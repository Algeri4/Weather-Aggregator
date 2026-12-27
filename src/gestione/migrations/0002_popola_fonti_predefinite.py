from django.db import migrations

FONTI_PREDEFINITE = [
    {
        "nome": "open_meteo",
        "attiva": True,
        "endpoint_base": "https://api.open-meteo.com/v1/forecast",
        "timeout_secondi": 3.0,
        "peso_iniziale": 1.0,
        "attribuzione": "Weather data by Open-Meteo.com",
    },
    {
        "nome": "met_norway",
        "attiva": True,
        "endpoint_base": "https://api.met.no/weatherapi/locationforecast/2.0/compact",
        "timeout_secondi": 3.0,
        "peso_iniziale": 1.0,
        "attribuzione": "Data from MET Norway",
    },
    {
        "nome": "visual_crossing",
        "attiva": True,
        "endpoint_base": (
            "https://weather.visualcrossing.com/"
            "VisualCrossingWebServices/rest/services/timeline"
        ),
        "timeout_secondi": 3.0,
        "peso_iniziale": 1.0,
        "attribuzione": "Powered by Visual Crossing Weather",
    },
    {
        "nome": "weatherapi",
        "attiva": True,
        "endpoint_base": "https://api.weatherapi.com/v1/forecast.json",
        "timeout_secondi": 3.0,
        "peso_iniziale": 1.0,
        "attribuzione": "Powered by WeatherAPI.com",
    },
    {
        "nome": "openweathermap",
        "attiva": True,
        "endpoint_base": "https://api.openweathermap.org/data/2.5/forecast",
        "timeout_secondi": 3.0,
        "peso_iniziale": 1.0,
        "attribuzione": "Weather data provided by OpenWeather",
    },
]


def popola_fonti(apps, schema_editor):
    FonteMeteo = apps.get_model("gestione", "FonteMeteo")
    for dati in FONTI_PREDEFINITE:
        FonteMeteo.objects.get_or_create(nome=dati["nome"], defaults=dati)


def rimuovi_fonti(apps, schema_editor):
    FonteMeteo = apps.get_model("gestione", "FonteMeteo")
    nomi = [dati["nome"] for dati in FONTI_PREDEFINITE]
    FonteMeteo.objects.filter(nome__in=nomi).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("gestione", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(popola_fonti, rimuovi_fonti),
    ]