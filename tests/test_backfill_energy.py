# -*- coding: utf-8 -*-
"""Que elige backfill_energy.py para recalcular y como arma lo que mostraria o escribiria.

Las consultas se prueban contra un sqlite3 en memoria con las mismas columnas: la SQL es la
misma que corre contra master.db, y asi el test no abre la base de Rekordbox.
"""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from backfill_energy import (  # noqa: E402
    a_recalcular,
    comparar_con_dj,
    histograma,
    momentos_de_cues,
    pending,
)
from plomo.energy import Momentos  # noqa: E402


@pytest.fixture
def con():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE djmdContent (ID TEXT, FileNameL TEXT, FolderPath TEXT, BPM INTEGER, "
              "Commnt TEXT, rb_local_deleted INTEGER)")
    c.execute("CREATE TABLE djmdCue (ContentID TEXT, Comment TEXT, InMsec INTEGER, rb_local_deleted INTEGER)")
    filas = [
        ("1", "a.mp3", "/m/a.mp3", 12200, "E:1.4", 0),
        ("2", "b.mp3", "/m/b.mp3", 12200, "E:1.4 [ambient] | v1:2.6", 0),
        ("3", "c.mp3", "/m/c.mp3", 12200, "E:? | v1:1.4", 0),
        ("4", "d.mp3", "/m/d.mp3", 12200, "E:1.45", 0),          # no es el bug
        ("5", "e.mp3", "/m/e.mp3", 12200, "E:6.1", 0),
        ("6", "f.mp3", "/m/f.mp3", 12200, "E:1.4", 1),           # borrado
        ("7", "g.mp3", "/m/g.mp3", 12200, None, 0),              # sin energia: es de pending
        ("8", "h.mp3", "/m/h.mp3", 12200, "/* 2025 */", 0),
    ]
    c.executemany("INSERT INTO djmdContent VALUES (?,?,?,?,?,?)", filas)
    cues = [
        ("1", "Bass IN", 0, 0), ("1", "Mix-OUT", 300_000, 0), ("1", "M-Bass IN", 0, 0),
        ("2", "Bass IN", 15_000, 0), ("2", "Breakdown", 120_000, 0), ("2", "DROP", 180_000, 0),
        ("2", "Mix-OUT", 360_000, 0), ("2", "DROP", 1, 1),      # cue borrado: no cuenta
    ]
    c.executemany("INSERT INTO djmdCue VALUES (?,?,?,?)", cues)
    yield c
    c.close()


@pytest.mark.unit
def test_recalcula_el_1_4_y_lo_desconocido_y_nada_mas(con):
    assert [f[0] for f in a_recalcular(con)] == ["1", "2", "3"]


@pytest.mark.unit
def test_pending_sigue_eligiendo_lo_que_no_tiene_energia(con):
    # E:? cuenta como procesado: si no, cada corrida volveria a analizar el mismo audio
    assert sorted(f[0] for f in pending(con)) == ["7", "8"]


@pytest.mark.unit
def test_momentos_de_cues_lee_los_cuatro_cues_por_su_nombre(con):
    assert momentos_de_cues(con, "2") == Momentos(15_000, 120_000, 180_000, 360_000)
    assert momentos_de_cues(con, "1") == Momentos(0, None, None, 300_000)
    assert momentos_de_cues(con, "99") == Momentos(None, None, None, None)


@pytest.mark.unit
def test_histograma_cuenta_por_unidad_y_aparte_lo_desconocido():
    lineas = histograma([1.4, 1.9, 6.1, 6.9, None, None])
    assert "  1-2  " in lineas[1] and lineas[1].rstrip().endswith("2")
    assert any(linea.startswith("  6-7") and linea.rstrip().endswith("2") for linea in lineas)
    assert lineas[-1].startswith("  E:?") and lineas[-1].rstrip().endswith("2")


@pytest.mark.unit
def test_comparar_con_dj_cruza_por_id_y_si_no_por_artista_y_titulo():
    resultados = [
        {"id": "1", "artista": "Dilby", "titulo": "Remember Me", "antes": 1.4, "despues": 6.0},
        {"id": "2", "artista": "Sirch", "titulo": "Grey Matter (Original Mix)", "antes": 1.4, "despues": None},
        {"id": "3", "artista": "Nadie", "titulo": "Nada", "antes": 1.4, "despues": 3.0},
    ]
    percibida = {
        "1": {"artist": "Dilby", "title": "Remember Me", "E": 6.5},
        "777": {"artist": "Sirch", "title": "Grey Matter (Original Mix)", "E": 7.0},  # el ContentID cambio
        "888": {"artist": "Otro", "title": "Sin E", "nota": "solo una nota"},
    }
    pares = comparar_con_dj(resultados, percibida)
    assert [(p["id"], p["dj"], p["despues"]) for p in pares] == [("1", 6.5, 6.0), ("2", 7.0, None)]
