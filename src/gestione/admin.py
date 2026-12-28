from django.contrib import admin, messages
from django.core.cache import cache
from django.db import models

from gestione.models import ApiKeyClient, FonteMeteo, ParametriAnalisi, genera_chiave_api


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


@admin.register(ParametriAnalisi)
class ParametriAnalisiAdmin(admin.ModelAdmin):
    """Riga unica dei parametri del motore di analisi (R-07): non si aggiunge né si elimina."""

    fieldsets = (
        ("Aggregazione", {"fields": ("passo_griglia_ore", "metodo_aggregazione")}),
        (
            "Rilevamento anomalie",
            {
                "fields": (
                    "soglia_anomalia_temperatura",
                    "soglia_anomalia_precipitazioni",
                    "soglia_anomalia_vento",
                )
            },
        ),
        ("Cache", {"fields": ("ttl_cache_secondi", "ttl_errore_secondi", "ttl_geocoding_secondi")}),
    )

    def has_add_permission(self, request) -> bool:
        return not ParametriAnalisi.objects.exists()

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(ApiKeyClient)
class ApiKeyClientAdmin(admin.ModelAdmin):
    list_display = (
        "nome_client",
        "prefisso",
        "attiva",
        "scade_il",
        "ultimo_utilizzo_il",
        "creata_il",
    )
    list_filter = ("attiva",)
    search_fields = ("nome_client", "prefisso")
    readonly_fields = ("prefisso", "chiave_hash", "revocata_il", "ultimo_utilizzo_il", "creata_il")
    actions = ("azione_revoca", "azione_ruota")

    def save_model(self, request, obj, form, change) -> None:
        if not change:
            chiave, prefisso, chiave_hash = genera_chiave_api()
            obj.prefisso = prefisso
            obj.chiave_hash = chiave_hash
            super().save_model(request, obj, form, change)
            messages.warning(
                request,
                (
                    f"Nuova API key generata per '{obj.nome_client}' "
                    f"(salvala ora, non sarà più visibile): {chiave}"
                ),
            )
        else:
            super().save_model(request, obj, form, change)

    @admin.action(description="Revoca le API key selezionate")
    def azione_revoca(self, request, queryset) -> None:
        for api_key in queryset:
            api_key.revoca()
        self.message_user(request, f"Revocate {queryset.count()} API key.", messages.SUCCESS)

    @admin.action(description="Ruota l'API key selezionata")
    def azione_ruota(self, request, queryset) -> None:
        for api_key in queryset:
            nuova = api_key.ruota()
            self.message_user(
                request,
                f"Chiave ruotata per '{api_key.nome_client}' (salvala ora): {nuova}",
                messages.WARNING,
            )
