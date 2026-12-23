from datetime import UTC, datetime, timedelta, timezone

from domain.modello import (
    IntervalloTemporale,
    Localita,
    PrevisioneAggregata,
    SerieGrezza,
    SerieTemporale,
    Variabile,
)
from domain.normalizzazione import Normalizzatore
from web import views
from web.confronto import costruisci_confronto

T0 = datetime(2026, 12, 23, 0, tzinfo=UTC)
ORA = timedelta(hours=1)


def previsione(intervallo: IntervalloTemporale) -> PrevisioneAggregata:
    t = intervallo.inizio
    return PrevisioneAggregata(
        localita=Localita("Bergamo", "", "", 45.696, 9.6672),
        variabile=Variabile.VENTO,
        intervallo=intervallo,
        serie=[
            SerieTemporale("open_meteo", Variabile.VENTO, {t: 3.6, t + ORA: None}),
            SerieTemporale(
                "openweathermap",
                Variabile.VENTO,
                {t: 7.2, t + ORA: 9.0},
                stimati=frozenset({t + ORA}),
            ),
        ],
        risultati=[],
        fonti_non_disponibili=["weatherapi"],
        attribuzioni=["Weather data by Open-Meteo.com", "Weather data provided by OpenWeather"],
    )


def test_confronto_conserva_lacune_e_stime():
    confronto = costruisci_confronto(previsione(IntervalloTemporale(T0, T0 + 2 * ORA)))

    assert confronto["grafico"]["unita"] == "km/h"
    assert confronto["grafico"]["serie"][0]["valori"] == [3.6, None]
    assert confronto["grafico"]["serie"][1]["stimati"] == [False, True]
    assert [c["valore"] for c in confronto["righe"][1]["celle"]] == [None, 9.0]


def test_normalizzazione_unita_e_timestamp():
    locale = T0.astimezone(timezone(ORA))
    grezza = SerieGrezza("openweathermap", Variabile.VENTO, "m/s", [(locale, 2.0)])

    serie = Normalizzatore().normalizza(grezza)

    assert serie.valori == {T0: 7.2}
    assert next(iter(serie.valori)).utcoffset() == timedelta(0)


def test_vista_mostra_il_confronto(client, monkeypatch):
    class ServizioFinto:
        def ottieni_previsione(self, localita, variabile, intervallo):
            return previsione(intervallo)

    monkeypatch.setattr(views, "_costruisci_servizio", ServizioFinto)

    risposta = client.get("/previsione?lat=45.696&lon=9.6672&variabile=vento&durata=6")

    assert risposta.status_code == 200
    assert len(risposta.context["confronto"]["righe"]) == 6
    pagina = risposta.content.decode()
    for testo in ("dati-confronto", "openweathermap", "n.d.", "9.0*", "Open-Meteo.com"):
        assert testo in pagina
