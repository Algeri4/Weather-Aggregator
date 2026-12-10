import json
from pathlib import Path

import pytest
import responses

from domain.localizzazione import ErroreGeocoding, OpenMeteoGeocoding


def leggi_fixture(nome_file: str) -> dict:
    percorso = Path("tests/fixtures") / nome_file
    return json.loads(percorso.read_text(encoding="utf-8"))


@responses.activate
def test_cerca_localita_valida():
    payload = leggi_fixture("open_meteo_geocoding.json")
    responses.add(responses.GET, OpenMeteoGeocoding.BASE_URL, json=payload, status=200)

    client = OpenMeteoGeocoding()
    risultati = client.cerca_localita("Bergamo")

    assert len(risultati) == 1
    assert risultati[0].nome == "Bergamo"
    assert risultati[0].latitudine == pytest.approx(45.69601)
    assert risultati[0].longitudine == pytest.approx(9.66721)


def test_cerca_localita_stringa_vuota():
    client = OpenMeteoGeocoding()
    assert client.cerca_localita("   ") == []


@responses.activate
def test_cerca_localita_nessun_risultato():
    responses.add(responses.GET, OpenMeteoGeocoding.BASE_URL, json={}, status=200)

    client = OpenMeteoGeocoding()
    assert client.cerca_localita("CittaInesistenteXYZ") == []


@responses.activate
def test_cerca_localita_errore_server():
    responses.add(responses.GET, OpenMeteoGeocoding.BASE_URL, status=500)

    client = OpenMeteoGeocoding()
    with pytest.raises(ErroreGeocoding):
        client.cerca_localita("Bergamo")