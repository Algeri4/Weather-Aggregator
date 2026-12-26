import os

import pytest
from dotenv import load_dotenv

from domain.acquisizione import (
    MetNorwayAdapter,
    OpenMeteoAdapter,
    OpenWeatherMapAdapter,
    VisualCrossingAdapter,
    WeatherApiAdapter,
)
from domain.localizzazione import GeocoderOpenMeteo
from domain.porte import ICache


class _CacheVuota(ICache):
    def leggi(self, chiave: str) -> object | None:
        return None

    def scrivi(self, chiave: str, valore: object, ttl_secondi: int) -> None:
        return None


@pytest.mark.live
def test_flusso_completo_api_reali():
    load_dotenv()

    vc_key = os.getenv("VISUAL_CROSSING_API_KEY", "").strip()
    wa_key = os.getenv("WEATHERAPI_KEY", "").strip()
    ow_key = os.getenv("OPENWEATHER_API_KEY", "").strip()
    assert vc_key and wa_key and ow_key, "Inserisci le 3 API key nel file .env"

    # 1. Chiamata reale al Geocoding per ottenere le coordinate di Bergamo
    geocoding = GeocoderOpenMeteo(cache=_CacheVuota(), ttl_secondi=60, timeout=5.0)
    localita_trovate = geocoding.cerca("Bergamo")
    assert len(localita_trovate) > 0

    bergamo = localita_trovate[0]
    lat = bergamo.latitudine
    lon = bergamo.longitudine

    # 2. Chiamate reali alle 5 API meteo: ogni adattatore restituisce 3 SerieGrezza (ADR-004)
    adattatori = [
        OpenMeteoAdapter(timeout=5.0),
        MetNorwayAdapter(timeout=5.0),
        VisualCrossingAdapter(api_key=vc_key, timeout=5.0),
        WeatherApiAdapter(api_key=wa_key, timeout=5.0),
        OpenWeatherMapAdapter(api_key=ow_key, timeout=5.0),
    ]
    for adattatore in adattatori:
        serie = adattatore.scarica_previsione(lat, lon)
        assert len(serie) == 3, adattatore.nome_fonte
        assert all(s.valori for s in serie), adattatore.nome_fonte
        assert all(t.tzinfo is not None for s in serie for t, _ in s.valori)
