from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from domain.acquisizione.base import (
    AdattatoreMeteo,
    CostruttoreSerie,
    ErroreSorgenteMeteo,
    da_epoch,
)
from domain.modello import SerieGrezza, Variabile


class WeatherApiAdapter(AdattatoreMeteo):
    BASE_URL = "https://api.weatherapi.com/v1/forecast.json"
    nome_fonte = "weatherapi"
    attribuzione = "Powered by WeatherAPI.com"

    def __init__(
        self,
        api_key: str,
        days: int = 3,
        timeout: float = 3.0,
        base_url: str | None = None,
        attribuzione: str | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.days = days
        self.timeout = timeout
        self.base_url = base_url or self.BASE_URL
        self.attribuzione = attribuzione or self.attribuzione

    def _scarica_json(self, lat: float, lon: float) -> dict:
        if self.api_key == "":
            raise ErroreSorgenteMeteo("API key mancante per WeatherAPI.com.")

        parametri = {
            "key": self.api_key,
            "q": f"{lat:.4f},{lon:.4f}",
            "days": self.days,
            "aqi": "no",
            "alerts": "no",
        }

        try:
            risposta = requests.get(self.base_url, params=parametri, timeout=self.timeout)
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreSorgenteMeteo("Errore durante la chiamata a WeatherAPI.com.") from err

        return dati

    def _converti(self, dati: dict) -> list[SerieGrezza]:
        costruttore = CostruttoreSerie(
            self.nome_fonte,
            {Variabile.TEMPERATURA: "°C", Variabile.PRECIPITAZIONI: "mm", Variabile.VENTO: "km/h"},
        )
        fuso = ZoneInfo(dati.get("location", {}).get("tz_id") or "UTC")
        for giorno in dati["forecast"]["forecastday"]:
            for ora in giorno["hour"]:
                istante = self._istante(ora, fuso)
                costruttore.aggiungi(Variabile.TEMPERATURA, istante, ora.get("temp_c"))
                costruttore.aggiungi(Variabile.PRECIPITAZIONI, istante, ora.get("precip_mm"))
                costruttore.aggiungi(Variabile.VENTO, istante, ora.get("wind_kph"))
        return costruttore.costruisci()

    @staticmethod
    def _istante(ora: dict, fuso: ZoneInfo) -> datetime:
        """Usa `time_epoch` (UTC) se presente, altrimenti l'ora locale `time` della località."""
        if "time_epoch" in ora:
            return da_epoch(ora["time_epoch"])
        return datetime.fromisoformat(ora["time"].replace(" ", "T")).replace(tzinfo=fuso)
