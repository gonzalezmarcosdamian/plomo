# -*- coding: utf-8 -*-
"""Las piezas puras del camino paralelo (scripts/pool_paralelo.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import pool_paralelo as PP  # noqa: E402


def test_la_rueda_castiga_dos_pasos_mas_que_tres():
    # los pros se quedan o saltan lejos, casi nunca 2
    assert PP.costo_rueda(0) < PP.costo_rueda(1) < PP.costo_rueda(2)
    assert PP.costo_rueda(3) < PP.costo_rueda(2)
    assert PP.costo_rueda(5) == PP.costo_rueda(3)


def test_tope_por_artista_cuenta_lo_que_ya_tiene_el_set():
    assert PP.tope_artista(0) == 2
    assert PP.tope_artista(3) == 1      # Kamilo x3 en el 168: entra uno solo
    assert PP.tope_artista(4) == 0
    assert PP.tope_artista(6) == 0


def test_la_vara_es_la_del_par_original_si_el_set_ya_la_rompe():
    assert PP.vara(1, 0.5) == (2, 1.25)
    # Pulente 4A -> Metro 12A: 4 pasos; la alternativa no puede pedirse mas dura que eso
    assert PP.vara(4, 0.8) == (4, 1.25)
    assert PP.vara(0, 1.9) == (2, 1.9)


def _paso_si(pares_ok, extra=0.0):
    return lambda i, a, b: extra if (a, b) in pares_ok else None


def test_viterbi_elige_el_camino_que_encadena_aunque_no_sea_el_mejor_de_cada_lugar():
    tabla = [[(0.0, "a1"), (1.0, "a2")], [(0.0, "b1"), (1.0, "b2")]]
    # a1 es el mejor del lugar 1 pero no mezcla con nadie del lugar 2
    camino = PP.viterbi(tabla, _paso_si({("a2", "b1")}), set())
    assert camino == ["a2", "b1"]


def test_viterbi_devuelve_none_si_no_hay_camino():
    tabla = [[(0.0, "a")], [(0.0, "b")]]
    assert PP.viterbi(tabla, _paso_si(set()), set()) is None


def test_viterbi_respeta_los_prohibidos():
    tabla = [[(0.0, "a"), (0.5, "a2")], [(0.0, "b")]]
    paso = _paso_si({("a", "b"), ("a2", "b")})
    assert PP.viterbi(tabla, paso, {(0, "a")}) == ["a2", "b"]


def test_viterbi_no_repite_el_mismo_tema_en_lugares_seguidos():
    tabla = [[(0.0, "x")], [(0.0, "x"), (2.0, "y")]]
    paso = _paso_si({("x", "x"), ("x", "y")})
    assert PP.viterbi(tabla, paso, set()) == ["x", "y"]


def test_conflicto_por_otra_version_de_la_misma_obra():
    obra = {"a": "lovin sun", "b": "lovin sun", "c": "otra"}.get
    nombres = lambda c: {c}  # noqa: E731
    assert PP.primer_conflicto(["a", "c", "b"], obra, nombres, set(), [], lambda a: 9) == (2, "b")


def test_conflicto_con_lo_que_ya_estaba_en_el_pool():
    obra = {"a": "movin on"}.get
    assert PP.primer_conflicto(["a"], obra, lambda c: set(), {"movin on"}, [], lambda a: 9) == (0, "a")


def test_conflicto_por_tope_de_artista_contando_el_pool_viejo():
    obra = {"a": "1", "b": "2"}.get
    nombres = {"a": {"budakid"}, "b": {"budakid"}}.get
    # Budakid ya esta en el pool viejo (Movin' On) y el tope es 2: el segundo del camino sobra
    assert PP.primer_conflicto(["a", "b"], obra, nombres, set(), ["budakid"], lambda a: 2) == (1, "b")
    assert PP.primer_conflicto(["a", "b"], obra, nombres, set(), [], lambda a: 2) is None


def test_bailable_premia_mas_sub_y_menos_medios_que_el_lugar():
    lugar = {"sub": 45.0, "med": 17.0}
    bailable = {"sub": 56.0, "med": 13.0}      # como Sizer, Dock: los groove_ok del DJ
    flojo = {"sub": 40.0, "med": 20.0}         # como Show Me the Stars, Pomelo
    assert PP.costo_bailable(lugar, bailable, 10.9) == 0.0
    assert PP.costo_bailable(lugar, flojo, 10.9) > 1.0


def test_bailable_castiga_bajar_el_sub_del_lugar_aunque_pase_el_piso():
    lugar = {"sub": 60.0, "med": 12.0}
    assert PP.costo_bailable(lugar, {"sub": 52.0, "med": 12.0}, 10.9) > 0
    assert PP.costo_bailable(lugar, {"sub": 61.0, "med": 12.0}, 10.9) == 0


def test_en_peak_bajar_la_energia_cuesta_mas_que_subirla():
    assert PP.costo_energia(6.0, 5.0, "peak") > PP.costo_energia(6.0, 7.0, "peak")
    assert PP.costo_energia(6.0, 5.0, "progressive") == PP.costo_energia(6.0, 7.0, "progressive")
    assert PP.costo_energia(None, 6.0, "peak") == 0.6


def test_peak_suma_melodic_house_al_progressive():
    assert set(PP.GENEROS["progressive"]) < set(PP.GENEROS["peak"])
    assert "Melodic House & Techno" in PP.GENEROS["peak"]


def test_en_peak_la_rueda_premia_mas_el_salto_lejos_y_castiga_mas_el_paso_de_a_uno():
    assert PP.costo_rueda(3, "peak") < PP.costo_rueda(3)
    assert PP.costo_rueda(1, "peak") > PP.costo_rueda(1)
    assert PP.costo_rueda(0, "peak") < PP.costo_rueda(1, "peak") < PP.costo_rueda(2, "peak")
