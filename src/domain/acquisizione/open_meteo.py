import requests

from domain.acquisizione.base import AdattatoreMeteo, ErroreSorgenteMeteo


class OpenMeteoAdapter(AdattatoreMeteo):
    BASE_URL = "https://api.open-meteo.com/v1/forecast"
    nome_fonte = "open_meteo"
    attribuzione = "Weather data by Open-Meteo.com"

    def __init__(self, forecast_days: int = 4, timeout: float = 3.0) -> None:
        self.forecast_days = forecast_days
        self.timeout = timeout

    def scarica_previsione(self, lat: float, lon: float) -> dict:
        parametri = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "hourly": "temperature_2m,precipitation,wind_speed_10m",
            "timezone": "auto",
            "forecast_days": self.forecast_days,
        }

        try:
            risposta = requests.get(self.BASE_URL, params=parametri, timeout=self.timeout)
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreSorgenteMeteo("Errore durante la chiamata a Open-Meteo.") from err

        return {
            "fonte": self.nome_fonte,
            "attribuzione": self.attribuzione,
            "dati": dati,
        }
