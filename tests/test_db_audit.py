# -*- coding: utf-8 -*-
"""db_audit solo informa salvo con --aplicar; aplicando, cada fila tocada lleva un numero del contador.

Hasta el 2026-12-18 escribia por defecto: correrlo sin flags daba de baja duplicados, reasignaba sus
entradas de lista y movia archivos, sin backup y sin mirar si Rekordbox estaba abierto.
Todo sobre sqlite3 en memoria: la master.db real no se toca.
"""
import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "src"))

import db_audit as da  # noqa: E402

ESQUEMA = """
CREATE TABLE agentRegistry (registry_id TEXT, int_1 INTEGER);
INSERT INTO agentRegistry VALUES ('localUpdateCount', 1000);
CREATE TABLE djmdArtist (ID TEXT, Name TEXT);
CREATE TABLE djmdContent (ID TEXT, Title TEXT, ArtistID TEXT, BPM INTEGER, FolderPath TEXT, Commnt TEXT,
                          rb_local_usn INTEGER, rb_local_deleted INTEGER DEFAULT 0, updated_at TEXT);
CREATE TABLE djmdPlaylist (ID TEXT, Name TEXT, Attribute INTEGER, rb_local_usn INTEGER,
                           rb_local_deleted INTEGER DEFAULT 0);
CREATE TABLE djmdSongPlaylist (ID TEXT, PlaylistID TEXT, ContentID TEXT, TrackNo INTEGER, rb_local_usn INTEGER,
                               rb_local_deleted INTEGER DEFAULT 0, updated_at TEXT);
CREATE TABLE djmdCue (ID TEXT, ContentID TEXT, rb_local_usn INTEGER, rb_local_deleted INTEGER DEFAULT 0,
                      updated_at TEXT);
INSERT INTO djmdArtist VALUES ('a1', 'Guy J');
-- 10 y 20 son el mismo tema: se queda el 10 (esta en tres listas), se va el 20
INSERT INTO djmdContent VALUES ('10', 'Lamur (Original Mix)', 'a1', 12200, '/m/10.mp3', 'E:5', 40, 0, NULL);
INSERT INTO djmdContent VALUES ('20', 'Lamur', 'a1', 12200, '/m/20.mp3', 'E:5', 40, 0, NULL);
INSERT INTO djmdContent VALUES ('30', 'Borrado', 'a1', 12200, '/m/30.mp3', NULL, 40, 1, NULL);
INSERT INTO djmdPlaylist VALUES ('P1', 'uno', 0, 40, 0);
INSERT INTO djmdPlaylist VALUES ('P3', 'tres', 0, 40, 0);
INSERT INTO djmdPlaylist VALUES ('P4', 'cuatro', 0, 40, 0);
INSERT INTO djmdSongPlaylist VALUES ('s1', 'P1', '10', 1, 50, 0, NULL);
INSERT INTO djmdSongPlaylist VALUES ('s2', 'P1', '10', 2, 50, 1, NULL);
INSERT INTO djmdSongPlaylist VALUES ('s3', 'P3', '10', 1, 50, 0, NULL);
INSERT INTO djmdSongPlaylist VALUES ('s4', 'P4', '10', 1, 50, 0, NULL);
INSERT INTO djmdSongPlaylist VALUES ('s5', 'P3', '20', 2, 50, 0, NULL);
INSERT INTO djmdSongPlaylist VALUES ('s6', 'P1', '20', 3, 50, 0, NULL);
INSERT INTO djmdSongPlaylist VALUES ('s7', 'P4', '30', 2, 50, 0, NULL);
INSERT INTO djmdCue VALUES ('c1', '20', 60, 0, NULL);
INSERT INTO djmdCue VALUES ('c2', '20', 60, 0, NULL);
INSERT INTO djmdCue VALUES ('c3', '99', 60, 0, NULL);
"""


@pytest.fixture
def con():
    c = sqlite3.connect(":memory:")
    c.executescript(ESQUEMA)
    c.commit()
    yield c
    c.close()


@pytest.fixture(autouse=True)
def sin_mover_archivos(monkeypatch):
    movidos = []
    monkeypatch.setattr(da, "archive_duplicate_file", lambda ruta: movidos.append(ruta) or False)
    return movidos


def _contador(con) -> int:
    return con.execute("SELECT int_1 FROM agentRegistry").fetchone()[0]


def _fila(con, tabla: str, fila_id: str) -> tuple:
    return con.execute(f"SELECT rb_local_deleted, rb_local_usn FROM {tabla} WHERE ID=?", (fila_id,)).fetchone()


# ----------------------------------------------------------------- por defecto solo informa


@pytest.mark.unit
@pytest.mark.parametrize("argv,escribe", [([], False), (["--dry"], False), (["--aplicar"], True)])
def test_escribe_solo_con_aplicar(argv, escribe):
    assert da.modo(argv) is escribe


@pytest.mark.unit
def test_dry_y_aplicar_juntos_no_se_adivina():
    with pytest.raises(SystemExit):
        da.modo(["--dry", "--aplicar"])


@pytest.mark.unit
def test_sin_aplicar_los_chequeos_no_tocan_nada(con, sin_mover_archivos):
    antes = list(con.iterdump())
    assert da.check_duplicates(con) == 1
    assert da.check_orphan_playlist_entries(con) == 1
    assert da.check_orphan_cues(con) == 1
    assert list(con.iterdump()) == antes and sin_mover_archivos == []


@pytest.mark.unit
def test_sin_aplicar_main_abre_en_solo_lectura_y_no_prepara(con, monkeypatch):
    pedidos = []

    def conectar(solo_lectura=True):
        pedidos.append(solo_lectura)
        return con

    monkeypatch.setattr(da, "db_connect", conectar)
    monkeypatch.setattr(da, "preparar", lambda: pytest.fail("sin --aplicar no se prepara escritura"))
    monkeypatch.setattr(sys, "argv", ["db_audit.py"])
    da.main()
    assert pedidos == [True]


# ----------------------------------------------------------------- aplicando


@pytest.mark.unit
def test_aplicar_reasigna_y_da_de_baja_con_numeros_del_contador(con, sin_mover_archivos):
    assert da.check_duplicates(con, aplicar=True) == 1
    # s5: el 10 ya estaba en P3 -> baja. s6: el 10 ya estaba en P1 -> baja. Ninguna para reasignar.
    assert _fila(con, "djmdSongPlaylist", "s5")[0] == 1 and _fila(con, "djmdSongPlaylist", "s6")[0] == 1
    assert _fila(con, "djmdContent", "20")[0] == 1
    assert [_fila(con, "djmdCue", c)[0] for c in ("c1", "c2")] == [1, 1]
    # 2 entradas + el tema + 2 cues = 5 numeros nuevos, todos distintos y del contador
    nuevos = sorted([_fila(con, "djmdSongPlaylist", "s5")[1], _fila(con, "djmdSongPlaylist", "s6")[1],
                     _fila(con, "djmdContent", "20")[1], _fila(con, "djmdCue", "c1")[1],
                     _fila(con, "djmdCue", "c2")[1]])
    assert nuevos == [1001, 1002, 1003, 1004, 1005] and _contador(con) == 1005
    assert sin_mover_archivos == ["/m/20.mp3"]          # el archivo, recien con la baja confirmada
    assert _fila(con, "djmdContent", "10") == (0, 40)   # el que queda no se toca


@pytest.mark.unit
def test_aplicar_reasigna_la_entrada_si_el_que_queda_no_estaba_en_la_lista(con):
    con.execute("UPDATE djmdSongPlaylist SET PlaylistID='P9' WHERE ID='s6'")
    con.commit()
    da.check_duplicates(con, aplicar=True)
    contenido, borrado, usn = con.execute(
        "SELECT ContentID, rb_local_deleted, rb_local_usn FROM djmdSongPlaylist WHERE ID='s6'").fetchone()
    assert (contenido, borrado) == ("10", 0) and usn > 1000


@pytest.mark.unit
def test_aplicar_da_de_baja_los_huerfanos_con_su_numero(con):
    assert da.check_orphan_playlist_entries(con, aplicar=True) == 1
    assert da.check_orphan_cues(con, aplicar=True) == 1
    assert _fila(con, "djmdSongPlaylist", "s7") == (1, 1001)
    assert _fila(con, "djmdCue", "c3") == (1, 1002)


@pytest.mark.unit
def test_aplicar_con_rekordbox_abierto_no_abre_la_base(monkeypatch):
    monkeypatch.setattr(da, "esta_abierto", lambda: True)
    monkeypatch.setattr(da, "respaldar", lambda motivo: pytest.fail("no tenia que respaldar"))
    monkeypatch.setattr(da, "db_connect", lambda solo_lectura=True: pytest.fail("no tenia que abrir la base"))
    monkeypatch.setattr(sys, "argv", ["db_audit.py", "--aplicar"])
    with pytest.raises(SystemExit) as fin:
        da.main()
    assert "Rekordbox esta abierto" in str(fin.value.code)


@pytest.mark.unit
def test_aplicar_hace_backup_verificado_antes_de_abrir(con, monkeypatch):
    pasos = []
    monkeypatch.setattr(da, "esta_abierto", lambda: False)
    monkeypatch.setattr(da, "exigir_espacio", lambda rutas: pasos.append("espacio"))
    monkeypatch.setattr(da, "respaldar", lambda motivo: pasos.append(motivo))
    monkeypatch.setattr(da, "db_connect", lambda solo_lectura=True: pasos.append(("abre", solo_lectura)) or con)
    monkeypatch.setattr(sys, "argv", ["db_audit.py", "--aplicar"])
    da.main()
    assert pasos == ["espacio", "antes_db_audit", ("abre", False)]


# ----------------------------------------------------------------- el guardian lo sabe

_spec = importlib.util.spec_from_file_location("guard_rekordbox", RAIZ / "scripts" / "hooks" / "guard_rekordbox.py")
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


@pytest.mark.unit
@pytest.mark.parametrize("cmd,esperado", [
    ("python scripts/db_audit.py", []),
    ("python scripts/db_audit.py --dry", []),
    ("python scripts/db_audit.py --aplicar", ["db_audit.py"]),
    ("python scripts/db_audit.py --dry --aplicar", ["db_audit.py"]),
])
def test_el_guardian_corta_db_audit_solo_con_aplicar(cmd, esperado):
    assert guard.invocados(cmd) == esperado
