from django.contrib import admin
from django.core.cache import cache
from django.db import models

from gestione.models import FonteMeteo


@admin.register(FonteMeteo)
class FonteMeteoAdmin(admin.ModelAdmin):
    formfield_overrides = {
        models.URLField: {"assume_scheme": "https"},
    }
    list_display = (
        "nome",
        "attiva",
        "peso_iniziale",
        "timeout_secondi",
        "endpoint_base",
        "attribuzione",
    )
    list_editable = ("attiva", "peso_iniziale", "timeout_secondi")
    list_filter = ("attiva",)
    search_fields = ("nome", "attribuzione")

    def save_model(self, request, obj, form, change) -> None:
        super().save_model(request, obj, form, change)
        # Evita che le richieste successive usino dati scaricati con la vecchia configurazione.
        cache.clear()

    def delete_model(self, request, obj) -> None:
        super().delete_model(request, obj)
        cache.clear()

    def delete_queryset(self, request, queryset) -> None:
        super().delete_queryset(request, queryset)
        cache.clear()
