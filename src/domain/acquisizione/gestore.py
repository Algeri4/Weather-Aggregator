from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import cast

from domain.acquisizione.base import AdattatoreMeteo, ErroreSorgenteMeteo
from domain.modello import IntervalloTemporale, Localita, SerieGrezza, SerieTemporale, Variabile
from domain.normalizzazione import ErroreNormalizzazione, INormalizzazione
from domain.porte import ICache, IConfigurazione

# Valore memorizzato in cache al posto delle serie quando la fonte ha restituito un errore.
_FONTE_IN_ERRORE = "fonte_in_errore"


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
        attivi = [
            self.adattatori[nome]
            for nome in self.configurazione.fonti_attive()
            if nome in self.adattatori
        ]
        for adattatore, risultato in zip(
            attivi, self._previsioni_fonti(attivi, localita), strict=True
        ):
            nome = adattatore.nome_fonte
            try:
                if isinstance(risultato, ErroreSorgenteMeteo):
                    raise risultato
                grezza = next((g for g in risultato if g.variabile is variabile), None)
                if grezza is None:
                    raise ErroreSorgenteMeteo(f"{nome}: variabile {variabile.value} assente.")
                serie.append(self.normalizzazione.normalizza(grezza))
            except (ErroreSorgenteMeteo, ErroreNormalizzazione):
                non_disponibili.append(nome)
        allineate = self.normalizzazione.allinea(
            serie, intervallo, self.configurazione.passo_griglia_ore()
        )
        return EsitoAcquisizione(
            serie=allineate,
            fonti_non_disponibili=non_disponibili,
            attribuzioni=self._costruisci_attribuzioni(allineate),
        )

    def _previsioni_fonti(
        self, adattatori: list[AdattatoreMeteo], localita: Localita
    ) -> list[list[SerieGrezza] | ErroreSorgenteMeteo]:
        """Previsioni di tutte le fonti, con le chiamate HTTP eseguite in parallelo (NF-01).

        Letture e scritture della cache restano nel thread principale (la cache Django usa
        il database); nei thread si eseguono solo i download delle fonti non in cache.
        Il tempo di attesa è quindi quello della fonte più lenta, non la somma dei tempi.
        """
        # TODO: per MET Norway rispettare gli header Expires / If-Modified-Since.
        risultati: list[list[SerieGrezza] | ErroreSorgenteMeteo | None] = []
        da_scaricare: list[int] = []
        for indice, adattatore in enumerate(adattatori):
            in_cache = self.cache.leggi(self._chiave(adattatore, localita))
            if in_cache == _FONTE_IN_ERRORE:
                risultati.append(
                    ErroreSorgenteMeteo(f"{adattatore.nome_fonte}: errore recente in cache.")
                )
            elif in_cache is not None:
                risultati.append(cast(list[SerieGrezza], in_cache))
            else:
                risultati.append(None)
                da_scaricare.append(indice)
        if da_scaricare:
            with ThreadPoolExecutor(max_workers=len(da_scaricare)) as esecutore:
                scaricati = list(
                    esecutore.map(lambda i: _scarica(adattatori[i], localita), da_scaricare)
                )
            for indice, esito in zip(da_scaricare, scaricati, strict=True):
                self._memorizza(adattatori[indice], localita, esito)
                risultati[indice] = esito
        return cast(list[list[SerieGrezza] | ErroreSorgenteMeteo], risultati)

    def _memorizza(
        self,
        adattatore: AdattatoreMeteo,
        localita: Localita,
        esito: list[SerieGrezza] | ErroreSorgenteMeteo,
    ) -> None:
        chiave = self._chiave(adattatore, localita)
        if isinstance(esito, ErroreSorgenteMeteo):
            self.cache.scrivi(chiave, _FONTE_IN_ERRORE, self.configurazione.ttl_errore_secondi())
        else:
            self.cache.scrivi(chiave, esito, self.configurazione.ttl_cache_secondi())

    @staticmethod
    def _chiave(adattatore: AdattatoreMeteo, localita: Localita) -> str:
        return f"meteo:{adattatore.nome_fonte}:{localita.latitudine:.4f}:{localita.longitudine:.4f}"

    def _costruisci_attribuzioni(self, serie: list[SerieTemporale]) -> dict[str, str]:
        attribuzioni: dict[str, str] = {}
        for s in serie:
            personalizzata = self.configurazione.attribuzione_fonte(s.fonte)
            attribuzioni[s.fonte] = personalizzata or self.adattatori[s.fonte].attribuzione
        return attribuzioni


def _scarica(
    adattatore: AdattatoreMeteo, localita: Localita
) -> list[SerieGrezza] | ErroreSorgenteMeteo:
    """Download di una fonte; l'errore è restituito invece che sollevato, per il thread pool."""
    try:
        return adattatore.scarica_previsione(localita.latitudine, localita.longitudine)
    except ErroreSorgenteMeteo as errore:
        return errore
