from django.conf import settings

from domain.modello import Variabile
from domain.porte import IConfigurazione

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
    """Implementazione di IConfigurazione basata su `settings.WEATHER_AGGREGATOR`.

    In iterazione 1 i parametri sono letti dai settings; con R-06 e R-07 saranno
    gestiti da Django Admin senza cambiare l'interfaccia verso il dominio.
    I pesi non configurati valgono 1.0 (pesi uniformi, R-02).
    """

    def _parametro(self, nome: str) -> object:
        configurati = getattr(settings, "WEATHER_AGGREGATOR", {})
        return configurati.get(nome, VALORI_PREDEFINITI[nome])

    def fonti_attive(self) -> list[str]:
        return list(self._parametro("FONTI_ATTIVE"))  # type: ignore[call-overload]

    def peso(self, fonte: str, variabile: Variabile) -> float:
        pesi = self._parametro("PESI")
        return float(pesi.get(fonte, 1.0))  # type: ignore[attr-defined]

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
