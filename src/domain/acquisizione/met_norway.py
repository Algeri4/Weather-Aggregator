import requests

from domain.acquisizione.base import AdattatoreMeteo, ErroreSorgenteMeteo


class MetNorwayAdapter(AdattatoreMeteo):
    BASE_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
    USER_AGENT = "WeatherAggregator/1.0 (https://github.com/Algeri4/Weather-Aggregator)"
    nome_fonte = "met_norway"
    attribuzione = "Data from MET Norway"

    def __init__(self, timeout: float = 3.0) -> None:
        self.timeout = timeout

    def scarica_previsione(self, lat: float, lon: float) -> dict:
        parametri = {
            "lat": round(lat, 4),
            "lon": round(lon, 4),
        }
        headers = {"User-Agent": self.USER_AGENT}

        try:
            risposta = requests.get(
                self.BASE_URL,
                params=parametri,
                headers=headers,
                timeout=self.timeout,
            )
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreSorgenteMeteo("Errore durante la chiamata a MET Norway.") from err

        return {
            "fonte": self.nome_fonte,
            "attribuzione": self.attribuzione,
            "dati": dati,
        }
