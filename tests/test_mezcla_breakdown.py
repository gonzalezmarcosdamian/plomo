# -*- coding: utf-8 -*-
"""El breakdown que encuentra plomo.mezcla: la corrida mas larga sin bombo en el medio del tema."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from plomo.mezcla import _breakdown  # noqa: E402

LLENO, PARCIAL, NADA = 1.0, 0.5, 0.0


def _bombo(*tramos: tuple[float, int]) -> np.ndarray:
    return np.concatenate([np.full(n, v) for v, n in tramos])


@pytest.mark.unit
def test_la_corrida_mas_larga_sin_bombo():
    b = _bombo((LLENO, 32), (NADA, 16), (LLENO, 32), (NADA, 24), (LLENO, 32))
    assert _breakdown(b, 0, len(b)) == (80, 104)


@pytest.mark.unit
def test_menos_de_ocho_compases_no_es_breakdown():
    b = _bombo((LLENO, 32), (NADA, 7), (LLENO, 32))
    assert _breakdown(b, 0, len(b)) is None


@pytest.mark.unit
def test_golpes_sueltos_no_parten_el_breakdown():
    # Daedalu: 88-120 sin bombo, con compases sueltos de percusion grave (parciales) adentro.
    # Partido en pedazos de 8 perdia contra un hueco de 11 compases cerca del final.
    b = _bombo((LLENO, 88), (NADA, 8), (PARCIAL, 1), (NADA, 8), (PARCIAL, 2), (NADA, 5),
               (PARCIAL, 1), (NADA, 7), (LLENO, 70), (NADA, 11), (LLENO, 40))
    assert _breakdown(b, 0, len(b)) == (88, 120)


@pytest.mark.unit
def test_un_compas_lleno_si_corta():
    b = _bombo((LLENO, 32), (NADA, 8), (LLENO, 1), (NADA, 9), (LLENO, 32), (NADA, 8), (LLENO, 32))
    assert _breakdown(b, 0, len(b)) == (41, 50)


@pytest.mark.unit
def test_parciales_en_el_borde_no_cuentan():
    # los parciales solo unen dos tramos sin bombo: no estiran el breakdown hacia el groove
    b = _bombo((LLENO, 32), (PARCIAL, 2), (NADA, 12), (PARCIAL, 2), (LLENO, 32))
    assert _breakdown(b, 0, len(b)) == (34, 46)


@pytest.mark.unit
def test_tres_parciales_no_cortan_y_cuatro_si():
    # Permission: 72-88 sin bombo con tres compases parciales seguidos; el bombo vuelve en el 88
    b = _bombo((LLENO, 32), (NADA, 8), (PARCIAL, 3), (NADA, 4), (LLENO, 32))
    assert _breakdown(b, 0, len(b)) == (32, 47)
    b = _bombo((LLENO, 32), (NADA, 8), (PARCIAL, 4), (NADA, 9), (LLENO, 32))
    assert _breakdown(b, 0, len(b)) == (44, 53)


@pytest.mark.unit
def test_con_empate_gana_el_ultimo():
    # Jodi Rush: dos cortes de 8; el principal es el de la segunda mitad
    b = _bombo((LLENO, 56), (NADA, 8), (LLENO, 72), (NADA, 8), (LLENO, 40))
    assert _breakdown(b, 0, len(b)) == (136, 144)


@pytest.mark.unit
def test_solo_mira_entre_desde_y_hasta():
    b = _bombo((NADA, 32), (LLENO, 32), (NADA, 12), (LLENO, 32), (NADA, 40))
    assert _breakdown(b, 32, 108) == (64, 76)


@pytest.mark.unit
def test_un_golpe_de_bombo_sin_bajo_no_corta():
    # Nobody Knows: el build tiene golpes de bombo sueltos sin bajo en el 124 y el 128; el bombo y
    # el bajo vuelven juntos en el 136. Contar el golpe como vuelta ponia el DROP en el 128.
    b = _bombo((LLENO, 92), (NADA, 32), (LLENO, 1), (NADA, 3), (LLENO, 1), (NADA, 7), (LLENO, 40))
    bajo = _bombo((LLENO, 92), (NADA, 32), (NADA, 1), (NADA, 3), (NADA, 1), (NADA, 7), (LLENO, 40))
    assert _breakdown(b, 0, len(b), bajo) == (92, 136)
    assert _breakdown(b, 0, len(b)) == (92, 124)      # sin el bajo, como antes


@pytest.mark.unit
def test_bombo_con_bajo_es_la_vuelta():
    b = _bombo((LLENO, 32), (NADA, 12), (LLENO, 1), (NADA, 8), (LLENO, 32))
    bajo = _bombo((LLENO, 32), (NADA, 12), (LLENO, 1), (NADA, 8), (LLENO, 32))
    assert _breakdown(b, 0, len(b), bajo) == (32, 44)


@pytest.mark.unit
def test_cuatro_golpes_sin_bajo_seguidos_cortan():
    # un bombo que vuelve solo y el bajo entra despues: el drop es donde vuelve el bombo
    b = _bombo((LLENO, 32), (NADA, 16), (LLENO, 40))
    bajo = _bombo((LLENO, 32), (NADA, 16), (NADA, 8), (LLENO, 32))
    assert _breakdown(b, 0, len(b), bajo) == (32, 48)


@pytest.mark.unit
@pytest.mark.parametrize("compas, frase", [(156, 152), (124, 120), (92, 88), (132, 128), (148, 144),
                                           (157, 160), (155, 152), (160, 160), (127, 128), (126, 128)])
def test_a_mitad_de_frase_el_cue_va_antes(compas, frase):
    # Fogbows y Opus: el bombo y el bajo vuelven en el 156; el redondeo de Python (al par) mandaba el
    # DROP al 160, cuatro compases despues del drop, y el de Astronauts (132) al 128. El empate va
    # siempre a la frase de antes: el cue que llega antes deja escuchar venir el drop.
    from plomo.mezcla import _frase_cercana
    assert _frase_cercana(compas) == frase
