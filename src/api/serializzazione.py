"""Conversione degli oggetti di dominio nello schema JSON versione 1 (R-08)."""

from dataclasses import asdict
from datetime import datetime

from domain.modello import Localita, PrevisioneAggregata, RisultatoIstante

VERSIONE = "1"


def istante_iso(istante: datetime) -> str:
    return istante.strftime("%Y-%m-%dT%H:%M:%SZ")


def serializza_localita(localita: Localita) -> dict:
    return asdict(localita)


def serializza_previsione(previsione: PrevisioneAggregata) -> dict:
    return {
        "istanti": [_serializza_istante(r) for r in previsione.risultati],
        "fonti_non_disponibili": previsione.fonti_non_disponibili,
        "attribuzioni": previsione.attribuzioni,
    }


def _serializza_istante(risultato: RisultatoIstante) -> dict:
    statistiche = risultato.statistiche
    return {
        "istante": istante_iso(risultato.istante),
        "fonti": list(risultato.fonti),
        "statistiche": None if statistiche is None else asdict(statistiche),
        "concordanza": risultato.concordanza,
        "anomalie": [asdict(a) for a in risultato.anomalie],
    }
