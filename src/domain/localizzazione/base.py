from abc import ABC, abstractmethod

from domain.modello import Localita


class ErroreGeocoding(Exception):
    """Sollevata quando il servizio di geocoding fallisce o restituisce dati non validi."""


class ILocalita(ABC):
    """Interfaccia del componente Localizzazione verso il resto del dominio."""

    @abstractmethod
    def cerca(self, nome: str) -> list[Localita]:
        """Restituisce le località candidate corrispondenti al nome indicato."""
