from abc import ABC, abstractmethod
from datetime import UTC, datetime, timedelta

from domain.modello import IntervalloTemporale, SerieGrezza, SerieTemporale, Variabile

# Fattori di conversione verso l'unità canonica di ciascuna variabile (Variabile.unita()).
_CONVERSIONI: dict[Variabile, dict[str, float]] = {
    Variabile.TEMPERATURA: {"°C": 1.0},
    Variabile.PRECIPITAZIONI: {"mm": 1.0},
    Variabile.VENTO: {"km/h": 1.0, "m/s": 3.6},
}

# Variabili continue: i buchi della griglia si colmano per interpolazione lineare (ADR-004, §6).
# Le precipitazioni sono già ripartite sulle ore dagli adattatori e non si interpolano.
_INTERPOLABILI = {Variabile.TEMPERATURA, Variabile.VENTO}

# Distanza massima tra due valori noti oltre la quale non si interpola: copre il passo
# di 3 h di OpenWeatherMap e di 6 h di MET Norway, ma non lacune più lunghe.
DISTANZA_MAX_INTERPOLAZIONE = timedelta(hours=6)


class ErroreNormalizzazione(ValueError):
    """Sollevata quando una serie usa un'unità di misura non gestita."""


class INormalizzazione(ABC):
    """Interfaccia del componente Normalizzazione (diagramma delle classi, iterazione 1)."""

    @abstractmethod
    def normalizza(self, serie: SerieGrezza) -> SerieTemporale:
        """Converte la serie nell'unità canonica della variabile."""

    @abstractmethod
    def allinea(
        self, serie: list[SerieTemporale], intervallo: IntervalloTemporale, passo_ore: int = 1
    ) -> list[SerieTemporale]:
        """Porta le serie sulla griglia comune dell'intervallo, con passo `passo_ore`."""


class Normalizzatore(INormalizzazione):
    def normalizza(self, serie: SerieGrezza) -> SerieTemporale:
        fattore = _CONVERSIONI[serie.variabile].get(serie.unita)
        if fattore is None:
            raise ErroreNormalizzazione(
                f"Unità '{serie.unita}' non gestita per {serie.variabile.value} ({serie.fonte})."
            )
        valori = {
            istante.astimezone(UTC): (None if valore is None else valore * fattore)
            for istante, valore in serie.valori
        }
        return SerieTemporale(
            fonte=serie.fonte,
            variabile=serie.variabile,
            valori=valori,
            stimati=frozenset(istante.astimezone(UTC) for istante in serie.stimati),
        )

    def allinea(
        self, serie: list[SerieTemporale], intervallo: IntervalloTemporale, passo_ore: int = 1
    ) -> list[SerieTemporale]:
        """Allinea sulla griglia oraria e, se `passo_ore` > 1, ricampiona sul passo (R-07).

        Temperatura e vento sono campionati negli istanti della griglia; le precipitazioni
        sono cumulate sulle `passo_ore` ore che precedono ciascun istante, coerentemente
        con la convenzione [t - 1 h, t) dell'ADR-004.
        """
        griglia = intervallo.istanti(passo_ore)
        if passo_ore == 1:
            return [self._allinea_serie(s, griglia) for s in serie]
        ore_necessarie = sorted({t - timedelta(hours=k) for t in griglia for k in range(passo_ore)})
        return [
            _ricampiona(self._allinea_serie(s, ore_necessarie), griglia, passo_ore) for s in serie
        ]

    def _allinea_serie(self, serie: SerieTemporale, griglia: list[datetime]) -> SerieTemporale:
        noti = sorted((t, v) for t, v in serie.valori.items() if v is not None)
        valori: dict[datetime, float | None] = {}
        stimati = set()
        for istante in griglia:
            if serie.valori.get(istante) is not None:
                valori[istante] = serie.valori[istante]
                if istante in serie.stimati:
                    stimati.add(istante)
                continue
            interpolato = None
            if serie.variabile in _INTERPOLABILI:
                interpolato = interpola(noti, istante)
            valori[istante] = interpolato
            if interpolato is not None:
                stimati.add(istante)
        return SerieTemporale(
            fonte=serie.fonte,
            variabile=serie.variabile,
            valori=valori,
            stimati=frozenset(stimati),
        )


def _ricampiona(oraria: SerieTemporale, griglia: list[datetime], passo_ore: int) -> SerieTemporale:
    """Porta una serie oraria sulla griglia con passo `passo_ore`.

    Precipitazioni: somma delle ore t-(passo-1)h, ..., t, cioè l'intervallo [t - passo, t);
    il risultato è None se manca anche una sola ora. Le altre variabili sono campionate in t.
    """
    valori: dict[datetime, float | None] = {}
    stimati = set()
    for istante in griglia:
        if oraria.variabile is Variabile.PRECIPITAZIONI:
            ore = [istante - timedelta(hours=k) for k in range(passo_ore)]
            parziali = [oraria.valori.get(t) for t in ore]
            valori[istante] = None if None in parziali else sum(parziali)  # type: ignore[arg-type]
            if valori[istante] is not None and any(t in oraria.stimati for t in ore):
                stimati.add(istante)
        else:
            valori[istante] = oraria.valori.get(istante)
            if istante in oraria.stimati:
                stimati.add(istante)
    return SerieTemporale(
        fonte=oraria.fonte, variabile=oraria.variabile, valori=valori, stimati=frozenset(stimati)
    )


def interpola(noti: list[tuple[datetime, float]], istante: datetime) -> float | None:
    """Interpolazione lineare tra i due valori noti che racchiudono `istante`.

    v(t) = v(t0) + (v(t1) - v(t0)) * (t - t0) / (t1 - t0)

    Restituisce None se `istante` è fuori dall'intervallo coperto dalla serie (nessuna
    estrapolazione) o se i due valori noti distano più di DISTANZA_MAX_INTERPOLAZIONE.
    """
    precedente = next((p for p in reversed(noti) if p[0] < istante), None)
    successivo = next((s for s in noti if s[0] > istante), None)
    if precedente is None or successivo is None:
        return None
    (t0, v0), (t1, v1) = precedente, successivo
    if t1 - t0 > DISTANZA_MAX_INTERPOLAZIONE:
        return None
    return v0 + (v1 - v0) * ((istante - t0) / (t1 - t0))
