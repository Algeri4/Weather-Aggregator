"""Test di NF-01: tempi di risposta con dati in cache e timeout massimo per fonte."""

import time

import pytest
import responses
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client
from test_vista_previsione import (  # pyrefly: ignore[missing-import]
    LAT,
    LON,
    payload_met_norway,
    payload_open_meteo,
)

from domain.acquisizione import MetNorwayAdapter, OpenMeteoAdapter
from gestione.models import FonteMeteo

RICHIESTE = 20
TEMPO_MEDIO_MASSIMO_S = 0.5


@pytest.fixture(autouse=True)
def _ambiente(settings, db):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-prestazioni",
        }
    }
    settings.WEATHER_AGGREGATOR = {"FONTI_ATTIVE": ["open_meteo", "met_norway"], "PESI": {}}
    FonteMeteo.objects.all().delete()
    cache.clear()


@responses.activate
def test_venti_richieste_in_cache_entro_500_ms_in_media():
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json=payload_open_meteo(4.0))
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=payload_met_norway(6.0))
    client = Client()
    parametri = {"lat": LAT, "lon": LON, "nome": "Bergamo"}
    assert client.get("/previsione", parametri).status_code == 200  # riempie la cache

    inizio = time.perf_counter()
    for _ in range(RICHIESTE):
        assert client.get("/previsione", parametri).status_code == 200
    tempo_medio = (time.perf_counter() - inizio) / RICHIESTE

    assert tempo_medio <= TEMPO_MEDIO_MASSIMO_S
    assert len(responses.calls) == 2  # solo la prima richiesta interroga le fonti


def test_timeout_di_una_fonte_non_supera_3_secondi():
    fonte = FonteMeteo(nome="open_meteo", timeout_secondi=5.0)
    with pytest.raises(ValidationError) as errore:
        fonte.full_clean()
    assert "timeout_secondi" in errore.value.message_dict
