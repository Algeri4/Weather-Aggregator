from datetime import UTC, datetime, timedelta

import pytest

from domain.acquisizione import EsitoAcquisizione, IAcquisizione
from domain.analisi import MotoreAnalisi
from domain.localizzazione import ILocalita
from domain.modello import IntervalloTemporale, Localita, SerieTemporale, Variabile
from domain.porte import IConfigurazione
from domain.servizio_previsioni import ErroreFontiInsufficienti, ServizioPrevisioni

T0 = datetime(2026, 12, 9, 0, tzinfo=UTC)
BERGAMO = Localita("Bergamo", "Lombardia", "Italia", 45.6960, 9.6672)
INTERVALLO = IntervalloTemporale(T0, T0 + timedelta(hours=1))


class ConfigurazioneFinta(IConfigurazione):
    def fonti_attive(self) -> list[str]:
        return []

    def peso(self, fonte: str, variabile: Variabile) -> float:
        return 1.0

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


class LocalizzazioneFinta(ILocalita):
    def cerca(self, nome: str) -> list[Localita]:
        return [BERGAMO]


class AcquisizioneFinta(IAcquisizione):
    def __init__(self, serie: list[SerieTemporale], non_disponibili: list[str]) -> None:
        self.esito = EsitoAcquisizione(
            serie, non_disponibili, {s.fonte: f"Dati di {s.fonte}" for s in serie}
        )

    def acquisisci(self, localita, variabile, intervallo) -> EsitoAcquisizione:
        return self.esito


def servizio(serie, non_disponibili=None):
    return ServizioPrevisioni(
        LocalizzazioneFinta(),
        AcquisizioneFinta(serie, non_disponibili or []),
        MotoreAnalisi(ConfigurazioneFinta()),
    )


def test_previsione_aggregata_con_due_fonti():
    serie = [
        SerieTemporale("a", Variabile.TEMPERATURA, {T0: 2.0}),
        SerieTemporale("b", Variabile.TEMPERATURA, {T0: 4.0}),
    ]

    previsione = servizio(serie, ["c"]).ottieni_previsione(
        BERGAMO, Variabile.TEMPERATURA, INTERVALLO
    )

    assert previsione.risultati[0].statistiche.media == pytest.approx(3.0)
    assert previsione.fonti_non_disponibili == ["c"]
    assert previsione.attribuzioni == ["Dati di a", "Dati di b"]


def test_fonti_senza_valori_non_contano_e_servono_almeno_due_fonti():
    serie = [
        SerieTemporale("a", Variabile.TEMPERATURA, {T0: 2.0}),
        SerieTemporale("b", Variabile.TEMPERATURA, {T0: None}),
    ]

    with pytest.raises(ErroreFontiInsufficienti) as errore:
        servizio(serie, ["c"]).ottieni_previsione(BERGAMO, Variabile.TEMPERATURA, INTERVALLO)
    assert errore.value.fonti_non_disponibili == ["c", "b"]


def test_servizio_senza_acquisizione_non_puo_dare_previsioni():
    with pytest.raises(RuntimeError):
        ServizioPrevisioni(LocalizzazioneFinta()).ottieni_previsione(
            BERGAMO, Variabile.TEMPERATURA, INTERVALLO
        )


def test_cerca_localita_delegata_alla_localizzazione():
    assert ServizioPrevisioni(LocalizzazioneFinta()).cerca_localita("Bergamo") == [BERGAMO]
