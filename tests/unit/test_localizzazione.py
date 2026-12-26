import json
from pathlib import Path

import pytest
import requests
import responses

from domain.localizzazione import ErroreGeocoding, GeocoderOpenMeteo
from domain.modello import Localita
from domain.porte import ICache
from domain.servizio_previsioni import ServizioPrevisioni

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


class CacheInMemoria(ICache):
    def __init__(self) -> None:
        self.dati: dict[str, object] = {}

    def leggi(self, chiave: str) -> object | None:
        return self.dati.get(chiave)

    def scrivi(self, chiave: str, valore: object, ttl_secondi: int) -> None:
        self.dati[chiave] = valore


@responses.activate
def test_cerca_localita_valida_da_fixture():
    payload = json.loads((FIXTURES_DIR / "open_meteo_geocoding.json").read_text(encoding="utf-8"))
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json=payload, status=200)

    cache = CacheInMemoria()
    geocoder = GeocoderOpenMeteo(cache=cache, ttl_secondi=60)
    risultati = geocoder.cerca("Bergamo")

    assert len(risultati) >= 1
    bergamo = risultati[0]
    assert isinstance(bergamo, Localita)
    assert bergamo.nome == "Bergamo"
    assert bergamo.regione == "Lombardia"
    assert bergamo.paese == "Italia"
    assert bergamo.latitudine == pytest.approx(45.69601)
    assert bergamo.longitudine == pytest.approx(9.66721)
    assert len(responses.calls) == 1
    assert "name=Bergamo" in responses.calls[0].request.url
    assert "count=5" in responses.calls[0].request.url
    assert "language=it" in responses.calls[0].request.url


@responses.activate
def test_cerca_localita_cache_hit_normalizza_spazi_e_maiuscole():
    payload = json.loads((FIXTURES_DIR / "open_meteo_geocoding.json").read_text(encoding="utf-8"))
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json=payload, status=200)

    cache = CacheInMemoria()
    geocoder = GeocoderOpenMeteo(cache=cache, ttl_secondi=60)
    primo = geocoder.cerca("Bergamo")
    secondo = geocoder.cerca("  bergamo  ")

    assert primo == secondo
    assert len(responses.calls) == 1


@responses.activate
def test_cerca_localita_omonimi_e_regione_mancante():
    payload = {
        "results": [
            {
                "name": "Roma",
                "latitude": 41.89193,
                "longitude": 12.51133,
                "country": "Italia",
                "admin1": "Lazio",
            },
            {
                "name": "Roma",
                "latitude": 26.4059,
                "longitude": -99.01559,
                "country": "Stati Uniti",
            },
        ]
    }
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json=payload, status=200)

    geocoder = GeocoderOpenMeteo(cache=CacheInMemoria(), ttl_secondi=60)
    risultati = geocoder.cerca("Roma")

    assert len(risultati) == 2
    assert risultati[0].regione == "Lazio"
    assert risultati[1].regione == ""
    assert risultati[1].paese == "Stati Uniti"


@responses.activate
def test_cerca_localita_inesistente_usa_cache_su_lista_vuota():
    responses.add(
        responses.GET,
        GeocoderOpenMeteo.BASE_URL,
        json={"generationtime_ms": 0.12},
        status=200,
    )

    cache = CacheInMemoria()
    geocoder = GeocoderOpenMeteo(cache=cache, ttl_secondi=60)

    assert geocoder.cerca("CittaInesistenteXYZ") == []
    assert geocoder.cerca("CittaInesistenteXYZ") == []
    assert len(responses.calls) == 1


def test_cerca_localita_stringa_vuota_non_chiama_rete_ne_cache():
    cache = CacheInMemoria()
    geocoder = GeocoderOpenMeteo(cache=cache, ttl_secondi=60)

    assert geocoder.cerca("   ") == []
    assert cache.dati == {}


@responses.activate
def test_cerca_localita_errore_http_non_scrive_in_cache():
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, status=503)

    cache = CacheInMemoria()
    geocoder = GeocoderOpenMeteo(cache=cache, ttl_secondi=60)

    with pytest.raises(ErroreGeocoding):
        geocoder.cerca("Bergamo")
    assert cache.dati == {}


@responses.activate
def test_cerca_localita_timeout_solleva_errore_geocoding():
    responses.add(
        responses.GET,
        GeocoderOpenMeteo.BASE_URL,
        body=requests.Timeout("Timeout connessione"),
    )

    geocoder = GeocoderOpenMeteo(cache=CacheInMemoria(), ttl_secondi=60)
    with pytest.raises(ErroreGeocoding):
        geocoder.cerca("Bergamo")


@responses.activate
def test_cerca_localita_risposta_non_dict_solleva_errore_geocoding():
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json=["non", "valido"], status=200)

    geocoder = GeocoderOpenMeteo(cache=CacheInMemoria(), ttl_secondi=60)
    with pytest.raises(ErroreGeocoding):
        geocoder.cerca("Bergamo")


@responses.activate
def test_cerca_localita_campi_mancanti_solleva_errore_geocoding():
    responses.add(
        responses.GET,
        GeocoderOpenMeteo.BASE_URL,
        json={"results": [{"name": "SenzaCoordinate"}]},
        status=200,
    )

    geocoder = GeocoderOpenMeteo(cache=CacheInMemoria(), ttl_secondi=60)
    with pytest.raises(ErroreGeocoding):
        geocoder.cerca("SenzaCoordinate")


@responses.activate
def test_servizio_previsioni_delega_a_geocoder():
    payload = json.loads((FIXTURES_DIR / "open_meteo_geocoding.json").read_text(encoding="utf-8"))
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json=payload, status=200)

    servizio = ServizioPrevisioni(
        localizzazione=GeocoderOpenMeteo(cache=CacheInMemoria(), ttl_secondi=60)
    )
    risultati = servizio.cerca_localita("Bergamo")

    assert len(risultati) >= 1
    assert risultati[0].nome == "Bergamo"
