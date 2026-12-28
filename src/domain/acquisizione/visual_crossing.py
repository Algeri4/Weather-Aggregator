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


class VisualCrossingAdapter(AdattatoreMeteo):
    BASE_URL = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline"
    nome_fonte = "visual_crossing"
    attribuzione = "Powered by Visual Crossing Weather"

    def __init__(
        self,
        api_key: str,
        timeout: float = 3.0,
        base_url: str | None = None,
        attribuzione: str | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.timeout = timeout
        self.base_url = (base_url or self.BASE_URL).rstrip("/")
        self.attribuzione = attribuzione or self.attribuzione

    def _scarica_json(self, lat: float, lon: float) -> dict:
        if self.api_key == "":
            raise ErroreSorgenteMeteo("API key mancante per Visual Crossing.")

        url = f"{self.base_url}/{lat:.4f},{lon:.4f}/today/next3days"
        parametri = {
            "unitGroup": "metric",
            "include": "hours",
            "elements": "datetime,datetimeEpoch,temp,precip,windspeed,source",
            "key": self.api_key,
            "contentType": "json",
        }

        try:
            risposta = requests.get(url, params=parametri, timeout=self.timeout)
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreSorgenteMeteo("Errore durante la chiamata a Visual Crossing.") from err

        return dati

    def scarica_previsione_e_osservazioni(
        self, lat: float, lon: float
    ) -> tuple[list[SerieGrezza], list[SerieGrezza]]:
        """Esegue una sola chiamata HTTP e separa previsioni ('fcst') e osservazioni ('obs')."""
        dati = self._scarica_json(lat, lon)
        try:
            previsioni = self._converti_con_filtro(dati, sorgente="fcst")
            osservazioni = self._converti_con_filtro(dati, sorgente="obs")
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as err:
            raise ErroreSorgenteMeteo(
                f"Formato della risposta non valido per la fonte {self.nome_fonte}."
            ) from err
        return previsioni, osservazioni

    def _converti(self, dati: dict) -> list[SerieGrezza]:
        return self._converti_con_filtro(dati)

    def _converti_con_filtro(self, dati: dict, sorgente: str | None = None) -> list[SerieGrezza]:
        costruttore = CostruttoreSerie(
            self.nome_fonte,
            {
                Variabile.TEMPERATURA: "°C",
                Variabile.PRECIPITAZIONI: "mm",
                Variabile.VENTO: "km/h",
            },
        )
        fuso = ZoneInfo(dati.get("timezone") or "UTC")
        for giorno in dati["days"]:
            for ora in giorno.get("hours", []):
                if sorgente is not None and ora.get("source") != sorgente:
                    continue
                istante = self._istante(giorno, ora, fuso)
                costruttore.aggiungi(Variabile.TEMPERATURA, istante, ora.get("temp"))
                costruttore.aggiungi(Variabile.PRECIPITAZIONI, istante, ora.get("precip"))
                costruttore.aggiungi(Variabile.VENTO, istante, ora.get("windspeed"))
        return costruttore.costruisci()

    @staticmethod
    def _istante(giorno: dict, ora: dict, fuso: ZoneInfo) -> datetime:
        """Usa `datetimeEpoch` (UTC) se presente, altrimenti data e ora locali della località."""
        if "datetimeEpoch" in ora:
            return da_epoch(ora["datetimeEpoch"])
        locale = datetime.fromisoformat(f"{giorno['datetime']}T{ora['datetime']}")
        return locale.replace(tzinfo=fuso)
