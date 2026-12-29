from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from domain.analisi import CAMPIONI_MINIMI
from domain.localizzazione import ErroreGeocoding, GeocoderOpenMeteo
from domain.modello import ErroreIntervallo, IntervalloTemporale, Localita, Variabile
from domain.servizio_previsioni import ErroreFontiInsufficienti
from weather_aggregator.composizione import (
    costruisci_consultazione_affidabilita,
    costruisci_servizio,
    costruisci_servizio_ricerca,
)
from web.attuali import condizioni_attuali
from web.concordanza import costruisci_concordanza
from web.confronto import costruisci_confronto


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
        risultati = costruisci_servizio_ricerca().cerca_localita(query)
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

    servizio = costruisci_servizio()
    try:
        contesto["previsione"] = servizio.ottieni_previsione(localita, variabile, intervallo)
    except ErroreFontiInsufficienti as err:
        contesto["messaggio"] = (
            "Meno di due fonti meteorologiche hanno fornito dati per l'intervallo scelto."
        )
        contesto["fonti_non_disponibili"] = err.fonti_non_disponibili
        return render(request, "web/previsione.html", contesto, status=503)
    contesto["fonti_non_disponibili"] = contesto["previsione"].fonti_non_disponibili
    contesto["confronto"] = costruisci_confronto(contesto["previsione"])
    contesto["concordanza"] = costruisci_concordanza(contesto["previsione"])
    contesto["attuali"] = condizioni_attuali(servizio, localita, timezone.now())
    return render(request, "web/previsione.html", contesto)


def affidabilita(request: HttpRequest) -> HttpResponse:
    """Classifica storica delle fonti per località e variabile (R-12, UC5)."""
    contesto: dict[str, object] = {
        "variabili": list(Variabile),
        "campioni_minimi": CAMPIONI_MINIMI,
        "messaggio": None,
    }
    try:
        localita, variabile = _leggi_localita_e_variabile(request)
    except ParametriNonValidi as err:
        contesto["messaggio"] = str(err)
        return render(request, "web/affidabilita.html", contesto, status=400)

    contesto.update(
        {
            "localita": localita,
            "variabile": variabile,
            "report": costruisci_consultazione_affidabilita().consulta(localita, variabile),
            "decimali": 2 if variabile is Variabile.PRECIPITAZIONI else 1,
        }
    )
    return render(request, "web/affidabilita.html", contesto)


def _leggi_parametri(request: HttpRequest) -> tuple[Localita, Variabile, int, int]:
    localita, variabile = _leggi_localita_e_variabile(request)
    try:
        inizio_ore = int(request.GET.get("inizio", 0))
        durata_ore = int(request.GET.get("durata", 24))
    except ValueError as err:
        raise ParametriNonValidi("Intervallo temporale non valido.") from err
    return localita, variabile, inizio_ore, durata_ore


def _leggi_localita_e_variabile(request: HttpRequest) -> tuple[Localita, Variabile]:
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
    nome = request.GET.get("nome", "").strip() or f"{lat:.4f}, {lon:.4f}"
    localita = Localita(nome=nome, regione="", paese="", latitudine=lat, longitudine=lon)
    return localita, variabile
