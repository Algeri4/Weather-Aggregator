"""Test della vista /previsione (R-02): validazione, errori ed end-to-end con API simulate."""

from datetime import UTC, datetime, timedelta

import pytest
import responses
from django.core.cache import cache
from django.test import Client

from domain.acquisizione import MetNorwayAdapter, OpenMeteoAdapter
from gestione.models import FonteMeteo

LAT, LON = 45.6960, 9.6672


@pytest.fixture(autouse=True)
def _ambiente_isolato(settings, db):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-previsione",
        }
    }
    settings.WEATHER_AGGREGATOR = {"FONTI_ATTIVE": ["open_meteo", "met_norway"], "PESI": {}}
    FonteMeteo.objects.all().delete()
    cache.clear()


def ora_corrente() -> datetime:
    return datetime.now(UTC).replace(minute=0, second=0, microsecond=0)


def payload_open_meteo(temperatura: float, ore: int = 30) -> dict:
    inizio = ora_corrente() - timedelta(hours=2)
    istanti = [inizio + timedelta(hours=k) for k in range(ore)]
    return {
        "timezone": "GMT",
        "hourly": {
            "time": [t.strftime("%Y-%m-%dT%H:%M") for t in istanti],
            "temperature_2m": [temperatura] * ore,
            "precipitation": [0.0] * ore,
            "wind_speed_10m": [10.0] * ore,
        },
    }


def payload_met_norway(temperatura: float, ore: int = 30) -> dict:
    inizio = ora_corrente() - timedelta(hours=2)
    return {
        "properties": {
            "timeseries": [
                {
                    "time": (inizio + timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "data": {
                        "instant": {"details": {"air_temperature": temperatura, "wind_speed": 2.0}},
                        "next_1_hours": {"details": {"precipitation_amount": 0.0}},
                    },
                }
                for k in range(ore)
            ]
        }
    }


@pytest.mark.django_db
@responses.activate
def test_previsione_end_to_end_con_due_fonti_simulate():
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json=payload_open_meteo(4.0))
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=payload_met_norway(6.0))

    risposta = Client().get(
        "/previsione",
        {"lat": LAT, "lon": LON, "nome": "Bergamo", "variabile": "temperatura", "durata": 6},
    )
    html = risposta.content.decode("utf-8")
    previsione = risposta.context["previsione"]

    assert risposta.status_code == 200
    assert "Bergamo" in html
    assert len(previsione.risultati) == 6
    assert all(r.statistiche.media == pytest.approx(5.0) for r in previsione.risultati)
    assert all(r.statistiche.minimo == 4.0 for r in previsione.risultati)
    assert "Weather data by Open-Meteo.com" in html
    assert "Data from MET Norway" in html


@pytest.mark.django_db
@responses.activate
def test_seconda_richiesta_non_richiama_le_api():
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json=payload_open_meteo(4.0))
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=payload_met_norway(6.0))
    client = Client()
    parametri = {"lat": LAT, "lon": LON, "durata": 6}

    client.get("/previsione", {**parametri, "variabile": "temperatura"})
    client.get("/previsione", {**parametri, "variabile": "vento"})

    assert len(responses.calls) == 2


@pytest.mark.django_db
@responses.activate
def test_una_sola_fonte_disponibile_mostra_avviso():
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json=payload_open_meteo(4.0))
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, status=503)

    risposta = Client().get("/previsione", {"lat": LAT, "lon": LON})
    html = risposta.content.decode("utf-8")

    assert risposta.status_code == 503
    assert "Meno di due fonti" in html
    assert "met_norway" in html


@pytest.mark.parametrize(
    "parametri",
    [
        {},
        {"lat": "abc", "lon": LON},
        {"lat": 95, "lon": LON},
        {"lat": LAT, "lon": LON, "variabile": "umidita"},
        {"lat": LAT, "lon": LON, "durata": "tante"},
    ],
)
def test_parametri_non_validi_restituiscono_400(parametri):
    risposta = Client().get("/previsione", parametri)

    assert risposta.status_code == 400
    assert risposta.context["messaggio"]


def test_intervallo_oltre_72_ore_restituisce_400_con_modulo():
    risposta = Client().get("/previsione", {"lat": LAT, "lon": LON, "inizio": 48, "durata": 48})
    html = risposta.content.decode("utf-8")

    assert risposta.status_code == 400
    assert "72 ore" in html
    assert 'name="variabile"' in html
