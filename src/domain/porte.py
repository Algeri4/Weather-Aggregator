from abc import ABC, abstractmethod

from domain.modello import Localita, MetodoAggregazione, Variabile


class ICache(ABC):
    """Porta verso il meccanismo di caching implementato dall'infrastruttura."""

    @abstractmethod
    def leggi(self, chiave: str) -> object | None:
        """Restituisce il valore associato alla chiave, oppure None se assente o scaduto."""

    @abstractmethod
    def scrivi(self, chiave: str, valore: object, ttl_secondi: int) -> None:
        """Memorizza un valore in cache con il tempo di validità indicato in secondi."""


class IConfigurazione(ABC):
    """Porta verso i parametri di funzionamento, gestiti dall'app Django `gestione`."""

    @abstractmethod
    def fonti_attive(self) -> list[str]:
        """Nomi delle fonti meteorologiche da interrogare (`AdattatoreMeteo.nome_fonte`)."""

    @abstractmethod
    def peso(self, fonte: str, variabile: Variabile) -> float:
        """Peso della fonte nella media pesata per la variabile indicata (R-02)."""

    @abstractmethod
    def soglia_anomalia(self, variabile: Variabile) -> float:
        """Scarto assoluto dalla media oltre il quale una fonte è anomala (R-04).

        Espressa nell'unità canonica della variabile (°C, mm, km/h).
        """

    @abstractmethod
    def ttl_cache_secondi(self) -> int:
        """Durata di validità in cache delle previsioni scaricate (R-05)."""

    @abstractmethod
    def ttl_errore_secondi(self) -> int:
        """Tempo durante il quale una fonte in errore non viene richiamata (R-05)."""

    @abstractmethod
    def ttl_geocoding_secondi(self) -> int:
        """Durata di validità in cache dei risultati del geocoding (R-05)."""

    @abstractmethod
    def timeout_fonte_secondi(self) -> float:
        """Tempo massimo di attesa della risposta di una fonte (NF-01)."""

    def pesi_storici(self, localita: Localita, variabile: Variabile) -> dict[str, float]:
        """Pesi di affidabilità ricavati dallo storico per la località (R-11).

        Dizionario vuoto se non sono disponibili: si usano allora i pesi di `peso()`.
        """
        return {}

    def passo_griglia_ore(self) -> int:
        """Passo della griglia temporale comune, in ore (R-07)."""
        return 1

    def metodo_aggregazione(self) -> MetodoAggregazione:
        """Statistica usata come valore aggregato principale (R-07)."""
        return MetodoAggregazione.MEDIA

    def endpoint_fonte(self, fonte: str) -> str | None:
        """Endpoint base personalizzato della fonte, o None per usare il default (R-06)."""
        return None

    def timeout_per_fonte(self, fonte: str) -> float:
        """Timeout in secondi per la singola fonte (R-06, NF-01)."""
        return self.timeout_fonte_secondi()

    def attribuzione_fonte(self, fonte: str) -> str | None:
        """Testo di attribuzione personalizzato, o None per usare il default (R-06, V-02)."""
        return None
