"""Composizione delle dipendenze del dominio, condivisa dalle app `web` e `api` (ADR-001)."""

import os

from django.conf import settings
from dotenv import load_dotenv

from domain.acquisizione import (
    AdattatoreMeteo,
    GestoreAcquisizione,
    MetNorwayAdapter,
    OpenMeteoAdapter,
    OpenWeatherMapAdapter,
    VisualCrossingAdapter,
    WeatherApiAdapter,
)
from domain.analisi import MotoreAnalisi
from domain.localizzazione import GeocoderOpenMeteo
from domain.normalizzazione import Normalizzatore
from domain.servizio_previsioni import ServizioPrevisioni
from gestione.configurazione import ConfigurazioneDjango
from infrastruttura.cache import CacheDjango
from infrastruttura.localita import RicercaConLocalitaMonitorate
from infrastruttura.persistenza import PersistenzaDjango
from storico.affidabilita import ServizioAffidabilita
from storico.consultazione import ConsultazioneAffidabilita
from storico.servizio import ServizioRaccoltaStorico

# Chiavi API delle fonti dal file .env nella root del repository (NF-02: mai versionato).
# Caricate qui e non in settings.py: le variabili POSTGRES_* del .env servono solo ai
# container Docker e non devono far passare a PostgreSQL l'esecuzione locale e i test.
load_dotenv(settings.BASE_DIR.parent / ".env")


def _costruisci_adattatori(configurazione: ConfigurazioneDjango) -> list[AdattatoreMeteo]:
    return [
        OpenMeteoAdapter(
            timeout=configurazione.timeout_per_fonte("open_meteo"),
            base_url=configurazione.endpoint_fonte("open_meteo"),
            attribuzione=configurazione.attribuzione_fonte("open_meteo"),
        ),
        MetNorwayAdapter(
            timeout=configurazione.timeout_per_fonte("met_norway"),
            base_url=configurazione.endpoint_fonte("met_norway"),
            attribuzione=configurazione.attribuzione_fonte("met_norway"),
        ),
        VisualCrossingAdapter(
            api_key=os.getenv("VISUAL_CROSSING_API_KEY", ""),
            timeout=configurazione.timeout_per_fonte("visual_crossing"),
            base_url=configurazione.endpoint_fonte("visual_crossing"),
            attribuzione=configurazione.attribuzione_fonte("visual_crossing"),
        ),
        WeatherApiAdapter(
            api_key=os.getenv("WEATHERAPI_KEY", ""),
            timeout=configurazione.timeout_per_fonte("weatherapi"),
            base_url=configurazione.endpoint_fonte("weatherapi"),
            attribuzione=configurazione.attribuzione_fonte("weatherapi"),
        ),
        OpenWeatherMapAdapter(
            api_key=os.getenv("OPENWEATHER_API_KEY", ""),
            timeout=configurazione.timeout_per_fonte("openweathermap"),
            base_url=configurazione.endpoint_fonte("openweathermap"),
            attribuzione=configurazione.attribuzione_fonte("openweathermap"),
        ),
    ]


def _localizzazione(
    cache: CacheDjango, configurazione: ConfigurazioneDjango
) -> RicercaConLocalitaMonitorate:
    """Geocoding Open-Meteo preceduto dalle località monitorate (R-11)."""
    return RicercaConLocalitaMonitorate(
        GeocoderOpenMeteo(cache=cache, ttl_secondi=configurazione.ttl_geocoding_secondi())
    )


def costruisci_servizio_ricerca() -> ServizioPrevisioni:
    """Istanzia solo la localizzazione: TTL del geocoding (R-07) e località monitorate (R-11)."""
    cache = CacheDjango()
    configurazione = ConfigurazioneDjango()
    return ServizioPrevisioni(localizzazione=_localizzazione(cache, configurazione))


def costruisci_servizio() -> ServizioPrevisioni:
    """Composizione delle dipendenze: passa le porte Django al dominio (ADR-001)."""
    cache = CacheDjango()
    configurazione = ConfigurazioneDjango()
    adattatori = _costruisci_adattatori(configurazione)
    acquisizione = GestoreAcquisizione(adattatori, Normalizzatore(), cache, configurazione)
    return ServizioPrevisioni(
        localizzazione=_localizzazione(cache, configurazione),
        acquisizione=acquisizione,
        analisi=MotoreAnalisi(configurazione),
        configurazione=configurazione,
    )


def costruisci_servizio_raccolta() -> ServizioRaccoltaStorico:
    """Costruisce il servizio di raccolta periodica dello storico (R-10)."""
    configurazione = ConfigurazioneDjango()
    return ServizioRaccoltaStorico(
        adattatori=_costruisci_adattatori(configurazione),
        normalizzazione=Normalizzatore(),
        configurazione=configurazione,
        persistenza=PersistenzaDjango(),
    )


def costruisci_servizio_affidabilita() -> ServizioAffidabilita:
    """Costruisce il servizio di ricalcolo delle metriche e dei pesi storici (R-11)."""
    return ServizioAffidabilita(persistenza=PersistenzaDjango())


def costruisci_consultazione_affidabilita() -> ConsultazioneAffidabilita:
    """Costruisce il servizio di consultazione dell'affidabilità storica (R-12)."""
    return ConsultazioneAffidabilita(
        persistenza=PersistenzaDjango(), configurazione=ConfigurazioneDjango()
    )
