from abc import ABC, abstractmethod

from domain.localizzazione import ILocalita
from domain.modello import Localita


def stato_dominio() -> str:
    """Restituisce lo stato operativo del layer di dominio."""
    return "domain-ready"


class IPrevisioni(ABC):
    """Interfaccia applicativa del dominio verso le app Django (web, api)."""

    @abstractmethod
    def cerca_localita(self, nome: str) -> list[Localita]:
        """Cerca le località candidate corrispondenti al nome fornito."""


class ServizioPrevisioni(IPrevisioni):
    """Orchestratore dei casi d'uso del dominio (esteso in R-02 per le previsioni)."""

    def __init__(self, localizzazione: ILocalita) -> None:
        self.localizzazione = localizzazione

    def cerca_localita(self, nome: str) -> list[Localita]:
        return self.localizzazione.cerca(nome)
