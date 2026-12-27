"""R-05: cache (hit, miss, scadenza) e fallback sulle fonti residue, con API simulate."""

import time

import pytest
import requests
import responses
from django.core.cache import cache
from django.test import Client
from test_vista_previsione import LAT, LON, payload_met_norway, payload_open_meteo

from domain.acquisizione import MetNorwayAdapter, OpenMeteoAdapter, WeatherApiAdapter
from gestione.models import FonteMeteo
from infrastruttura.cache import CacheDjango

PARAMETRI = {"lat": LAT, "lon": LON, "durata": 6}


@pytest.fixture(autouse=True)
def _ambiente_isolato(settings, monkeypatch, db):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-r05",
        }
    }
    settings.WEATHER_AGGREGATOR = {"FONTI_ATTIVE": ["open_meteo", "met_norway", "weatherapi"]}
    monkeypatch.setenv("WEATHERAPI_KEY", "chiave-finta")
    FonteMeteo.objects.all().delete()
    cache.clear()


def payload_weatherapi_senza_dati() -> dict:
    return {"location": {"tz_id": "UTC"}, "forecast": {"forecastday": []}}


def simula_fonti_valide():
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json=payload_open_meteo(4.0))
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=payload_met_norway(6.0))


@pytest.mark.parametrize(
    "guasto",
    [{"status": 429}, {"status": 500}, {"body": requests.Timeout("timeout")}],
    ids=["429", "500", "timeout"],
)
@responses.activate
def test_fonte_in_errore_esclusa_con_avviso_e_non_richiamata(guasto):
    simula_fonti_valide()
    responses.add(responses.GET, WeatherApiAdapter.BASE_URL, **guasto)

    prima = Client().get("/previsione", PARAMETRI)
    seconda = Client().get("/previsione", PARAMETRI)

    for risposta in (prima, seconda):
        assert risposta.status_code == 200
        assert risposta.context["previsione"].fonti_non_disponibili == ["weatherapi"]
        assert 'role="alert"' in risposta.content.decode("utf-8")
    assert len(responses.calls) == 3


@responses.activate
def test_fonte_senza_dati_nell_intervallo_segnalata():
    simula_fonti_valide()
    responses.add(responses.GET, WeatherApiAdapter.BASE_URL, json=payload_weatherapi_senza_dati())

    risposta = Client().get("/previsione", PARAMETRI)

    assert risposta.context["previsione"].fonti_non_disponibili == ["weatherapi"]
    assert "escluse dal calcolo: weatherapi" in risposta.content.decode("utf-8")


@pytest.mark.django_db
def test_voce_scaduta_non_viene_restituita(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "weather_cache",
        }
    }
    archivio = CacheDjango()
    archivio.scrivi("chiave", [1], 1)

    assert archivio.leggi("chiave") == [1]
    time.sleep(2.1)
    assert archivio.leggi("chiave") is None
