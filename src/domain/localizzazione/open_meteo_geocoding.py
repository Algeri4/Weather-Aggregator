from dataclasses import dataclass

import requests


class ErroreGeocoding(Exception):
    """Errore sollevato quando il servizio di geocoding non risponde o fallisce."""


@dataclass
class Localita:
    id_esterno: int
    nome: str
    latitudine: float
    longitudine: float
    fuso_orario: str
    paese: str
    regione: str | None = None


class OpenMeteoGeocoding:
    BASE_URL = "https://geocoding-api.open-meteo.com/v1/search"
    ATTRIBUZIONE = "Weather data by Open-Meteo.com"

    def __init__(self, timeout: float = 3.0) -> None:
        self.timeout = timeout

    def cerca_localita(
        self,
        nome: str,
        count: int = 5,
        language: str = "it",
    ) -> list[Localita]:
        testo = nome.strip()
        if testo == "":
            return []

        parametri = {
            "name": testo,
            "count": count,
            "language": language,
            "format": "json",
        }

        try:
            risposta = requests.get(self.BASE_URL, params=parametri, timeout=self.timeout)
            risposta.raise_for_status()
            dati = risposta.json()
        except (requests.RequestException, ValueError) as err:
            raise ErroreGeocoding("Errore nella ricerca della località.") from err

        risultati = []
        for elemento in dati.get("results", []):
            localita = Localita(
                id_esterno=int(elemento["id"]),
                nome=str(elemento["name"]),
                latitudine=float(elemento["latitude"]),
                longitudine=float(elemento["longitude"]),
                fuso_orario=str(elemento.get("timezone", "UTC")),
                paese=str(elemento.get("country", "")),
                regione=elemento.get("admin1"),
            )
            risultati.append(localita)

        return risultati