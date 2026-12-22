class ErroreSorgenteMeteo(Exception):
    """Errore sollevato quando una fonte meteo esterna fallisce o va in timeout."""


class AdattatoreMeteo:
    """Classe base comune a tutti gli adattatori delle API meteo."""

    nome_fonte = ""
    attribuzione = ""

    def scarica_previsione(self, lat: float, lon: float) -> dict:
        raise NotImplementedError("Ogni adattatore deve implementare scarica_previsione.")
