"""Comando Django per raccogliere previsioni e osservazioni nello storico (R-10)."""

from django.core.management.base import BaseCommand

from weather_aggregator.composizione import costruisci_servizio_raccolta


class Command(BaseCommand):
    help = "Raccoglie e archivia previsioni e dati osservati per le località monitorate (R-10)."

    def handle(self, *args, **options) -> None:
        servizio = costruisci_servizio_raccolta()
        esito = servizio.esegui()
        messaggio = (
            f"Slot {esito.timestamp_emissione.isoformat()} | "
            f"località: {esito.localita_elaborate} | "
            f"previsioni nuove: {esito.previsioni_salvate} | "
            f"osservazioni nuove: {esito.osservazioni_salvate}"
        )
        self.stdout.write(self.style.SUCCESS(messaggio))
        if esito.fonti_in_errore:
            errori = ", ".join(esito.fonti_in_errore)
            self.stdout.write(self.style.WARNING(f"Fonti in errore: {errori}"))
