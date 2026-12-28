"""Endpoint REST/JSON per le applicazioni client esterne (IPrevisioniPubbliche, R-08)."""

from django.http import HttpRequest, JsonResponse
from django.utils import timezone

from api.parametri import ParametriNonValidi, Richiesta, leggi_richiesta
from api.serializzazione import (
    VERSIONE,
    istante_iso,
    serializza_localita,
    serializza_previsione,
)
from domain.localizzazione import ErroreGeocoding
from domain.modello import Localita
from domain.servizio_previsioni import ErroreFontiInsufficienti
from weather_aggregator.composizione import costruisci_servizio, costruisci_servizio_ricerca

from gestione.autenticazione import AutenticazioneApiKeyDjango


def previsione(request: HttpRequest) -> JsonResponse:
    """`GET /api/v1/forecast/`: previsione aggregata, concordanza e anomalie."""
    if request.method != "GET":
        risposta = _errore(405, "metodo_non_consentito", "È ammesso solo il metodo GET.")
        risposta["Allow"] = "GET"
        return risposta
        
    esito = AutenticazioneApiKeyDjango().valida_chiave(request.headers.get("X-API-Key"))
    if not esito.autorizzato:
        return _errore(esito.codice_http, esito.codice_errore, esito.motivo)
        
        
    try:
        richiesta = leggi_richiesta(request.GET, timezone.now())
    except ParametriNonValidi as err:
        return _errore(400, "parametri_non_validi", str(err), dettagli=err.dettagli)

    try:
        localita = _risolvi_localita(richiesta)
    except ErroreGeocoding:
        return _errore(
            503, "geocoding_non_disponibile", "Ricerca località temporaneamente non disponibile."
        )
    if not localita:
        return _errore(404, "localita_non_trovata", "Località non trovata.")

    return _risposta_previsioni(richiesta, localita)


def _risolvi_localita(richiesta: Richiesta) -> list[Localita]:
    if richiesta.localita is not None:
        return [richiesta.localita]
    return costruisci_servizio_ricerca().cerca_localita(richiesta.nome)[: richiesta.limite]


def _risposta_previsioni(richiesta: Richiesta, localita: list[Localita]) -> JsonResponse:
    """Un risultato per località; l'errore di una non esclude le altre."""
    servizio = costruisci_servizio()
    risultati = []
    falliti = []
    for candidata in localita:
        elemento = {"localita": serializza_localita(candidata)}
        try:
            aggregata = servizio.ottieni_previsione(
                candidata, richiesta.variabile, richiesta.intervallo
            )
        except ErroreFontiInsufficienti as err:
            fallimento = {"fonti_non_disponibili": err.fonti_non_disponibili}
            falliti.append({**elemento, **fallimento})
            elemento["errore"] = {
                "codice": "fonti_insufficienti",
                "messaggio": str(err),
                **fallimento,
            }
        else:
            elemento["previsione"] = serializza_previsione(aggregata)
        risultati.append(elemento)

    if len(falliti) == len(localita):
        return _errore(
            503,
            "fonti_insufficienti",
            "Fonti meteorologiche disponibili insufficienti.",
            dettagli=falliti,
        )
    return JsonResponse(
        {
            "versione": VERSIONE,
            "variabile": richiesta.variabile.value,
            "unita": richiesta.variabile.unita(),
            "intervallo": {
                "inizio": istante_iso(richiesta.intervallo.inizio),
                "fine": istante_iso(richiesta.intervallo.fine),
            },
            "risultati": risultati,
        }
    )


def _errore(status: int, codice: str, messaggio: str, **extra: object) -> JsonResponse:
    corpo = {"codice": codice, "messaggio": messaggio, **extra}
    return JsonResponse({"versione": VERSIONE, "errore": corpo}, status=status)
