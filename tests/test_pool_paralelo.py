# -*- coding: utf-8 -*-
"""Las piezas puras del camino paralelo (scripts/pool_paralelo.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import pool_paralelo as PP  # noqa: E402
import select_set as S  # noqa: E402
from plomo.rules import R  # noqa: E402


def test_la_rueda_cobra_la_tabla_de_las_reglas_sin_premiar_ningun_salto():
    # Habia dos tablas a mano que PREMIABAN los saltos de 3+ (-0.3 y -1.3) para pasar al juez viejo.
    # Ahora es armonia.costo_por_distancia: quedarse no cuesta, nada descuenta.
    tabla = {int(k): float(v) for k, v in R.get("armonia.costo_por_distancia").items()}
    for kd, costo in tabla.items():
        assert PP.costo_rueda(kd) == costo
    assert PP.costo_rueda(0) == 0.0
    assert all(PP.costo_rueda(kd) >= 0 for kd in range(8))
    assert PP.costo_rueda(99) == max(tabla.values())   # key ilegible: lo peor, no gratis


def test_el_camino_paralelo_y_el_solver_miden_la_rueda_con_la_misma_vara():
    for kd in list(range(8)) + [99]:
        assert PP.costo_rueda(kd) == S.costo_cam(kd)


def test_tope_por_artista_cuenta_lo_que_ya_tiene_el_set():
    tope = PP.TOPE_ARTISTA_SET
    assert tope == R.get("repeticion.max_por_artista_en_set")
    assert PP.tope_artista(0) == min(PP.TOPE_ARTISTA_POOL, tope)
    assert PP.tope_artista(tope - 1) == 1      # Kamilo x3 en el 168 con tope 4: entra uno solo
    assert PP.tope_artista(tope) == 0
    assert PP.tope_artista(tope + 2) == 0


def test_la_vara_de_groove_es_la_del_par_original_si_el_set_ya_la_rompe():
    assert PP.vara(0.5) == PP.MAX_GROOVE
    assert PP.vara(1.9) == 1.9


class _Datos:
    """Lo minimo que lee par(): P con key y BPM, y el groove de cada par."""

    def __init__(self, P, groove=None):
        self.P, self._g = P, groove or {}

    def groove(self, a, b):
        return self._g.get((a, b), 0.5)


def test_un_salto_lejos_mezcla_si_el_bpm_y_el_groove_dan():
    # Pulente 4A -> Metro 12A son 4 pasos. Antes la vara de key rechazaba la alternativa;
    # ahora mezcla y paga costo_rueda(4).
    d = _Datos({"a": {"key": "4A", "bpm": 122}, "b": {"key": "12A", "bpm": 123},
                "x": {"key": "4A", "bpm": 122}, "y": {"key": "5A", "bpm": 122}})
    ok, kd, _ = PP.par(d, "a", "b", ("x", "y"))
    assert ok and kd == 4


def test_el_bpm_y_el_groove_siguen_cortando():
    P = {"a": {"key": "4A", "bpm": 122}, "b": {"key": "4A", "bpm": 126}}
    assert PP.par(_Datos(P), "a", "b", ("a", "a"))[0] is False          # 4 BPM
    P["b"]["bpm"] = 122
    assert PP.par(_Datos(P, {("a", "b"): 3.0}), "a", "b", ("a", "a"))[0] is False   # groove fuera de vara


def test_un_tema_del_pool_viejo_que_ya_no_esta_se_ignora():
    dentro, fuera = PP.en_biblioteca(["1", "138450965", "2"], {"1": {}, "2": {}})
    assert dentro == ["1", "2"] and fuera == ["138450965"]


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
