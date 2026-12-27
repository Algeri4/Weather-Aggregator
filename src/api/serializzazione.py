"""Conversione degli oggetti di dominio nello schema JSON versione 1 (R-08)."""

from dataclasses import asdict
from datetime import datetime

from domain.modello import Localita, MetodoAggregazione, PrevisioneAggregata, RisultatoIstante

VERSIONE = "1"


def istante_iso(istante: datetime) -> str:
    return istante.strftime("%Y-%m-%dT%H:%M:%SZ")


def serializza_localita(localita: Localita) -> dict:
    return asdict(localita)


def serializza_previsione(previsione: PrevisioneAggregata) -> dict:
    metodo = previsione.metodo_aggregazione
    return {
        "passo_ore": previsione.passo_ore,
        "metodo_aggregazione": metodo.value,
        "istanti": [_serializza_istante(r, metodo) for r in previsione.risultati],
        "fonti_non_disponibili": previsione.fonti_non_disponibili,
        "attribuzioni": previsione.attribuzioni,
    }


def _serializza_istante(risultato: RisultatoIstante, metodo: MetodoAggregazione) -> dict:
    statistiche = risultato.statistiche
    return {
        "istante": istante_iso(risultato.istante),
        "fonti": list(risultato.fonti),
        "valore": None if statistiche is None else statistiche.valore(metodo),
        "statistiche": None if statistiche is None else asdict(statistiche),
        "concordanza": risultato.concordanza,
        "anomalie": [asdict(a) for a in risultato.anomalie],
    }
