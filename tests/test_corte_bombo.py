"""El corte por bombo mide entre el bass_in y el ultimo bombo, con el mismo umbral en las dos puntas.

Fractured Lens (Barry Jamieson, Lemon8 Remix), 2026-12-23: su bombo alterna compases fuertes y suaves, el
ultimo compas "con bombo fuerte" (3 de 4 tiempos) era el 36 de 275 y el corte se midio solo hasta ahi:
dio 1 compas, entro al tramo del 168 que el DJ pidio sin breakdowns largos, y tenia uno de 24.
"""
import pytest

from plomo.corte_bombo import fin_del_bombo, resumen


def _sin_bombo(bombo):
    return [x < 0.5 for x in bombo]


@pytest.mark.unit
def test_un_bombo_que_alterna_no_corta_la_medida_en_el_primer_tramo():
    # Arrange: 36 compases llenos, despues fuerte/suave alternado, un hueco de 24 y vuelve
    bombo = [1.0] * 37 + [0.5, 0.25] * 36 + [0.0] * 24 + [0.5, 0.25] * 40 + [0.0] * 10
    ultimo_fuerte = 36

    # Act
    fin = fin_del_bombo(bombo, ultimo_fuerte)
    r = resumen(_sin_bombo(bombo), 14, fin)

    # Assert
    assert fin > 200
    assert r["max"] >= 24


@pytest.mark.unit
def test_un_tema_comun_mide_lo_mismo_que_antes():
    # Arrange: bombo lleno con un breakdown de 16 y el outro sin bombo
    bombo = [1.0] * 100 + [0.0] * 16 + [1.0] * 80 + [0.0] * 8
    ultimo_fuerte = 195

    # Act
    fin = fin_del_bombo(bombo, ultimo_fuerte)

    # Assert
    assert fin == ultimo_fuerte
    assert resumen(_sin_bombo(bombo), 0, fin)["max"] == 16


@pytest.mark.unit
def test_sin_ningun_compas_con_bombo_queda_el_fin_que_vino():
    assert fin_del_bombo([0.0, 0.25, 0.0], 0) == 0
