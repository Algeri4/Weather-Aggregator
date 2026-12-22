from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import cast

from domain.acquisizione.base import AdattatoreMeteo, ErroreSorgenteMeteo
from domain.modello import IntervalloTemporale, Localita, SerieGrezza, SerieTemporale, Variabile
from domain.normalizzazione import ErroreNormalizzazione, INormalizzazione
from domain.porte import ICache, IConfigurazione


@dataclass(frozen=True)
class EsitoAcquisizione:
    """Serie allineate delle fonti disponibili e fonti che non hanno risposto."""

    serie: list[SerieTemporale]
    fonti_non_disponibili: list[str]
    attribuzioni: dict[str, str]


class IAcquisizione(ABC):
    """Interfaccia del componente Acquisizione (diagramma delle classi, iterazione 1)."""

    @abstractmethod
    def acquisisci(
        self, localita: Localita, variabile: Variabile, intervallo: IntervalloTemporale
    ) -> EsitoAcquisizione:
        """Scarica, normalizza e allinea le previsioni delle fonti attive."""


class GestoreAcquisizione(IAcquisizione):
    """Interroga le fonti attive, usa la cache (R-05) ed esclude quelle in errore."""

    def __init__(
        self,
        adattatori: list[AdattatoreMeteo],
        normalizzazione: INormalizzazione,
        cache: ICache,
        configurazione: IConfigurazione,
    ) -> None:
        self.adattatori = {a.nome_fonte: a for a in adattatori}
        self.normalizzazione = normalizzazione
        self.cache = cache
        self.configurazione = configurazione

    def acquisisci(
        self, localita: Localita, variabile: Variabile, intervallo: IntervalloTemporale
    ) -> EsitoAcquisizione:
        serie: list[SerieTemporale] = []
        non_disponibili: list[str] = []
        for nome in self.configurazione.fonti_attive():
            adattatore = self.adattatori.get(nome)
            if adattatore is None:
                continue
            try:
                grezze = self._previsione_fonte(adattatore, localita)
                grezza = next((g for g in grezze if g.variabile is variabile), None)
                if grezza is None:
                    raise ErroreSorgenteMeteo(f"{nome}: variabile {variabile.value} assente.")
                serie.append(self.normalizzazione.normalizza(grezza))
            except (ErroreSorgenteMeteo, ErroreNormalizzazione):
                non_disponibili.append(nome)
        allineate = self.normalizzazione.allinea(serie, intervallo)
        return EsitoAcquisizione(
            serie=allineate,
            fonti_non_disponibili=non_disponibili,
            attribuzioni={s.fonte: self.adattatori[s.fonte].attribuzione for s in allineate},
        )

    def _previsione_fonte(
        self, adattatore: AdattatoreMeteo, localita: Localita
    ) -> list[SerieGrezza]:
        """Una sola chiamata per fonte e località: la risposta contiene tutte le variabili."""
        chiave = (
            f"meteo:{adattatore.nome_fonte}:{localita.latitudine:.4f}:{localita.longitudine:.4f}"
        )
        in_cache = self.cache.leggi(chiave)
        if in_cache is not None:
            return cast(list[SerieGrezza], in_cache)
        grezze = adattatore.scarica_previsione(localita.latitudine, localita.longitudine)
        self.cache.scrivi(chiave, grezze, self.configurazione.ttl_cache_secondi())
        return grezze
