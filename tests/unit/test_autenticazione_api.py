"""Test di R-09: test di sicurezza (401 chiave mancante, 401 chiave non valida, 403 chiave revocata, 403 chiave scaduta, e volendo i test unitari di ruota() / revoca())"""

from datetime import UTC, datetime, timedelta

import pytest
from django.test import Client

from gestione.models import ApiKeyClient, genera_chiave_api


pytestmark = pytest.mark.django_db


URL = "/api/v1/forecast/"
LAT, LON = 45.6960, 9.6672


def ora() -> datetime:
    return datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    
def parametri(**altri) -> dict:
    adesso = ora()
    base = {
        "variabile": "temperatura",
        "inizio": (adesso + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fine": (adesso + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    return {**base, **altri}
    

def test_api_key_mancante_restituisce_401():
    risposta = Client().get(URL, parametri(lat=LAT, lon=LON))
    assert risposta.status_code == 401
    assert risposta.json()["errore"]["codice"] == "api_key_mancante"


def test_api_key_non_valida_restituisce_401():
    risposta = Client(headers={"X-API-Key": "wa_inesistente"}).get(URL, parametri(lat=LAT, lon=LON))
    assert risposta.status_code == 401
    assert risposta.json()["errore"]["codice"] == "api_key_non_valida"


def test_api_key_revocata_restituisce_403():
    chiave, prefisso, chiave_hash = genera_chiave_api()
    record = ApiKeyClient.objects.create(
        nome_client="client-revocato", prefisso=prefisso, chiave_hash=chiave_hash
    )
    record.revoca()

    risposta = Client(headers={"X-API-Key": chiave}).get(URL, parametri(lat=LAT, lon=LON))
    assert risposta.status_code == 403
    assert risposta.json()["errore"]["codice"] == "api_key_revocata"


def test_api_key_scaduta_restituisce_403():
    chiave, prefisso, chiave_hash = genera_chiave_api()
    ApiKeyClient.objects.create(
        nome_client="client-scaduto",
        prefisso=prefisso,
        chiave_hash=chiave_hash,
        scade_il=ora() - timedelta(minutes=1),
    )

    risposta = Client(headers={"X-API-Key": chiave}).get(URL, parametri(lat=LAT, lon=LON))
    assert risposta.status_code == 403
    assert risposta.json()["errore"]["codice"] == "api_key_scaduta"


def test_rotazione_invalida_vecchia_chiave():
    vecchia, prefisso, chiave_hash = genera_chiave_api()
    record = ApiKeyClient.objects.create(
        nome_client="client-rotazione", prefisso=prefisso, chiave_hash=chiave_hash
    )
    nuova = record.ruota()

    assert nuova != vecchia
    risposta_vecchia = Client(headers={"X-API-Key": vecchia}).get(URL, parametri(lat=LAT, lon=LON))
    assert risposta_vecchia.status_code == 401

