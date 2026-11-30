"""qa_tema: el veredicto bloquea por ritmo, por robotico y por distorsion, siempre relativo al real."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import qa_tema as Q  # noqa: E402

REF = {"robotico": {"clones_%": 13.0, "dinamica_db": 3.3, "novedad_x_min": 2.0}}


def _nuestro(**cambios) -> dict:
    base = {"grilla_ok": True, "ritmo": {"bombo": 0.95, "bajo": 0.9, "perc": 0.9, "hats": 0.85},
            "robotico": {"clones_%": 15.0, "dinamica_db": 3.0, "novedad_x_min": 1.5}, "clip_mezcla": 0, "clip_tomas": {}}
    return {**base, **cambios}


def test_un_tema_como_el_real_pasa():
    assert all(f["ok"] for f in Q.veredicto(_nuestro(), REF))


def test_el_bajo_corrido_bloquea():
    filas = Q.veredicto(_nuestro(ritmo={"bombo": 0.95, "bajo": 0.19, "perc": 0.9, "hats": 0.85}), REF)
    assert [f["chequeo"] for f in filas if not f["ok"]] == ["ritmo bajo vs real"]


def test_con_stems_bloquea_la_voz_sobre_otro_acorde_y_corrida():
    m = {"armonia": {"frac_ok": 0.9, "voz_ajena_frac": 0.4}, "voz_desfase_ms": {"64": -110.0, "160": 2.0},
         "ritmo_secciones": {"groove bajo": 0.9}, "espectro": {"groove": {"fuera": 2}}}
    malos = {f["chequeo"] for f in Q.veredicto_stems(m) if not f["ok"]}
    assert malos == {"voz sobre otro acorde (fraccion)", "voz desde el compas 64: desfase ms"}


def test_una_capa_a_destiempo_bloquea():
    m = {"armonia": {"frac_ok": 0.97, "voz_ajena_frac": 0.03}, "voz_desfase_ms": {}, "ritmo_secciones": {},
         "espectro": {}, "tiempo_capas": {"kick": 15.0, "hats": 27.0, "bajo": 2.0}}
    malos = {f["chequeo"] for f in Q.veredicto_stems(m) if not f["ok"]}
    assert malos == {"tiempo kick vs real (drop) ms", "tiempo hats vs real (drop) ms"}


def test_robotico_y_clip_bloquean():
    filas = Q.veredicto(_nuestro(robotico={"clones_%": 33.0, "dinamica_db": 2.1, "novedad_x_min": 0.5},
                                 clip_tomas={"bajo": 553}), REF)
    malos = {f["chequeo"] for f in filas if not f["ok"]}
    assert malos == {"compases clonados %", "dinamica de golpes dB", "novedad por minuto", "toma bajo: muestras en 0 dBFS"}
