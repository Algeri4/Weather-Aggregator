import requests

from domain.acquisizione.base import AdattatoreMeteo, ErroreSorgenteMeteo


class WeatherApiAdapter(AdattatoreMeteo):
    BASE_URL = "https://api.weatherapi.com/v1/forecast.json"
    nome_fonte = "weatherapi"
    attribuzione = "Powered by WeatherAPI.com"

    def __init__(self, api_key: str, days: int = 3, timeout: float = 3.0) -> None:
        self.api_key = api_key.strip()
        self.days = days
        self.timeout = timeout

    def scarica_previsione(self, lat: float, lon: float) -> dict:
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
            risposta = requests.get(self.BASE_URL, params=parametri, timeout=self.timeout)
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreSorgenteMeteo("Errore durante la chiamata a WeatherAPI.com.") from err

        return {
            "fonte": self.nome_fonte,
            "attribuzione": self.attribuzione,
            "dati": dati,
        }
