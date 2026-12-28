"""Ricerca delle località che include quelle monitorate dallo storico (R-10, R-11)."""

from domain.localizzazione import ErroreGeocoding, ILocalita
from domain.modello import Localita
from infrastruttura.models import LocalitaMonitorata


def _coordinate(localita: Localita) -> tuple[float, float]:
    return round(localita.latitudine, 4), round(localita.longitudine, 4)


class RicercaConLocalitaMonitorate(ILocalita):
    """Mette prima le località monitorate il cui nome contiene il testo cercato.

    Così si trovano anche località assenti dal geocoding (es. Valbrembo) e, scegliendo una
    località monitorata, la previsione usa le sue coordinate esatte e quindi i pesi storici
    (R-11). I risultati del geocoding con le stesse coordinate non sono ripetuti.
    """

    def __init__(self, geocoder: ILocalita) -> None:
        self.geocoder = geocoder

    def cerca(self, nome: str) -> list[Localita]:
        testo = nome.strip()
        monitorate = (
            [
                localita.a_dominio()
                for localita in LocalitaMonitorata.objects.filter(
                    attiva=True, nome__icontains=testo
                )
            ]
            if testo
            else []
        )
        try:
            trovate = self.geocoder.cerca(nome)
        except ErroreGeocoding:
            if monitorate:
                return monitorate
            raise
        gia_presenti = {_coordinate(localita) for localita in monitorate}
        return monitorate + [loc for loc in trovate if _coordinate(loc) not in gia_presenti]
