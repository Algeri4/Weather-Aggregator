from abc import ABC, abstractmethod

from domain.acquisizione import IAcquisizione
from domain.analisi import FONTI_MINIME, IAnalisi
from domain.localizzazione import ILocalita
from domain.modello import (
    IntervalloTemporale,
    Localita,
    MetodoAggregazione,
    PrevisioneAggregata,
    Variabile,
)
from domain.porte import IConfigurazione


def stato_dominio() -> str:
    """Restituisce lo stato operativo del layer di dominio."""
    return "domain-ready"


class ErroreFontiInsufficienti(Exception):
    """Sollevata quando meno di FONTI_MINIME fonti forniscono dati per l'intervallo (R-02)."""

    def __init__(self, fonti_non_disponibili: list[str]) -> None:
        super().__init__("Fonti meteorologiche disponibili insufficienti.")
        self.fonti_non_disponibili = fonti_non_disponibili


class IPrevisioni(ABC):
    """Interfaccia applicativa del dominio verso le app Django (web, api)."""

    @abstractmethod
    def cerca_localita(self, nome: str) -> list[Localita]:
        """Cerca le località candidate corrispondenti al nome fornito."""

    @abstractmethod
    def ottieni_previsione(
        self, localita: Localita, variabile: Variabile, intervallo: IntervalloTemporale
    ) -> PrevisioneAggregata:
        """Previsione aggregata della variabile sull'intervallo per la località (R-02)."""


class ServizioPrevisioni(IPrevisioni):
    """Orchestratore dei casi d'uso del dominio (R-01, R-02)."""

    def __init__(
        self,
        localizzazione: ILocalita,
        acquisizione: IAcquisizione | None = None,
        analisi: IAnalisi | None = None,
        configurazione: IConfigurazione | None = None,
    ) -> None:
        self.localizzazione = localizzazione
        self.acquisizione = acquisizione
        self.analisi = analisi
        self.configurazione = configurazione

    def cerca_localita(self, nome: str) -> list[Localita]:
        return self.localizzazione.cerca(nome)

    def ottieni_previsione(
        self, localita: Localita, variabile: Variabile, intervallo: IntervalloTemporale
    ) -> PrevisioneAggregata:
        if self.acquisizione is None or self.analisi is None:
            raise RuntimeError("Servizio previsioni configurato senza acquisizione o analisi.")
        esito = self.acquisizione.acquisisci(localita, variabile, intervallo)
        serie_utili = [s for s in esito.serie if s.numero_valori() > 0]
        senza_dati = [s.fonte for s in esito.serie if s.numero_valori() == 0]
        non_disponibili = esito.fonti_non_disponibili + senza_dati
        if len(serie_utili) < FONTI_MINIME:
            raise ErroreFontiInsufficienti(non_disponibili)
        return PrevisioneAggregata(
            localita=localita,
            variabile=variabile,
            intervallo=intervallo,
            serie=serie_utili,
            risultati=self.analisi.analizza(serie_utili, variabile, localita),
            fonti_non_disponibili=non_disponibili,
            attribuzioni=[esito.attribuzioni[s.fonte] for s in serie_utili],
            passo_ore=self._passo_ore(),
            metodo_aggregazione=self._metodo_aggregazione(),
        )

    def _passo_ore(self) -> int:
        return self.configurazione.passo_griglia_ore() if self.configurazione else 1

    def _metodo_aggregazione(self) -> MetodoAggregazione:
        if self.configurazione is None:
            return MetodoAggregazione.MEDIA
        return self.configurazione.metodo_aggregazione()
