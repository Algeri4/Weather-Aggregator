from abc import ABC, abstractmethod
from datetime import UTC, datetime

from domain.modello import Localita, SerieTemporale
from infrastruttura.models import (
    LocalitaMonitorata,
    OsservazioneStorica,
    PrevisioneStorica,
)


class IPersistenza(ABC):
    """Interfaccia esposta da infrastruttura per lo storico (R-10)."""

    @abstractmethod
    def localita_attive(self) -> list[Localita]:
        """Restituisce le località monitorate attualmente attive."""

    @abstractmethod
    def salva_previsioni(
        self,
        localita: Localita,
        serie: SerieTemporale,
        timestamp_emissione: datetime,
    ) -> int:
        """Salva i valori non nulli senza creare duplicati; ritorna il numero di nuove righe."""

    @abstractmethod
    def salva_osservazioni(self, localita: Localita, serie: SerieTemporale) -> int:
        """Salva o aggiorna i valori osservati non nulli; ritorna il numero di nuove righe."""


class PersistenzaDjango(IPersistenza):
    """Implementazione di IPersistenza basata su Django ORM."""

    def localita_attive(self) -> list[Localita]:
        return [loc.a_dominio() for loc in LocalitaMonitorata.objects.filter(attiva=True)]

    def _trova_localita(self, localita: Localita) -> LocalitaMonitorata:
        return LocalitaMonitorata.objects.get(
            latitudine=round(localita.latitudine, 4),
            longitudine=round(localita.longitudine, 4),
        )

    def salva_previsioni(
        self,
        localita: Localita,
        serie: SerieTemporale,
        timestamp_emissione: datetime,
    ) -> int:
        loc_db = self._trova_localita(localita)
        emissione_utc = timestamp_emissione.astimezone(UTC)
        oggetti = [
            PrevisioneStorica(
                localita=loc_db,
                fonte=serie.fonte,
                variabile=serie.variabile.value,
                timestamp_emissione=emissione_utc,
                timestamp_validita=istante.astimezone(UTC),
                valore=valore,
                stimato=istante in serie.stimati,
            )
            for istante, valore in serie.valori.items()
            if valore is not None
        ]
        if not oggetti:
            return 0
        # Confronto del conteggio per restituire il numero esatto sia su SQLite sia su PostgreSQL.
        prima = PrevisioneStorica.objects.count()
        PrevisioneStorica.objects.bulk_create(oggetti, ignore_conflicts=True)
        return PrevisioneStorica.objects.count() - prima

    def salva_osservazioni(self, localita: Localita, serie: SerieTemporale) -> int:
        loc_db = self._trova_localita(localita)
        salvate = 0
        for istante, valore in serie.valori.items():
            if valore is None:
                continue
            _, creata = OsservazioneStorica.objects.update_or_create(
                localita=loc_db,
                fonte=serie.fonte,
                variabile=serie.variabile.value,
                timestamp_validita=istante.astimezone(UTC),
                defaults={"valore": valore},
            )
            if creata:
                salvate += 1
        return salvate
