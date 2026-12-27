from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import Enum


@dataclass(frozen=True)
class Localita:
    """Località geografica restituita dal servizio di geocoding (R-01)."""

    nome: str
    regione: str
    paese: str
    latitudine: float
    longitudine: float


class Variabile(Enum):
    """Variabili meteorologiche gestite dal sistema (R-02)."""

    TEMPERATURA = "temperatura"
    PRECIPITAZIONI = "precipitazioni"
    VENTO = "vento"

    def unita(self) -> str:
        """Unità di misura canonica, comune a tutte le fonti dopo la normalizzazione."""
        return _UNITA_CANONICHE[self]

    def etichetta(self) -> str:
        """Nome leggibile della variabile, usato nell'interfaccia."""
        return _ETICHETTE[self]


_UNITA_CANONICHE = {
    Variabile.TEMPERATURA: "°C",
    Variabile.PRECIPITAZIONI: "mm",
    Variabile.VENTO: "km/h",
}

_ETICHETTE = {
    Variabile.TEMPERATURA: "Temperatura (a 2 m)",
    Variabile.PRECIPITAZIONI: "Precipitazioni (nell'ora)",
    Variabile.VENTO: "Velocità del vento (a 10 m)",
}


class ErroreIntervallo(ValueError):
    """Sollevata quando un intervallo temporale non rispetta i vincoli di R-02."""


@dataclass(frozen=True)
class IntervalloTemporale:
    """Intervallo [inizio, fine) espresso in UTC, con passo orario.

    Gli estremi devono essere datetime aware, allineati all'ora, e la durata
    non può superare l'orizzonte di previsione di 72 ore.
    """

    inizio: datetime
    fine: datetime
    ORIZZONTE_MAX_ORE = 72

    def __post_init__(self) -> None:
        for estremo in (self.inizio, self.fine):
            if estremo.tzinfo is None:
                raise ErroreIntervallo("Gli estremi dell'intervallo devono avere un fuso orario.")
            if estremo.minute or estremo.second or estremo.microsecond:
                raise ErroreIntervallo("Gli estremi dell'intervallo devono essere orari.")
        if self.fine <= self.inizio:
            raise ErroreIntervallo("La fine dell'intervallo deve seguire l'inizio.")
        if self.fine - self.inizio > timedelta(hours=self.ORIZZONTE_MAX_ORE):
            raise ErroreIntervallo(f"L'intervallo non può superare {self.ORIZZONTE_MAX_ORE} ore.")

    @classmethod
    def da_ore(
        cls, riferimento: datetime, inizio_ore: int, durata_ore: int
    ) -> "IntervalloTemporale":
        """Costruisce l'intervallo che inizia `inizio_ore` dopo l'ora di `riferimento`."""
        base = riferimento.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
        if inizio_ore < 0 or durata_ore < 1:
            raise ErroreIntervallo("Inizio e durata dell'intervallo non validi.")
        if inizio_ore + durata_ore > cls.ORIZZONTE_MAX_ORE:
            raise ErroreIntervallo(
                f"L'intervallo deve terminare entro {cls.ORIZZONTE_MAX_ORE} ore da ora."
            )
        inizio = base + timedelta(hours=inizio_ore)
        return cls(inizio=inizio, fine=inizio + timedelta(hours=durata_ore))

    @classmethod
    def entro_orizzonte(
        cls, riferimento: datetime, inizio: datetime, fine: datetime
    ) -> "IntervalloTemporale":
        """Intervallo da estremi assoluti, compreso nelle 72 ore dall'ora di `riferimento`."""
        inizio, fine = (e.astimezone(UTC) if e.tzinfo else e for e in (inizio, fine))
        intervallo = cls(inizio=inizio, fine=fine)
        base = riferimento.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
        if inizio < base or fine > base + timedelta(hours=cls.ORIZZONTE_MAX_ORE):
            raise ErroreIntervallo(
                f"L'intervallo deve essere compreso nelle prossime {cls.ORIZZONTE_MAX_ORE} ore."
            )
        return intervallo

    def istanti_orari(self) -> list[datetime]:
        """Istanti della griglia oraria comune, in UTC, da `inizio` incluso a `fine` escluso."""
        return self.istanti(passo_ore=1)

    def istanti(self, passo_ore: int = 1) -> list[datetime]:
        """Istanti con passo `passo_ore`, in UTC, da `inizio` incluso a `fine` escluso.

        Il passo è configurabile da Django Admin (R-07); il valore predefinito è un'ora.
        """
        if passo_ore < 1:
            raise ErroreIntervallo("Il passo della griglia deve essere di almeno un'ora.")
        inizio = self.inizio.astimezone(UTC)
        ore = int((self.fine - self.inizio) / timedelta(hours=1))
        return [inizio + timedelta(hours=k) for k in range(0, ore, passo_ore)]


@dataclass(frozen=True)
class SerieGrezza:
    """Serie restituita da un adattatore (ADR-004).

    Timestamp in UTC, valori nell'unità della fonte, valori mancanti come None.
    `stimati` contiene gli istanti il cui valore è stato ricavato (ADR-004, §6).
    """

    fonte: str
    variabile: Variabile
    unita: str
    valori: list[tuple[datetime, float | None]] = field(default_factory=list)
    stimati: frozenset[datetime] = frozenset()


@dataclass(frozen=True)
class SerieTemporale:
    """Serie normalizzata: unità canonica e, dopo l'allineamento, griglia oraria comune."""

    fonte: str
    variabile: Variabile
    valori: dict[datetime, float | None] = field(default_factory=dict)
    stimati: frozenset[datetime] = frozenset()

    def numero_valori(self) -> int:
        """Numero di istanti con un valore disponibile."""
        return sum(1 for valore in self.valori.values() if valore is not None)


class MetodoAggregazione(Enum):
    """Statistica usata come valore aggregato principale (R-07)."""

    MEDIA = "media"
    MEDIANA = "mediana"
    MEDIA_PESATA = "media_pesata"

    def etichetta(self) -> str:
        return {
            MetodoAggregazione.MEDIA: "Media",
            MetodoAggregazione.MEDIANA: "Mediana",
            MetodoAggregazione.MEDIA_PESATA: "Media pesata",
        }[self]


@dataclass(frozen=True)
class Statistiche:
    """Statistiche aggregate delle fonti in un istante (R-02)."""

    media: float
    mediana: float
    minimo: float
    massimo: float
    deviazione_standard: float
    media_pesata: float

    def valore(self, metodo: MetodoAggregazione) -> float:
        """Valore aggregato secondo il metodo configurato (R-07)."""
        return {
            MetodoAggregazione.MEDIA: self.media,
            MetodoAggregazione.MEDIANA: self.mediana,
            MetodoAggregazione.MEDIA_PESATA: self.media_pesata,
        }[metodo]


@dataclass(frozen=True)
class Anomalia:
    """Previsione anomala (outlier) rilevata da una fonte in un istante (R-04)."""

    fonte: str
    valore: float
    punteggio: float


@dataclass(frozen=True)
class RisultatoIstante:
    """Risultato dell'analisi per un istante della griglia.

    `statistiche` è None quando meno di due fonti hanno un valore in quell'istante.
    """

    istante: datetime
    fonti: tuple[str, ...]
    statistiche: Statistiche | None
    concordanza: float | None = None
    anomalie: tuple[Anomalia, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class PrevisioneAggregata:
    """Previsione aggregata restituita al livello web (R-02)."""

    localita: Localita
    variabile: Variabile
    intervallo: IntervalloTemporale
    serie: list[SerieTemporale]
    risultati: list[RisultatoIstante]
    fonti_non_disponibili: list[str]
    attribuzioni: list[str]
    passo_ore: int = 1
    metodo_aggregazione: MetodoAggregazione = MetodoAggregazione.MEDIA

    def istanti(self) -> list[datetime]:
        """Istanti della griglia su cui è calcolata la previsione."""
        return self.intervallo.istanti(self.passo_ore)
