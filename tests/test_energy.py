# -*- coding: utf-8 -*-
"""La formula de energia y su respaldo cuando el cue engine no vio el bajo o el drop.

E:1.4 era un numero inventado: el cue engine deja el bajo en 0 s cuando no lo encuentra, la
formula lo tomaba como "desconocido" (1.0), sin drop no sumaba nada mas, y 1.0 x 10/7 = 1.4.
Llego a 150 temas de la biblioteca. Estos tests fijan que eso no vuelve a pasar: o se mide la
estructura sobre la grilla de Rekordbox, o la energia queda desconocida (E:?).
"""
import pytest

from plomo.energy import (
    Momentos,
    calculate_energy,
    comentario_energia,
    energia_con_respaldo,
    leer_energia,
    momentos_medidos,
)

COMPLETOS = Momentos(bass_in_ms=15_000, breakdown_ms=120_000, drop_ms=180_000, outro_ms=360_000)


# ----------------------------------------------------------------- formula vieja, intacta


@pytest.mark.unit
def test_la_formula_con_cues_completos_no_cambia():
    # 15 s de intro (1.75) + 60 s de breakdown (1.25) + drop (1) + 180 s de peak (1.5) = 5.5 -> 7.9
    assert calculate_energy(122, 15_000, 120_000, 180_000, 360_000, None) == 7.9


@pytest.mark.unit
def test_bajo_en_cero_del_cue_engine_sigue_siendo_dudoso_para_los_llamadores_viejos():
    # post_import y recalcular_energia llaman asi y esperan un float: no se les cambia el contrato
    assert calculate_energy(122, 0, None, None, 300_000, None) == 1.4


@pytest.mark.unit
def test_bajo_medido_en_cero_es_bajo_desde_el_arranque():
    # medido sobre la grilla, el compas 0 con bombo y bajo es un dato: intro de 2 puntos
    assert calculate_energy(122, 0, None, None, 300_000, None, bajo_medido=True) == 2.9


# ----------------------------------------------------------------- momentos incompletos


@pytest.mark.unit
@pytest.mark.parametrize("momentos,incompletos", [
    (COMPLETOS, False),
    # bajo en 0 con drop: la intro va neutral como en el 60% de la biblioteca, no se mide
    (Momentos(0, 120_000, 180_000, 360_000), False),
    (Momentos(None, 120_000, 180_000, 360_000), True),    # sin cue de bajo
    (Momentos(15_000, None, None, 360_000), True),        # sin drop
    (Momentos(0, None, None, 300_000), True),             # el caso del E:1.4
])
def test_cuando_los_cues_no_alcanzan(momentos, incompletos):
    assert momentos.incompletos() is incompletos


# ----------------------------------------------------------------- respaldo por medicion


def _no_medir():
    raise AssertionError("no tenia que medir")


@pytest.mark.unit
def test_con_cues_completos_no_se_mide():
    assert energia_con_respaldo(122, COMPLETOS, _no_medir) == 7.9


@pytest.mark.unit
def test_bajo_en_cero_con_drop_sigue_la_convencion_de_la_biblioteca_sin_medir():
    # intro neutral (1) + 60 s de breakdown (1.25) + drop (1) + 180 s de peak (1.5) = 4.75 -> 6.8
    assert energia_con_respaldo(122, Momentos(0, 120_000, 180_000, 360_000), _no_medir) == 6.8


@pytest.mark.unit
def test_sin_drop_el_tramo_sale_de_lo_medido_y_la_intro_de_los_cues():
    # Medido de punta a punta, el grupo "bajo en 0 con drop" da +1.31 sobre lo guardado (50 temas,
    # 2026-12-17): la intro medida no esta en la escala del 60% de la biblioteca. Con la intro de
    # los cues y el tramo medido, +0.48. Se completa solo lo que falta.
    cues = Momentos(0, None, None, 300_000)
    medido = Momentos(0, 120_000, 180_000, 360_000)
    assert energia_con_respaldo(122, cues, lambda: medido) == 6.8


@pytest.mark.unit
def test_sin_cue_de_bajo_usa_el_bajo_medido():
    # bajo medido en 0 = desde el arranque (2) + el tramo de los cues (1.25 + 1 + 1.5) = 5.75 -> 8.2
    cues = Momentos(None, 120_000, 180_000, 360_000)
    assert energia_con_respaldo(122, cues, lambda: Momentos(0, 1, 2, 3)) == 8.2


@pytest.mark.unit
def test_sin_cue_de_bajo_y_sin_medicion_la_intro_va_neutral():
    cues = Momentos(None, 120_000, 180_000, 360_000)
    assert energia_con_respaldo(122, cues, lambda: None) == 6.8


@pytest.mark.unit
def test_sin_poder_medir_la_energia_es_desconocida_y_no_1_4():
    assert energia_con_respaldo(122, Momentos(0, None, None, 300_000), lambda: None) is None
    assert energia_con_respaldo(122, Momentos(0, None, None, 300_000)) is None


@pytest.mark.unit
def test_medido_sin_drop_es_desconocida():
    assert energia_con_respaldo(122, Momentos(0, None, None, 1), lambda: Momentos(0, None, None, 1)) is None


@pytest.mark.unit
def test_medido_sin_breakdown_es_desconocida():
    # Un tema sin breakdown medible no es ambient: la formula solo sabe puntuar la intro y le
    # pondria 2.9 a un tema de pico. Mejor faltante que otro numero inventado.
    medido = Momentos(0, None, None, 360_000)
    assert energia_con_respaldo(122, Momentos(0, None, None, 300_000), lambda: medido) is None


# ----------------------------------------------------------------- de compases a milisegundos


@pytest.mark.unit
def test_momentos_medidos_pasan_compases_a_ms_sobre_la_grilla():
    compases = [0.5 + 2.0 * i for i in range(100)]      # 120 BPM, primer tiempo en 0.5 s
    m = momentos_medidos(bass_in=8, breakdown=(40, 56), mix_out=80, compases=compases)
    assert m == Momentos(bass_in_ms=16_500, breakdown_ms=80_500, drop_ms=112_500, outro_ms=160_500)


@pytest.mark.unit
def test_momentos_medidos_mas_alla_de_la_grilla_se_extrapolan():
    compases = [2.0 * i for i in range(10)]
    m = momentos_medidos(bass_in=0, breakdown=None, mix_out=12, compases=compases)
    assert m == Momentos(bass_in_ms=0, breakdown_ms=None, drop_ms=None, outro_ms=24_000)


# ----------------------------------------------------------------- el comentario


@pytest.mark.unit
@pytest.mark.parametrize("score,previo,esperado", [
    (6.1, None, "E:6.1"),
    (None, None, "E:?"),
    (6.1, "/* 2025 / Love It */", "E:6.1 | /* 2025 / Love It */"),
    (6.1, "E:1.4", "E:6.1"),
    (6.1, "E:1.4 [ambient] | v1:2.6 | Purchased", "E:6.1 | v1:2.6 | Purchased"),
    (None, "E:1.4 [ambient] | v1:1.4", "E:? | v1:1.4"),
    (5.0, "E:? | v1:1.4", "E:5.0 | v1:1.4"),
])
def test_comentario_reemplaza_la_energia_y_conserva_el_resto(score, previo, esperado):
    assert comentario_energia(score, previo) == esperado


@pytest.mark.unit
@pytest.mark.parametrize("comentario,esperado", [
    ("E:6.1", 6.1),
    ("E:7.9 [peak] | v1:7.0", 7.9),
    ("E:?", None),
    ("E:? | v1:1.4", None),
    ("/* 2025 */", None),
    (None, None),
])
def test_leer_energia_trata_e_desconocida_como_faltante(comentario, esperado):
    assert leer_energia(comentario) == esperado
