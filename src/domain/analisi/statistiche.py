import statistics

from domain.modello import Statistiche


def calcola_statistiche(valori: dict[str, float], pesi: dict[str, float]) -> Statistiche:
    """Statistiche aggregate dei valori delle fonti in un istante (R-02).

    `valori` associa a ogni fonte il suo valore; `pesi` il peso nella media pesata.
    Se la somma dei pesi delle fonti presenti non è positiva si usano pesi uniformi.
    La deviazione standard è quella della popolazione delle fonti disponibili.
    Richiede almeno un valore. Complessità O(n log n) per la mediana, con n fonti.
    """
    if not valori:
        raise ValueError("Servono valori per calcolare le statistiche.")
    numeri = list(valori.values())
    return Statistiche(
        media=statistics.fmean(numeri),
        mediana=statistics.median(numeri),
        minimo=min(numeri),
        massimo=max(numeri),
        deviazione_standard=statistics.pstdev(numeri),
        media_pesata=media_pesata(valori, pesi),
    )


def media_pesata(valori: dict[str, float], pesi: dict[str, float]) -> float:
    pesi_presenti = {fonte: max(pesi.get(fonte, 1.0), 0.0) for fonte in valori}
    totale = sum(pesi_presenti.values())
    if totale <= 0:
        return statistics.fmean(valori.values())
    return sum(valori[fonte] * peso for fonte, peso in pesi_presenti.items()) / totale
