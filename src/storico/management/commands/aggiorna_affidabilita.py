"""Comando Django per ricalcolare errore storico e pesi delle fonti (R-11)."""

from django.core.management.base import BaseCommand

from weather_aggregator.composizione import costruisci_servizio_affidabilita


class Command(BaseCommand):
    help = "Ricalcola MAE, RMSE e pesi di affidabilità delle fonti dallo storico (R-11)."

    def handle(self, *args, **options) -> None:
        esito = costruisci_servizio_affidabilita().esegui()
        self.stdout.write(
            self.style.SUCCESS(
                f"Periodo {esito.finestra_da:%Y-%m-%d %H:%M} – "
                f"{esito.finestra_a:%Y-%m-%d %H:%M} UTC"
                f" | località: {esito.localita_elaborate}"
                f" | metriche: {esito.metriche_aggiornate}"
                f" | località e variabili con pesi: {esito.combinazioni_con_pesi}"
            )
        )
