from abc import ABC, abstractmethod

from domain.analisi.concordanza import indice_concordanza, rileva_anomalie
from domain.analisi.statistiche import calcola_statistiche
from domain.modello import Localita, RisultatoIstante, SerieTemporale, Variabile
from domain.porte import IConfigurazione

# Numero minimo di fonti con un valore perché l'aggregazione abbia senso (R-02).
FONTI_MINIME = 2


class IAnalisi(ABC):
    """Interfaccia del Motore di analisi (diagramma delle classi, iterazione 1)."""

    @abstractmethod
    def analizza(
        self,
        serie: list[SerieTemporale],
        variabile: Variabile,
        localita: Localita | None = None,
    ) -> list[RisultatoIstante]:
        """Calcola i risultati per ogni istante della griglia comune delle serie.

        Con la località, la media pesata usa i pesi storici, se disponibili (R-11).
        """


class MotoreAnalisi(IAnalisi):
    def __init__(self, configurazione: IConfigurazione) -> None:
        self.configurazione = configurazione

    def analizza(
        self,
        serie: list[SerieTemporale],
        variabile: Variabile,
        localita: Localita | None = None,
    ) -> list[RisultatoIstante]:
        pesi = self._pesi(serie, variabile, localita)
        soglia_anomalia = self.configurazione.soglia_anomalia(variabile)
        istanti = sorted({istante for s in serie for istante in s.valori})
        risultati = []

        for istante in istanti:
            valori = {
                s.fonte: s.valori[istante] for s in serie if s.valori.get(istante) is not None
            }
            if len(valori) >= FONTI_MINIME:
                statistiche = calcola_statistiche(valori, pesi)
                concordanza = indice_concordanza(statistiche.deviazione_standard)
                anomalie = rileva_anomalie(valori, statistiche.media, soglia_anomalia)
            else:
                statistiche = None
                concordanza = None
                anomalie = ()

            risultati.append(
                RisultatoIstante(
                    istante=istante,
                    fonti=tuple(sorted(valori)),
                    statistiche=statistiche,
                    concordanza=concordanza,
                    anomalie=anomalie,
                )
            )
        return risultati

    def _pesi(
        self, serie: list[SerieTemporale], variabile: Variabile, localita: Localita | None
    ) -> dict[str, float]:
        """Pesi storici se coprono tutte le fonti delle serie, altrimenti pesi configurati.

        I pesi storici non sono mescolati a quelli configurati, che hanno un'altra scala.
        """
        if localita is not None:
            storici = self.configurazione.pesi_storici(localita, variabile)
            if storici and all(s.fonte in storici for s in serie):
                return {s.fonte: storici[s.fonte] for s in serie}
        return {s.fonte: self.configurazione.peso(s.fonte, variabile) for s in serie}
