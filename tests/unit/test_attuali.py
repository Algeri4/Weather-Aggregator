"""Test dei valori dell'ora corrente mostrati accanto al nome della località."""

import pytest
import responses
from django.core.cache import cache
from django.test import Client
from test_vista_previsione import (  # pyrefly: ignore[missing-import]
    LAT,
    LON,
    payload_met_norway,
    payload_open_meteo,
)

from domain.acquisizione import MetNorwayAdapter, OpenMeteoAdapter
from gestione.models import FonteMeteo


@pytest.fixture(autouse=True)
def _ambiente(settings, db):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-attuali",
        }
    }
    settings.WEATHER_AGGREGATOR = {"FONTI_ATTIVE": ["open_meteo", "met_norway"], "PESI": {}}
    FonteMeteo.objects.all().delete()
    cache.clear()


@responses.activate
def test_valori_attuali_col_metodo_configurato_senza_nuove_chiamate():
    # Open-Meteo: 4 °C, 10 km/h; MET Norway: 6 °C, 2 m/s = 7,2 km/h; precipitazioni 0.
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json=payload_open_meteo(4.0))
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=payload_met_norway(6.0))

    risposta = Client().get("/previsione", {"lat": LAT, "lon": LON, "nome": "Bergamo"})
    attuali = risposta.context["attuali"]
    html = risposta.content.decode("utf-8")

    assert risposta.status_code == 200
    assert attuali["temperatura"] == pytest.approx(5.0)
    assert attuali["precipitazioni"] == pytest.approx(0.0)
    assert attuali["vento"] == pytest.approx(8.6)
    assert attuali["metodo"].value == "media"  # metodo predefinito
    assert "Ora attuale" in html
    assert len(responses.calls) == 2  # una chiamata per fonte: le tre variabili usano la cache


@responses.activate
def test_fonti_insufficienti_nessun_valore_attuale():
    responses.add(responses.GET, OpenMeteoAdapter.BASE_URL, json=payload_open_meteo(4.0))
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, status=503)

    risposta = Client().get("/previsione", {"lat": LAT, "lon": LON, "nome": "Bergamo"})

    # Con una sola fonte la previsione principale non si può calcolare: niente valori attuali.
    assert risposta.status_code == 503
    assert "attuali" not in risposta.context
