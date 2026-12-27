from datetime import UTC, datetime, timedelta, timezone

import pytest

from domain.modello import ErroreIntervallo, IntervalloTemporale, SerieTemporale, Variabile

T0 = datetime(2026, 12, 9, 0, tzinfo=UTC)


def test_unita_canoniche_delle_variabili():
    assert Variabile.TEMPERATURA.unita() == "°C"
    assert Variabile.PRECIPITAZIONI.unita() == "mm"
    assert Variabile.VENTO.unita() == "km/h"


def test_istanti_orari_da_inizio_incluso_a_fine_esclusa():
    intervallo = IntervalloTemporale(T0, T0 + timedelta(hours=3))

    assert intervallo.istanti_orari() == [T0 + timedelta(hours=k) for k in range(3)]


def test_istanti_orari_sempre_in_utc():
    roma = timezone(timedelta(hours=1))
    intervallo = IntervalloTemporale(datetime(2026, 12, 9, 1, tzinfo=roma), T0 + timedelta(hours=2))

    assert intervallo.istanti_orari() == [T0, T0 + timedelta(hours=1)]
    assert all(t.tzinfo is UTC for t in intervallo.istanti_orari())


@pytest.mark.parametrize(
    ("inizio", "fine"),
    [
        (datetime(2026, 12, 9, 0), datetime(2026, 12, 9, 3)),  # senza fuso orario
        (T0 + timedelta(minutes=30), T0 + timedelta(hours=3)),  # non allineato all'ora
        (T0, T0),  # durata nulla
        (T0, T0 + timedelta(hours=73)),  # oltre l'orizzonte di 72 ore
    ],
)
def test_intervallo_non_valido(inizio, fine):
    with pytest.raises(ErroreIntervallo):
        IntervalloTemporale(inizio, fine)


def test_da_ore_parte_dall_ora_corrente_troncata():
    riferimento = datetime(2026, 12, 9, 10, 42, 7, tzinfo=UTC)

    intervallo = IntervalloTemporale.da_ore(riferimento, inizio_ore=2, durata_ore=6)

    assert intervallo.inizio == datetime(2026, 12, 9, 12, tzinfo=UTC)
    assert intervallo.fine == datetime(2026, 12, 9, 18, tzinfo=UTC)


@pytest.mark.parametrize(("inizio_ore", "durata_ore"), [(48, 48), (-1, 6), (0, 0)])
def test_da_ore_rifiuta_intervalli_oltre_72_ore_o_negativi(inizio_ore, durata_ore):
    with pytest.raises(ErroreIntervallo):
        IntervalloTemporale.da_ore(T0, inizio_ore, durata_ore)


def test_numero_valori_ignora_i_mancanti():
    serie = SerieTemporale("f", Variabile.VENTO, {T0: 1.0, T0 + timedelta(hours=1): None})

    assert serie.numero_valori() == 1


def test_entro_orizzonte_converte_in_utc_e_rifiuta_estremi_non_orari():
    adesso = datetime(2026, 12, 9, 0, 30, tzinfo=UTC)
    indiano = timezone(timedelta(hours=5, minutes=30))

    with pytest.raises(ErroreIntervallo):
        IntervalloTemporale.entro_orizzonte(
            adesso,
            datetime(2026, 12, 9, 10, tzinfo=indiano),
            datetime(2026, 12, 9, 12, tzinfo=indiano),
        )


@pytest.mark.parametrize(("ora_inizio", "ore"), [(-1, 2), (71, 2)])
def test_entro_orizzonte_rifiuta_intervalli_fuori_dalle_72_ore(ora_inizio, ore):
    adesso = datetime(2026, 12, 9, 0, tzinfo=UTC)
    inizio = adesso + timedelta(hours=ora_inizio)

    with pytest.raises(ErroreIntervallo):
        IntervalloTemporale.entro_orizzonte(adesso, inizio, inizio + timedelta(hours=ore))
