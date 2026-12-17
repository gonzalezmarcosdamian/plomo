# -*- coding: utf-8 -*-
"""Las redes de seguridad de src/plomo/rekordbox_db.py, probadas sin tocar la master.db real.

Todo corre sobre bases y XML en tmp_path: una base sqlite comun para el __exit__, una cifrada con
sqlcipher3 para get_max_usn, y una en memoria para los numeros de cambio.
"""
import sqlite3
import subprocess
import sys
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from plomo import rekordbox_db as rdb  # noqa: E402

XML_CRLF = (
    '<?xml version="1.0" encoding="UTF-8"?>\r\n\r\n<MASTER_PLAYLIST Version="3.0.0" AutomaticSync="0">\r\n'
    '  <PRODUCT Name="rekordbox" Version="7.2.14" Company="Pioneer DJ"/>\r\n'
    '  <PLAYLISTS>\r\n'
    '    <NODE Id="00000020" ParentId="0" Attribute="1" Timestamp="0" Lib_Type="0" CheckType="0"/>\r\n'
    '  </PLAYLISTS>\r\n</MASTER_PLAYLIST>\r\n'
)


# --- __exit__: un error no restaura solo -----------------------------------------------------

class _PyrekordboxFalso:
    """Lo que __exit__ usa de Rekordbox6Database: session.rollback() y close()."""

    def __init__(self, con: sqlite3.Connection):
        self.con = con
        self.session = SimpleNamespace(rollback=con.rollback)
        self.cerrada = False

    def close(self) -> None:
        self.con.close()
        self.cerrada = True


def _base_wal(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE t (x INTEGER)")
    con.execute("INSERT INTO t VALUES (1)")
    con.commit()
    return con


@pytest.mark.unit
def test_un_error_no_copia_el_backup_encima_de_la_base(tmp_path, capsys):
    base = tmp_path / "master.db"
    con = _base_wal(base)
    backup = tmp_path / "master.db.backup-20261217-120000"
    backup.write_bytes(b"un backup que no es esta base")
    con.execute("INSERT INTO t VALUES (2)")          # transaccion a medias cuando algo falla

    db = rdb.RekordboxDB(db_path=base, key="k")
    db.db = _PyrekordboxFalso(con)
    db._backup_path = backup

    suprime = db.__exit__(RuntimeError, RuntimeError("fallo a mitad"), None)

    assert not suprime                                # el error sigue su camino
    assert db.db.cerrada
    assert base.read_bytes() != backup.read_bytes()   # la base no se piso con el backup
    otra = sqlite3.connect(base)
    assert otra.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 1   # rollback, y la base abre
    otra.close()
    dice = capsys.readouterr().out
    assert str(backup) in dice
    assert "-wal" in dice and "-shm" in dice
    assert "Rekordbox" in dice


@pytest.mark.unit
def test_sin_error_solo_cierra(tmp_path, capsys):
    base = tmp_path / "master.db"
    con = _base_wal(base)
    db = rdb.RekordboxDB(db_path=base, key="k")
    db.db = _PyrekordboxFalso(con)
    db._backup_path = tmp_path / "no-existe"
    assert not db.__exit__(None, None, None)
    assert db.db.cerrada
    assert "restaurar" not in capsys.readouterr().out.lower()


@pytest.mark.unit
def test_las_instrucciones_dicen_que_hacer_y_en_que_orden(tmp_path):
    texto = rdb.instrucciones_restaurar(tmp_path / "master.db", tmp_path / "master.db.backup-1")
    assert texto.index("Rekordbox") < texto.index("-wal") < texto.index("master.db.backup-1")


@pytest.mark.unit
def test_sin_backup_lo_dice(tmp_path):
    assert "no hay backup" in rdb.instrucciones_restaurar(tmp_path / "master.db", None).lower()


# --- el nodo del XML sin abrir pyrekordbox ---------------------------------------------------

@pytest.mark.unit
def test_agrega_el_nodo_antes_del_cierre_con_el_fin_de_linea_del_archivo():
    xml = rdb.agregar_nodo(XML_CRLF, 1975667623, 0x20, attribute=0, ts_ms=123)
    linea = '    <NODE Id="75C24BA7" ParentId="00000020" Attribute="0" Timestamp="123" Lib_Type="0" CheckType="0"/>\r\n'
    assert linea + "  </PLAYLISTS>" in xml
    assert "\n" not in xml.replace("\r\n", "")       # no mezcla fines de linea


@pytest.mark.unit
def test_un_nodo_que_ya_esta_no_se_duplica():
    xml = rdb.agregar_nodo(XML_CRLF, 0x20, 0, attribute=1, ts_ms=5)
    assert xml == XML_CRLF


@pytest.mark.unit
def test_un_xml_sin_cierre_de_playlists_corta():
    with pytest.raises(ValueError):
        rdb.agregar_nodo("<MASTER_PLAYLIST/>", 1975667623, 0x20, attribute=0, ts_ms=1)


@pytest.mark.unit
def test_un_id_de_mas_de_32_bits_corta():
    # un id mas grande no entra en 8 hex y la lista aparece vacia en Rekordbox
    with pytest.raises(ValueError):
        rdb.agregar_nodo(XML_CRLF, 2 ** 32, 0x20, attribute=0, ts_ms=1)


@pytest.mark.unit
def test_agregar_nodo_xml_escribe_el_archivo_sin_tocar_el_resto(tmp_path):
    f = tmp_path / "masterPlaylists6.xml"
    f.write_bytes(XML_CRLF.encode("utf-8"))
    assert rdb.agregar_nodo_xml(1975667623, 0x20, xml_path=f) is True
    texto = f.read_bytes().decode("utf-8")
    assert 'Id="75C24BA7" ParentId="00000020"' in texto
    assert texto.replace(texto[texto.index('    <NODE Id="75C24BA7"'):texto.index("  </PLAYLISTS>")], "") == XML_CRLF
    assert rdb.agregar_nodo_xml(1975667623, 0x20, xml_path=f) is False   # la segunda vez no hace nada


@pytest.mark.unit
def test_el_metodo_viejo_usa_la_misma_funcion(tmp_path):
    f = tmp_path / "masterPlaylists6.xml"
    f.write_bytes(XML_CRLF.encode("utf-8"))
    db = rdb.RekordboxDB(db_path=tmp_path / "master.db", key="k")
    db.xml_path = f
    db.add_node_to_xml(1975667623, 0x20, attribute=1)
    assert 'Id="75C24BA7" ParentId="00000020" Attribute="1"' in f.read_text(encoding="utf-8")


@pytest.mark.unit
def test_importar_el_modulo_no_carga_pyrekordbox():
    # build_set y build_arbol lo importan por marcar_cambio mientras sqlcipher3 escribe
    r = subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, 'src'); import plomo.rekordbox_db; "
                        "print('pyrekordbox' in sys.modules)"],
                       cwd=RAIZ, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "False"


# --- numeros de cambio: el contador de Rekordbox ---------------------------------------------

TABLAS_USN = ("djmdPlaylist", "djmdSongPlaylist", "djmdContent")


def _crear_usn(con, contador: int | None, maximos: dict[str, int]) -> None:
    con.execute("CREATE TABLE agentRegistry (registry_id TEXT, int_1 INTEGER)")
    con.execute("INSERT INTO agentRegistry VALUES ('localUpdateCount', ?)", (contador,))
    for t in TABLAS_USN:
        con.execute(f"CREATE TABLE {t} (rb_local_usn INTEGER)")
        con.execute(f"INSERT INTO {t} VALUES (?)", (maximos.get(t),))


@pytest.mark.unit
def test_next_usn_arranca_arriba_del_contador_y_lo_sube():
    con = sqlite3.connect(":memory:")
    _crear_usn(con, 105981, {"djmdPlaylist": 102485})
    assert rdb.usn_actual(con) == 105981
    assert rdb.next_usn(con, 3) == 105982
    assert rdb.usn_actual(con) == 105984          # reservo 3


@pytest.mark.unit
def test_next_usn_arranca_arriba_de_las_tablas_si_quedaron_por_encima():
    con = sqlite3.connect(":memory:")
    _crear_usn(con, 100, {"djmdContent": 108134})
    assert rdb.next_usn(con) == 108135
    assert con.execute("SELECT int_1 FROM agentRegistry").fetchone()[0] == 108135


@pytest.mark.unit
def test_get_max_usn_lee_el_contador_y_no_el_max_de_una_tabla(tmp_path):
    sqlcipher3 = pytest.importorskip("sqlcipher3")
    base = tmp_path / "master.db"
    con = sqlcipher3.connect(str(base))
    con.execute("PRAGMA key = 'clave-de-prueba'")
    _crear_usn(con, 105981, {"djmdPlaylist": 102485})
    con.commit()
    con.close()
    db = rdb.RekordboxDB(db_path=base, key="clave-de-prueba")
    assert db.get_max_usn() == 105981
    # solo lee: el contador no se mueve
    assert db.get_max_usn() == 105981


# --- espacio en disco --------------------------------------------------------------------------

Uso = namedtuple("Uso", "total used free")


@pytest.mark.unit
def test_corta_con_menos_de_5_gb_libres(tmp_path, monkeypatch):
    monkeypatch.setattr(rdb.shutil, "disk_usage", lambda p: Uso(100, 99, 4 * 1024 ** 3))
    with pytest.raises(rdb.PocoEspacioError) as e:
        rdb.exigir_espacio([tmp_path])
    assert "GB" in str(e.value) and str(tmp_path) in str(e.value)


@pytest.mark.unit
def test_con_espacio_sigue(tmp_path, monkeypatch):
    monkeypatch.setattr(rdb.shutil, "disk_usage", lambda p: Uso(100, 1, 50 * 1024 ** 3))
    rdb.exigir_espacio([tmp_path, tmp_path / "no-existe-todavia" / "master.db"])


# --- backup de RekordboxDB ---------------------------------------------------------------------

@pytest.mark.unit
def test_el_backup_lleva_el_wal_y_rota_con_sus_companeros(tmp_path, monkeypatch):
    base = tmp_path / "rb" / "master.db"
    base.parent.mkdir()
    base.write_bytes(b"db")
    Path(str(base) + "-wal").write_bytes(b"wal con transacciones")
    carpeta = tmp_path / "outputs"
    carpeta.mkdir()
    # tres backups viejos, con su -wal y su XML
    for i in range(3):
        ts = f"2026010{i}-000000"
        (carpeta / f"master.db.backup-{ts}").write_bytes(b"x")
        (carpeta / f"master.db.backup-{ts}-wal").write_bytes(b"x")
        (carpeta / f"masterPlaylists6.xml.backup-{ts}").write_bytes(b"x")
    monkeypatch.setattr(rdb.config, "BACKUP_FOLDER", carpeta)
    monkeypatch.setattr(rdb.config, "BACKUP_RETENTION", 2)
    monkeypatch.setattr(rdb.shutil, "disk_usage", lambda p: Uso(100, 1, 50 * 1024 ** 3))
    db = rdb.RekordboxDB(db_path=base, key="k")
    db.xml_path = tmp_path / "no-hay-xml.xml"
    db._backup()
    assert Path(str(db._backup_path) + "-wal").read_bytes() == b"wal con transacciones"
    quedan = sorted(p.name for p in carpeta.glob("master.db.backup-*") if not p.name.endswith(("-wal", "-shm")))
    assert len(quedan) == 2 and db._backup_path.name in quedan
    # los companeros del que se fue tambien se van; no queda un -wal huerfano
    assert not (carpeta / "master.db.backup-20260100-000000-wal").exists()
    assert not (carpeta / "masterPlaylists6.xml.backup-20260100-000000").exists()
