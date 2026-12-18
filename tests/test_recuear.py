# -*- coding: utf-8 -*-
"""Que temas recuea recuear.py cuando lee la receta y no Rekordbox."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from recuear import ids_de_receta  # noqa: E402


@pytest.mark.unit
def test_la_receta_con_su_pool_sin_repetir_y_en_orden(tmp_path):
    receta = {"tracks": [{"content_id": "1"}, {"content_id": 2}],
              "_pool": {"tracks": [{"content_id": "3"}, {"content_id": "1"}]}}
    (tmp_path / "set_168.json").write_text(json.dumps(receta), encoding="utf-8")
    assert ids_de_receta("168", carpeta=tmp_path) == ["1", "2"]
    assert ids_de_receta("168", con_pool=True, carpeta=tmp_path) == ["1", "2", "3"]


@pytest.mark.unit
def test_sin_pool_en_la_receta(tmp_path):
    (tmp_path / "set_1.json").write_text(json.dumps({"tracks": [{"content_id": "9"}]}), encoding="utf-8")
    assert ids_de_receta("1", con_pool=True, carpeta=tmp_path) == ["9"]


@pytest.mark.unit
def test_los_que_no_estan_en_rekordbox_se_separan(tmp_path):
    receta = {"tracks": [{"content_id": "1"}, {"content_id": "muzpa:77"}, {"content_id": "2"}]}
    (tmp_path / "set_5.json").write_text(json.dumps(receta), encoding="utf-8")
    assert ids_de_receta("5", carpeta=tmp_path) == ["1", "2"]
    assert ids_de_receta("5", carpeta=tmp_path, sin_importar=True) == ["muzpa:77"]


# --- no reescribir cues que ya estan iguales ----------------------------------------------------

import json  # noqa: E402
import sqlite3  # noqa: E402

from plomo.cue_engine import CueAnalysis, layout_v9  # noqa: E402
from recuear import cues_iguales  # noqa: E402

ANALISIS = CueAnalysis(first_beat=0.207, bass_in=15.817, breakdown=187.524, drop=249.963,
                       drop_mid=312.402, outro=386.549)


def _con_cues(marcadores, content_cue=True, extra=()):
    """Una base con los cues escritos como los escribe apply_cues_v8_direct."""
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE djmdCue (ContentID TEXT, Comment TEXT, InMsec INTEGER, OutMsec INTEGER,"
                " Kind INTEGER, Color INTEGER, rb_local_deleted INTEGER)")
    con.execute("CREATE TABLE ContentCue (ContentID TEXT, Cues TEXT, rb_local_deleted INTEGER)")
    filas = [("7", m.nombre, m.msec, -1, m.kind, m.color, 0) for m in marcadores] + list(extra)
    con.executemany("INSERT INTO djmdCue VALUES (?,?,?,?,?,?,?)", filas)
    # una lapida vieja no cuenta
    con.execute("INSERT INTO djmdCue VALUES ('7', 'Mix-OUT', 1, -1, 6, 13, 1)")
    if content_cue:
        cues = [{"Comment": c, "InMsec": ms, "OutMsec": out, "Kind": k, "Color": col}
                for _, c, ms, out, k, col, borrado in filas if not borrado]
        con.execute("INSERT INTO ContentCue VALUES ('7', ?, 0)", (json.dumps(cues),))
    return con


@pytest.mark.unit
def test_cues_iguales_no_se_reescriben():
    # cada recueo deja 10 lapidas por tema: 108 mil en djmdCue el 2026-12-17
    assert cues_iguales(_con_cues(layout_v9(ANALISIS)), "7", ANALISIS) is True


@pytest.mark.unit
def test_un_cue_que_se_movio_si_se_reescribe():
    otro = CueAnalysis(first_beat=0.207, bass_in=15.817, breakdown=187.524, drop=249.963,
                       drop_mid=None, outro=386.549)
    assert cues_iguales(_con_cues(layout_v9(otro)), "7", ANALISIS) is False


@pytest.mark.unit
def test_un_loop_obliga_a_reescribir():
    loop = ("7", "Loop Outro 4b", 380000, 388000, 0, -1, 0)
    assert cues_iguales(_con_cues(layout_v9(ANALISIS), extra=[loop]), "7", ANALISIS) is False


@pytest.mark.unit
def test_sin_content_cue_se_reescribe():
    assert cues_iguales(_con_cues(layout_v9(ANALISIS), content_cue=False), "7", ANALISIS) is False


@pytest.mark.unit
def test_content_cue_distinto_se_reescribe():
    con = _con_cues(layout_v9(ANALISIS))
    con.execute("UPDATE ContentCue SET Cues='[]'")
    assert cues_iguales(con, "7", ANALISIS) is False
    con.execute("UPDATE ContentCue SET Cues='no es json'")
    assert cues_iguales(con, "7", ANALISIS) is False


@pytest.mark.unit
def test_un_color_nulo_no_rompe_la_comparacion():
    raro = ("7", "Mix-IN First Beat", 207, -1, 1, None, 0)
    assert cues_iguales(_con_cues(layout_v9(ANALISIS), extra=[raro]), "7", ANALISIS) is False


# --- varios sets en un recueo: cada tema una vez (2026-12-18) -------------------------------------

from recuear import ids_de_sets  # noqa: E402


@pytest.mark.unit
def test_varios_sets_cada_tema_una_vez_y_el_pool_solo_del_que_lo_pide(tmp_path):
    # 11 de los 19 del 169 estan en el 168 y su pool: pasar_a_rekordbox los media dos veces
    (tmp_path / "set_168.json").write_text(json.dumps({
        "tracks": [{"content_id": "1"}, {"content_id": "2"}],
        "_pool": {"tracks": [{"content_id": "3"}]}}), encoding="utf-8")
    (tmp_path / "set_169.json").write_text(json.dumps({
        "tracks": [{"content_id": "2"}, {"content_id": "muzpa:9"}, {"content_id": "4"}],
        "_pool": {"tracks": [{"content_id": "5"}]}}), encoding="utf-8")
    assert ids_de_sets(["168", "169"], {"168"}, carpeta=tmp_path) == ["1", "2", "3", "4"]
    assert ids_de_sets(["168", "169"], carpeta=tmp_path) == ["1", "2", "4"]
    assert ids_de_sets(["168", "169"], {"168", "169"}, carpeta=tmp_path) == ["1", "2", "3", "4", "5"]
    assert ids_de_sets(["168", "169"], carpeta=tmp_path, sin_importar=True) == ["muzpa:9"]
