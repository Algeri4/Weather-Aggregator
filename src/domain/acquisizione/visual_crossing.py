import requests

from domain.acquisizione.base import AdattatoreMeteo, ErroreSorgenteMeteo


class VisualCrossingAdapter(AdattatoreMeteo):
    BASE_URL = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline"
    nome_fonte = "visual_crossing"
    attribuzione = "Powered by Visual Crossing Weather"

    def __init__(self, api_key: str, timeout: float = 3.0) -> None:
        self.api_key = api_key.strip()
        self.timeout = timeout

    def scarica_previsione(self, lat: float, lon: float) -> dict:
        if self.api_key == "":
            raise ErroreSorgenteMeteo("API key mancante per Visual Crossing.")

        url = f"{self.BASE_URL}/{lat:.4f},{lon:.4f}/today/next3days"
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

        return {
            "fonte": self.nome_fonte,
            "attribuzione": self.attribuzione,
            "dati": dati,
        }
