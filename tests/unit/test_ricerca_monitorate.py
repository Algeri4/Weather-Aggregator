"""R-11: le località monitorate compaiono nella ricerca con le loro coordinate esatte."""

import pytest
import requests
import responses
from django.core.cache import cache
from django.test import Client

from domain.localizzazione import GeocoderOpenMeteo
from infrastruttura.models import LocalitaMonitorata

pytestmark = pytest.mark.django_db

BERGAMO_GEOCODING = {
    "name": "Bergamo",
    "admin1": "Lombardia",
    "country": "Italia",
    "latitude": 45.69601,
    "longitude": 9.66721,
}


@pytest.fixture(autouse=True)
def _ambiente(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-ricerca-monitorate",
        }
    }
    cache.clear()
    LocalitaMonitorata.objects.create(
        nome="Valbrembo",
        regione="Lombardia",
        paese="Italia",
        latitudine=45.7195,
        longitudine=9.6101,
    )


def _cerca(testo: str) -> str:
    return Client().get("/cerca", {"q": testo}).content.decode("utf-8")


@responses.activate
def test_localita_monitorata_trovata_anche_se_assente_dal_geocoding():
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json={})
    html = _cerca("valbrembo")
    assert "Località non trovata." not in html
    assert "/previsione?lat=45.7195&amp;lon=9.6101&amp;nome=Valbrembo" in html


@responses.activate
def test_monitorata_prima_dei_risultati_del_geocoding_senza_duplicati():
    LocalitaMonitorata.objects.create(
        nome="Bergamo", regione="Lombardia", paese="Italia", latitudine=45.696, longitudine=9.6672
    )
    # Il geocoding restituisce Bergamo con le stesse coordinate a 4 decimali: non è ripetuta.
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json={"results": [BERGAMO_GEOCODING]})
    html = _cerca("bergamo")
    assert html.count('class="risultato"') == 1
    assert "lat=45.696&amp;lon=9.6672" in html


@responses.activate
def test_monitorata_mostrata_anche_con_geocoding_non_disponibile():
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, body=requests.ConnectionError())
    html = _cerca("valbrembo")
    assert "Valbrembo" in html
    assert "temporaneamente" not in html


@responses.activate
def test_localita_monitorata_disattivata_non_compare():
    LocalitaMonitorata.objects.update(attiva=False)
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json={})
    assert "Località non trovata." in _cerca("valbrembo")
