import os

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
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
from domain.localizzazione import ErroreGeocoding, GeocoderOpenMeteo
from domain.modello import ErroreIntervallo, IntervalloTemporale, Localita, Variabile
from domain.normalizzazione import Normalizzatore
from domain.servizio_previsioni import ErroreFontiInsufficienti, ServizioPrevisioni
from gestione.configurazione import ConfigurazioneDjango
from infrastruttura.cache import CacheDjango
from web.concordanza import costruisci_concordanza
from web.confronto import costruisci_confronto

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


def _costruisci_servizio_ricerca() -> ServizioPrevisioni:
    """Istanzia solo la localizzazione, senza interrogare il DB per le fonti meteo."""
    cache = CacheDjango()
    configurazione = ConfigurazioneDjango()
    return ServizioPrevisioni(
        localizzazione=GeocoderOpenMeteo(
            cache=cache, ttl_secondi=configurazione.ttl_geocoding_secondi()
        )
    )


def _costruisci_servizio() -> ServizioPrevisioni:
    """Composizione delle dipendenze: passa le porte Django al dominio (ADR-001)."""
    cache = CacheDjango()
    configurazione = ConfigurazioneDjango()
    adattatori = _costruisci_adattatori(configurazione)
    acquisizione = GestoreAcquisizione(adattatori, Normalizzatore(), cache, configurazione)
    return ServizioPrevisioni(
        localizzazione=GeocoderOpenMeteo(
            cache=cache, ttl_secondi=configurazione.ttl_geocoding_secondi()
        ),
        acquisizione=acquisizione,
        analisi=MotoreAnalisi(configurazione),
    )


def cerca_localita(request: HttpRequest) -> HttpResponse:
    """Gestisce la ricerca e selezione della località (R-01, scenario S-01)."""
    contesto: dict[str, object] = {
        "query": "",
        "risultati": [],
        "messaggio": None,
        "attribuzione": GeocoderOpenMeteo.ATTRIBUZIONE,
    }
    if "q" not in request.GET:
        return render(request, "web/cerca.html", contesto)

    query = request.GET["q"].strip()
    contesto["query"] = query
    if not query:
        contesto["messaggio"] = "Inserire una località."
        return render(request, "web/cerca.html", contesto)

    return _risposta_ricerca(request, query, contesto)


def _risposta_ricerca(
    request: HttpRequest,
    query: str,
    contesto: dict[str, object],
) -> HttpResponse:
    try:
        risultati = _costruisci_servizio_ricerca().cerca_localita(query)
    except ErroreGeocoding:
        contesto["messaggio"] = "Servizio di ricerca località temporaneamente non disponibile."
        return render(request, "web/cerca.html", contesto, status=503)

    contesto["risultati"] = risultati
    if not risultati:
        contesto["messaggio"] = "Località non trovata."
    return render(request, "web/cerca.html", contesto)


DURATE_ORE = [6, 12, 24, 48, 72]
INIZI_ORE = [0, 6, 12, 24, 48]


class ParametriNonValidi(ValueError):
    """Parametri della richiesta di previsione mancanti o non validi."""


def previsione(request: HttpRequest) -> HttpResponse:
    """Previsione aggregata per variabile e intervallo temporale (R-02, scenario S-02)."""
    contesto: dict[str, object] = {
        "variabili": list(Variabile),
        "durate": DURATE_ORE,
        "inizi": INIZI_ORE,
        "previsione": None,
        "messaggio": None,
    }
    try:
        localita, variabile, inizio_ore, durata_ore = _leggi_parametri(request)
    except ParametriNonValidi as err:
        contesto["messaggio"] = str(err)
        return render(request, "web/previsione.html", contesto, status=400)

    contesto.update(
        {
            "localita": localita,
            "variabile": variabile,
            "inizio_ore": inizio_ore,
            "durata_ore": durata_ore,
        }
    )
    try:
        intervallo = IntervalloTemporale.da_ore(timezone.now(), inizio_ore, durata_ore)
    except ErroreIntervallo as err:
        contesto["messaggio"] = str(err)
        return render(request, "web/previsione.html", contesto, status=400)

    try:
        contesto["previsione"] = _costruisci_servizio().ottieni_previsione(
            localita, variabile, intervallo
        )
    except ErroreFontiInsufficienti as err:
        contesto["messaggio"] = (
            "Meno di due fonti meteorologiche hanno fornito dati per l'intervallo scelto."
        )
        contesto["fonti_non_disponibili"] = err.fonti_non_disponibili
        return render(request, "web/previsione.html", contesto, status=503)
    contesto["fonti_non_disponibili"] = contesto["previsione"].fonti_non_disponibili
    contesto["confronto"] = costruisci_confronto(contesto["previsione"])
    contesto["concordanza"] = costruisci_concordanza(contesto["previsione"])
    return render(request, "web/previsione.html", contesto)


def _leggi_parametri(request: HttpRequest) -> tuple[Localita, Variabile, int, int]:
    try:
        lat = float(request.GET["lat"])
        lon = float(request.GET["lon"])
    except (KeyError, ValueError) as err:
        raise ParametriNonValidi("Coordinate della località mancanti o non valide.") from err
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ParametriNonValidi("Coordinate della località fuori dall'intervallo ammesso.")
    try:
        variabile = Variabile(request.GET.get("variabile", Variabile.TEMPERATURA.value))
    except ValueError as err:
        raise ParametriNonValidi("Variabile meteorologica non valida.") from err
    try:
        inizio_ore = int(request.GET.get("inizio", 0))
        durata_ore = int(request.GET.get("durata", 24))
    except ValueError as err:
        raise ParametriNonValidi("Intervallo temporale non valido.") from err
    nome = request.GET.get("nome", "").strip() or f"{lat:.4f}, {lon:.4f}"
    localita = Localita(nome=nome, regione="", paese="", latitudine=lat, longitudine=lon)
    return localita, variabile, inizio_ore, durata_ore
