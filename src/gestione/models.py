from django.core.exceptions import ValidationError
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


def valida_positivo(valore: float) -> None:
    """La soglia di anomalia deve essere strettamente positiva (R-07)."""
    if valore <= 0:
        raise ValidationError("Il valore deve essere maggiore di zero.")


class ParametriAnalisi(models.Model):
    """Parametri del motore di analisi modificabili da Django Admin (R-07).

    Esiste una sola riga (pk = 1): i valori valgono per tutte le richieste successive.
    """

    PASSI_AMMESSI = [(1, "1 ora"), (2, "2 ore"), (3, "3 ore"), (6, "6 ore")]
    METODI = [
        ("media", "Media"),
        ("mediana", "Mediana"),
        ("media_pesata", "Media pesata"),
    ]

    passo_griglia_ore = models.PositiveSmallIntegerField(
        choices=PASSI_AMMESSI,
        default=1,
        help_text=(
            "Passo della griglia temporale comune. Con passo > 1 temperatura e vento sono "
            "campionati e le precipitazioni cumulate sul passo."
        ),
    )
    metodo_aggregazione = models.CharField(
        max_length=20,
        choices=METODI,
        default="media",
        help_text="Statistica mostrata come valore aggregato principale.",
    )
    soglia_anomalia_temperatura = models.FloatField(
        default=2.0,
        validators=[valida_positivo],
        help_text="Scarto dalla media oltre il quale una fonte è anomala, in °C (> 0).",
    )
    soglia_anomalia_precipitazioni = models.FloatField(
        default=2.0,
        validators=[valida_positivo],
        help_text="Scarto dalla media oltre il quale una fonte è anomala, in mm (> 0).",
    )
    soglia_anomalia_vento = models.FloatField(
        default=2.0,
        validators=[valida_positivo],
        help_text="Scarto dalla media oltre il quale una fonte è anomala, in km/h (> 0).",
    )
    ttl_cache_secondi = models.PositiveIntegerField(
        default=1800,
        validators=[MinValueValidator(60), MaxValueValidator(86400)],
        help_text="Validità in cache delle previsioni scaricate (da 60 s a 24 h).",
    )
    ttl_errore_secondi = models.PositiveIntegerField(
        default=300,
        validators=[MinValueValidator(10), MaxValueValidator(3600)],
        help_text="Durata dell'esclusione di una fonte dopo un errore (da 10 s a 1 h).",
    )
    ttl_geocoding_secondi = models.PositiveIntegerField(
        default=86400,
        validators=[MinValueValidator(3600), MaxValueValidator(604800)],
        help_text="Validità in cache delle ricerche di località (da 1 h a 7 giorni).",
    )

    class Meta:
        verbose_name = "Parametri del motore di analisi"
        verbose_name_plural = "Parametri del motore di analisi"

    def save(self, *args, **kwargs) -> None:
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def correnti(cls) -> "ParametriAnalisi | None":
        return cls.objects.filter(pk=1).first()

    def __str__(self) -> str:
        return "Parametri del motore di analisi"
