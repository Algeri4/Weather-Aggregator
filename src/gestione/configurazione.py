from django.conf import settings

from domain.modello import Variabile
from domain.porte import IConfigurazione
from gestione.models import FonteMeteo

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
}


class ConfigurazioneDjango(IConfigurazione):
    """Implementazione di IConfigurazione basata su database (R-06) e settings.

    Per le fonti meteorologiche legge il modello FonteMeteo (gestito in Django Admin).
    Se la tabella FonteMeteo è vuota, usa settings.WEATHER_AGGREGATOR o VALORI_PREDEFINITI.
    Gli altri parametri restano letti dai settings fino a R-07.
    """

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
        soglie = self._parametro("SOGLIE_ANOMALIA")
        return float(soglie.get(variabile.value, 2.0))  # type: ignore[attr-defined]

    def ttl_cache_secondi(self) -> int:
        return int(self._parametro("TTL_CACHE_SECONDI"))  # type: ignore[call-overload]

    def ttl_errore_secondi(self) -> int:
        return int(self._parametro("TTL_ERRORE_SECONDI"))  # type: ignore[call-overload]

    def ttl_geocoding_secondi(self) -> int:
        return int(self._parametro("TTL_GEOCODING_SECONDI"))  # type: ignore[call-overload]

    def timeout_fonte_secondi(self) -> float:
        return float(self._parametro("TIMEOUT_FONTE_SECONDI"))  # type: ignore[arg-type]
