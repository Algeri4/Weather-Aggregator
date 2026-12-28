"""Ricalcolo periodico dell'errore storico e dei pesi delle fonti (R-11)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from domain.analisi import calcola_metriche, calcola_pesi
from domain.modello import Variabile
from infrastruttura.persistenza import IPersistenza

# Periodo valutato: le ultime settimane pesano le condizioni recenti delle fonti.
FINESTRA_GIORNI = 30


@dataclass
class RiepilogoAffidabilita:
    """Esito sintetico di un ricalcolo delle metriche (R-11)."""

    finestra_da: datetime
    finestra_a: datetime
    localita_elaborate: int = 0
    metriche_aggiornate: int = 0
    combinazioni_con_pesi: int = 0


class ServizioAffidabilita:
    """Calcola MAE, RMSE e pesi per fonte, località e variabile dallo storico (R-10)."""

    def __init__(self, persistenza: IPersistenza, finestra_giorni: int = FINESTRA_GIORNI) -> None:
        self.persistenza = persistenza
        self.finestra = timedelta(days=finestra_giorni)

    def esegui(self, adesso: datetime | None = None) -> RiepilogoAffidabilita:
        fine = (adesso or datetime.now(UTC)).astimezone(UTC)
        inizio = fine - self.finestra
        riepilogo = RiepilogoAffidabilita(finestra_da=inizio, finestra_a=fine)
        for localita in self.persistenza.localita_attive():
            riepilogo.localita_elaborate += 1
            for variabile in Variabile:
                coppie = self.persistenza.coppie_previsione_osservazione(
                    localita, variabile, inizio, fine
                )
                metriche = [
                    calcola_metriche(valori, fonte) for fonte, valori in sorted(coppie.items())
                ]
                pesi = calcola_pesi(metriche)
                self.persistenza.salva_metriche(localita, variabile, metriche, pesi, inizio, fine)
                riepilogo.metriche_aggiornate += len(metriche)
                riepilogo.combinazioni_con_pesi += 1 if pesi else 0
        return riepilogo
