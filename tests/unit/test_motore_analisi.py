from datetime import UTC, datetime, timedelta

import pytest

from domain.analisi import MotoreAnalisi, calcola_statistiche, media_pesata
from domain.modello import SerieTemporale, Variabile
from domain.porte import IConfigurazione

T0 = datetime(2026, 12, 9, 0, tzinfo=UTC)
T1 = T0 + timedelta(hours=1)


class ConfigurazioneFinta(IConfigurazione):
    def __init__(self, pesi: dict[str, float] | None = None) -> None:
        self.pesi = pesi or {}

    def fonti_attive(self) -> list[str]:
        return []

    def peso(self, fonte: str, variabile: Variabile) -> float:
        return self.pesi.get(fonte, 1.0)

    def soglia_anomalia(self, variabile: Variabile) -> float:
        return 2.0

    def ttl_cache_secondi(self) -> int:
        return 60

    def ttl_errore_secondi(self) -> int:
        return 10

    def ttl_geocoding_secondi(self) -> int:
        return 60

    def timeout_fonte_secondi(self) -> float:
        return 1.0


def test_statistiche_su_dataset_sintetico():
    statistiche = calcola_statistiche({"a": 2.0, "b": 4.0, "c": 9.0}, {})

    assert statistiche.media == pytest.approx(5.0)
    assert statistiche.mediana == 4.0
    assert statistiche.minimo == 2.0
    assert statistiche.massimo == 9.0
    assert statistiche.deviazione_standard == pytest.approx(2.943920, abs=1e-6)
    assert statistiche.media_pesata == pytest.approx(5.0)  # pesi uniformi


def test_mediana_con_numero_pari_di_fonti():
    assert calcola_statistiche({"a": 1.0, "b": 3.0}, {}).mediana == 2.0


def test_media_pesata_con_pesi_configurati():
    assert media_pesata({"a": 10.0, "b": 20.0}, {"a": 3.0, "b": 1.0}) == pytest.approx(12.5)


def test_media_pesata_torna_uniforme_se_i_pesi_sono_nulli():
    assert media_pesata({"a": 10.0, "b": 20.0}, {"a": 0.0, "b": 0.0}) == pytest.approx(15.0)


def test_statistiche_senza_valori_non_ammesse():
    with pytest.raises(ValueError):
        calcola_statistiche({}, {})


def test_motore_calcola_per_istante_e_richiede_almeno_due_fonti():
    serie = [
        SerieTemporale("a", Variabile.TEMPERATURA, {T0: 2.0, T1: 5.0}),
        SerieTemporale("b", Variabile.TEMPERATURA, {T0: 4.0, T1: None}),
    ]

    risultati = MotoreAnalisi(ConfigurazioneFinta()).analizza(serie, Variabile.TEMPERATURA)

    assert [r.istante for r in risultati] == [T0, T1]
    assert risultati[0].fonti == ("a", "b")
    assert risultati[0].statistiche.media == pytest.approx(3.0)
    assert risultati[1].fonti == ("a",)
    assert risultati[1].statistiche is None


def test_motore_usa_i_pesi_della_configurazione():
    serie = [
        SerieTemporale("a", Variabile.VENTO, {T0: 10.0}),
        SerieTemporale("b", Variabile.VENTO, {T0: 20.0}),
    ]

    [risultato] = MotoreAnalisi(ConfigurazioneFinta({"a": 3.0})).analizza(serie, Variabile.VENTO)

    assert risultato.statistiche.media_pesata == pytest.approx(12.5)
    assert risultato.statistiche.media == pytest.approx(15.0)
