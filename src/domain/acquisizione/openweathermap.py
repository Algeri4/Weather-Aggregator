import requests

from domain.acquisizione.base import AdattatoreMeteo, ErroreSorgenteMeteo


class OpenWeatherMapAdapter(AdattatoreMeteo):
    BASE_URL = "https://api.openweathermap.org/data/2.5/forecast"
    nome_fonte = "openweathermap"
    attribuzione = "Weather data provided by OpenWeather"

    def __init__(self, api_key: str, timeout: float = 3.0) -> None:
        self.api_key = api_key.strip()
        self.timeout = timeout

    def scarica_previsione(self, lat: float, lon: float) -> dict:
        if self.api_key == "":
            raise ErroreSorgenteMeteo("API key mancante per OpenWeatherMap.")

        parametri = {
            "lat": round(lat, 4),
            "lon": round(lon, 4),
            "appid": self.api_key,
            "units": "metric",
        }

        try:
            risposta = requests.get(self.BASE_URL, params=parametri, timeout=self.timeout)
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreSorgenteMeteo("Errore durante la chiamata a OpenWeatherMap.") from err

        return {
            "fonte": self.nome_fonte,
            "attribuzione": self.attribuzione,
            "dati": dati,
        }
