from datetime import UTC, datetime, timedelta

import pytest

from domain.modello import IntervalloTemporale, SerieGrezza, SerieTemporale, Variabile
from domain.normalizzazione import ErroreNormalizzazione, Normalizzatore, interpola

T0 = datetime(2026, 12, 9, 0, tzinfo=UTC)


def ore(n: int) -> datetime:
    return T0 + timedelta(hours=n)


def test_vento_da_metri_al_secondo_a_chilometri_orari():
    grezza = SerieGrezza("met_norway", Variabile.VENTO, "m/s", [(T0, 10.0), (ore(1), None)])

    serie = Normalizzatore().normalizza(grezza)

    assert serie.valori == {T0: pytest.approx(36.0), ore(1): None}


def test_unita_non_gestita_solleva_errore():
    grezza = SerieGrezza("x", Variabile.TEMPERATURA, "K", [(T0, 273.15)])

    with pytest.raises(ErroreNormalizzazione):
        Normalizzatore().normalizza(grezza)


def test_normalizza_conserva_gli_istanti_stimati():
    grezza = SerieGrezza("f", Variabile.PRECIPITAZIONI, "mm", [(T0, 0.4)], frozenset({T0}))

    assert Normalizzatore().normalizza(grezza).stimati == frozenset({T0})


def test_interpolazione_lineare_esempio_adr_004():
    # 4 °C alle 00 e 7 °C alle 03 -> 5 °C alle 01 e 6 °C alle 02
    noti = [(T0, 4.0), (ore(3), 7.0)]

    assert interpola(noti, ore(1)) == pytest.approx(5.0)
    assert interpola(noti, ore(2)) == pytest.approx(6.0)


def test_nessuna_estrapolazione_e_nessuna_interpolazione_su_lacune_lunghe():
    assert interpola([(T0, 4.0), (ore(3), 7.0)], ore(4)) is None
    assert interpola([(T0, 4.0), (ore(3), 7.0)], T0 - timedelta(hours=1)) is None
    assert interpola([(T0, 4.0), (ore(7), 7.0)], ore(1)) is None


def test_allinea_interpola_temperatura_e_marca_valori_stimati():
    serie = SerieTemporale("openweathermap", Variabile.TEMPERATURA, {T0: 4.0, ore(3): 7.0})
    intervallo = IntervalloTemporale(T0, ore(4))

    [allineata] = Normalizzatore().allinea([serie], intervallo)

    assert allineata.valori == {
        T0: 4.0,
        ore(1): pytest.approx(5.0),
        ore(2): pytest.approx(6.0),
        ore(3): 7.0,
    }
    assert allineata.stimati == frozenset({ore(1), ore(2)})


def test_allinea_non_interpola_le_precipitazioni():
    serie = SerieTemporale("f", Variabile.PRECIPITAZIONI, {T0: 1.0, ore(2): 1.0})

    [allineata] = Normalizzatore().allinea([serie], IntervalloTemporale(T0, ore(3)))

    assert allineata.valori == {T0: 1.0, ore(1): None, ore(2): 1.0}


def test_allinea_scarta_istanti_fuori_intervallo_e_mette_none_dove_mancano():
    serie = SerieTemporale("f", Variabile.VENTO, {ore(-1): 1.0, T0: 2.0})

    [allineata] = Normalizzatore().allinea([serie], IntervalloTemporale(T0, ore(2)))

    assert allineata.valori == {T0: 2.0, ore(1): None}
