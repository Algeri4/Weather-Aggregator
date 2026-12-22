import hashlib
from typing import cast

import requests

from domain.localizzazione.base import ErroreGeocoding, ILocalita
from domain.modello import Localita
from domain.porte import ICache


class GeocoderOpenMeteo(ILocalita):
    """Adattatore per Open-Meteo Geocoding API con supporto cache (R-01, R-05)."""

    BASE_URL = "https://geocoding-api.open-meteo.com/v1/search"
    ATTRIBUZIONE = "Weather data by Open-Meteo.com"

    def __init__(
        self,
        cache: ICache,
        timeout: float = 3.0,
        ttl_secondi: int = 86400,
        count: int = 5,
        language: str = "it",
    ) -> None:
        self.cache = cache
        self.timeout = timeout
        self.ttl_secondi = ttl_secondi
        self.count = count
        self.language = language

    def cerca(self, nome: str) -> list[Localita]:
        query = " ".join(nome.split())
        if not query:
            return []

        chiave = self._chiave_cache(query)
        in_cache = self.cache.leggi(chiave)
        if in_cache is not None:
            return cast(list[Localita], in_cache)

        payload = self._chiama_api(query)
        risultati = self._mappa_risultati(payload)
        self.cache.scrivi(chiave, risultati, self.ttl_secondi)
        return risultati

    def _chiama_api(self, query: str) -> dict:
        params = {
            "name": query,
            "count": self.count,
            "language": self.language,
            "format": "json",
        }
        try:
            response = requests.get(self.BASE_URL, params=params, timeout=self.timeout)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ErroreGeocoding(
                "Errore durante l'interrogazione di Open-Meteo Geocoding"
            ) from exc

        if not isinstance(payload, dict):
            raise ErroreGeocoding("Risposta non valida da Open-Meteo Geocoding")
        return payload

    def _mappa_risultati(self, payload: dict) -> list[Localita]:
        risultati_grezzi = payload.get("results") or []
        try:
            return [self._mappa_localita(item) for item in risultati_grezzi]
        except (KeyError, TypeError, ValueError) as exc:
            raise ErroreGeocoding("Formato risultati non valido da Open-Meteo Geocoding") from exc

    def _chiave_cache(self, query: str) -> str:
        raw = f"{query.lower()}|{self.count}|{self.language}"
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return f"geo:{digest}"

    @staticmethod
    def _mappa_localita(item: dict) -> Localita:
        return Localita(
            nome=str(item["name"]),
            regione=str(item.get("admin1") or ""),
            paese=str(item.get("country") or ""),
            latitudine=float(item["latitude"]),
            longitudine=float(item["longitude"]),
        )
