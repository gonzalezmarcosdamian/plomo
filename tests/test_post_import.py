# -*- coding: utf-8 -*-
"""post_import: no escribe con Rekordbox abierto, hace (o no) su backup, y cada tema lleva un numero
del contador de Rekordbox. importar.py le pasa --sin-backup porque el backup lo hizo el.

Todo sobre sqlite3 en memoria: la master.db real no se toca.
"""
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "src"))

import post_import as pi  # noqa: E402
from backup import BackupFallido  # noqa: E402
from plomo.rekordbox_db import PocoEspacioError  # noqa: E402

ESQUEMA = """
CREATE TABLE agentRegistry (registry_id TEXT, int_1 INTEGER);
INSERT INTO agentRegistry VALUES ('localUpdateCount', 1000);
CREATE TABLE djmdContent (ID TEXT, FileNameL TEXT, FolderPath TEXT, BPM INTEGER, Commnt TEXT,
                          DeliveryControl TEXT, rb_local_usn INTEGER, rb_local_deleted INTEGER DEFAULT 0,
                          updated_at TEXT);
CREATE TABLE djmdPlaylist (ID TEXT, rb_local_usn INTEGER);
CREATE TABLE djmdSongPlaylist (ID TEXT, ContentID TEXT, rb_local_usn INTEGER);
-- el MAX de la tabla queda MUY por debajo del contador: el caso del 157
INSERT INTO djmdSongPlaylist VALUES ('1', '1', 102);
"""

INBOX = "C:/Users/gonza/Documents/Music/2026/Nuevos/Inbox"


def _base(*filas) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(ESQUEMA)
    con.executemany("INSERT INTO djmdContent (ID, FileNameL, FolderPath, BPM, Commnt, rb_local_usn, "
                    "rb_local_deleted) VALUES (?,?,?,?,?,?,?)", filas)
    con.commit()
    return con


def _contador(con) -> int:
    return con.execute("SELECT int_1 FROM agentRegistry").fetchone()[0]


def _fila(con, cid: str) -> tuple:
    return con.execute("SELECT FolderPath, DeliveryControl, rb_local_usn, Commnt FROM djmdContent WHERE ID=?",
                       (cid,)).fetchone()


# ----------------------------------------------------------------- que procesa


@pytest.mark.unit
def test_pendientes_es_lo_analizado_que_no_tiene_energia():
    con = _base(
        ("1", "a.mp3", f"{INBOX}/a.mp3", 12400, None, 50, 0),
        ("2", "b.mp3", f"{INBOX}/b.mp3", 12400, "E:5.0", 50, 0),     # ya tiene energia
        ("3", "c.mp3", f"{INBOX}/c.mp3", 0, None, 50, 0),            # Rekordbox todavia no lo analizo
        ("4", "d.mp3", f"{INBOX}/d.mp3", 12400, None, 50, 1),        # dado de baja
        ("5", "e.mp3", "C:/otra/e.mp3", 12400, None, 50, 0),         # fuera del arbol
    )
    assert [t[0] for t in pi.pendientes(con, todo=False)] == ["1"]
    assert sorted(t[0] for t in pi.pendientes(con, todo=True)) == ["1", "2"]


# ----------------------------------------------------------------- como escribe


@pytest.mark.unit
def test_cada_tema_lleva_un_numero_del_contador_y_no_del_max_de_la_tabla():
    con = _base(("1", "a.mp3", "C:\\no\\existe\\a.mp3", 12400, None, 50, 0))
    pi.procesar_tema(con, "1", "a.mp3", "C:\\no\\existe\\a.mp3", 12400, "ts", {})
    ruta, entrega, usn, _ = _fila(con, "1")
    # con MAX(rb_local_usn) de djmdSongPlaylist habria sido 103, por debajo del contador
    assert usn == 1001 and _contador(con) == 1001
    assert ruta == "C:/no/existe/a.mp3" and entrega == "on"


@pytest.mark.unit
def test_con_cues_la_energia_va_con_el_mismo_numero(monkeypatch):
    con = _base(("1", "a.mp3", f"{INBOX}/a.mp3", 12400, None, 50, 0))
    cues = SimpleNamespace(bass_in=15.0, breakdown=120.0, drop=180.0, outro=300.0)
    monkeypatch.setattr(pi, "_cues", lambda *a: cues)
    monkeypatch.setattr(pi, "medidor", lambda *a: (lambda: None))
    monkeypatch.setattr(pi, "energia_con_respaldo", lambda bpm, momentos, medir: 6.2)
    pi.procesar_tema(con, "1", "a.mp3", f"{INBOX}/a.mp3", 12400, "ts", {})
    _, _, usn, comentario = _fila(con, "1")
    assert comentario.startswith("E:6.2")
    assert usn == 1001 and _contador(con) == 1001       # un numero por tema, no uno por UPDATE


@pytest.mark.unit
def test_un_tema_que_falla_se_deshace_entero_y_sigue_con_el_resto(monkeypatch):
    con = _base(("1", "a.mp3", "C:\\x\\a.mp3", 12400, None, 50, 0),
                ("2", "b.mp3", "C:\\x\\b.mp3", 12400, None, 50, 0))

    def cues(cid, *a):
        if cid == "1":
            raise RuntimeError("djmdCue roto")
        return None

    monkeypatch.setattr(pi, "_cues", cues)
    fallos = pi.procesar(con, [("1", "a.mp3", "C:\\x\\a.mp3", 12400), ("2", "b.mp3", "C:\\x\\b.mp3", 12400)])
    assert fallos == 1
    assert _fila(con, "1")[:3] == ("C:\\x\\a.mp3", None, 50)    # ni la ruta ni el numero quedaron
    assert _fila(con, "2")[2] == 1001 and _contador(con) == 1001


@pytest.mark.unit
def test_ya_no_restaura_listas_viejas_ni_copia_al_pen():
    # data/track_playlist_mapping.json (22/5) apuntaba a 12 listas que ya no existen, y el pen
    # lo maneja el Sync Manager: D: puede ser el disco externo
    assert not hasattr(pi, "MAPPING_FILE") and not hasattr(pi, "copy_anlz_to_pen")
    assert not hasattr(pi, "PEN_ROOT")


# ----------------------------------------------------------------- antes de escribir


def _sin_tocar(*a, **k):
    raise AssertionError("no tenia que llegar aca")


@pytest.mark.unit
def test_con_rekordbox_abierto_no_abre_la_base(monkeypatch):
    monkeypatch.setattr(pi, "esta_abierto", lambda: True)
    monkeypatch.setattr(pi, "conectar", _sin_tocar)
    monkeypatch.setattr(pi, "respaldar", _sin_tocar)
    monkeypatch.setattr(sys, "argv", ["post_import.py"])
    with pytest.raises(SystemExit) as fin:
        pi.main()
    assert fin.value.code not in (0, None)
    assert "Rekordbox esta abierto" in str(fin.value.code)


@pytest.mark.unit
@pytest.mark.parametrize("sin_backup,respaldos", [(False, ["antes_post_import"]), (True, [])])
def test_exige_lugar_siempre_y_el_backup_salvo_sin_backup(monkeypatch, sin_backup, respaldos):
    medidos, hechos = [], []
    monkeypatch.setattr(pi, "esta_abierto", lambda: False)
    monkeypatch.setattr(pi, "exigir_espacio", lambda rutas: medidos.append(list(rutas)))
    monkeypatch.setattr(pi, "respaldar", lambda motivo: hechos.append(motivo))
    pi.preparar(sin_backup=sin_backup)
    assert len(medidos) == 1 and hechos == respaldos


@pytest.mark.unit
@pytest.mark.parametrize("falla", ["espacio", "backup"])
def test_sin_lugar_o_con_backup_fallido_no_escribe(monkeypatch, falla):
    def sin_lugar(rutas):
        if falla == "espacio":
            raise PocoEspacioError("quedan 2 GB")

    def backup(motivo):
        if falla == "espacio":
            raise AssertionError("con poco lugar no se intenta el backup")
        raise BackupFallido("quick_check dio 'malformed'")

    monkeypatch.setattr(pi, "esta_abierto", lambda: False)
    monkeypatch.setattr(pi, "exigir_espacio", sin_lugar)
    monkeypatch.setattr(pi, "respaldar", backup)
    monkeypatch.setattr(pi, "conectar", _sin_tocar)
    monkeypatch.setattr(sys, "argv", ["post_import.py"])
    with pytest.raises(SystemExit) as fin:
        pi.main()
    assert "No se escribe nada" in str(fin.value.code)


@pytest.mark.unit
def test_dry_abre_en_solo_lectura_y_no_prepara_nada(monkeypatch):
    con = _base(("1", "a.mp3", f"{INBOX}/a.mp3", 12400, None, 50, 0))
    pedidos = []

    def conectar(solo_lectura):
        pedidos.append(solo_lectura)
        return con

    monkeypatch.setattr(pi, "conectar", conectar)
    monkeypatch.setattr(pi, "preparar", _sin_tocar)
    monkeypatch.setattr(pi, "procesar", _sin_tocar)
    monkeypatch.setattr(sys, "argv", ["post_import.py", "--dry"])
    pi.main()
    assert pedidos == [True]


class _IntegridadRota(sqlite3.Connection):
    def execute(self, sql, *a):
        if sql.startswith("PRAGMA integrity_check"):
            return super().execute("SELECT '*** in database main *** Page 7: btree'")
        return super().execute(sql, *a)


@pytest.mark.unit
def test_integridad_rota_sale_con_error_para_que_importar_no_archive(monkeypatch):
    con = sqlite3.connect(":memory:", factory=_IntegridadRota)
    con.executescript(ESQUEMA)
    monkeypatch.setattr(pi, "preparar", lambda sin_backup: None)
    monkeypatch.setattr(pi, "conectar", lambda solo_lectura: con)
    monkeypatch.setattr(sys, "argv", ["post_import.py", "--sin-backup"])
    with pytest.raises(SystemExit) as fin:
        pi.main()
    assert "integrity_check" in str(fin.value.code)


# ----------------------------------------------------------------- importar.py lo llama asi


@pytest.mark.unit
def test_importar_hace_el_backup_antes_y_le_pasa_sin_backup(monkeypatch):
    import importar
    corridos = []
    monkeypatch.setattr(importar, "inbox", lambda: ([], [Path("resto_de_una_corrida.mp3")]))
    monkeypatch.setattr(importar, "pendientes_inbox", lambda: [])
    monkeypatch.setattr(importar, "descargas", lambda: [])
    monkeypatch.setattr(importar, "cerrar_rekordbox", lambda permitido: None)
    monkeypatch.setattr(importar, "correr", lambda *args: corridos.append(list(args)))
    monkeypatch.setattr(sys, "argv", ["importar.py"])
    importar.main()
    assert corridos == [["scripts/backup.py", "antes_importar"],
                        ["scripts/post_import.py", "--sin-backup"],
                        ["scripts/import_all.py", "--archive"]]
