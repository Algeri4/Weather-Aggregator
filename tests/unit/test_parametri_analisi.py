"""Test di R-07: parametri del motore di analisi configurabili da Django Admin."""

from datetime import UTC, datetime, timedelta

import pytest
import responses
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client
from test_api_previsione import (  # pyrefly: ignore[missing-import]
    URL,
    iso,
    ora,
    parametri,
    simula_fonti,
)

from domain.modello import (
    IntervalloTemporale,
    MetodoAggregazione,
    SerieTemporale,
    Statistiche,
    Variabile,
)
from domain.normalizzazione import Normalizzatore
from gestione.configurazione import ConfigurazioneDjango
from gestione.models import FonteMeteo, ParametriAnalisi

from gestione.models import ApiKeyClient, FonteMeteo, ParametriAnalisi, genera_chiave_api


T0 = datetime(2026, 12, 27, 0, tzinfo=UTC)
ORA = timedelta(hours=1)


@pytest.fixture
def ambiente(settings, db):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-r07",
        }
    }
    settings.WEATHER_AGGREGATOR = {"FONTI_ATTIVE": ["open_meteo", "met_norway"], "PESI": {}}
    FonteMeteo.objects.all().delete()
    cache.clear()


@pytest.fixture
def api_client(ambiente) -> Client:
    ApiKeyClient.objects.all().delete()
    chiave, prefisso, chiave_hash = genera_chiave_api()
    ApiKeyClient.objects.create(
        nome_client="client-test-r07",
        prefisso=prefisso,
        chiave_hash=chiave_hash,
    )
    return Client(headers={"X-API-Key": chiave})
    

# --- Modello e configurazione -----------------------------------------------------------


@pytest.mark.django_db
def test_migrazione_crea_la_riga_unica_con_i_valori_dell_iterazione_1():
    parametri_db = ParametriAnalisi.correnti()

    assert parametri_db is not None
    assert parametri_db.passo_griglia_ore == 1
    assert parametri_db.metodo_aggregazione == "media"
    assert parametri_db.soglia_anomalia_temperatura == 2.0
    assert parametri_db.ttl_cache_secondi == 1800


@pytest.mark.django_db
def test_esiste_una_sola_riga_di_parametri():
    ParametriAnalisi(passo_griglia_ore=3).save()

    assert ParametriAnalisi.objects.count() == 1
    assert ParametriAnalisi.correnti().passo_griglia_ore == 3


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("campo", "valore"),
    [
        ("soglia_anomalia_temperatura", 0.0),
        ("soglia_anomalia_vento", -1.0),
        ("passo_griglia_ore", 4),
        ("metodo_aggregazione", "moda"),
        ("ttl_cache_secondi", 10),
        ("ttl_errore_secondi", 7200),
        ("ttl_geocoding_secondi", 60),
    ],
)
def test_valori_fuori_dai_limiti_rifiutati(campo, valore):
    parametri_db = ParametriAnalisi.correnti()
    setattr(parametri_db, campo, valore)

    with pytest.raises(ValidationError):
        parametri_db.full_clean()


@pytest.mark.django_db
def test_configurazione_legge_i_parametri_dal_database():
    ParametriAnalisi(
        passo_griglia_ore=3,
        metodo_aggregazione="mediana",
        soglia_anomalia_temperatura=1.5,
        soglia_anomalia_precipitazioni=0.5,
        soglia_anomalia_vento=8.0,
        ttl_cache_secondi=600,
        ttl_errore_secondi=60,
        ttl_geocoding_secondi=7200,
    ).save()

    configurazione = ConfigurazioneDjango()

    assert configurazione.passo_griglia_ore() == 3
    assert configurazione.metodo_aggregazione() is MetodoAggregazione.MEDIANA
    assert configurazione.soglia_anomalia(Variabile.TEMPERATURA) == 1.5
    assert configurazione.soglia_anomalia(Variabile.PRECIPITAZIONI) == 0.5
    assert configurazione.soglia_anomalia(Variabile.VENTO) == 8.0
    assert configurazione.ttl_cache_secondi() == 600
    assert configurazione.ttl_errore_secondi() == 60
    assert configurazione.ttl_geocoding_secondi() == 7200


@pytest.mark.django_db
def test_senza_riga_nel_database_si_usano_i_settings(settings):
    ParametriAnalisi.objects.all().delete()
    settings.WEATHER_AGGREGATOR = {
        "SOGLIE_ANOMALIA": {"temperatura": 3.0},
        "TTL_CACHE_SECONDI": 900,
    }

    configurazione = ConfigurazioneDjango()

    assert configurazione.soglia_anomalia(Variabile.TEMPERATURA) == 3.0
    assert configurazione.ttl_cache_secondi() == 900
    assert configurazione.passo_griglia_ore() == 1
    assert configurazione.metodo_aggregazione() is MetodoAggregazione.MEDIA


# --- Dominio: metodo di aggregazione e passo della griglia ------------------------------


def test_valore_aggregato_secondo_il_metodo():
    statistiche = Statistiche(
        media=5.0, mediana=4.0, minimo=1.0, massimo=10.0, deviazione_standard=2.0, media_pesata=6.0
    )

    assert statistiche.valore(MetodoAggregazione.MEDIA) == 5.0
    assert statistiche.valore(MetodoAggregazione.MEDIANA) == 4.0
    assert statistiche.valore(MetodoAggregazione.MEDIA_PESATA) == 6.0


def test_istanti_con_passo():
    intervallo = IntervalloTemporale(T0, T0 + 6 * ORA)

    assert intervallo.istanti(3) == [T0, T0 + 3 * ORA]
    assert intervallo.istanti_orari() == intervallo.istanti(1)


def test_temperatura_campionata_sul_passo():
    serie = SerieTemporale(
        "a", Variabile.TEMPERATURA, {T0 + k * ORA: float(k) for k in range(-2, 7)}
    )

    [allineata] = Normalizzatore().allinea([serie], IntervalloTemporale(T0, T0 + 6 * ORA), 3)

    assert allineata.valori == {T0: 0.0, T0 + 3 * ORA: 3.0}


def test_precipitazioni_cumulate_sulle_ore_del_passo():
    # Valori orari 1, 2, 3, ... alle ore -2, -1, 0, 1, 2, 3
    valori = {T0 + k * ORA: float(k + 3) for k in range(-2, 4)}
    serie = SerieTemporale("a", Variabile.PRECIPITAZIONI, valori, frozenset({T0 + 2 * ORA}))

    [allineata] = Normalizzatore().allinea([serie], IntervalloTemporale(T0, T0 + 6 * ORA), 3)

    # Istante 0: ore -2, -1, 0 -> 1 + 2 + 3; istante 3: ore 1, 2, 3 -> 4 + 5 + 6
    assert allineata.valori == {T0: 6.0, T0 + 3 * ORA: 15.0}
    assert allineata.stimati == frozenset({T0 + 3 * ORA})


def test_precipitazioni_none_se_manca_un_ora_del_passo():
    serie = SerieTemporale("a", Variabile.PRECIPITAZIONI, {T0: 1.0, T0 - ORA: 1.0})

    [allineata] = Normalizzatore().allinea([serie], IntervalloTemporale(T0, T0 + 3 * ORA), 3)

    assert allineata.valori == {T0: None}


def test_passo_non_valido():
    with pytest.raises(ValueError):
        IntervalloTemporale(T0, T0 + ORA).istanti(0)


# --- Effetto sulle richieste (web e API) ------------------------------------------------


@responses.activate
def test_api_usa_passo_e_metodo_configurati(api_client):
    ParametriAnalisi(passo_griglia_ore=3, metodo_aggregazione="mediana").save()
    simula_fonti()
    inizio = ora() + timedelta(hours=1)

    risposta = api_client().get(
        URL,
        parametri(
            lat=45.696, lon=9.6672, inizio=iso(inizio), fine=iso(inizio + timedelta(hours=6))
        ),
    )
    previsione = risposta.json()["risultati"][0]["previsione"]

    assert risposta.status_code == 200
    assert previsione["passo_ore"] == 3
    assert previsione["metodo_aggregazione"] == "mediana"
    assert len(previsione["istanti"]) == 2
    assert previsione["istanti"][0]["valore"] == previsione["istanti"][0]["statistiche"]["mediana"]


@responses.activate
def test_soglia_configurata_cambia_le_anomalie(api_client):
    # Open-Meteo 4 °C e MET Norway 10 °C: scarto dalla media 3 °C per entrambe.
    simula_fonti()

    ParametriAnalisi(soglia_anomalia_temperatura=5.0).save()
    con_soglia_alta = api_client().get(URL, parametri(lat=45.696, lon=9.6672)).json()
    cache.clear()
    ParametriAnalisi(soglia_anomalia_temperatura=2.0).save()
    con_soglia_bassa = api_client().get(URL, parametri(lat=45.696, lon=9.6672)).json()

    primo = lambda corpo: corpo["risultati"][0]["previsione"]["istanti"][0]  # noqa: E731
    assert primo(con_soglia_alta)["anomalie"] == []
    assert len(primo(con_soglia_bassa)["anomalie"]) == 2


@responses.activate
def test_pagina_mostra_passo_e_metodo(ambiente):
    ParametriAnalisi(passo_griglia_ore=6, metodo_aggregazione="media_pesata").save()
    simula_fonti()

    risposta = Client().get(
        "/previsione", {"lat": 45.696, "lon": 9.6672, "variabile": "temperatura", "durata": 6}
    )
    html = risposta.content.decode("utf-8")

    assert risposta.status_code == 200
    assert len(risposta.context["previsione"].risultati) == 1
    assert "Passo della griglia: 6 h" in html
    assert "<strong>Media pesata</strong>" in html


@pytest.mark.django_db
def test_admin_modifica_i_parametri_e_non_permette_aggiunta_o_eliminazione():
    utente = get_user_model().objects.create_superuser("admin", "a@test.it", "password123")
    client = Client()
    client.force_login(utente)

    modulo = client.get("/admin/gestione/parametrianalisi/1/change/")
    aggiunta = client.get("/admin/gestione/parametrianalisi/add/")
    eliminazione = client.get("/admin/gestione/parametrianalisi/1/delete/")
    salvataggio = client.post(
        "/admin/gestione/parametrianalisi/1/change/",
        {
            "passo_griglia_ore": 2,
            "metodo_aggregazione": "mediana",
            "soglia_anomalia_temperatura": 1.0,
            "soglia_anomalia_precipitazioni": 1.0,
            "soglia_anomalia_vento": 4.0,
            "ttl_cache_secondi": 1200,
            "ttl_errore_secondi": 120,
            "ttl_geocoding_secondi": 86400,
        },
    )

    assert modulo.status_code == 200
    assert aggiunta.status_code == 403
    assert eliminazione.status_code == 403
    assert salvataggio.status_code == 302
    assert ParametriAnalisi.correnti().passo_griglia_ore == 2
