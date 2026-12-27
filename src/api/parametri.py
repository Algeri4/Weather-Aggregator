"""Lettura e validazione dei parametri di `GET /api/v1/forecast/` (R-08)."""

from dataclasses import dataclass
from datetime import UTC, datetime

from django.http import QueryDict

from domain.modello import ErroreIntervallo, IntervalloTemporale, Localita, Variabile

LIMITE_MASSIMO = 5  # numero massimo di candidati restituiti dal geocoding


@dataclass(frozen=True)
class Richiesta:
    """Parametri validati. È valorizzato uno solo tra `nome` e `localita`."""

    nome: str | None
    localita: Localita | None
    variabile: Variabile
    intervallo: IntervalloTemporale
    limite: int


class ParametriNonValidi(ValueError):
    """Contiene il dettaglio di tutti i parametri mancanti o non validi."""

    def __init__(self, dettagli: list[dict[str, str]]) -> None:
        super().__init__("Parametri mancanti o non validi.")
        self.dettagli = dettagli


class _Errori(list):
    def aggiungi(self, parametro: str, messaggio: str) -> None:
        self.append({"parametro": parametro, "messaggio": messaggio})


def leggi_richiesta(query: QueryDict, adesso: datetime) -> Richiesta:
    errori = _Errori()
    nome, localita = _leggi_localita(query, errori)
    variabile = _leggi_variabile(query, errori)
    intervallo = _leggi_intervallo(query, adesso, errori)
    limite = _leggi_limite(query, errori)
    if errori:
        raise ParametriNonValidi(list(errori))
    return Richiesta(nome, localita, variabile, intervallo, limite)


def _leggi_localita(query: QueryDict, errori: _Errori) -> tuple[str | None, Localita | None]:
    ha_coordinate = "lat" in query or "lon" in query
    if ha_coordinate == ("nome" in query):
        errori.aggiungi("localita", "Indicare il parametro nome oppure la coppia lat e lon.")
        return None, None
    if not ha_coordinate:
        nome = query["nome"].strip()
        if not nome:
            errori.aggiungi("nome", "Il nome della località è vuoto.")
        return nome, None
    lat = _leggi_coordinata(query, "lat", 90, errori)
    lon = _leggi_coordinata(query, "lon", 180, errori)
    if lat is None or lon is None:
        return None, None
    return None, Localita(f"{lat:.4f}, {lon:.4f}", "", "", lat, lon)


def _leggi_coordinata(query: QueryDict, parametro: str, massimo: int, errori: _Errori):
    try:
        valore = float(query[parametro])
    except (KeyError, ValueError):
        errori.aggiungi(parametro, "Valore numerico mancante o non valido.")
        return None
    if not -massimo <= valore <= massimo:
        errori.aggiungi(parametro, f"Il valore deve essere compreso tra -{massimo} e {massimo}.")
        return None
    return valore


def _leggi_variabile(query: QueryDict, errori: _Errori) -> Variabile | None:
    try:
        return Variabile(query.get("variabile"))
    except ValueError:
        ammesse = ", ".join(v.value for v in Variabile)
        errori.aggiungi("variabile", f"Parametro obbligatorio. Valori ammessi: {ammesse}.")
        return None


def _leggi_intervallo(
    query: QueryDict, adesso: datetime, errori: _Errori
) -> IntervalloTemporale | None:
    estremi = []
    for parametro in ("inizio", "fine"):
        try:
            istante = datetime.fromisoformat(query[parametro])
            if istante.tzinfo is None:
                raise ValueError("fuso orario mancante")
            estremi.append(istante.astimezone(UTC))
        except (KeyError, ValueError, OverflowError):
            errori.aggiungi(
                parametro,
                "Data e ora ISO 8601 con fuso orario obbligatorie, es. 2026-12-28T06:00:00Z "
                "(il carattere + va codificato come %2B).",
            )
    if len(estremi) < 2:
        return None
    try:
        return IntervalloTemporale.entro_orizzonte(adesso, *estremi)
    except ErroreIntervallo as err:
        errori.aggiungi("intervallo", str(err))
        return None


def _leggi_limite(query: QueryDict, errori: _Errori) -> int:
    try:
        limite = int(query.get("limite", LIMITE_MASSIMO))
    except ValueError:
        limite = 0
    if not 1 <= limite <= LIMITE_MASSIMO:
        errori.aggiungi("limite", f"Il valore deve essere un intero tra 1 e {LIMITE_MASSIMO}.")
    return limite
