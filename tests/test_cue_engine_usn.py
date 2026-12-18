# -*- coding: utf-8 -*-
"""apply_cues_v8_direct numera cada fila que cambia con el contador de Rekordbox.

Hasta el 2026-12-18 los cues nuevos y el ContentCue quedaban con rb_local_usn NULL y la baja de los
viejos sin numerar. El sync al pen lleva lo que esta por encima del ultimo sync: un recueo podia no
llegar al pen. Y un tema sin ContentCue cortaba con NameError (llamaba a un new_id() que no existia).
"""
import json
import sqlite3

import pytest

from plomo.cue_engine import CueAnalysis, apply_cues_v8_direct, layout_v9
from plomo.rekordbox_db import usn_actual

ANALISIS = CueAnalysis(first_beat=0.207, bass_in=15.817, breakdown=187.524, drop=249.963,
                       drop_mid=312.402, outro=386.549)
N = len(layout_v9(ANALISIS))
UUID = "b485be1c-6808-4592-a4f8-bb43156cb260"
CONTADOR = 1000

ESQUEMA = f"""
CREATE TABLE agentRegistry (registry_id TEXT, int_1 INTEGER);
INSERT INTO agentRegistry VALUES ('localUpdateCount', {CONTADOR});
CREATE TABLE djmdContent (ID TEXT PRIMARY KEY, UUID TEXT, CueUpdated TEXT, rb_local_synced INTEGER,
                          rb_local_usn INTEGER, updated_at TEXT, rb_local_deleted INTEGER DEFAULT 0);
CREATE TABLE djmdPlaylist (ID TEXT, rb_local_usn INTEGER);
CREATE TABLE djmdSongPlaylist (ID TEXT, rb_local_usn INTEGER);
CREATE TABLE djmdCue (ID TEXT PRIMARY KEY, ContentID TEXT, InMsec INTEGER, InFrame INTEGER, InMpegFrame INTEGER,
    InMpegAbs INTEGER, OutMsec INTEGER, OutFrame INTEGER, OutMpegFrame INTEGER, OutMpegAbs INTEGER, Kind INTEGER,
    Color INTEGER, ColorTableIndex INTEGER, ActiveLoop INTEGER, Comment TEXT, BeatLoopSize INTEGER, ContentUUID TEXT,
    UUID TEXT, rb_data_status INTEGER, rb_local_data_status INTEGER, rb_local_deleted INTEGER, rb_local_synced INTEGER,
    usn INTEGER, rb_local_usn INTEGER, created_at TEXT, updated_at TEXT);
CREATE TABLE ContentCue (ID TEXT PRIMARY KEY, ContentID TEXT, Cues TEXT, rb_cue_count INTEGER, UUID TEXT,
    rb_data_status INTEGER, rb_local_data_status INTEGER, rb_local_deleted INTEGER, rb_local_synced INTEGER,
    usn INTEGER, rb_local_usn INTEGER, created_at TEXT, updated_at TEXT);
INSERT INTO djmdContent (ID, UUID, CueUpdated, rb_local_synced, rb_local_usn) VALUES ('7', '{UUID}', '0', 1, 500);
"""


def _con(cues_viejos: int = 0, content_cue: str | None = "cc1") -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(ESQUEMA)
    for k in range(cues_viejos):
        con.execute("INSERT INTO djmdCue (ID, ContentID, Comment, InMsec, OutMsec, rb_local_deleted, rb_local_usn)"
                    " VALUES (?, '7', 'viejo', ?, -1, 0, NULL)", (str(100 + k), k * 1000))
    if content_cue:
        con.execute("INSERT INTO ContentCue (ID, ContentID, Cues, rb_local_deleted, rb_local_synced, rb_local_usn)"
                    " VALUES (?, '7', '[]', 0, 1, 400)", (content_cue,))
    return con


def _vivos(con) -> list[int | None]:
    return [u for (u,) in con.execute("SELECT rb_local_usn FROM djmdCue WHERE ContentID='7' AND rb_local_deleted=0"
                                      " ORDER BY rb_local_usn")]


@pytest.mark.unit
def test_los_cues_nuevos_llevan_numero_y_el_contador_sube():
    con = _con()
    assert apply_cues_v8_direct(con, 7, ANALISIS) == N
    vivos = _vivos(con)
    assert None not in vivos and len(set(vivos)) == N and min(vivos) > CONTADOR
    # sin cues viejos: uno por cue, uno para ContentCue y uno para djmdContent
    assert usn_actual(con) == CONTADOR + N + 2
    assert con.execute("SELECT int_1 FROM agentRegistry").fetchone()[0] == CONTADOR + N + 2


@pytest.mark.unit
def test_la_baja_de_los_cues_viejos_lleva_numero():
    con = _con(cues_viejos=10)
    apply_cues_v8_direct(con, 7, ANALISIS)
    bajas = con.execute("SELECT DISTINCT rb_local_usn, rb_local_synced FROM djmdCue WHERE rb_local_deleted=1").fetchall()
    assert bajas == [(CONTADOR + 1, 0)]
    assert min(_vivos(con)) == CONTADOR + 2
    assert usn_actual(con) == CONTADOR + 1 + N + 2


@pytest.mark.unit
def test_el_content_cue_y_el_tema_quedan_numerados_y_sin_sincronizar():
    con = _con()
    apply_cues_v8_direct(con, 7, ANALISIS)
    cc_usn, cc_sync, cues = con.execute("SELECT rb_local_usn, rb_local_synced, Cues FROM ContentCue").fetchone()
    assert (cc_usn, cc_sync) == (CONTADOR + N + 1, 0)
    assert len(json.loads(cues)) == N and all(c["OutMsec"] == -1 for c in json.loads(cues))
    assert con.execute("SELECT rb_local_usn, rb_local_synced, CueUpdated FROM djmdContent").fetchone() == \
        (CONTADOR + N + 2, 0, "1")


@pytest.mark.unit
def test_sin_content_cue_crea_uno_con_el_uuid_del_tema():
    # antes: NameError por new_id(); Rekordbox crea los suyos con el UUID del tema como ID
    con = _con(content_cue=None)
    assert apply_cues_v8_direct(con, 7, ANALISIS) == N
    assert con.execute("SELECT ID, rb_local_usn FROM ContentCue").fetchall() == [(UUID, CONTADOR + N + 1)]


@pytest.mark.unit
def test_si_el_uuid_lo_ocupa_una_baja_usa_otro_id():
    con = _con(content_cue=None)
    con.execute("INSERT INTO ContentCue (ID, ContentID, Cues, rb_local_deleted) VALUES (?, '7', '[]', 1)", (UUID,))
    apply_cues_v8_direct(con, 7, ANALISIS)
    nuevo = con.execute("SELECT ID FROM ContentCue WHERE rb_local_deleted=0").fetchone()[0]
    assert nuevo != UUID and nuevo.isdigit() and len(nuevo) == 9


@pytest.mark.unit
def test_un_tema_que_no_esta_no_toca_el_contador():
    con = _con()
    assert apply_cues_v8_direct(con, 99, ANALISIS) == 0
    assert con.execute("SELECT int_1 FROM agentRegistry").fetchone()[0] == CONTADOR


@pytest.mark.unit
def test_dos_recueos_seguidos_no_repiten_numeros():
    con = _con(cues_viejos=3)
    apply_cues_v8_direct(con, 7, ANALISIS)
    primera = set(_vivos(con))
    apply_cues_v8_direct(con, 7, ANALISIS)
    segunda = set(_vivos(con))
    assert not primera & segunda and min(segunda) > max(primera)
