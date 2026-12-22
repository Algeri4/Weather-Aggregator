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
    geocoding = GeocoderOpenMeteo(cache=_CacheVuota(), timeout=5.0)
    localita_trovate = geocoding.cerca("Bergamo")
    localita_trovate = geocoding.cerca_localita("Bergamo")
    assert len(localita_trovate) > 0

    bergamo = localita_trovate[0]
    lat = bergamo.latitudine
    lon = bergamo.longitudine

    # 2. Chiamate reali alle 5 API meteo usando le coordinate appena trovate
    dati_open_meteo = OpenMeteoAdapter(timeout=5.0).scarica_previsione(lat, lon)
    assert "hourly" in dati_open_meteo["dati"]
    assert "temperature_2m" in dati_open_meteo["dati"]["hourly"]

    dati_met_norway = MetNorwayAdapter(timeout=5.0).scarica_previsione(lat, lon)
    assert "properties" in dati_met_norway["dati"]
    assert "timeseries" in dati_met_norway["dati"]["properties"]

    dati_visual_crossing = VisualCrossingAdapter(
        api_key=vc_key,
        timeout=5.0,
    ).scarica_previsione(lat, lon)
    assert "days" in dati_visual_crossing["dati"]
    assert len(dati_visual_crossing["dati"]["days"]) > 0

    dati_weatherapi = WeatherApiAdapter(
        api_key=wa_key,
        timeout=5.0,
    ).scarica_previsione(lat, lon)
    assert "forecast" in dati_weatherapi["dati"]
    assert "forecastday" in dati_weatherapi["dati"]["forecast"]

    dati_openweather = OpenWeatherMapAdapter(
        api_key=ow_key,
        timeout=5.0,
    ).scarica_previsione(lat, lon)
    assert "list" in dati_openweather["dati"]
    assert len(dati_openweather["dati"]["list"]) > 0
