"""Dati per l'indice di concordanza e il rilevamento outlier, ricavati da `PrevisioneAggregata`."""

import math
from domain.modello import PrevisioneAggregata, Variabile


def costruisci_concordanza(
    previsione: PrevisioneAggregata,
    soglia_outlier: float = 2.0,
    soglia_concordanza: float = 0.65,
    sigma_max: float = 5.0,
) -> dict:
    """Calcola dispersione, indice di concordanza [0, 1] e fonti anomale per ogni istante.

    I valori mancanti (None) vengono esclusi dal calcolo statistico dell'istante.
    Se le fonti valide sono meno di 2, dispersione e indice non sono calcolabili (None).
    Complessità O(n·f), con n istanti e f fonti.
    """
    istanti = previsione.intervallo.istanti_orari()
    righe = []
    somma_ic = 0.0
    count_ic = 0
    istanti_bassa_concordanza = 0
    totale_outlier = 0

    for istante in istanti:
        valori_validi = [
            s.valori.get(istante)
            for s in previsione.serie
            if s.valori.get(istante) is not None
        ]

        if len(valori_validi) >= 2:
            media = sum(valori_validi) / len(valori_validi)
            varianza = sum((v - media) ** 2 for v in valori_validi) / len(valori_validi)
            dev_std = math.sqrt(varianza)
            ic = max(0.0, min(1.0, 1.0 - (dev_std / sigma_max))) if sigma_max > 0 else 0.0
            bassa_concordanza = ic < soglia_concordanza

            somma_ic += ic
            count_ic += 1
            if bassa_concordanza:
                istanti_bassa_concordanza += 1
        else:
            media = valori_validi[0] if valori_validi else None
            dev_std = None
            ic = None
            bassa_concordanza = False

        celle = []
        outlier_istante = []
        for s in previsione.serie:
            val = s.valori.get(istante)
            is_outlier = (
                val is not None
                and media is not None
                and len(valori_validi) >= 2
                and abs(val - media) > soglia_outlier
            )
            if is_outlier:
                outlier_istante.append(s.fonte)
                totale_outlier += 1
            celle.append(
                {
                    "fonte": s.fonte,
                    "valore": val,
                    "stimato": istante in s.stimati,
                    "outlier": is_outlier,
                }
            )

        righe.append(
            {
                "istante": istante,
                "celle": celle,
                "media": media,
                "dev_std": dev_std,
                "indice_concordanza": ic,
                "bassa_concordanza": bassa_concordanza,
                "outlier_fonti": outlier_istante,
            }
        )

    ic_medio = (somma_ic / count_ic) if count_ic > 0 else None
    decimali = 2 if previsione.variabile is Variabile.PRECIPITAZIONI else 1

    grafico = {
        "unita": previsione.variabile.unita(),
        "etichette": [istante.strftime("%d/%m %H:%M") for istante in istanti],
        "indici": [
            round(r["indice_concordanza"], 3) if r["indice_concordanza"] is not None else None
            for r in righe
        ],
        "bassa_concordanza": [r["bassa_concordanza"] for r in righe],
        "soglia_concordanza": soglia_concordanza,
    }

    return {
        "righe": righe,
        "grafico": grafico,
        "decimali": decimali,
        "parametri": {
            "soglia_outlier": soglia_outlier,
            "soglia_concordanza": soglia_concordanza,
            "sigma_max": sigma_max,
        },
        "kpi": {
            "ic_medio": ic_medio,
            "istanti_bassa_concordanza": istanti_bassa_concordanza,
            "totale_istanti": len(istanti),
            "totale_outlier": totale_outlier,
        },
    }
