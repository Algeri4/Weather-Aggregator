from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from domain.acquisizione.base import AdattatoreMeteo, CostruttoreSerie, ErroreSorgenteMeteo
from domain.modello import SerieGrezza, Variabile


class OpenMeteoAdapter(AdattatoreMeteo):
    BASE_URL = "https://api.open-meteo.com/v1/forecast"
    nome_fonte = "open_meteo"
    attribuzione = "Weather data by Open-Meteo.com"

    def __init__(
        self,
        forecast_days: int = 4,
        timeout: float = 3.0,
        base_url: str | None = None,
        attribuzione: str | None = None,
    ) -> None:
        self.forecast_days = forecast_days
        self.timeout = timeout
        self.base_url = base_url or self.BASE_URL
        self.attribuzione = attribuzione or self.attribuzione

    def _scarica_json(self, lat: float, lon: float) -> dict:
        parametri = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "hourly": "temperature_2m,precipitation,wind_speed_10m",
            "timezone": "GMT",
            "forecast_days": self.forecast_days,
        }

        try:
            risposta = requests.get(self.base_url, params=parametri, timeout=self.timeout)
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreSorgenteMeteo("Errore durante la chiamata a Open-Meteo.") from err

        return dati

    def _converti(self, dati: dict) -> list[SerieGrezza]:
        costruttore = CostruttoreSerie(
            self.nome_fonte,
            {Variabile.TEMPERATURA: "°C", Variabile.PRECIPITAZIONI: "mm", Variabile.VENTO: "km/h"},
        )
        # Con timezone=GMT gli orari sono già in UTC; il campo "timezone" li rende univoci
        # anche per risposte ottenute con un fuso diverso.
        fuso = ZoneInfo(dati.get("timezone") or "GMT")
        orario = dati["hourly"]
        for i, testo in enumerate(orario["time"]):
            istante = datetime.fromisoformat(testo).replace(tzinfo=fuso)
            costruttore.aggiungi(Variabile.TEMPERATURA, istante, orario["temperature_2m"][i])
            costruttore.aggiungi(Variabile.PRECIPITAZIONI, istante, orario["precipitation"][i])
            costruttore.aggiungi(Variabile.VENTO, istante, orario["wind_speed_10m"][i])
        return costruttore.costruisci()
