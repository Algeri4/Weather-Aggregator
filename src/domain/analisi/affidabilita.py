"""Metriche di errore storico e pesi di affidabilità delle fonti (R-11).

Funzioni pure: ricevono le coppie (valore previsto, valore osservato) già estratte dallo
storico e non dipendono da Django.
"""

import math
from dataclasses import dataclass

# Coppie minime perché le metriche di una fonte siano usate per calcolare i pesi.
# Sotto questa soglia la fonte non riceve un peso storico (cold start, R-11).
CAMPIONI_MINIMI = 24


@dataclass(frozen=True)
class MetricheErrore:
    """Errore storico di una fonte per una località e una variabile."""

    fonte: str
    campioni: int
    mae: float
    rmse: float


def calcola_metriche(coppie: list[tuple[float, float]], fonte: str) -> MetricheErrore:
    """MAE e RMSE delle coppie (previsto, osservato) di una fonte.

    MAE = (1/n) Σ |p_i − o_i|;  RMSE = √((1/n) Σ (p_i − o_i)²).
    Richiede almeno una coppia. Complessità O(n), con n coppie.
    """
    if not coppie:
        raise ValueError("Servono coppie (previsto, osservato) per calcolare le metriche.")
    errori = [previsto - osservato for previsto, osservato in coppie]
    n = len(errori)
    return MetricheErrore(
        fonte=fonte,
        campioni=n,
        mae=sum(abs(e) for e in errori) / n,
        rmse=math.sqrt(sum(e * e for e in errori) / n),
    )


def calcola_pesi(
    metriche: list[MetricheErrore], campioni_minimi: int = CAMPIONI_MINIMI
) -> dict[str, float]:
    """Pesi normalizzati (somma 1) inversamente proporzionali all'errore quadratico medio.

    w_i = (1 / RMSE_i²) / Σ_j (1 / RMSE_j²), sulle sole fonti con almeno `campioni_minimi`
    coppie. Se una o più fonti hanno RMSE nullo, il peso è diviso in parti uguali tra loro.
    Restituisce un dizionario vuoto se nessuna fonte ha campioni sufficienti.
    Complessità O(f), con f fonti.
    """
    valide = [m for m in metriche if m.campioni >= campioni_minimi]
    if not valide:
        return {}
    if any(m.rmse == 0 for m in valide):
        return _pesi_senza_errore(valide)
    inversi = {m.fonte: 1 / (m.rmse * m.rmse) for m in valide}
    totale = sum(inversi.values())
    return {fonte: inverso / totale for fonte, inverso in inversi.items()}


def _pesi_senza_errore(valide: list[MetricheErrore]) -> dict[str, float]:
    """Divide il peso in parti uguali tra le fonti con RMSE nullo (1/RMSE² non è definito)."""
    esatte = [m.fonte for m in valide if m.rmse == 0]
    return {m.fonte: (1 / len(esatte) if m.fonte in esatte else 0.0) for m in valide}
