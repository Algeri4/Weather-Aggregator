from functools import cached_property

from django.conf import settings

from domain.modello import Localita, MetodoAggregazione, Variabile
from domain.porte import IConfigurazione
from gestione.models import FonteMeteo, ParametriAnalisi
from infrastruttura.models import MetricaAffidabilita

VALORI_PREDEFINITI = {
    "FONTI_ATTIVE": [
        "open_meteo",
        "met_norway",
        "visual_crossing",
        "weatherapi",
        "openweathermap",
    ],
    "PESI": {},
    # Scarto dalla media oltre il quale una fonte è anomala, nell'unità della variabile (R-04).
    # Valore iniziale uguale per tutte le variabili; da calibrare con R-07.
    "SOGLIE_ANOMALIA": {"temperatura": 2.0, "precipitazioni": 2.0, "vento": 2.0},
    "TTL_CACHE_SECONDI": 1800,
    "TTL_ERRORE_SECONDI": 300,
    "TTL_GEOCODING_SECONDI": 86400,
    "TIMEOUT_FONTE_SECONDI": 3.0,
    "PASSO_GRIGLIA_ORE": 1,
    "METODO_AGGREGAZIONE": "media",
}

_CAMPI_SOGLIA = {
    Variabile.TEMPERATURA: "soglia_anomalia_temperatura",
    Variabile.PRECIPITAZIONI: "soglia_anomalia_precipitazioni",
    Variabile.VENTO: "soglia_anomalia_vento",
}


class ConfigurazioneDjango(IConfigurazione):
    """Implementazione di IConfigurazione basata su database (R-06) e settings.

    Per le fonti meteorologiche legge il modello FonteMeteo (gestito in Django Admin).
    Se la tabella FonteMeteo è vuota, usa settings.WEATHER_AGGREGATOR o VALORI_PREDEFINITI.
    I parametri del motore di analisi sono letti dal modello ParametriAnalisi (R-07);
    se la riga non esiste si usano settings.WEATHER_AGGREGATOR o VALORI_PREDEFINITI.
    Un'istanza è creata per ogni richiesta, quindi le modifiche in Admin valgono subito.
    """

    @cached_property
    def _parametri_db(self) -> ParametriAnalisi | None:
        return ParametriAnalisi.correnti()

    def _parametro(self, nome: str) -> object:
        configurati = getattr(settings, "WEATHER_AGGREGATOR", {})
        return configurati.get(nome, VALORI_PREDEFINITI[nome])

    def _fonte_db(self, nome: str) -> FonteMeteo | None:
        return FonteMeteo.objects.filter(nome=nome).first()

    def fonti_attive(self) -> list[str]:
        if FonteMeteo.objects.exists():
            return list(FonteMeteo.objects.filter(attiva=True).values_list("nome", flat=True))
        return list(self._parametro("FONTI_ATTIVE"))  # type: ignore[call-overload]

    def peso(self, fonte: str, variabile: Variabile) -> float:
        record = self._fonte_db(fonte)
        if record is not None:
            return float(record.peso_iniziale)
        pesi = self._parametro("PESI")
        return float(pesi.get(fonte, 1.0))  # type: ignore[attr-defined]

    def pesi_storici(self, localita: Localita, variabile: Variabile) -> dict[str, float]:
        """Pesi calcolati da `aggiorna_affidabilita` per una località monitorata (R-11)."""
        metriche = MetricaAffidabilita.objects.filter(
            localita__latitudine=round(localita.latitudine, 4),
            localita__longitudine=round(localita.longitudine, 4),
            variabile=variabile.value,
            peso__isnull=False,
        ).values_list("fonte", "peso")
        return dict(metriche)

    def endpoint_fonte(self, fonte: str) -> str | None:
        record = self._fonte_db(fonte)
        if record is not None and record.endpoint_base:
            return record.endpoint_base
        return None

    def timeout_per_fonte(self, fonte: str) -> float:
        record = self._fonte_db(fonte)
        if record is not None:
            return float(record.timeout_secondi)
        return self.timeout_fonte_secondi()

    def attribuzione_fonte(self, fonte: str) -> str | None:
        record = self._fonte_db(fonte)
        if record is not None and record.attribuzione:
            return record.attribuzione
        return None

    def soglia_anomalia(self, variabile: Variabile) -> float:
        if self._parametri_db is not None:
            return float(getattr(self._parametri_db, _CAMPI_SOGLIA[variabile]))
        soglie = self._parametro("SOGLIE_ANOMALIA")
        return float(soglie.get(variabile.value, 2.0))  # type: ignore[attr-defined]

    def passo_griglia_ore(self) -> int:
        if self._parametri_db is not None:
            return int(self._parametri_db.passo_griglia_ore)
        return int(self._parametro("PASSO_GRIGLIA_ORE"))  # type: ignore[call-overload]

    def metodo_aggregazione(self) -> MetodoAggregazione:
        if self._parametri_db is not None:
            return MetodoAggregazione(self._parametri_db.metodo_aggregazione)
        return MetodoAggregazione(self._parametro("METODO_AGGREGAZIONE"))

    def ttl_cache_secondi(self) -> int:
        if self._parametri_db is not None:
            return int(self._parametri_db.ttl_cache_secondi)
        return int(self._parametro("TTL_CACHE_SECONDI"))  # type: ignore[call-overload]

    def ttl_errore_secondi(self) -> int:
        if self._parametri_db is not None:
            return int(self._parametri_db.ttl_errore_secondi)
        return int(self._parametro("TTL_ERRORE_SECONDI"))  # type: ignore[call-overload]

    def ttl_geocoding_secondi(self) -> int:
        if self._parametri_db is not None:
            return int(self._parametri_db.ttl_geocoding_secondi)
        return int(self._parametro("TTL_GEOCODING_SECONDI"))  # type: ignore[call-overload]

    def timeout_fonte_secondi(self) -> float:
        return float(self._parametro("TIMEOUT_FONTE_SECONDI"))  # type: ignore[arg-type]
