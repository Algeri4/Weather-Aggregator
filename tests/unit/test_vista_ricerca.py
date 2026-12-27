import json
from pathlib import Path

import pytest
import requests
import responses
from django.core.cache import cache
from django.test import Client

from domain.localizzazione import GeocoderOpenMeteo

# Il TTL del geocoding è letto dai parametri in database (R-07).
pytestmark = pytest.mark.django_db

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


@pytest.fixture(autouse=True)
def _cache_isolata(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-ricerca-localita",
        }
    }
    cache.clear()


def test_pagina_iniziale_e_cerca_senza_query():
    client = Client()
    for url in ("/", "/cerca"):
        response = client.get(url)
        html = response.content.decode("utf-8")
        assert response.status_code == 200
        assert 'name="q"' in html
        assert "Weather data by Open-Meteo.com" in html
        assert "Inserire una località." not in html


def test_pulsante_amministrazione_porta_al_login_dell_admin():
    client = Client()
    html = client.get("/").content.decode("utf-8")
    assert 'href="/admin/"' in html
    # Senza login l'admin rimanda alla pagina di accesso: le fonti restano protette.
    response = client.get("/admin/")
    assert response.status_code == 302
    assert "/admin/login/" in response["Location"]


def test_cerca_stringa_vuota_mostra_avviso():
    client = Client()
    response = client.get("/cerca", {"q": "   "})
    html = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Inserire una località." in html


@responses.activate
def test_cerca_valida_mostra_risultati_link_e_usa_cache():
    payload = json.loads((FIXTURES_DIR / "open_meteo_geocoding.json").read_text(encoding="utf-8"))
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json=payload, status=200)

    client = Client()
    prima = client.get("/cerca", {"q": "Bergamo"})
    seconda = client.get("/cerca", {"q": "Bergamo"})
    html = prima.content.decode("utf-8")

    assert prima.status_code == 200
    assert seconda.status_code == 200
    assert "Bergamo" in html
    assert "Lombardia" in html
    assert "Italia" in html
    assert 'href="/previsione?lat=45.69601&amp;lon=9.66721&amp;nome=Bergamo"' in html
    assert "Weather data by Open-Meteo.com" in html
    assert len(responses.calls) == 1


@responses.activate
def test_cerca_localita_inesistente_mostra_messaggio():
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json={}, status=200)

    client = Client()
    response = client.get("/cerca", {"q": "InesistenteXYZ"})
    html = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Località non trovata." in html


@responses.activate
def test_cerca_errore_servizio_esterno_restituisce_503():
    responses.add(
        responses.GET,
        GeocoderOpenMeteo.BASE_URL,
        body=requests.Timeout("Timeout"),
    )

    client = Client()
    response = client.get("/cerca", {"q": "Bergamo"})
    html = response.content.decode("utf-8")

    assert response.status_code == 503
    assert "Servizio di ricerca località temporaneamente non disponibile." in html
    assert "Traceback" not in html
