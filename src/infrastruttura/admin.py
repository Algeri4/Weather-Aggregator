from django.contrib import admin

from infrastruttura.models import (
    LocalitaMonitorata,
    OsservazioneStorica,
    PrevisioneStorica,
)


@admin.register(LocalitaMonitorata)
class LocalitaMonitorataAdmin(admin.ModelAdmin):
    list_display = ("nome", "regione", "paese", "latitudine", "longitudine", "attiva")
    list_editable = ("attiva",)
    list_filter = ("attiva", "paese")
    search_fields = ("nome", "regione", "paese")


@admin.register(PrevisioneStorica)
class PrevisioneStoricaAdmin(admin.ModelAdmin):
    list_display = (
        "localita",
        "fonte",
        "variabile",
        "timestamp_emissione",
        "timestamp_validita",
        "valore",
        "stimato",
    )
    list_filter = ("fonte", "variabile", "stimato", "localita")
    search_fields = ("localita__nome", "fonte")
    date_hierarchy = "timestamp_validita"
    readonly_fields = (
        "localita",
        "fonte",
        "variabile",
        "timestamp_emissione",
        "timestamp_validita",
        "valore",
        "stimato",
    )


@admin.register(OsservazioneStorica)
class OsservazioneStoricaAdmin(admin.ModelAdmin):
    list_display = (
        "localita",
        "fonte",
        "variabile",
        "timestamp_validita",
        "valore",
        "aggiornata_il",
    )
    list_filter = ("fonte", "variabile", "localita")
    search_fields = ("localita__nome", "fonte")
    date_hierarchy = "timestamp_validita"
    readonly_fields = (
        "localita",
        "fonte",
        "variabile",
        "timestamp_validita",
        "valore",
        "aggiornata_il",
    )
