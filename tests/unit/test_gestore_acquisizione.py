import time
from datetime import UTC, datetime, timedelta

from domain.acquisizione import AdattatoreMeteo, ErroreSorgenteMeteo, GestoreAcquisizione
from domain.modello import IntervalloTemporale, Localita, SerieGrezza, Variabile
from domain.normalizzazione import Normalizzatore
from domain.porte import ICache, IConfigurazione

T0 = datetime(2026, 12, 9, 0, tzinfo=UTC)
BERGAMO = Localita("Bergamo", "Lombardia", "Italia", 45.6960, 9.6672)
INTERVALLO = IntervalloTemporale(T0, T0 + timedelta(hours=2))


class CacheInMemoria(ICache):
    def __init__(self) -> None:
        self.dati: dict[str, object] = {}
        self.ttl: dict[str, int] = {}

    def leggi(self, chiave: str) -> object | None:
        return self.dati.get(chiave)

    def scrivi(self, chiave: str, valore: object, ttl_secondi: int) -> None:
        self.dati[chiave] = valore
        self.ttl[chiave] = ttl_secondi


class Configurazione(IConfigurazione):
    def __init__(self, fonti: list[str]) -> None:
        self.fonti = fonti

    def fonti_attive(self) -> list[str]:
        return self.fonti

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


class AdattatoreFinto(AdattatoreMeteo):
    def __init__(self, nome: str, vento_ms: float, guasto: bool = False) -> None:
        self.nome_fonte = nome
        self.attribuzione = f"Dati di {nome}"
        self.vento_ms = vento_ms
        self.guasto = guasto
        self.chiamate = 0

    def scarica_previsione(self, lat: float, lon: float) -> list[SerieGrezza]:
        self.chiamate += 1
        if self.guasto:
            raise ErroreSorgenteMeteo("timeout")
        valori = [(T0, self.vento_ms), (T0 + timedelta(hours=1), self.vento_ms)]
        return [
            SerieGrezza(self.nome_fonte, Variabile.VENTO, "m/s", valori),
            SerieGrezza(self.nome_fonte, Variabile.TEMPERATURA, "°C", valori),
        ]


def costruisci(adattatori, fonti, cache=None):
    return GestoreAcquisizione(
        adattatori, Normalizzatore(), cache or CacheInMemoria(), Configurazione(fonti)
    )


def test_normalizza_e_allinea_la_variabile_richiesta():
    a = AdattatoreFinto("a", 10.0)
    b = AdattatoreFinto("b", 5.0)

    esito = costruisci([a, b], ["a", "b"]).acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)

    assert [s.fonte for s in esito.serie] == ["a", "b"]
    assert esito.serie[0].valori[T0] == 36.0
    assert esito.fonti_non_disponibili == []
    assert esito.attribuzioni == {"a": "Dati di a", "b": "Dati di b"}


def test_fonte_in_errore_esclusa_e_segnalata():
    esito = costruisci(
        [AdattatoreFinto("a", 1.0), AdattatoreFinto("b", 1.0, guasto=True)], ["a", "b"]
    ).acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)

    assert [s.fonte for s in esito.serie] == ["a"]
    assert esito.fonti_non_disponibili == ["b"]


def test_variabile_assente_rende_la_fonte_non_disponibile():
    esito = costruisci([AdattatoreFinto("a", 1.0)], ["a"]).acquisisci(
        BERGAMO, Variabile.PRECIPITAZIONI, INTERVALLO
    )

    assert esito.serie == []
    assert esito.fonti_non_disponibili == ["a"]


def test_solo_le_fonti_attive_vengono_interrogate():
    a = AdattatoreFinto("a", 1.0)
    b = AdattatoreFinto("b", 1.0)

    esito = costruisci([a, b], ["a", "sconosciuta"]).acquisisci(
        BERGAMO, Variabile.VENTO, INTERVALLO
    )

    assert [s.fonte for s in esito.serie] == ["a"]
    assert b.chiamate == 0


def test_seconda_richiesta_usa_la_cache_anche_per_un_altra_variabile():
    a = AdattatoreFinto("a", 1.0)
    gestore = costruisci([a], ["a"])

    gestore.acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)
    gestore.acquisisci(BERGAMO, Variabile.TEMPERATURA, INTERVALLO)

    assert a.chiamate == 1


def test_ttl_diverso_per_risposte_valide_ed_errori():
    cache = CacheInMemoria()
    a = AdattatoreFinto("a", 1.0)
    b = AdattatoreFinto("b", 1.0, guasto=True)

    costruisci([a, b], ["a", "b"], cache).acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)

    assert cache.ttl == {"meteo:a:45.6960:9.6672": 60, "meteo:b:45.6960:9.6672": 10}


def test_fonte_in_errore_non_richiamata_finche_l_errore_e_in_cache():
    cache = CacheInMemoria()
    a = AdattatoreFinto("a", 1.0, guasto=True)
    gestore = costruisci([a], ["a"], cache)

    gestore.acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)
    esito = gestore.acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)

    assert a.chiamate == 1
    assert esito.fonti_non_disponibili == ["a"]

    cache.dati.clear()
    a.guasto = False
    esito = gestore.acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)

    assert a.chiamate == 2
    assert esito.fonti_non_disponibili == []


class AdattatoreLento(AdattatoreFinto):
    """Simula una fonte che impiega `ritardo` secondi a rispondere."""

    def __init__(self, nome: str, ritardo: float, guasto: bool = False) -> None:
        super().__init__(nome, 1.0, guasto)
        self.ritardo = ritardo

    def scarica_previsione(self, lat: float, lon: float) -> list[SerieGrezza]:
        time.sleep(self.ritardo)
        return super().scarica_previsione(lat, lon)


def test_fonti_scaricate_in_parallelo():
    # Cinque fonti da 0,3 s: in sequenza servirebbero 1,5 s, in parallelo circa 0,3 s (NF-01).
    nomi = ["a", "b", "c", "d", "e"]
    gestore = costruisci([AdattatoreLento(n, 0.3) for n in nomi], nomi)

    inizio = time.perf_counter()
    esito = gestore.acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)
    durata = time.perf_counter() - inizio

    assert [s.fonte for s in esito.serie] == nomi  # ordine delle fonti attive preservato
    assert durata < 1.0


def test_errore_in_parallelo_esclude_solo_la_fonte_guasta_e_va_in_cache():
    cache = CacheInMemoria()
    guasta = AdattatoreLento("b", 0.05, guasto=True)
    gestore = costruisci([AdattatoreLento("a", 0.05), guasta], ["a", "b"], cache)

    primo = gestore.acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)
    secondo = gestore.acquisisci(BERGAMO, Variabile.VENTO, INTERVALLO)

    assert [s.fonte for s in primo.serie] == ["a"]
    assert primo.fonti_non_disponibili == ["b"]
    assert secondo.fonti_non_disponibili == ["b"]
    assert guasta.chiamate == 1  # il secondo accesso usa l'errore memorizzato in cache
