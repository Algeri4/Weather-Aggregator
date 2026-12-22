from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from domain.localizzazione import ErroreGeocoding, GeocoderOpenMeteo
from domain.servizio_previsioni import ServizioPrevisioni
from infrastruttura.cache import CacheDjango


def _costruisci_servizio() -> ServizioPrevisioni:
    geocoder = GeocoderOpenMeteo(cache=CacheDjango())
    return ServizioPrevisioni(localizzazione=geocoder)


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
        risultati = _costruisci_servizio().cerca_localita(query)
    except ErroreGeocoding:
        contesto["messaggio"] = "Servizio di ricerca località temporaneamente non disponibile."
        return render(request, "web/cerca.html", contesto, status=503)

    contesto["risultati"] = risultati
    if not risultati:
        contesto["messaggio"] = "Località non trovata."
    return render(request, "web/cerca.html", contesto)
