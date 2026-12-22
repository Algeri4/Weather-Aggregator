from dataclasses import dataclass


@dataclass(frozen=True)
class Localita:
    """Località geografica restituita dal servizio di geocoding (R-01)."""

    nome: str
    regione: str
    paese: str
    latitudine: float
    longitudine: float
