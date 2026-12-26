"""Test di R-04: indice di concordanza, rilevamento anomalie e dati per la vista."""

from datetime import UTC, datetime, timedelta

import pytest

from domain.analisi import MotoreAnalisi, indice_concordanza, rileva_anomalie
from domain.modello import (
    IntervalloTemporale,
    Localita,
    PrevisioneAggregata,
    SerieTemporale,
    Variabile,
)
from domain.porte import IConfigurazione
from web.concordanza import costruisci_concordanza

T0 = datetime(2026, 12, 23, 0, tzinfo=UTC)
ORA = timedelta(hours=1)


class Configurazione(IConfigurazione):
    def __init__(self, soglia: float = 2.0) -> None:
        self.soglia = soglia

    def fonti_attive(self) -> list[str]:
        return []

    def peso(self, fonte: str, variabile: Variabile) -> float:
        return 1.0

    def soglia_anomalia(self, variabile: Variabile) -> float:
        return self.soglia

    def ttl_cache_secondi(self) -> int:
        return 60

    def ttl_errore_secondi(self) -> int:
        return 10

    def ttl_geocoding_secondi(self) -> int:
        return 3600

    def timeout_fonte_secondi(self) -> float:
        return 1.0


def serie(valori_per_fonte: dict[str, float]) -> list[SerieTemporale]:
    return [
        SerieTemporale(fonte, Variabile.TEMPERATURA, {T0: valore})
        for fonte, valore in valori_per_fonte.items()
    ]


def test_indice_concordanza_limiti():
    assert indice_concordanza(0.0) == 1.0
    assert indice_concordanza(2.5) == pytest.approx(0.5)
    assert indice_concordanza(5.0) == 0.0
    assert indice_concordanza(12.0) == 0.0  # limitato a [0, 1]


def test_indice_concordanza_sigma_max_non_valido():
    with pytest.raises(ValueError):
        indice_concordanza(1.0, sigma_max=0.0)


def test_fonti_identiche_concordanza_massima_e_nessuna_anomalia():
    [risultato] = MotoreAnalisi(Configurazione()).analizza(
        serie({"a": 4.0, "b": 4.0, "c": 4.0}), Variabile.TEMPERATURA
    )

    assert risultato.concordanza == 1.0
    assert risultato.anomalie == ()


def test_fonte_fortemente_divergente_segnalata():
    # media = (4 + 4 + 4 + 4 + 14) / 5 = 6; scarti: 2 per le quattro fonti, 8 per "e"
    [risultato] = MotoreAnalisi(Configurazione(soglia=2.0)).analizza(
        serie({"a": 4.0, "b": 4.0, "c": 4.0, "d": 4.0, "e": 14.0}), Variabile.TEMPERATURA
    )

    assert [a.fonte for a in risultato.anomalie] == ["e"]
    assert risultato.anomalie[0].punteggio == 8.0
    assert risultato.concordanza == pytest.approx(0.2)  # sigma = 4 -> 1 - 4/5


def test_due_sole_fonti_sono_entrambe_anomale_se_distanti():
    # Con due fonti la media sta a metà: gli scarti sono uguali e la fonte anomala
    # non è distinguibile (limite noto del metodo basato sulla media).
    [risultato] = MotoreAnalisi(Configurazione(soglia=2.0)).analizza(
        serie({"a": 0.0, "b": 6.0}), Variabile.TEMPERATURA
    )

    assert [a.fonte for a in risultato.anomalie] == ["a", "b"]


def test_una_sola_fonte_nessun_indice_e_nessuna_anomalia():
    [risultato] = MotoreAnalisi(Configurazione()).analizza(serie({"a": 4.0}), Variabile.TEMPERATURA)

    assert risultato.statistiche is None
    assert risultato.concordanza is None
    assert risultato.anomalie == ()


def test_scarto_uguale_alla_soglia_non_e_anomalo():
    assert rileva_anomalie({"a": 3.0, "b": 7.0}, media=5.0, soglia=2.0) == ()


def test_dati_vista_concordanza():
    intervallo = IntervalloTemporale(T0, T0 + 2 * ORA)
    serie_t = [
        SerieTemporale("a", Variabile.TEMPERATURA, {T0: 4.0, T0 + ORA: 4.0}),
        SerieTemporale("b", Variabile.TEMPERATURA, {T0: 4.0, T0 + ORA: 14.0}),
        SerieTemporale("c", Variabile.TEMPERATURA, {T0: 4.0, T0 + ORA: 4.0}),
    ]
    # Istante 2: media 7.33, scarti 3.33 (a, c) e 6.67 (b): con soglia 4 è anomala solo b.
    risultati = MotoreAnalisi(Configurazione(soglia=4.0)).analizza(serie_t, Variabile.TEMPERATURA)
    previsione = PrevisioneAggregata(
        localita=Localita("Bergamo", "", "", 45.696, 9.6672),
        variabile=Variabile.TEMPERATURA,
        intervallo=intervallo,
        serie=serie_t,
        risultati=risultati,
        fonti_non_disponibili=[],
        attribuzioni=[],
    )

    dati = costruisci_concordanza(previsione)

    # Istante 2: valori 4, 14, 4 -> sigma = 4.714 -> IC = 1 - 4.714/5 = 0.057
    assert [r["indice_concordanza"] for r in dati["righe"]] == [
        1.0,
        pytest.approx(0.0572, abs=1e-4),
    ]
    assert [r["bassa_concordanza"] for r in dati["righe"]] == [False, True]
    assert dati["righe"][1]["outlier_fonti"] == ["b"]
    assert dati["kpi"]["ic_medio"] == pytest.approx(0.5286, abs=1e-4)
    assert dati["kpi"]["istanti_bassa_concordanza"] == 1
    assert dati["kpi"]["totale_istanti"] == 2
    assert dati["kpi"]["totale_outlier"] == 1
