"""Dos fallas del 2026-11-22 (set 165).

1. `muzpa_download.py --help` no tenia ayuda: tomaba "--help" como artista y BAJABA
   el primer tema que devolvia Muzpa a Descargas, donde importar.py lo habria
   levantado.
2. post_import dejo a Mayro - Want You con 6 de 10 cues: el ID aleatorio de 9 cifras
   de un cue choco con uno que ya existia (UNIQUE constraint failed: djmdCue.ID) y la
   excepcion corto el resto. Los cues dados de baja (rb_local_deleted=1) siguen
   ocupando su ID, asi que con ~29.000 filas el choque no es imposible.
"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from plomo import cue_engine  # noqa: E402


def test_muzpa_help_no_baja_nada(monkeypatch, capsys):
    import muzpa_download as md

    llamados = []
    monkeypatch.setattr(md, "process", lambda *a, **k: llamados.append(a))
    monkeypatch.setattr(md, "get_session", lambda: llamados.append("sesion"))
    for flag in ("--help", "-h"):
        monkeypatch.setattr(sys, "argv", ["muzpa_download.py", flag])
        md.main()
    assert llamados == []
    assert "Uso" in capsys.readouterr().out or md.__doc__


def test_id_de_cue_libre_esquiva_los_que_existen(monkeypatch):
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE djmdCue (ID TEXT PRIMARY KEY, rb_local_deleted INTEGER)")
    con.execute("INSERT INTO djmdCue VALUES ('111111111', 1)")   # dado de baja: igual ocupa el ID
    con.execute("INSERT INTO djmdCue VALUES ('222222222', 0)")
    salidas = iter([111111111, 222222222, 333333333])
    monkeypatch.setattr(cue_engine.random, "randint", lambda a, b: next(salidas))
    assert cue_engine.id_de_cue_libre(con) == "333333333"


def test_id_de_cue_libre_no_repite_dentro_de_la_misma_tanda(monkeypatch):
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE djmdCue (ID TEXT PRIMARY KEY, rb_local_deleted INTEGER)")
    salidas = iter([444444444, 444444444, 555555555])
    monkeypatch.setattr(cue_engine.random, "randint", lambda a, b: next(salidas))
    usados: set[str] = set()
    assert cue_engine.id_de_cue_libre(con, usados) == "444444444"
    assert cue_engine.id_de_cue_libre(con, usados) == "555555555"
