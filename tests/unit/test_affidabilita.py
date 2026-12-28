"""R-11: MAE, RMSE, pesi di affidabilità e loro uso nella media pesata."""

import math
from datetime import UTC, datetime, timedelta
from io import StringIO

import pytest
from django.core.management import call_command

from domain.analisi import (
    CAMPIONI_MINIMI,
    MetricheErrore,
    MotoreAnalisi,
    calcola_metriche,
    calcola_pesi,
)
from domain.modello import Localita, SerieTemporale, Variabile
from domain.porte import IConfigurazione
from gestione.configurazione import ConfigurazioneDjango
from infrastruttura.models import (
    LocalitaMonitorata,
    MetricaAffidabilita,
    OsservazioneStorica,
    PrevisioneStorica,
)
from infrastruttura.persistenza import PersistenzaDjango
from storico.affidabilita import ServizioAffidabilita

ADESSO = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
BERGAMO = Localita("Bergamo", "Lombardia", "Italia", 45.6960, 9.6672)


# --- Metriche e pesi (dominio) ---------------------------------------------------------


def test_mae_e_rmse_su_valori_noti():
    # Errori: +1, −1, +2, −2 → MAE = 1,5; RMSE = √((1 + 1 + 4 + 4) / 4) = √2,5.
    metriche = calcola_metriche([(11, 10), (9, 10), (12, 10), (8, 10)], "open_meteo")
    assert metriche == MetricheErrore("open_meteo", 4, 1.5, pytest.approx(math.sqrt(2.5)))


def test_metriche_senza_coppie_sollevano_errore():
    with pytest.raises(ValueError):
        calcola_metriche([], "open_meteo")


def test_pesi_inversi_all_errore_quadratico_e_normalizzati():
    metriche = [
        MetricheErrore("a", CAMPIONI_MINIMI, 1.0, 1.0),
        MetricheErrore("b", CAMPIONI_MINIMI, 2.0, 2.0),
    ]
    pesi = calcola_pesi(metriche)
    # 1/1² : 1/2² = 4 : 1 → 0,8 e 0,2.
    assert pesi == {"a": pytest.approx(0.8), "b": pytest.approx(0.2)}
    assert sum(pesi.values()) == pytest.approx(1.0)


def test_fonti_con_pochi_campioni_escluse_dai_pesi():
    metriche = [
        MetricheErrore("a", CAMPIONI_MINIMI, 1.0, 1.0),
        MetricheErrore("b", CAMPIONI_MINIMI - 1, 0.1, 0.1),
    ]
    assert calcola_pesi(metriche) == {"a": pytest.approx(1.0)}


def test_nessuna_fonte_con_campioni_sufficienti():
    assert calcola_pesi([MetricheErrore("a", 1, 1.0, 1.0)]) == {}


def test_fonti_senza_errore_si_dividono_il_peso():
    metriche = [
        MetricheErrore("a", CAMPIONI_MINIMI, 0.0, 0.0),
        MetricheErrore("b", CAMPIONI_MINIMI, 0.0, 0.0),
        MetricheErrore("c", CAMPIONI_MINIMI, 1.0, 1.0),
    ]
    assert calcola_pesi(metriche) == {"a": 0.5, "b": 0.5, "c": 0.0}


# --- Uso dei pesi nel Motore di analisi --------------------------------------------------


class ConfigurazioneConStorico(IConfigurazione):
    def __init__(self, storici: dict[str, float]) -> None:
        self.storici = storici

    def fonti_attive(self):
        return ["a", "b"]

    def peso(self, fonte, variabile):
        return 1.0

    def pesi_storici(self, localita, variabile):
        return self.storici

    def soglia_anomalia(self, variabile):
        return 100.0

    def ttl_cache_secondi(self):
        return 60

    def ttl_errore_secondi(self):
        return 60

    def ttl_geocoding_secondi(self):
        return 60

    def timeout_fonte_secondi(self):
        return 3.0


def _serie(fonte: str, valore: float) -> SerieTemporale:
    return SerieTemporale(fonte, Variabile.TEMPERATURA, {ADESSO: valore})


def _media_pesata(storici: dict[str, float], localita: Localita | None = BERGAMO) -> float:
    motore = MotoreAnalisi(ConfigurazioneConStorico(storici))
    risultati = motore.analizza(
        [_serie("a", 10.0), _serie("b", 20.0)], Variabile.TEMPERATURA, localita
    )
    return risultati[0].statistiche.media_pesata


def test_motore_usa_i_pesi_storici_della_localita():
    assert _media_pesata({"a": 0.8, "b": 0.2}) == pytest.approx(12.0)


def test_motore_usa_i_pesi_configurati_se_lo_storico_non_copre_tutte_le_fonti():
    assert _media_pesata({"a": 0.8}) == pytest.approx(15.0)


def test_motore_senza_localita_usa_i_pesi_configurati():
    assert _media_pesata({"a": 0.8, "b": 0.2}, localita=None) == pytest.approx(15.0)


# --- Ricalcolo dallo storico (Django) -----------------------------------------------------


@pytest.fixture
def localita_db(db) -> LocalitaMonitorata:
    return LocalitaMonitorata.objects.create(
        nome=BERGAMO.nome,
        regione=BERGAMO.regione,
        paese=BERGAMO.paese,
        latitudine=BERGAMO.latitudine,
        longitudine=BERGAMO.longitudine,
    )


def _popola_storico(localita: LocalitaMonitorata, ore: int, inizio: datetime) -> None:
    """Osservato 10 °C; open_meteo sbaglia di ±1 °C, met_norway di ±2 °C."""
    emissione = inizio - timedelta(hours=6)
    for k in range(ore):
        istante = inizio + timedelta(hours=k)
        segno = 1 if k % 2 == 0 else -1
        OsservazioneStorica.objects.create(
            localita=localita,
            fonte="visual_crossing",
            variabile="temperatura",
            timestamp_validita=istante,
            valore=10.0,
        )
        for fonte, errore in (("open_meteo", 1.0), ("met_norway", 2.0)):
            PrevisioneStorica.objects.create(
                localita=localita,
                fonte=fonte,
                variabile="temperatura",
                timestamp_emissione=emissione,
                timestamp_validita=istante,
                valore=10.0 + segno * errore,
            )


def test_ricalcolo_salva_metriche_e_pesi(localita_db):
    _popola_storico(localita_db, CAMPIONI_MINIMI, ADESSO - timedelta(days=2))

    esito = ServizioAffidabilita(PersistenzaDjango()).esegui(ADESSO)

    assert (esito.localita_elaborate, esito.metriche_aggiornate) == (1, 2)
    assert esito.combinazioni_con_pesi == 1
    righe = {m.fonte: m for m in MetricaAffidabilita.objects.filter(variabile="temperatura")}
    assert righe["open_meteo"].campioni == CAMPIONI_MINIMI
    assert (righe["open_meteo"].mae, righe["open_meteo"].rmse) == (1.0, 1.0)
    assert (righe["met_norway"].mae, righe["met_norway"].rmse) == (2.0, 2.0)
    assert righe["open_meteo"].peso == pytest.approx(0.8)
    assert righe["met_norway"].peso == pytest.approx(0.2)


def test_ricalcolo_ripetuto_aggiorna_senza_duplicare(localita_db):
    _popola_storico(localita_db, CAMPIONI_MINIMI, ADESSO - timedelta(days=2))
    servizio = ServizioAffidabilita(PersistenzaDjango())
    servizio.esegui(ADESSO)
    servizio.esegui(ADESSO + timedelta(hours=6))
    assert MetricaAffidabilita.objects.count() == 2


def test_storico_fuori_dalla_finestra_ignorato(localita_db):
    _popola_storico(localita_db, CAMPIONI_MINIMI, ADESSO - timedelta(days=40))
    esito = ServizioAffidabilita(PersistenzaDjango(), finestra_giorni=30).esegui(ADESSO)
    assert esito.metriche_aggiornate == 0
    assert not MetricaAffidabilita.objects.exists()


def test_pochi_campioni_metriche_senza_peso(localita_db):
    _popola_storico(localita_db, CAMPIONI_MINIMI - 1, ADESSO - timedelta(days=2))
    ServizioAffidabilita(PersistenzaDjango()).esegui(ADESSO)
    assert MetricaAffidabilita.objects.count() == 2
    assert not MetricaAffidabilita.objects.filter(peso__isnull=False).exists()
    assert ConfigurazioneDjango().pesi_storici(BERGAMO, Variabile.TEMPERATURA) == {}


def test_configurazione_espone_i_pesi_storici(localita_db):
    _popola_storico(localita_db, CAMPIONI_MINIMI, ADESSO - timedelta(days=2))
    ServizioAffidabilita(PersistenzaDjango()).esegui(ADESSO)
    pesi = ConfigurazioneDjango().pesi_storici(BERGAMO, Variabile.TEMPERATURA)
    assert pesi == {"open_meteo": pytest.approx(0.8), "met_norway": pytest.approx(0.2)}
    assert ConfigurazioneDjango().pesi_storici(BERGAMO, Variabile.VENTO) == {}


def test_comando_aggiorna_affidabilita(localita_db):
    _popola_storico(localita_db, CAMPIONI_MINIMI, datetime.now(UTC) - timedelta(days=2))
    uscita = StringIO()
    call_command("aggiorna_affidabilita", stdout=uscita)
    assert "metriche: 2" in uscita.getvalue()
    assert MetricaAffidabilita.objects.filter(peso__isnull=False).count() == 2
