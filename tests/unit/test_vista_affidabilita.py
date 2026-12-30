"""Vista dell'affidabilità storica delle fonti (R-12)."""

from datetime import UTC, datetime

import pytest

from infrastruttura.models import LocalitaMonitorata, MetricaAffidabilita

pytestmark = pytest.mark.django_db

PARAMETRI = {"lat": "45.6983", "lon": "9.6773", "nome": "Bergamo"}


@pytest.fixture
def localita():
    return LocalitaMonitorata.objects.create(nome="Bergamo", latitudine=45.6983, longitudine=9.6773)


def crea_metrica(localita, fonte, rmse, peso, campioni=100, variabile="temperatura"):
    MetricaAffidabilita.objects.create(
        localita=localita,
        fonte=fonte,
        variabile=variabile,
        campioni=campioni,
        mae=rmse / 2,
        rmse=rmse,
        peso=peso,
        finestra_da=datetime(2026, 11, 1, tzinfo=UTC),
        finestra_a=datetime(2026, 12, 1, tzinfo=UTC),
    )


def test_classifica_ordinata_con_metriche_pesi_e_periodo(client, localita):
    crea_metrica(localita, "open_meteo", rmse=2.0, peso=0.2)
    crea_metrica(localita, "met_norway", rmse=1.0, peso=0.8, campioni=120)

    risposta = client.get("/affidabilita", PARAMETRI)

    assert risposta.status_code == 200
    fonti = risposta.context["report"].fonti
    assert [f.fonte for f in fonti] == ["met_norway", "open_meteo"]
    assert (fonti[0].mae, fonti[0].rmse, fonti[0].campioni) == (0.5, 1.0, 120)
    assert (fonti[0].peso_storico, fonti[0].peso_configurato) == (0.8, 1.0)
    pagina = risposta.content.decode()
    for testo in ("80%", "20%", "1.00", "01/11/2026 00:00", "01/12/2026 00:00"):
        assert testo in pagina


def test_fonte_con_pochi_campioni_senza_peso_storico(client, localita):
    crea_metrica(localita, "weatherapi", rmse=1.5, peso=None, campioni=5)

    risposta = client.get("/affidabilita", PARAMETRI)

    assert "campioni insufficienti" in risposta.content.decode()


def test_mostra_solo_la_variabile_selezionata(client, localita):
    crea_metrica(localita, "open_meteo", rmse=2.0, peso=1.0)
    crea_metrica(localita, "met_norway", rmse=1.0, peso=1.0, variabile="vento")

    risposta = client.get("/affidabilita", {**PARAMETRI, "variabile": "vento"})

    assert [f.fonte for f in risposta.context["report"].fonti] == ["met_norway"]


def test_localita_monitorata_senza_storico(client, localita):
    risposta = client.get("/affidabilita", PARAMETRI)

    assert risposta.status_code == 200
    assert "Non c'è ancora uno storico" in risposta.content.decode()
    assert "<table" not in risposta.content.decode()


def test_localita_non_monitorata(client):
    risposta = client.get("/affidabilita", PARAMETRI)

    assert risposta.status_code == 200
    assert "non è monitorata" in risposta.content.decode()


@pytest.mark.parametrize("parametri", [{}, {**PARAMETRI, "variabile": "neve"}])
def test_parametri_non_validi(client, parametri):
    assert client.get("/affidabilita", parametri).status_code == 400
