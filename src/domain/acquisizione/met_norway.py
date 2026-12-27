from datetime import datetime, timedelta

import requests

from domain.acquisizione.base import AdattatoreMeteo, CostruttoreSerie, ErroreSorgenteMeteo
from domain.modello import SerieGrezza, Variabile


class MetNorwayAdapter(AdattatoreMeteo):
    BASE_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
    USER_AGENT = "WeatherAggregator/1.0 (https://github.com/Algeri4/Weather-Aggregator)"
    nome_fonte = "met_norway"
    attribuzione = "Data from MET Norway"

    def __init__(
        self,
        timeout: float = 3.0,
        base_url: str | None = None,
        attribuzione: str | None = None,
    ) -> None:
        self.timeout = timeout
        self.base_url = base_url or self.BASE_URL
        self.attribuzione = attribuzione or self.attribuzione

    def _scarica_json(self, lat: float, lon: float) -> dict:
        parametri = {
            "lat": round(lat, 4),
            "lon": round(lon, 4),
        }
        headers = {"User-Agent": self.USER_AGENT}

        try:
            risposta = requests.get(
                self.base_url,
                params=parametri,
                headers=headers,
                timeout=self.timeout,
            )
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreSorgenteMeteo("Errore durante la chiamata a MET Norway.") from err

        return dati

    def _converti(self, dati: dict) -> list[SerieGrezza]:
        costruttore = CostruttoreSerie(
            self.nome_fonte,
            {Variabile.TEMPERATURA: "°C", Variabile.PRECIPITAZIONI: "mm", Variabile.VENTO: "m/s"},
        )
        for slot in dati["properties"]["timeseries"]:
            istante = datetime.fromisoformat(slot["time"].replace("Z", "+00:00"))
            dettagli = slot["data"]["instant"]["details"]
            costruttore.aggiungi(Variabile.TEMPERATURA, istante, dettagli.get("air_temperature"))
            costruttore.aggiungi(Variabile.VENTO, istante, dettagli.get("wind_speed"))
            self._aggiungi_precipitazione(costruttore, istante, slot["data"])
        return costruttore.costruisci()

    @staticmethod
    def _aggiungi_precipitazione(
        costruttore: CostruttoreSerie, istante: datetime, dati_slot: dict
    ) -> None:
        """`next_N_hours` si riferisce a [t, t+N h): la quantità va riferita a t+1h, ..., t+N h."""
        for chiave, ore in (("next_1_hours", 1), ("next_6_hours", 6)):
            quantita = dati_slot.get(chiave, {}).get("details", {}).get("precipitation_amount")
            if quantita is not None:
                costruttore.ripartisci_precipitazione(
                    istante + timedelta(hours=ore), float(quantita), ore
                )
                return
