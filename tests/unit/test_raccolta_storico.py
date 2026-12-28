"""R-10: raccolta periodica, separazione obs/fcst e idempotenza con mock HTTP."""

from datetime import UTC, datetime
from io import StringIO

import pytest
import responses
from django.core.management import call_command

from domain.acquisizione import (
    ErroreSorgenteMeteo,
    MetNorwayAdapter,
    VisualCrossingAdapter,
)
from domain.normalizzazione import Normalizzatore
from gestione.configurazione import ConfigurazioneDjango
from gestione.models import FonteMeteo
from infrastruttura.models import (
    LocalitaMonitorata,
    OsservazioneStorica,
    PrevisioneStorica,
)
from infrastruttura.persistenza import PersistenzaDjango
from storico.servizio import ServizioRaccoltaStorico

LAT = 45.6960
LON = 9.6672
ADESSO = datetime(2026, 12, 28, 12, 15, tzinfo=UTC)
SLOT = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _ambiente_isolato(settings, monkeypatch, db):
    settings.WEATHER_AGGREGATOR = {"FONTI_ATTIVE": ["visual_crossing", "met_norway"]}
    monkeypatch.setenv("VISUAL_CROSSING_API_KEY", "chiave-finta")
    FonteMeteo.objects.all().delete()


def _url_visual_crossing() -> str:
    return f"{VisualCrossingAdapter.BASE_URL}/{LAT:.4f},{LON:.4f}/today/next3days"


def _payload_visual_crossing(temp_oss: float = 3.0) -> dict:
    return {
        "timezone": "UTC",
        "days": [
            {
                "datetime": "2026-12-28",
                "hours": [
                    {
                        "datetime": "10:00:00",
                        "temp": temp_oss,
                        "precip": 0.5,
                        "windspeed": 6.0,
                        "source": "obs",
                    },
                    {
                        "datetime": "11:00:00",
                        "temp": 4.0,
                        "precip": 0.0,
                        "windspeed": 5.0,
                        "source": "fcst",
                    },
                    {
                        "datetime": "12:00:00",
                        "temp": 5.0,
                        "precip": 0.0,
                        "windspeed": 7.0,
                        "source": "fcst",
                    },
                    {
                        "datetime": "13:00:00",
                        "temp": 6.0,
                        "precip": None,
                        "windspeed": 8.0,
                        "source": "fcst",
                    },
                ],
            }
        ],
    }


def _payload_met_norway() -> dict:
    return {
        "properties": {
            "timeseries": [
                {
                    "time": "2026-12-28T12:00:00Z",
                    "data": {
                        "instant": {"details": {"air_temperature": 4.0, "wind_speed": 2.0}},
                        "next_1_hours": {"details": {"precipitation_amount": 0.2}},
                    },
                }
            ]
        }
    }


def _costruisci_servizio() -> ServizioRaccoltaStorico:
    return ServizioRaccoltaStorico(
        adattatori=[
            VisualCrossingAdapter(api_key="chiave-finta"),
            MetNorwayAdapter(),
        ],
        normalizzazione=Normalizzatore(),
        configurazione=ConfigurazioneDjango(),
        persistenza=PersistenzaDjango(),
    )


@responses.activate
def test_visual_crossing_separa_obs_e_fcst_in_una_sola_chiamata():
    responses.add(responses.GET, _url_visual_crossing(), json=_payload_visual_crossing())
    adattatore = VisualCrossingAdapter(api_key="chiave-finta")
    previsioni, osservazioni = adattatore.scarica_previsione_e_osservazioni(LAT, LON)

    assert len(responses.calls) == 1
    assert len(previsioni[0].valori) == 3
    assert len(osservazioni[0].valori) == 1


@responses.activate
def test_visual_crossing_risposta_malformata_solleva_errore():
    responses.add(responses.GET, _url_visual_crossing(), json={"inatteso": 1})
    adattatore = VisualCrossingAdapter(api_key="chiave-finta")
    with pytest.raises(ErroreSorgenteMeteo):
        adattatore.scarica_previsione_e_osservazioni(LAT, LON)


@responses.activate
def test_raccolta_salva_previsioni_e_osservazioni_normalizzate():
    loc = LocalitaMonitorata.objects.create(
        nome="Bergamo", latitudine=45.696012, longitudine=9.667249, attiva=True
    )
    assert (loc.latitudine, loc.longitudine) == (LAT, LON)

    responses.add(responses.GET, _url_visual_crossing(), json=_payload_visual_crossing())
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=_payload_met_norway())

    esito = _costruisci_servizio().esegui(adesso=ADESSO)

    assert esito.timestamp_emissione == SLOT
    assert esito.localita_elaborate == 1
    assert esito.previsioni_salvate == 8
    assert esito.osservazioni_salvate == 3
    assert esito.fonti_in_errore == []

    vento_met = PrevisioneStorica.objects.get(
        localita=loc, fonte="met_norway", variabile="vento", timestamp_validita=SLOT
    )
    assert vento_met.valore == pytest.approx(7.2)

    obs_temp = OsservazioneStorica.objects.get(
        localita=loc,
        fonte="visual_crossing",
        variabile="temperatura",
        timestamp_validita=datetime(2026, 12, 28, 10, 0, tzinfo=UTC),
    )
    assert obs_temp.valore == 3.0


@responses.activate
def test_raccolta_idempotente_stesso_slot():
    LocalitaMonitorata.objects.create(nome="Bergamo", latitudine=LAT, longitudine=LON)
    responses.add(responses.GET, _url_visual_crossing(), json=_payload_visual_crossing())
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=_payload_met_norway())
    responses.add(responses.GET, _url_visual_crossing(), json=_payload_visual_crossing())
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=_payload_met_norway())

    servizio = _costruisci_servizio()
    primo = servizio.esegui(adesso=ADESSO)
    secondo = servizio.esegui(adesso=datetime(2026, 12, 28, 12, 45, tzinfo=UTC))

    assert primo.previsioni_salvate == 8
    assert secondo.previsioni_salvate == 0
    assert secondo.osservazioni_salvate == 0
    assert PrevisioneStorica.objects.count() == 8
    assert OsservazioneStorica.objects.count() == 3


@responses.activate
def test_osservazione_aggiornata_senza_duplicati():
    loc = LocalitaMonitorata.objects.create(nome="Bergamo", latitudine=LAT, longitudine=LON)
    responses.add(
        responses.GET, _url_visual_crossing(), json=_payload_visual_crossing(temp_oss=3.0)
    )
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=_payload_met_norway())
    responses.add(
        responses.GET, _url_visual_crossing(), json=_payload_visual_crossing(temp_oss=3.8)
    )
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=_payload_met_norway())

    servizio = _costruisci_servizio()
    servizio.esegui(adesso=ADESSO)
    secondo = servizio.esegui(adesso=ADESSO)

    assert secondo.osservazioni_salvate == 0
    assert OsservazioneStorica.objects.count() == 3
    aggiornata = OsservazioneStorica.objects.get(
        localita=loc,
        fonte="visual_crossing",
        variabile="temperatura",
        timestamp_validita=datetime(2026, 12, 28, 10, 0, tzinfo=UTC),
    )
    assert aggiornata.valore == 3.8


@responses.activate
def test_resilienza_se_una_fonte_fallisce():
    LocalitaMonitorata.objects.create(nome="Bergamo", latitudine=LAT, longitudine=LON)
    responses.add(responses.GET, _url_visual_crossing(), status=500)
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=_payload_met_norway())

    esito = _costruisci_servizio().esegui(adesso=ADESSO)

    assert esito.fonti_in_errore == ["Bergamo:visual_crossing"]
    assert esito.previsioni_salvate == 3
    assert esito.osservazioni_salvate == 0


@responses.activate
def test_nessuna_localita_attiva_non_fa_chiamate_http():
    LocalitaMonitorata.objects.create(nome="Bergamo", latitudine=LAT, longitudine=LON, attiva=False)
    esito = _costruisci_servizio().esegui(adesso=ADESSO)

    assert esito.localita_elaborate == 0
    assert len(responses.calls) == 0


@responses.activate
def test_comando_raccogli_storico(settings):
    settings.WEATHER_AGGREGATOR = {"FONTI_ATTIVE": ["visual_crossing"]}
    LocalitaMonitorata.objects.create(nome="Bergamo", latitudine=LAT, longitudine=LON)
    ora_corrente = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    payload = {
        "timezone": "UTC",
        "days": [
            {
                "datetime": ora_corrente.strftime("%Y-%m-%d"),
                "hours": [
                    {
                        "datetime": ora_corrente.strftime("%H:%M:%S"),
                        "temp": 5.0,
                        "precip": 0.0,
                        "windspeed": 4.0,
                        "source": "fcst",
                    }
                ],
            }
        ],
    }
    responses.add(responses.GET, _url_visual_crossing(), json=payload)

    uscita = StringIO()
    call_command("raccogli_storico", stdout=uscita)

    assert "previsioni nuove: 3" in uscita.getvalue()
    assert PrevisioneStorica.objects.count() == 3
