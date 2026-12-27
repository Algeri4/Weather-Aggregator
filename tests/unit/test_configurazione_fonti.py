"""Test di R-06: modello FonteMeteo, Django Admin, ConfigurazioneDjango e adattamento dinamico."""

from datetime import UTC, datetime, timedelta

import pytest
import responses
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client
from test_vista_previsione import LAT, LON, payload_met_norway, payload_open_meteo

from domain.acquisizione import (
    AdattatoreMeteo,
    GestoreAcquisizione,
    MetNorwayAdapter,
    OpenMeteoAdapter,
    VisualCrossingAdapter,
)
from domain.modello import IntervalloTemporale, Localita, SerieGrezza, Variabile
from domain.normalizzazione import Normalizzatore
from domain.porte import ICache, IConfigurazione
from gestione.configurazione import ConfigurazioneDjango
from gestione.models import FonteMeteo

T0 = datetime(2026, 12, 9, 0, tzinfo=UTC)
BERGAMO = Localita("Bergamo", "Lombardia", "Italia", LAT, LON)
INTERVALLO = IntervalloTemporale(T0, T0 + timedelta(hours=1))


@pytest.fixture(autouse=True)
def _cache_in_memoria(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "test-r06",
        }
    }
    cache.clear()


class _CacheInMemoria(ICache):
    def __init__(self) -> None:
        self.dati: dict[str, object] = {}

    def leggi(self, chiave: str) -> object | None:
        return self.dati.get(chiave)

    def scrivi(self, chiave: str, valore: object, ttl_secondi: int) -> None:
        self.dati[chiave] = valore


class _ConfigurazioneDinamica(IConfigurazione):
    def __init__(self, fonti: list[str], attribuzioni: dict[str, str] | None = None) -> None:
        self.fonti = fonti
        self.attribuzioni = attribuzioni or {}

    def fonti_attive(self) -> list[str]:
        return list(self.fonti)

    def peso(self, fonte: str, variabile: Variabile) -> float:
        return 1.0

    def soglia_anomalia(self, variabile: Variabile) -> float:
        return 2.0

    def ttl_cache_secondi(self) -> int:
        return 60

    def ttl_errore_secondi(self) -> int:
        return 10

    def ttl_geocoding_secondi(self) -> int:
        return 60

    def timeout_fonte_secondi(self) -> float:
        return 1.0

    def attribuzione_fonte(self, fonte: str) -> str | None:
        return self.attribuzioni.get(fonte)


class _ConfigurazioneMinimale(IConfigurazione):
    def fonti_attive(self) -> list[str]:
        return []

    def peso(self, fonte: str, variabile: Variabile) -> float:
        return 1.0

    def soglia_anomalia(self, variabile: Variabile) -> float:
        return 2.0

    def ttl_cache_secondi(self) -> int:
        return 60

    def ttl_errore_secondi(self) -> int:
        return 10

    def ttl_geocoding_secondi(self) -> int:
        return 60

    def timeout_fonte_secondi(self) -> float:
        return 2.5


class _AdattatoreFinto(AdattatoreMeteo):
    def __init__(self, nome: str) -> None:
        self.nome_fonte = nome
        self.attribuzione = f"Default {nome}"
        self.chiamate = 0

    def scarica_previsione(self, lat: float, lon: float) -> list[SerieGrezza]:
        self.chiamate += 1
        valori = [(T0, 10.0), (T0 + timedelta(hours=1), 10.0)]
        return [SerieGrezza(self.nome_fonte, Variabile.TEMPERATURA, "°C", valori)]


@pytest.mark.django_db
def test_migrazione_popola_cinque_fonti_predefinite():
    nomi = set(FonteMeteo.objects.values_list("nome", flat=True))
    assert nomi == {
        "open_meteo",
        "met_norway",
        "visual_crossing",
        "weatherapi",
        "openweathermap",
    }
    assert FonteMeteo.objects.filter(attiva=True).count() == 5


@pytest.mark.django_db
def test_modello_valida_timeout_e_peso_e_stringa():
    fonte = FonteMeteo.objects.get(nome="open_meteo")
    assert str(fonte) == "open_meteo (attiva)"
    fonte.attiva = False
    assert str(fonte) == "open_meteo (disattiva)"

    fonte.timeout_secondi = 0.0
    with pytest.raises(ValidationError):
        fonte.full_clean()

    fonte.timeout_secondi = 4.0
    with pytest.raises(ValidationError):
        fonte.full_clean()

    fonte.timeout_secondi = 2.0
    fonte.peso_iniziale = -0.5
    with pytest.raises(ValidationError):
        fonte.full_clean()


@pytest.mark.django_db
def test_configurazione_legge_valori_da_database():
    FonteMeteo.objects.all().delete()
    FonteMeteo.objects.create(
        nome="open_meteo",
        attiva=True,
        endpoint_base="https://esempio.test/open-meteo",
        timeout_secondi=1.5,
        peso_iniziale=2.5,
        attribuzione="Open-Meteo personalizzato",
    )
    FonteMeteo.objects.create(nome="met_norway", attiva=False)

    conf = ConfigurazioneDjango()
    assert conf.fonti_attive() == ["open_meteo"]
    assert conf.peso("open_meteo", Variabile.TEMPERATURA) == 2.5
    assert conf.endpoint_fonte("open_meteo") == "https://esempio.test/open-meteo"
    assert conf.timeout_per_fonte("open_meteo") == 1.5
    assert conf.attribuzione_fonte("open_meteo") == "Open-Meteo personalizzato"
    assert conf.endpoint_fonte("met_norway") is None
    assert conf.attribuzione_fonte("met_norway") is None


@pytest.mark.django_db
def test_configurazione_usa_default_se_tabella_vuota(settings):
    FonteMeteo.objects.all().delete()
    settings.WEATHER_AGGREGATOR = {
        "FONTI_ATTIVE": ["open_meteo", "met_norway"],
        "PESI": {"open_meteo": 2.0},
        "TIMEOUT_FONTE_SECONDI": 2.0,
    }
    conf = ConfigurazioneDjango()
    assert conf.fonti_attive() == ["open_meteo", "met_norway"]
    assert conf.peso("open_meteo", Variabile.TEMPERATURA) == 2.0
    assert conf.timeout_per_fonte("open_meteo") == 2.0


@pytest.mark.django_db
def test_tutte_fonti_disattivate_non_usa_default(settings):
    FonteMeteo.objects.update(attiva=False)
    settings.WEATHER_AGGREGATOR = {"FONTI_ATTIVE": ["open_meteo", "met_norway"]}
    assert ConfigurazioneDjango().fonti_attive() == []


def test_metodi_default_interfaccia_iconfigurazione():
    conf = _ConfigurazioneMinimale()
    assert conf.endpoint_fonte("open_meteo") is None
    assert conf.timeout_per_fonte("open_meteo") == 2.5
    assert conf.attribuzione_fonte("open_meteo") is None


def test_adattamento_dinamico_fonti_attive_e_attribuzione():
    a = _AdattatoreFinto("a")
    b = _AdattatoreFinto("b")
    conf = _ConfigurazioneDinamica(["a", "b"])
    gestore = GestoreAcquisizione([a, b], Normalizzatore(), _CacheInMemoria(), conf)

    primo = gestore.acquisisci(BERGAMO, Variabile.TEMPERATURA, INTERVALLO)
    assert [s.fonte for s in primo.serie] == ["a", "b"]
    assert primo.attribuzioni["a"] == "Default a"

    # Disabilitiamo b e cambiamo l'attribuzione di a senza ricreare il gestore.
    conf.fonti = ["a"]
    conf.attribuzioni = {"a": "Attribuzione aggiornata"}
    secondo = gestore.acquisisci(BERGAMO, Variabile.TEMPERATURA, INTERVALLO)
    assert [s.fonte for s in secondo.serie] == ["a"]
    assert secondo.attribuzioni["a"] == "Attribuzione aggiornata"
    assert b.chiamate == 1


@responses.activate
def test_adattatori_usano_base_url_e_attribuzione_personalizzati():
    url_om = "https://esempio.test/open-meteo"
    responses.add(responses.GET, url_om, json=payload_open_meteo(5.0), status=200)
    om = OpenMeteoAdapter(base_url=url_om, attribuzione="Custom OM")
    om.scarica_previsione(LAT, LON)
    assert om.attribuzione == "Custom OM"
    assert OpenMeteoAdapter.attribuzione == "Weather data by Open-Meteo.com"

    url_vc = "https://esempio.test/vc"
    responses.add(
        responses.GET,
        f"{url_vc}/45.6960,9.6672/today/next3days",
        json={"timezone": "UTC", "days": []},
        status=200,
    )
    vc = VisualCrossingAdapter(api_key="x", base_url=f"{url_vc}/", attribuzione="Custom VC")
    vc.scarica_previsione(LAT, LON)
    assert vc.attribuzione == "Custom VC"


@pytest.mark.django_db
def test_admin_modifica_fonte_e_svuota_cache():
    admin_user = get_user_model().objects.create_superuser("admin", "a@test.it", "password123")
    client = Client()
    client.force_login(admin_user)

    lista = client.get("/admin/gestione/fontemeteo/")
    assert lista.status_code == 200
    assert "open_meteo" in lista.content.decode("utf-8")

    fonte = FonteMeteo.objects.get(nome="open_meteo")
    cache.set("chiave_prova", "valore", 60)

    risposta = client.post(
        f"/admin/gestione/fontemeteo/{fonte.pk}/change/",
        {
            "nome": fonte.nome,
            "attiva": "on",
            "endpoint_base": "https://nuovo.example.com/forecast",
            "timeout_secondi": "2.5",
            "peso_iniziale": "3.0",
            "attribuzione": "Nuova attribuzione Admin",
        },
    )
    assert risposta.status_code == 302
    fonte.refresh_from_db()
    assert fonte.endpoint_base == "https://nuovo.example.com/forecast"
    assert fonte.timeout_secondi == 2.5
    assert fonte.peso_iniziale == 3.0
    assert fonte.attribuzione == "Nuova attribuzione Admin"
    assert cache.get("chiave_prova") is None


@pytest.mark.django_db
@responses.activate
def test_vista_previsione_applica_modifiche_db_immediatamente():
    FonteMeteo.objects.update(attiva=False)
    url_custom = "https://esempio.test/forecast"
    FonteMeteo.objects.filter(nome="open_meteo").update(
        attiva=True,
        endpoint_base=url_custom,
        peso_iniziale=3.0,
        attribuzione="Open-Meteo da DB",
    )
    FonteMeteo.objects.filter(nome="met_norway").update(
        attiva=True,
        peso_iniziale=1.0,
    )

    responses.add(responses.GET, url_custom, json=payload_open_meteo(4.0))
    responses.add(responses.GET, MetNorwayAdapter.BASE_URL, json=payload_met_norway(6.0))

    risposta = Client().get("/previsione", {"lat": LAT, "lon": LON, "durata": 6})
    html = risposta.content.decode("utf-8")
    previsione = risposta.context["previsione"]

    assert risposta.status_code == 200
    assert "Open-Meteo da DB" in html
    assert previsione.fonti_non_disponibili == []
    # Media pesata: (4.0 * 3 + 6.0 * 1) / (3 + 1) = 4.5
    assert all(r.statistiche.media_pesata == pytest.approx(4.5) for r in previsione.risultati)

    # Disattivando una delle due fonti, la richiesta successiva fallisce subito con 503.
    FonteMeteo.objects.filter(nome="met_norway").update(attiva=False)
    seconda = Client().get("/previsione", {"lat": LAT, "lon": LON, "durata": 6})
    assert seconda.status_code == 503
