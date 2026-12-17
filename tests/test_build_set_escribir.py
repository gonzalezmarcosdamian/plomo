# -*- coding: utf-8 -*-
"""build_set escribe solo lo que cambia, crea listas sin pyrekordbox y avisa los errores con codigo != 0.

Todo sobre una base sqlite en memoria y un XML en tmp_path: la master.db real no se toca.
"""
import sqlite3
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "src"))

import build_set as bs  # noqa: E402
from plomo import rekordbox_db as rdb  # noqa: E402

ESQUEMA = """
CREATE TABLE agentRegistry (registry_id TEXT, int_1 INTEGER);
INSERT INTO agentRegistry VALUES ('localUpdateCount', 1000);
CREATE TABLE djmdArtist (ID TEXT, Name TEXT);
CREATE TABLE djmdKey (ID TEXT, ScaleName TEXT);
CREATE TABLE djmdContent (ID TEXT, Title TEXT, ArtistID TEXT, BPM INTEGER, Commnt TEXT, KeyID TEXT,
                          Length INTEGER, rb_local_usn INTEGER, rb_local_deleted INTEGER DEFAULT 0);
CREATE TABLE djmdPlaylist (ID TEXT, Seq INTEGER, Name TEXT, ImagePath TEXT, Attribute INTEGER, ParentID TEXT,
                           SmartList TEXT, UUID TEXT, rb_data_status INTEGER, rb_local_data_status INTEGER,
                           rb_local_deleted INTEGER, rb_local_synced INTEGER, usn INTEGER, rb_local_usn INTEGER,
                           created_at TEXT, updated_at TEXT);
CREATE TABLE djmdSongPlaylist (ID TEXT, PlaylistID TEXT, ContentID TEXT, TrackNo INTEGER, UUID TEXT,
                               rb_data_status INTEGER, rb_local_data_status INTEGER, rb_local_deleted INTEGER,
                               rb_local_synced INTEGER, usn INTEGER, rb_local_usn INTEGER,
                               created_at TEXT, updated_at TEXT);
"""

XML = ('<?xml version="1.0" encoding="UTF-8"?>\r\n<MASTER_PLAYLIST Version="3.0.0" AutomaticSync="0">\r\n'
       '  <PLAYLISTS>\r\n'
       '    <NODE Id="75C24BA7" ParentId="0" Attribute="1" Timestamp="0" Lib_Type="0" CheckType="0"/>\r\n'
       '  </PLAYLISTS>\r\n</MASTER_PLAYLIST>\r\n')


def _base() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(ESQUEMA)
    return con


def _con_lista(ids: list[str]) -> sqlite3.Connection:
    con = _base()
    con.execute("INSERT INTO djmdPlaylist (ID, Name, Attribute, ParentID, rb_local_deleted, rb_local_usn)"
                " VALUES ('10', '168. X', 0, '1975667623', 0, 5)")
    bs.rebuild_playlist(con, "10", [{"id": i} for i in ids], "ts")
    return con


def _filas(con) -> int:
    return con.execute("SELECT COUNT(*) FROM djmdSongPlaylist").fetchone()[0]


@pytest.mark.unit
def test_una_lista_igual_a_la_receta_no_se_reescribe():
    # cada rearmado deja una lapida por fila: 77 mil en djmdSongPlaylist el 2026-12-17
    con = _con_lista(["1", "2", "3"])
    filas, usn = _filas(con), rdb.usn_actual(con)
    assert bs.actualizar_lista(con, "10", [{"id": "1"}, {"id": "2"}, {"id": "3"}], "ts2") is False
    assert _filas(con) == filas
    assert rdb.usn_actual(con) == usn


@pytest.mark.unit
def test_otro_orden_si_se_reescribe():
    con = _con_lista(["1", "2", "3"])
    assert bs.actualizar_lista(con, "10", [{"id": "2"}, {"id": "1"}, {"id": "3"}], "ts2") is True
    assert bs.ids_de(con, "10") == ["2", "1", "3"]
    assert con.execute("SELECT COUNT(*) FROM djmdSongPlaylist WHERE rb_local_deleted=1").fetchone()[0] == 3


@pytest.mark.unit
def test_crear_lista_agrega_el_nodo_sin_abrir_pyrekordbox(tmp_path):
    xml = tmp_path / "masterPlaylists6.xml"
    xml.write_bytes(XML.encode("utf-8"))
    con = _base()
    pl = bs.crear_lista(con, "170. Nuevo", "1975667623", xml_path=xml)
    assert con.execute("SELECT Name, ParentID FROM djmdPlaylist WHERE ID=?", (pl,)).fetchone() == \
        ("170. Nuevo", "1975667623")
    assert f'Id="{int(pl):08X}" ParentId="75C24BA7" Attribute="0"' in xml.read_text(encoding="utf-8")
    # pyrekordbox abierto mientras sqlcipher3 escribe es "database locked" (o peor)
    assert "RekordboxDB" not in vars(bs)


# --- errores con codigo de salida ----------------------------------------------------------------

@pytest.mark.unit
def test_sin_receta_sale_con_error(tmp_path, monkeypatch):
    monkeypatch.setattr(bs, "TARGETS_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["build_set.py", "999", "--dry"])
    with pytest.raises(SystemExit) as e:
        bs.main()
    assert e.value.code not in (0, None)


@pytest.mark.unit
def test_un_numero_invalido_sale_con_error(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["build_set.py", "abc", "--dry"])
    with pytest.raises(SystemExit) as e:
        bs.main()
    assert e.value.code not in (0, None)


@pytest.mark.unit
@pytest.mark.parametrize("dry", [True, False])
def test_sin_temas_resueltos_corta_antes_de_crear_la_lista(tmp_path, monkeypatch, dry):
    (tmp_path / "set_05.json").write_text('{"name": "05. X", "tracks": [{"content_id": "404"}]}', encoding="utf-8")
    base = tmp_path / "master.db"
    sqlite3.connect(base).executescript(ESQUEMA).connection.close()
    monkeypatch.setattr(bs, "TARGETS_DIR", tmp_path)
    monkeypatch.setattr(bs, "db_connect", lambda: sqlite3.connect(base))
    monkeypatch.setattr(bs, "resolve_parent", lambda c, n: "1975667623")

    def no_escribir(*a, **k):
        raise AssertionError("no tenia que tocar el XML")

    monkeypatch.setattr(bs, "agregar_nodo_xml", no_escribir)
    monkeypatch.setattr(bs, "marcar_cambio", no_escribir)
    with pytest.raises(bs.BuildError):
        bs.build_one(5, dry=dry)
    # antes creaba la lista vacia y despues decia ERROR, saliendo con 0
    con = sqlite3.connect(base)
    assert con.execute("SELECT COUNT(*) FROM djmdPlaylist").fetchone()[0] == 0
    con.close()
