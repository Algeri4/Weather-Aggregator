from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class FonteMeteo(models.Model):
    """Configurazione di una fonte meteorologica esterna gestita da Django Admin (R-06).

    Le chiavi API non sono salvate nel database: restano nel file .env (NF-02).
    """

    nome = models.CharField(
        max_length=50,
        unique=True,
        help_text=(
            "Nome tecnico dell'adattatore (es. open_meteo, met_norway, "
            "visual_crossing, weatherapi, openweathermap)."
        ),
    )
    attiva = models.BooleanField(default=True)
    endpoint_base = models.URLField(
        max_length=255,
        blank=True,
        default="",
        help_text="Se lasciato vuoto usa l'endpoint predefinito dell'adattatore.",
    )
    timeout_secondi = models.FloatField(
        default=3.0,
        validators=[MinValueValidator(0.1), MaxValueValidator(3.0)],
        help_text="Tempo massimo di attesa in secondi (max 3.0 s, NF-01).",
    )
    peso_iniziale = models.FloatField(
        default=1.0,
        validators=[MinValueValidator(0.0)],
        help_text="Peso usato nella media pesata (>= 0.0).",
    )
    attribuzione = models.CharField(
        max_length=200,
        blank=True,
        default="",
        help_text="Testo di licenza mostrato all'utente (V-02). Se vuoto usa il default.",
    )

    class Meta:
        verbose_name = "Fonte meteorologica"
        verbose_name_plural = "Fonti meteorologiche"
        ordering = ["nome"]

    def __str__(self) -> str:
        stato = "attiva" if self.attiva else "disattiva"
        return f"{self.nome} ({stato})"
