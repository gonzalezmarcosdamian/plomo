# -*- coding: utf-8 -*-
"""backup.respaldar: copia la base con su WAL, la verifica, y no deja un backup falso.

Las bases son copias chicas cifradas en tmp_path; la master.db real no se toca.
"""
import sys
from collections import namedtuple
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "src"))

sqlcipher3 = pytest.importorskip("sqlcipher3")

import backup  # noqa: E402
from plomo import rekordbox_db  # noqa: E402

CLAVE = "clave-de-prueba"
Uso = namedtuple("Uso", "total used free")


@pytest.fixture
def clave(monkeypatch):
    monkeypatch.setattr(backup.config, "SQLCIPHER_KEY", CLAVE)


@pytest.fixture
def disco_holgado(monkeypatch):
    monkeypatch.setattr(rekordbox_db.shutil, "disk_usage", lambda p: Uso(100, 1, 50 * 1024 ** 3))


def _base(path: Path):
    """Una base cifrada con las tablas que mira verificar(), en WAL y con un commit sin volcar."""
    con = sqlcipher3.connect(str(path))
    con.execute(f"PRAGMA key = '{CLAVE}'")
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA wal_autocheckpoint=0")
    for t in ("djmdContent", "djmdPlaylist", "djmdCue"):
        con.execute(f"CREATE TABLE {t} (ID TEXT, rb_local_deleted INTEGER)")
    con.execute("INSERT INTO djmdContent VALUES ('1', 0)")
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    # este tema queda solo en el -wal: un backup sin el -wal lo pierde
    con.execute("INSERT INTO djmdContent VALUES ('2', 0)")
    con.commit()
    return con


@pytest.mark.unit
def test_respalda_con_el_wal_y_lo_verifica(tmp_path, clave, disco_holgado):
    rb = tmp_path / "rb"
    rb.mkdir()
    db = rb / "master.db"
    con = _base(db)
    try:
        assert Path(str(db) + "-wal").stat().st_size > 0
        xml = rb / "masterPlaylists6.xml"
        xml.write_text("<x/>", encoding="utf-8")
        copia, detalle = backup.respaldar("antes_prueba", db=db, destino=tmp_path / "out", xml=xml)
    finally:
        con.close()
    assert copia.exists() and copia.name.endswith("_antes_prueba.db")
    assert "2 tracks" in detalle                    # el tema del -wal esta en el backup
    assert any(p.name.startswith("masterPlaylists6_") for p in (tmp_path / "out").iterdir())


@pytest.mark.unit
def test_una_copia_que_no_abre_se_borra_y_corta(tmp_path, clave, disco_holgado):
    db = tmp_path / "master.db"
    db.write_bytes(b"esto no es una base" * 100)
    with pytest.raises(backup.BackupFallido):
        backup.respaldar("roto", db=db, destino=tmp_path / "out", xml=tmp_path / "no.xml")
    assert not any((tmp_path / "out").glob("master_*"))   # ni la copia ni sus companeros


@pytest.mark.unit
def test_sin_espacio_no_copia_nada(tmp_path, clave, monkeypatch):
    monkeypatch.setattr(rekordbox_db.shutil, "disk_usage", lambda p: Uso(100, 99, 1024 ** 3))
    db = tmp_path / "master.db"
    db.write_bytes(b"x")
    with pytest.raises(rekordbox_db.PocoEspacioError):
        backup.respaldar("sin_lugar", db=db, destino=tmp_path / "out", xml=tmp_path / "no.xml")
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())
