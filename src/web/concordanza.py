"""Dati per la vista di concordanza e anomalie (R-04), ricavati da `PrevisioneAggregata`."""

from domain.modello import PrevisioneAggregata, Variabile


def costruisci_concordanza(
    previsione: PrevisioneAggregata,
    soglia_concordanza: float = 0.65,
) -> dict:
    """Adatta i `RisultatoIstante` già calcolati da `MotoreAnalisi` per tabella e grafico.

    Non esegue calcoli statistici di dominio: legge direttamente `statistiche`,
    `concordanza` e `anomalie` da `previsione.risultati`.
    """
    risultati_per_istante = {r.istante: r for r in previsione.risultati}
    istanti = previsione.intervallo.istanti_orari()

    righe = []
    somma_ic = 0.0
    count_ic = 0
    istanti_bassa_concordanza = 0
    totale_outlier = 0

    for istante in istanti:
        ris = risultati_per_istante.get(istante)
        stat = ris.statistiche if ris else None
        ic = ris.concordanza if ris else None
        anomalie = ris.anomalie if ris else []

        # Mappa rapida fonte -> Anomalia per evidenziare le celle e mostrare il punteggio
        anomalie_per_fonte = {a.fonte: a for a in anomalie}
        outlier_fonti = list(anomalie_per_fonte.keys())
        totale_outlier += len(outlier_fonti)

        if ic is not None:
            bassa_concordanza = ic < soglia_concordanza
            somma_ic += ic
            count_ic += 1
            if bassa_concordanza:
                istanti_bassa_concordanza += 1
        else:
            bassa_concordanza = False

        celle = []
        for s in previsione.serie:
            anomalia = anomalie_per_fonte.get(s.fonte)
            celle.append(
                {
                    "fonte": s.fonte,
                    "valore": s.valori.get(istante),
                    "stimato": istante in s.stimati,
                    "outlier": anomalia is not None,
                    "punteggio": anomalia.punteggio if anomalia is not None else None,
                }
            )

        righe.append(
            {
                "istante": istante,
                "celle": celle,
                "media": stat.media if stat else None,
                "dev_std": stat.deviazione_standard if stat else None,
                "indice_concordanza": ic,
                "bassa_concordanza": bassa_concordanza,
                "outlier_fonti": outlier_fonti,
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
            "soglia_concordanza": soglia_concordanza,
        },
        "kpi": {
            "ic_medio": ic_medio,
            "istanti_bassa_concordanza": istanti_bassa_concordanza,
            "totale_istanti": len(istanti),
            "totale_outlier": totale_outlier,
        },
    }
