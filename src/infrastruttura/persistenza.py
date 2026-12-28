from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import UTC, datetime

from domain.analisi import MetricheErrore
from domain.modello import Localita, SerieTemporale, Variabile
from infrastruttura.models import (
    LocalitaMonitorata,
    MetricaAffidabilita,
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

    @abstractmethod
    def coppie_previsione_osservazione(
        self, localita: Localita, variabile: Variabile, da: datetime, a: datetime
    ) -> dict[str, list[tuple[float, float]]]:
        """Coppie (previsto, osservato) per fonte, con validità in [da, a) (R-11)."""

    @abstractmethod
    def salva_metriche(
        self,
        localita: Localita,
        variabile: Variabile,
        metriche: list[MetricheErrore],
        pesi: dict[str, float],
        da: datetime,
        a: datetime,
    ) -> None:
        """Sostituisce metriche e pesi della località e della variabile (R-11)."""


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

    def coppie_previsione_osservazione(
        self, localita: Localita, variabile: Variabile, da: datetime, a: datetime
    ) -> dict[str, list[tuple[float, float]]]:
        loc_db = self._trova_localita(localita)
        finestra = {
            "localita": loc_db,
            "variabile": variabile.value,
            "timestamp_validita__gte": da,
            "timestamp_validita__lt": a,
        }
        # Più osservazioni nello stesso istante (fonti diverse) sono mediate.
        osservati: dict[datetime, list[float]] = defaultdict(list)
        for istante, valore in OsservazioneStorica.objects.filter(**finestra).values_list(
            "timestamp_validita", "valore"
        ):
            osservati[istante].append(valore)
        coppie: dict[str, list[tuple[float, float]]] = defaultdict(list)
        for fonte, istante, previsto in PrevisioneStorica.objects.filter(**finestra).values_list(
            "fonte", "timestamp_validita", "valore"
        ):
            if istante in osservati:
                valori = osservati[istante]
                coppie[fonte].append((previsto, sum(valori) / len(valori)))
        return dict(coppie)

    def salva_metriche(
        self,
        localita: Localita,
        variabile: Variabile,
        metriche: list[MetricheErrore],
        pesi: dict[str, float],
        da: datetime,
        a: datetime,
    ) -> None:
        loc_db = self._trova_localita(localita)
        MetricaAffidabilita.objects.filter(localita=loc_db, variabile=variabile.value).exclude(
            fonte__in=[m.fonte for m in metriche]
        ).delete()
        for metrica in metriche:
            MetricaAffidabilita.objects.update_or_create(
                localita=loc_db,
                fonte=metrica.fonte,
                variabile=variabile.value,
                defaults={
                    "campioni": metrica.campioni,
                    "mae": metrica.mae,
                    "rmse": metrica.rmse,
                    "peso": pesi.get(metrica.fonte),
                    "finestra_da": da,
                    "finestra_a": a,
                },
            )
