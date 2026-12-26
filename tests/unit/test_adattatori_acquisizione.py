import json
from pathlib import Path

import pytest
import responses

from domain.acquisizione import (
    AdattatoreMeteo,
    ErroreSorgenteMeteo,
    MetNorwayAdapter,
    OpenMeteoAdapter,
    OpenWeatherMapAdapter,
    VisualCrossingAdapter,
    WeatherApiAdapter,
)

LAT_BERGAMO = 45.6960
LON_BERGAMO = 9.6672


def leggi_fixture(nome_file: str) -> dict:
    percorso = Path("tests/fixtures") / nome_file
    return json.loads(percorso.read_text(encoding="utf-8"))


@responses.activate
def test_open_meteo_adapter():
    payload = leggi_fixture("open_meteo_forecast.json")
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json=payload, status=200)

    adapter = OpenMeteoAdapter()
    risultato = adapter.scarica_previsione(LAT_BERGAMO, LON_BERGAMO)

    assert {s.fonte for s in risultato} == {"open_meteo"}
    assert len(risultato) == 3


@responses.activate
def test_met_norway_adapter_invia_user_agent():
    payload = leggi_fixture("met_norway_forecast.json")
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=payload, status=200)

    adapter = MetNorwayAdapter()
    risultato = adapter.scarica_previsione(LAT_BERGAMO, LON_BERGAMO)

    assert {s.fonte for s in risultato} == {"met_norway"}
    assert responses.calls[0].request.headers["User-Agent"] == MetNorwayAdapter.USER_AGENT


@responses.activate
def test_visual_crossing_adapter():
    payload = leggi_fixture("visual_crossing_forecast.json")
    url_atteso = f"{VisualCrossingAdapter.BASE_URL}/45.6960,9.6672/today/next3days"
    responses.add(responses.GET, url_atteso, json=payload, status=200)

    adapter = VisualCrossingAdapter(api_key="chiave-finta")
    risultato = adapter.scarica_previsione(LAT_BERGAMO, LON_BERGAMO)

    assert {s.fonte for s in risultato} == {"visual_crossing"}


@responses.activate
def test_weatherapi_adapter():
    payload = leggi_fixture("weatherapi_forecast.json")
    responses.add(responses.GET, WeatherApiAdapter.BASE_URL, json=payload, status=200)

    adapter = WeatherApiAdapter(api_key="chiave-finta")
    risultato = adapter.scarica_previsione(LAT_BERGAMO, LON_BERGAMO)

    assert {s.fonte for s in risultato} == {"weatherapi"}


@responses.activate
def test_openweathermap_adapter():
    payload = leggi_fixture("openweathermap_forecast.json")
    responses.add(responses.GET, OpenWeatherMapAdapter.BASE_URL, json=payload, status=200)

    adapter = OpenWeatherMapAdapter(api_key="chiave-finta")
    risultato = adapter.scarica_previsione(LAT_BERGAMO, LON_BERGAMO)

    assert {s.fonte for s in risultato} == {"openweathermap"}


def test_errore_se_api_key_vuota():
    with pytest.raises(ErroreSorgenteMeteo):
        VisualCrossingAdapter(api_key="").scarica_previsione(LAT_BERGAMO, LON_BERGAMO)

    with pytest.raises(ErroreSorgenteMeteo):
        WeatherApiAdapter(api_key="").scarica_previsione(LAT_BERGAMO, LON_BERGAMO)

    with pytest.raises(ErroreSorgenteMeteo):
        OpenWeatherMapAdapter(api_key="").scarica_previsione(LAT_BERGAMO, LON_BERGAMO)


@responses.activate
def test_errore_http_adapter():
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, status=503)

    adapter = OpenMeteoAdapter()
    with pytest.raises(ErroreSorgenteMeteo):
        adapter.scarica_previsione(LAT_BERGAMO, LON_BERGAMO)


@responses.activate
def test_risposta_malformata_diventa_errore_sorgente():
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json={"inattesa": 1}, status=200)

    with pytest.raises(ErroreSorgenteMeteo):
        OpenMeteoAdapter().scarica_previsione(LAT_BERGAMO, LON_BERGAMO)


def test_classe_base_non_implementata():
    with pytest.raises(NotImplementedError):
        AdattatoreMeteo().scarica_previsione(LAT_BERGAMO, LON_BERGAMO)


@responses.activate
def test_array_incompleto_diventa_errore_sorgente():
    payload = leggi_fixture("open_meteo_forecast.json")
    payload["hourly"]["temperature_2m"] = [1.0]
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json=payload, status=200)

    with pytest.raises(ErroreSorgenteMeteo):
        OpenMeteoAdapter().scarica_previsione(LAT_BERGAMO, LON_BERGAMO)
