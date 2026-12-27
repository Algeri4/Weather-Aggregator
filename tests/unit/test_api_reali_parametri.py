"""Test live di R-07: previsione aggregata con le cinque fonti reali e parametri da Admin.

Escluso dall'esecuzione ordinaria (marcatore `live`): richiede le API key nel file .env e
consuma una chiamata di geocoding e una per fonte. Si esegue con `pytest -m live`.
"""

import os
from datetime import UTC, datetime, timedelta

import pytest
from dotenv import load_dotenv

from domain.modello import IntervalloTemporale, MetodoAggregazione, Variabile
from gestione.models import ParametriAnalisi
from weather_aggregator.composizione import costruisci_servizio

FONTI = {"open_meteo", "met_norway", "visual_crossing", "weatherapi", "openweathermap"}

# Intervalli plausibili per controllare che conversioni e aggregazione non producano
# valori assurdi (unità sbagliate, segni invertiti); non sono un controllo di accuratezza.
INTERVALLI_PLAUSIBILI = {
    Variabile.TEMPERATURA: (-50.0, 50.0),  # °C
    Variabile.PRECIPITAZIONI: (0.0, 200.0),  # mm sul passo
    Variabile.VENTO: (0.0, 250.0),  # km/h
}


@pytest.mark.live
@pytest.mark.django_db
def test_previsione_reale_con_passo_e_metodo_configurati(settings):
    load_dotenv()
    chiavi = ("VISUAL_CROSSING_API_KEY", "WEATHERAPI_KEY", "OPENWEATHER_API_KEY")
    assert all(os.getenv(c, "").strip() for c in chiavi), "Inserisci le 3 API key nel file .env"

    # Cache in memoria: la prima variabile scarica i dati, le altre li riusano.
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-live-r07",
        }
    }
    ParametriAnalisi(passo_griglia_ore=3, metodo_aggregazione="mediana").save()

    servizio = costruisci_servizio()
    bergamo = servizio.cerca_localita("Bergamo")[0]
    intervallo = IntervalloTemporale.da_ore(datetime.now(UTC), inizio_ore=1, durata_ore=24)

    for variabile in Variabile:
        previsione = servizio.ottieni_previsione(bergamo, variabile, intervallo)

        assert {s.fonte for s in previsione.serie} == FONTI, previsione.fonti_non_disponibili
        assert previsione.passo_ore == 3
        assert previsione.metodo_aggregazione is MetodoAggregazione.MEDIANA
        istanti = [r.istante for r in previsione.risultati]
        assert len(istanti) == 8
        assert all(b - a == timedelta(hours=3) for a, b in zip(istanti, istanti[1:], strict=False))

        minimo, massimo = INTERVALLI_PLAUSIBILI[variabile]
        con_statistiche = [r for r in previsione.risultati if r.statistiche is not None]
        assert con_statistiche, variabile
        for risultato in con_statistiche:
            statistiche = risultato.statistiche
            assert statistiche.valore(MetodoAggregazione.MEDIANA) == statistiche.mediana
            assert minimo <= statistiche.minimo <= statistiche.massimo <= massimo, variabile
            assert 0.0 <= risultato.concordanza <= 1.0
