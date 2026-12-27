"""Valori dell'ora corrente mostrati accanto al nome della località."""

from datetime import datetime

from domain.modello import IntervalloTemporale, Localita, Variabile
from domain.servizio_previsioni import ErroreFontiInsufficienti, IPrevisioni


def condizioni_attuali(servizio: IPrevisioni, localita: Localita, adesso: datetime) -> dict:
    """Valore aggregato di ciascuna variabile nell'ora corrente.

    Usa il metodo di aggregazione configurato in Admin (R-07). Le previsioni delle fonti
    sono già in cache dopo la previsione principale, quindi non servono nuove chiamate HTTP.
    Una variabile con meno di due fonti disponibili vale None.
    """
    intervallo = IntervalloTemporale.da_ore(adesso, inizio_ore=0, durata_ore=1)
    attuali: dict = {"istante": intervallo.inizio, "metodo": None, "passo_ore": 1}
    for variabile in Variabile:
        attuali[variabile.value] = None
        try:
            previsione = servizio.ottieni_previsione(localita, variabile, intervallo)
        except ErroreFontiInsufficienti:
            continue
        attuali["metodo"] = previsione.metodo_aggregazione
        attuali["passo_ore"] = previsione.passo_ore
        statistiche = previsione.risultati[0].statistiche if previsione.risultati else None
        if statistiche is not None:
            attuali[variabile.value] = statistiche.valore(previsione.metodo_aggregazione)
    return attuali
