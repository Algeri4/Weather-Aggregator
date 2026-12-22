from abc import ABC, abstractmethod


class ICache(ABC):
    """Porta verso il meccanismo di caching implementato dall'infrastruttura."""

    @abstractmethod
    def leggi(self, chiave: str) -> object | None:
        """Restituisce il valore associato alla chiave, oppure None se assente o scaduto."""

    @abstractmethod
    def scrivi(self, chiave: str, valore: object, ttl_secondi: int) -> None:
        """Memorizza un valore in cache con il tempo di validità indicato in secondi."""
