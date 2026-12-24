from abc import ABC, abstractmethod

from domain.analisi.statistiche import calcola_statistiche
from domain.modello import Anomalia, RisultatoIstante, SerieTemporale, Variabile
from domain.porte import IConfigurazione

# Numero minimo di fonti con un valore perché l'aggregazione abbia senso (R-02).
FONTI_MINIME = 2
# Dispersione massima di riferimento per normalizzare l'indice di concordanza in [0, 1].
SIGMA_MAX_DEFAULT = 5.0


class IAnalisi(ABC):
    """Interfaccia del Motore di analisi (diagramma delle classi, iterazione 1)."""

    @abstractmethod
    def analizza(self, serie: list[SerieTemporale], variabile: Variabile) -> list[RisultatoIstante]:
        """Calcola i risultati per ogni istante della griglia comune delle serie."""


class MotoreAnalisi(IAnalisi):
    def __init__(self, configurazione: IConfigurazione) -> None:
        self.configurazione = configurazione

    def analizza(self, serie: list[SerieTemporale], variabile: Variabile) -> list[RisultatoIstante]:
        pesi = {s.fonte: self.configurazione.peso(s.fonte, variabile) for s in serie}
        soglia_anomalia = self.configurazione.soglia_anomalia()
        istanti = sorted({istante for s in serie for istante in s.valori})
        risultati = []

        for istante in istanti:
            valori = {
                s.fonte: s.valori[istante] for s in serie if s.valori.get(istante) is not None
            }
            if len(valori) >= FONTI_MINIME:
                statistiche = calcola_statistiche(valori, pesi)
                # Indice di concordanza normalizzato in [0, 1]
                concordanza = max(
                    0.0,
                    min(1.0, 1.0 - (statistiche.deviazione_standard / SIGMA_MAX_DEFAULT)),
                )
                # Rilevamento anomalie: scarto assoluto dalla media > soglia
                anomalie = tuple(
                    Anomalia(fonte=fonte, valore=valore, punteggio=round(abs(valore - statistiche.media), 2))
                    for fonte, valore in sorted(valori.items())
                    if abs(valore - statistiche.media) > soglia_anomalia
                )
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
