"""Dati per il confronto tra le fonti (R-03), ricavati da `PrevisioneAggregata`."""

from domain.modello import PrevisioneAggregata, Variabile


def costruisci_confronto(previsione: PrevisioneAggregata) -> dict:
    """Righe della tabella e dati del grafico sulla griglia oraria comune.

    I valori mancanti restano None. Complessità O(n·f), con n istanti e f fonti.
    """
    istanti = previsione.intervallo.istanti_orari()
    righe = [
        {
            "istante": istante,
            "celle": [
                {"valore": s.valori.get(istante), "stimato": istante in s.stimati}
                for s in previsione.serie
            ],
        }
        for istante in istanti
    ]
    grafico = {
        "unita": previsione.variabile.unita(),
        "etichette": [istante.strftime("%d/%m %H:%M") for istante in istanti],
        "serie": [
            {
                "fonte": s.fonte,
                "valori": [s.valori.get(istante) for istante in istanti],
                "stimati": [istante in s.stimati for istante in istanti],
            }
            for s in previsione.serie
        ],
    }
    decimali = 2 if previsione.variabile is Variabile.PRECIPITAZIONI else 1
    return {"righe": righe, "grafico": grafico, "decimali": decimali}
