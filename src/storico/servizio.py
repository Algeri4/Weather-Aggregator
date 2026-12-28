from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from domain.acquisizione import (
    AdattatoreMeteo,
    ErroreSorgenteMeteo,
    VisualCrossingAdapter,
)
from domain.modello import IntervalloTemporale, Localita, SerieGrezza, SerieTemporale
from domain.normalizzazione import ErroreNormalizzazione, INormalizzazione
from domain.porte import IConfigurazione
from infrastruttura.persistenza import IPersistenza


@dataclass
class RiepilogoRaccolta:
    """Esito sintetico di una singola esecuzione della raccolta (R-10)."""

    timestamp_emissione: datetime
    localita_elaborate: int = 0
    previsioni_salvate: int = 0
    osservazioni_salvate: int = 0
    fonti_in_errore: list[str] = field(default_factory=list)


def ora_slot_utc(adesso: datetime | None = None) -> datetime:
    """Arrotonda all'ora intera in UTC così lo slot di emissione è deterministico."""
    riferimento = adesso or datetime.now(UTC)
    return riferimento.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


class ServizioRaccoltaStorico:
    """Raccoglie, normalizza e archivia previsioni e osservazioni per le località attive."""

    def __init__(
        self,
        adattatori: list[AdattatoreMeteo],
        normalizzazione: INormalizzazione,
        configurazione: IConfigurazione,
        persistenza: IPersistenza,
    ) -> None:
        self.adattatori = {a.nome_fonte: a for a in adattatori}
        self.normalizzazione = normalizzazione
        self.configurazione = configurazione
        self.persistenza = persistenza

    def esegui(self, adesso: datetime | None = None) -> RiepilogoRaccolta:
        emissione = ora_slot_utc(adesso)
        riepilogo = RiepilogoRaccolta(timestamp_emissione=emissione)
        localita_attive = self.persistenza.localita_attive()
        if not localita_attive:
            return riepilogo
        attivi = self._adattatori_attivi()
        for localita in localita_attive:
            riepilogo.localita_elaborate += 1
            for adattatore in attivi:
                self._raccogli_fonte(localita, adattatore, emissione, riepilogo)
        return riepilogo

    def _adattatori_attivi(self) -> list[AdattatoreMeteo]:
        return [
            self.adattatori[nome]
            for nome in self.configurazione.fonti_attive()
            if nome in self.adattatori
        ]

    def _raccogli_fonte(
        self,
        localita: Localita,
        adattatore: AdattatoreMeteo,
        emissione: datetime,
        riepilogo: RiepilogoRaccolta,
    ) -> None:
        try:
            grezze_prev, grezze_oss = _scarica_dati_fonte(adattatore, localita)
            riepilogo.previsioni_salvate += self._salva_previsioni(localita, grezze_prev, emissione)
            riepilogo.osservazioni_salvate += self._salva_osservazioni(localita, grezze_oss)
        except (ErroreSorgenteMeteo, ErroreNormalizzazione):
            riepilogo.fonti_in_errore.append(f"{localita.nome}:{adattatore.nome_fonte}")

    def _salva_previsioni(
        self,
        localita: Localita,
        grezze: list[SerieGrezza],
        emissione: datetime,
    ) -> int:
        fine_orizzonte = emissione + timedelta(hours=IntervalloTemporale.ORIZZONTE_MAX_ORE)
        salvate = 0
        for grezza in grezze:
            serie = self.normalizzazione.normalizza(grezza)
            # Esclude le ore passate eventualmente incluse nella risposta (es. Open-Meteo).
            filtrate = {
                istante: valore
                for istante, valore in serie.valori.items()
                if emissione <= istante < fine_orizzonte
            }
            serie_filtrata = SerieTemporale(
                fonte=serie.fonte,
                variabile=serie.variabile,
                valori=filtrate,
                stimati=serie.stimati,
            )
            salvate += self.persistenza.salva_previsioni(localita, serie_filtrata, emissione)
        return salvate

    def _salva_osservazioni(self, localita: Localita, grezze: list[SerieGrezza]) -> int:
        salvate = 0
        for grezza in grezze:
            serie = self.normalizzazione.normalizza(grezza)
            salvate += self.persistenza.salva_osservazioni(localita, serie)
        return salvate


def _scarica_dati_fonte(
    adattatore: AdattatoreMeteo, localita: Localita
) -> tuple[list[SerieGrezza], list[SerieGrezza]]:
    if isinstance(adattatore, VisualCrossingAdapter):
        return adattatore.scarica_previsione_e_osservazioni(
            localita.latitudine, localita.longitudine
        )
    return adattatore.scarica_previsione(localita.latitudine, localita.longitudine), []
