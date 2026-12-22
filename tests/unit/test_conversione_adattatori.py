"""Conversione del formato di ciascuna fonte in SerieGrezza (ADR-004), senza rete."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from domain.acquisizione import (
    MetNorwayAdapter,
    OpenMeteoAdapter,
    OpenWeatherMapAdapter,
    VisualCrossingAdapter,
    WeatherApiAdapter,
)
from domain.modello import Variabile

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def leggi_fixture(nome_file: str) -> dict:
    return json.loads((FIXTURES_DIR / nome_file).read_text(encoding="utf-8"))


def per_variabile(serie_grezze):
    return {s.variabile: s for s in serie_grezze}


def ora_utc(giorno: int, ora: int) -> datetime:
    return datetime(2026, 12, giorno, ora, tzinfo=UTC)


def test_open_meteo_converte_ora_locale_in_utc():
    serie = per_variabile(OpenMeteoAdapter()._converti(leggi_fixture("open_meteo_forecast.json")))

    # Fixture con timezone Europe/Rome: le 00:00 locali del 9/12 sono le 23:00 UTC dell'8/12.
    assert serie[Variabile.TEMPERATURA].valori[0] == (ora_utc(8, 23), 3.5)
    assert serie[Variabile.VENTO].unita == "km/h"
    assert serie[Variabile.PRECIPITAZIONI].valori[1] == (ora_utc(9, 0), 0.0)


def test_met_norway_sposta_precipitazione_all_ora_successiva():
    serie = per_variabile(MetNorwayAdapter()._converti(leggi_fixture("met_norway_forecast.json")))

    assert serie[Variabile.TEMPERATURA].valori == [(ora_utc(9, 7), 3.0)]
    assert serie[Variabile.VENTO].unita == "m/s"
    # next_1_hours riferito a [07:00, 08:00): con la convenzione [t-1h, t) va alle 08:00.
    assert serie[Variabile.PRECIPITAZIONI].valori == [(ora_utc(9, 8), 0.0)]
    assert serie[Variabile.PRECIPITAZIONI].stimati == frozenset()


def test_met_norway_ripartisce_next_6_hours_in_sei_ore():
    payload = {
        "properties": {
            "timeseries": [
                {
                    "time": "2026-12-12T06:00:00Z",
                    "data": {
                        "instant": {"details": {"air_temperature": 1.0, "wind_speed": 2.0}},
                        "next_6_hours": {"details": {"precipitation_amount": 3.0}},
                    },
                }
            ]
        }
    }

    precipitazioni = per_variabile(MetNorwayAdapter()._converti(payload))[Variabile.PRECIPITAZIONI]

    attesi = [(ora_utc(12, 7) + timedelta(hours=k), 0.5) for k in range(6)]
    assert precipitazioni.valori == attesi
    assert precipitazioni.stimati == frozenset(t for t, _ in attesi)


def test_visual_crossing_null_diventa_none_e_ora_locale_in_utc():
    payload = {
        "timezone": "Europe/Rome",
        "days": [
            {
                "datetime": "2026-12-09",
                "hours": [{"datetime": "01:00:00", "temp": 4.0, "precip": None, "windspeed": 5.4}],
            }
        ],
    }

    serie = per_variabile(VisualCrossingAdapter(api_key="x")._converti(payload))

    assert serie[Variabile.TEMPERATURA].valori == [(ora_utc(9, 0), 4.0)]
    assert serie[Variabile.PRECIPITAZIONI].valori == [(ora_utc(9, 0), None)]


def test_visual_crossing_preferisce_datetime_epoch():
    payload = {
        "timezone": "Europe/Rome",
        "days": [
            {
                "datetime": "2026-12-09",
                "hours": [
                    {"datetime": "00:00:00", "datetimeEpoch": 1796774400, "temp": 4.0},
                ],
            }
        ],
    }

    serie = per_variabile(VisualCrossingAdapter(api_key="x")._converti(payload))

    assert serie[Variabile.TEMPERATURA].valori == [(ora_utc(9, 0), 4.0)]


def test_weatherapi_converte_ora_locale_in_utc():
    serie = per_variabile(
        WeatherApiAdapter(api_key="x")._converti(leggi_fixture("weatherapi_forecast.json"))
    )

    assert serie[Variabile.TEMPERATURA].valori == [(ora_utc(8, 23), 3.8)]
    assert serie[Variabile.VENTO].valori == [(ora_utc(8, 23), 6.1)]


def test_weatherapi_preferisce_time_epoch():
    payload = {
        "location": {"tz_id": "Europe/Rome"},
        "forecast": {
            "forecastday": [
                {"hour": [{"time_epoch": 1796774400, "time": "2026-12-09 01:00", "temp_c": 2.0}]}
            ]
        },
    }

    serie = per_variabile(WeatherApiAdapter(api_key="x")._converti(payload))

    assert serie[Variabile.TEMPERATURA].valori == [(ora_utc(9, 0), 2.0)]


def test_openweathermap_senza_pioggia_vale_zero_ripartito_su_tre_ore():
    serie = per_variabile(
        OpenWeatherMapAdapter(api_key="x")._converti(leggi_fixture("openweathermap_forecast.json"))
    )

    # Nella fixture dt = 1765270800, cioè 2025-12-09 09:00 UTC (dt_txt riporta il 2026).
    dt = datetime(2025, 12, 9, 9, tzinfo=UTC)
    assert serie[Variabile.TEMPERATURA].valori == [(dt, 5.2)]
    assert serie[Variabile.VENTO].unita == "m/s"
    assert serie[Variabile.PRECIPITAZIONI].valori == [
        (dt - timedelta(hours=2), 0.0),
        (dt - timedelta(hours=1), 0.0),
        (dt, 0.0),
    ]


def test_openweathermap_divide_pioggia_e_neve_per_tre_nella_finestra_precedente():
    payload = {
        "list": [
            {
                "dt": 1796806800,
                "main": {"temp": 1.0},
                "wind": {"speed": 1.0},
                "rain": {"3h": 0.9},
                "snow": {"3h": 0.3},
            }
        ]
    }

    precipitazioni = per_variabile(OpenWeatherMapAdapter(api_key="x")._converti(payload))[
        Variabile.PRECIPITAZIONI
    ]

    istanti = [ora_utc(9, 7), ora_utc(9, 8), ora_utc(9, 9)]
    assert [t for t, _ in precipitazioni.valori] == istanti
    assert all(abs(v - 0.4) < 1e-9 for _, v in precipitazioni.valori)
    assert precipitazioni.stimati == frozenset(istanti)
