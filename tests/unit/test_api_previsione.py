"""Test di integrazione di GET /api/v1/forecast/ (R-08) con API esterne simulate."""

import json
from datetime import UTC, datetime, timedelta

import pytest
import responses
from django.core.cache import cache
from django.test import Client

from domain.acquisizione import MetNorwayAdapter, OpenMeteoAdapter
from domain.localizzazione import GeocoderOpenMeteo
from gestione.models import FonteMeteo

from gestione.models import ApiKeyClient, FonteMeteo, genera_chiave_api


URL = "/api/v1/forecast/"
LAT, LON = 45.6960, 9.6672


@pytest.fixture(autouse=True)
def _ambiente_isolato(settings, db):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-api",
        }
    }
    settings.WEATHER_AGGREGATOR = {"FONTI_ATTIVE": ["open_meteo", "met_norway"], "PESI": {}}
    FonteMeteo.objects.all().delete()
    cache.clear()

@pytest.fixture
def api_client() -> Client:
    ApiKeyClient.objects.all().delete()
    chiave, prefisso, chiave_hash = genera_chiave_api()
    ApiKeyClient.objects.create(
        nome_client="client-test",
        prefisso=prefisso,
        chiave_hash=chiave_hash,
    )
    return Client(headers={"X-API-Key": chiave})

def ora() -> datetime:
    return datetime.now(UTC).replace(minute=0, second=0, microsecond=0)


def iso(istante: datetime) -> str:
    return istante.strftime("%Y-%m-%dT%H:%M:%SZ")


def parametri(**altri) -> dict:
    base = {
        "variabile": "temperatura",
        "inizio": iso(ora() + timedelta(hours=1)),
        "fine": iso(ora() + timedelta(hours=4)),
    }
    return {**base, **altri}


def simula_fonti(stato_met_norway: int = 200) -> None:
    istanti = [ora() + timedelta(hours=k) for k in range(8)]
    responses.add(
        responses.GET,
        OpenMeteoAdapter.BASE_URL,
        json={
            "timezone": "GMT",
            "hourly": {
                "time": [t.strftime("%Y-%m-%dT%H:%M") for t in istanti],
                "temperature_2m": [4.0] * 8,
                "precipitation": [0.0] * 8,
                "wind_speed_10m": [10.0] * 8,
            },
        },
    )
    serie = [
        {
            "time": iso(t),
            "data": {
                "instant": {"details": {"air_temperature": 10.0, "wind_speed": 2.0}},
                "next_1_hours": {"details": {"precipitation_amount": 0.0}},
            },
        }
        for t in istanti
    ]
    responses.add(
        responses.GET,
        MetNorwayAdapter.BASE_URL,
        json={"properties": {"timeseries": serie}},
        status=stato_met_norway,
    )


def simula_geocoding(quanti: int) -> None:
    risultati = [
        {"name": f"Luogo {k}", "latitude": LAT + k, "longitude": LON, "country": "Italia"}
        for k in range(quanti)
    ]
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, json={"results": risultati})


@responses.activate
def test_richiesta_con_coordinate_restituisce_un_risultato(api_client):
    simula_fonti()

    risposta = api_client().get(URL, parametri(lat=LAT, lon=LON))
    corpo = json.loads(risposta.content)

    assert risposta.status_code == 200
    assert corpo["versione"] == "1"
    assert corpo["unita"] == "°C"
    assert len(corpo["risultati"]) == 1
    previsione = corpo["risultati"][0]["previsione"]
    assert len(previsione["istanti"]) == 3
    primo = previsione["istanti"][0]
    assert primo["statistiche"]["media"] == pytest.approx(7.0)
    assert primo["concordanza"] == pytest.approx(0.4)
    assert [a["fonte"] for a in primo["anomalie"]] == ["met_norway", "open_meteo"]
    assert len(previsione["attribuzioni"]) == 2


@pytest.mark.parametrize(("limite", "attesi"), [(None, 3), (1, 1)])
@responses.activate
def test_nome_restituisce_i_candidati_entro_il_limite(limite, attesi, api_client):
    simula_geocoding(3)
    simula_fonti()
    extra = {} if limite is None else {"limite": limite}

    risposta = api_client().get(URL, parametri(nome="Luogo", **extra))

    assert risposta.status_code == 200
    assert len(risposta.json()["risultati"]) == attesi


@responses.activate
def test_localita_non_trovata_restituisce_404(api_client):
    simula_geocoding(0)

    risposta = api_client().get(URL, parametri(nome="Inesistente"))

    assert risposta.status_code == 404
    assert risposta.json()["errore"]["codice"] == "localita_non_trovata"


@responses.activate
def test_errore_del_geocoding_restituisce_503(api_client):
    responses.add(responses.GET, GeocoderOpenMeteo.BASE_URL, status=500)

    assert api_client().get(URL, parametri(nome="Bergamo")).status_code == 503


@responses.activate
def test_fonti_insufficienti_per_tutti_restituisce_503(api_client):
    simula_fonti(stato_met_norway=503)

    risposta = api_client().get(URL, parametri(lat=LAT, lon=LON))

    assert risposta.status_code == 503
    dettaglio = risposta.json()["errore"]["dettagli"][0]
    assert dettaglio["fonti_non_disponibili"] == ["met_norway"]


@responses.activate
def test_fallimento_parziale_resta_200(api_client):
    simula_geocoding(2)
    # La fonte risponde per la prima località e va in errore per la seconda.
    simula_fonti()
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, status=503)

    risposta = api_client().get(URL, parametri(nome="Luogo"))
    primo, secondo = risposta.json()["risultati"]

    assert risposta.status_code == 200
    assert "previsione" in primo
    assert secondo["errore"]["codice"] == "fonti_insufficienti"


@pytest.mark.parametrize(
    ("modifiche", "parametro"),
    [
        ({"lat": None, "lon": None}, "localita"),
        ({"nome": "Bergamo"}, "localita"),
        ({"lat": None, "lon": None, "nome": " "}, "nome"),
        ({"lon": None}, "lon"),
        ({"lat": "nan"}, "lat"),
        ({"variabile": None}, "variabile"),
        ({"variabile": "umidita"}, "variabile"),
        ({"inizio": None}, "inizio"),
        ({"fine": "2026-12-28T10:00:00"}, "fine"),
        ({"inizio": "2000-01-01T00:00:00Z", "fine": "2000-01-01T05:00:00Z"}, "intervallo"),
        ({"limite": "0"}, "limite"),
        ({"limite": "6"}, "limite"),
        ({"limite": "due"}, "limite"),
    ],
)
def test_parametri_non_validi_restituiscono_400(modifiche, parametro, api_client):
    query = {**parametri(lat=LAT, lon=LON), **modifiche}

    risposta = api_client().get(URL, {k: v for k, v in query.items() if v is not None})

    assert risposta.status_code == 400
    assert parametro in [d["parametro"] for d in risposta.json()["errore"]["dettagli"]]


def test_metodo_diverso_da_get_restituisce_405():
    risposta = Client().post(URL)

    assert risposta.status_code == 405
    assert risposta["Allow"] == "GET"
