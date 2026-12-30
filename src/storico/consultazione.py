"""Consultazione dell'affidabilità storica delle fonti (R-12)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from domain.modello import Localita, Variabile
from domain.porte import IConfigurazione
from infrastruttura.persistenza import IPersistenza


@dataclass(frozen=True)
class AffidabilitaFonte:
    """Riga della classifica di una fonte."""

    fonte: str
    campioni: int
    mae: float
    rmse: float
    peso_storico: float | None
    peso_configurato: float


@dataclass(frozen=True)
class ReportAffidabilita:
    """Classifica delle fonti per una località e una variabile.

    Periodo e data di aggiornamento sono None se non ci sono metriche.
    """

    monitorata: bool
    fonti: tuple[AffidabilitaFonte, ...] = ()
    finestra_da: datetime | None = None
    finestra_a: datetime | None = None
    aggiornata_il: datetime | None = None


class IConsultazioneAffidabilita(ABC):
    """Interfaccia esposta da `storico` verso `web`."""

    @abstractmethod
    def consulta(self, localita: Localita, variabile: Variabile) -> ReportAffidabilita:
        """Fonti ordinate per errore crescente (RMSE, poi MAE)."""


class ConsultazioneAffidabilita(IConsultazioneAffidabilita):
    def __init__(self, persistenza: IPersistenza, configurazione: IConfigurazione) -> None:
        self.persistenza = persistenza
        self.configurazione = configurazione

    def consulta(self, localita: Localita, variabile: Variabile) -> ReportAffidabilita:
        record = self.persistenza.metriche_affidabilita(localita, variabile)
        if record is None:
            return ReportAffidabilita(monitorata=False)
        if not record:
            return ReportAffidabilita(monitorata=True)
        ordinati = sorted(record, key=lambda r: (r.errore.rmse, r.errore.mae, r.errore.fonte))
        return ReportAffidabilita(
            monitorata=True,
            fonti=tuple(
                AffidabilitaFonte(
                    fonte=r.errore.fonte,
                    campioni=r.errore.campioni,
                    mae=r.errore.mae,
                    rmse=r.errore.rmse,
                    peso_storico=r.peso,
                    peso_configurato=self.configurazione.peso(r.errore.fonte, variabile),
                )
                for r in ordinati
            ),
            finestra_da=min(r.finestra_da for r in record),
            finestra_a=max(r.finestra_a for r in record),
            aggiornata_il=max(r.aggiornata_il for r in record),
        )
