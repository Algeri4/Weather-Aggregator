from datetime import UTC, datetime, timedelta

from domain.modello import SerieGrezza, Variabile


class ErroreSorgenteMeteo(Exception):
    """Errore sollevato quando una fonte meteo esterna fallisce o va in timeout."""


class AdattatoreMeteo:
    """Classe base comune a tutti gli adattatori delle API meteo (pattern Adapter, ADR-004).

    `scarica_previsione` esegue una sola chiamata HTTP e restituisce una `SerieGrezza`
    per ciascuna variabile. Le sottoclassi implementano `_scarica_json` (chiamata HTTP)
    e `_converti` (lettura del formato specifico della fonte).
    """

    nome_fonte = ""
    attribuzione = ""

    def scarica_previsione(self, lat: float, lon: float) -> list[SerieGrezza]:
        dati = self._scarica_json(lat, lon)
        try:
            return self._converti(dati)
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as err:
            raise ErroreSorgenteMeteo(
                f"Formato della risposta non valido per la fonte {self.nome_fonte}."
            ) from err

    def _scarica_json(self, lat: float, lon: float) -> dict:
        raise NotImplementedError("Ogni adattatore deve implementare _scarica_json.")

    def _converti(self, dati: dict) -> list[SerieGrezza]:
        raise NotImplementedError("Ogni adattatore deve implementare _converti.")


class CostruttoreSerie:
    """Raccoglie i valori di una fonte e produce le tre `SerieGrezza` (ADR-004).

    Uniforma tre aspetti comuni a tutti gli adattatori: valori mancanti come None,
    timestamp in UTC e ripartizione uniforme delle precipitazioni cumulate.
    """

    def __init__(self, fonte: str, unita: dict[Variabile, str]) -> None:
        self.fonte = fonte
        self.unita = unita
        self._valori: dict[Variabile, dict[datetime, float | None]] = {v: {} for v in Variabile}
        self._stimati: set[datetime] = set()

    def aggiungi(self, variabile: Variabile, istante: datetime, valore: object) -> None:
        self._valori[variabile][istante.astimezone(UTC)] = numero_o_none(valore)

    def ripartisci_precipitazione(self, fine_finestra: datetime, quantita: float, ore: int) -> None:
        """Ripartisce `quantita`, caduta nelle `ore` precedenti `fine_finestra`, in parti uguali.

        Con la convenzione di ADR-004 il valore all'istante t si riferisce a [t-1h, t):
        la quota oraria va quindi agli istanti fine-(ore-1)h, ..., fine.
        """
        quota = quantita / ore
        for k in range(ore):
            istante = (fine_finestra - timedelta(hours=k)).astimezone(UTC)
            self._valori[Variabile.PRECIPITAZIONI][istante] = quota
            if ore > 1:
                self._stimati.add(istante)

    def costruisci(self) -> list[SerieGrezza]:
        serie = []
        for variabile in Variabile:
            valori = sorted(self._valori[variabile].items())
            stimati = (
                frozenset(self._stimati) if variabile is Variabile.PRECIPITAZIONI else frozenset()
            )
            serie.append(
                SerieGrezza(
                    fonte=self.fonte,
                    variabile=variabile,
                    unita=self.unita[variabile],
                    valori=valori,
                    stimati=stimati,
                )
            )
        return serie


def numero_o_none(valore: object) -> float | None:
    """Converte in float; None, stringhe vuote e valori non numerici diventano None."""
    if valore is None or isinstance(valore, bool):
        return None
    try:
        return float(valore)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def da_epoch(secondi: object) -> datetime:
    """Converte un timestamp Unix (secondi) in datetime aware UTC."""
    return datetime.fromtimestamp(int(secondi), tz=UTC)  # type: ignore[call-overload]
