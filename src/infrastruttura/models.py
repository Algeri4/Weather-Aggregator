from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from domain.modello import Localita


class LocalitaMonitorata(models.Model):
    """Località tracciata periodicamente dallo scheduler (R-10)."""

    nome = models.CharField(max_length=120)
    regione = models.CharField(max_length=120, blank=True, default="")
    paese = models.CharField(max_length=120, blank=True, default="")
    latitudine = models.FloatField(validators=[MinValueValidator(-90.0), MaxValueValidator(90.0)])
    longitudine = models.FloatField(
        validators=[MinValueValidator(-180.0), MaxValueValidator(180.0)]
    )
    attiva = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Località monitorata"
        verbose_name_plural = "Località monitorate"
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["latitudine", "longitudine"],
                name="uniq_localita_coordinate",
            )
        ]

    def save(self, *args, **kwargs) -> None:
        # Vincolo MET Norway e coerenza cache: massimo 4 decimali.
        self.latitudine = round(float(self.latitudine), 4)
        self.longitudine = round(float(self.longitudine), 4)
        super().save(*args, **kwargs)

    def a_dominio(self) -> Localita:
        return Localita(
            nome=self.nome,
            regione=self.regione,
            paese=self.paese,
            latitudine=self.latitudine,
            longitudine=self.longitudine,
        )

    def __str__(self) -> str:
        stato = "attiva" if self.attiva else "disattiva"
        return f"{self.nome} ({self.latitudine:.4f}, {self.longitudine:.4f} - {stato})"


class PrevisioneStorica(models.Model):
    """Valore previsto archiviato per località, fonte, variabile e slot (R-10)."""

    localita = models.ForeignKey(
        LocalitaMonitorata,
        on_delete=models.CASCADE,
        related_name="previsioni",
    )
    fonte = models.CharField(max_length=50)
    variabile = models.CharField(max_length=30)
    timestamp_emissione = models.DateTimeField()
    timestamp_validita = models.DateTimeField()
    valore = models.FloatField()
    stimato = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Previsione storica"
        verbose_name_plural = "Previsioni storiche"
        ordering = ["timestamp_validita", "fonte", "variabile"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "localita",
                    "fonte",
                    "variabile",
                    "timestamp_emissione",
                    "timestamp_validita",
                ],
                name="uniq_previsione_storica",
            )
        ]

    def __str__(self) -> str:
        return (
            f"{self.localita.nome} | {self.fonte} | {self.variabile} | "
            f"{self.timestamp_validita.isoformat()}"
        )


class OsservazioneStorica(models.Model):
    """Dato meteorologico osservato archiviato per confronto storico (R-10, R-11)."""

    localita = models.ForeignKey(
        LocalitaMonitorata,
        on_delete=models.CASCADE,
        related_name="osservazioni",
    )
    fonte = models.CharField(max_length=50)
    variabile = models.CharField(max_length=30)
    timestamp_validita = models.DateTimeField()
    valore = models.FloatField()
    aggiornata_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Osservazione storica"
        verbose_name_plural = "Osservazioni storiche"
        ordering = ["timestamp_validita", "fonte", "variabile"]
        constraints = [
            models.UniqueConstraint(
                fields=["localita", "fonte", "variabile", "timestamp_validita"],
                name="uniq_osservazione_storica",
            )
        ]

    def __str__(self) -> str:
        return (
            f"{self.localita.nome} | {self.fonte} | {self.variabile} | "
            f"{self.timestamp_validita.isoformat()}"
        )


class MetricaAffidabilita(models.Model):
    """Errore storico e peso di affidabilità di una fonte per località e variabile (R-11)."""

    localita = models.ForeignKey(
        LocalitaMonitorata,
        on_delete=models.CASCADE,
        related_name="metriche",
    )
    fonte = models.CharField(max_length=50)
    variabile = models.CharField(max_length=30)
    campioni = models.PositiveIntegerField(help_text="Coppie (previsto, osservato) valutate.")
    mae = models.FloatField(help_text="Errore assoluto medio, nell'unità della variabile.")
    rmse = models.FloatField(help_text="Radice dell'errore quadratico medio.")
    peso = models.FloatField(
        null=True,
        blank=True,
        help_text="Peso normalizzato (somma 1 per località e variabile); vuoto se i campioni "
        "non bastano.",
    )
    finestra_da = models.DateTimeField(help_text="Inizio del periodo valutato (UTC).")
    finestra_a = models.DateTimeField(help_text="Fine del periodo valutato (UTC).")
    aggiornata_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Metrica di affidabilità"
        verbose_name_plural = "Metriche di affidabilità"
        ordering = ["localita", "variabile", "rmse"]
        constraints = [
            models.UniqueConstraint(
                fields=["localita", "fonte", "variabile"],
                name="uniq_metrica_affidabilita",
            )
        ]

    def __str__(self) -> str:
        return f"{self.localita.nome} | {self.fonte} | {self.variabile} | RMSE {self.rmse:.2f}"
