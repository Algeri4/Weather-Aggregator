import requests

from domain.acquisizione.base import (
    AdattatoreMeteo,
    CostruttoreSerie,
    ErroreSorgenteMeteo,
    da_epoch,
)
from domain.modello import SerieGrezza, Variabile


class OpenWeatherMapAdapter(AdattatoreMeteo):
    BASE_URL = "https://api.openweathermap.org/data/2.5/forecast"
    nome_fonte = "openweathermap"
    attribuzione = "Weather data provided by OpenWeather"

    def __init__(
        self,
        api_key: str,
        timeout: float = 3.0,
        base_url: str | None = None,
        attribuzione: str | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.timeout = timeout
        self.base_url = base_url or self.BASE_URL
        self.attribuzione = attribuzione or self.attribuzione

    def _scarica_json(self, lat: float, lon: float) -> dict:
        if self.api_key == "":
            raise ErroreSorgenteMeteo("API key mancante per OpenWeatherMap.")

        parametri = {
            "lat": round(lat, 4),
            "lon": round(lon, 4),
            "appid": self.api_key,
            "units": "metric",
        }

        try:
            risposta = requests.get(self.base_url, params=parametri, timeout=self.timeout)
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreSorgenteMeteo("Errore durante la chiamata a OpenWeatherMap.") from err

        return dati

    def _converti(self, dati: dict) -> list[SerieGrezza]:
        costruttore = CostruttoreSerie(
            self.nome_fonte,
            {Variabile.TEMPERATURA: "°C", Variabile.PRECIPITAZIONI: "mm", Variabile.VENTO: "m/s"},
        )
        for slot in dati["list"]:
            istante = da_epoch(slot["dt"])
            costruttore.aggiungi(Variabile.TEMPERATURA, istante, slot["main"].get("temp"))
            costruttore.aggiungi(Variabile.VENTO, istante, slot.get("wind", {}).get("speed"))
            # rain.3h e snow.3h: volume delle ultime 3 ore, cioè della finestra (dt-3h, dt].
            # L'assenza del campo significa "nessuna precipitazione" (0 mm), non dato mancante.
            pioggia = slot.get("rain", {}).get("3h", 0.0)
            neve = slot.get("snow", {}).get("3h", 0.0)
            costruttore.ripartisci_precipitazione(istante, float(pioggia) + float(neve), 3)
        return costruttore.costruisci()
