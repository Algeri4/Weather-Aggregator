"""Indice di concordanza e rilevamento delle previsioni anomale (R-04)."""

from domain.modello import Anomalia

# Dispersione di riferimento per normalizzare l'indice di concordanza in [0, 1].
SIGMA_MAX_DEFAULT = 5.0


def indice_concordanza(deviazione_standard: float, sigma_max: float = SIGMA_MAX_DEFAULT) -> float:
    """IC = 1 - sigma / sigma_max, limitato a [0, 1].

    Vale 1 quando le fonti coincidono e 0 quando la dispersione raggiunge sigma_max.
    Complessità O(1), dato sigma già calcolato nelle statistiche.
    """
    if sigma_max <= 0:
        raise ValueError("sigma_max deve essere positivo.")
    return max(0.0, min(1.0, 1.0 - deviazione_standard / sigma_max))


def rileva_anomalie(valori: dict[str, float], media: float, soglia: float) -> tuple[Anomalia, ...]:
    """Fonti il cui scarto assoluto dalla media supera la soglia, in ordine di nome.

    Il punteggio è lo scarto |valore - media|, arrotondato a due decimali.
    Complessità O(n log n) per l'ordinamento, con n fonti.
    """
    return tuple(
        Anomalia(fonte=fonte, valore=valore, punteggio=round(abs(valore - media), 2))
        for fonte, valore in sorted(valori.items())
        if abs(valore - media) > soglia
    )
