"""Cue Engine v8 - Algoritmo de cues automático con feedback DJ aplicado.

Layout v9 (10 markers):
- Cue 1 / M1 — Mix-IN First Beat: primer onset absoluto
- Cue 2 / M2 — Bass IN: primer kick sustained
- Cue 3 / M3 — Breakdown: longest kick-absent stretch
- Cue 4 / M4 — DROP: kick re-entry post-breakdown
- Cue 5 — Medio (no Memory): SOLO si el tramo final es largo
- Cue 6 — Mix-OUT (no Memory): 16 bars antes del último kick

El "Medio" existe porque en los temas con drop largo quedaban dos minutos sin un
solo punto donde agarrarse: del DROP al Mix-OUT, y si el tema no tenia drop
detectado, del Breakdown al Mix-OUT. Pedido del DJ mirando Lane 8, Sultan +
Shepard - The Little Mushroom That Got Away, que tiene el ultimo tercio entero
sin cue. Se pone en la frase de 16 compases mas cercana a la mitad del tramo, o
en la bajada de medios mas marcada si hay una: un tramo largo casi siempre tiene
un respiro adentro, y ese respiro es donde un DJ quiere entrar.

Las letras siguen el orden del tiempo: el Medio se queda con E y el Mix-OUT pasa
a F. Un hot cue que suena antes tiene que estar antes en el teclado.

Sin loops: el engine no escribe ningun cue con OutMsec/BeatLoopSize.
El loop se arma a mano en el CDJ cuando hace falta.
"""
import json
import random
import uuid as uuid_lib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import librosa
import numpy as np
from scipy.signal import butter, filtfilt

from plomo.rekordbox_db import next_usn

try:
    from pyrekordbox.db6 import DjmdContent, DjmdCue, ContentCue
except ImportError:
    DjmdContent = DjmdCue = ContentCue = None


@dataclass
class CueAnalysis:
    """Resultado del análisis de un track."""
    first_beat: float       # seconds - Cue 1 / M1
    bass_in: float          # seconds - Cue 2 / M2
    breakdown: Optional[float] = None  # Cue 3 / M3
    drop: Optional[float] = None       # Cue 4 / M4
    drop_mid: Optional[float] = None   # Cue 5 - Medio (solo si el tramo es largo)
    outro: float = 0.0      # Cue 6 - Mix-OUT


@dataclass(frozen=True)
class Marcador:
    """Un punto del layout. `kind` 0 es memory cue; 1 a 6 son los hot A a F."""
    nombre: str
    msec: int
    kind: int
    color: int


def layout_v9(cues: "CueAnalysis") -> list[Marcador]:
    """Los marcadores que lleva un track, en orden de tiempo.

    Existe porque esto estaba escrito DOS veces —una en `apply_cues_v8`, que
    escribe por pyrekordbox, y otra en `apply_cues_v8_direct`, que escribe por
    SQL— y las dos listas tenian que decir lo mismo sin que nada lo garantizara.
    Hoy coinciden; el dia que alguien agregue un cue en una sola, la biblioteca
    queda con dos layouts distintos segun por donde entro cada track, y eso no
    se ve hasta que el DJ aprieta una tecla y no hay nada.

    Sin loops: un Marcador no tiene donde guardar OutMsec ni BeatLoopSize. El
    loop interfiere con el automix y se arma a mano en el CDJ.
    """
    m = [
        Marcador("Mix-IN First Beat", int(cues.first_beat * 1000), 1, 1),
        Marcador("M-First Beat", int(cues.first_beat * 1000), 0, -1),
        Marcador("Bass IN", int(cues.bass_in * 1000), 2, 4),
        Marcador("M-Bass IN", int(cues.bass_in * 1000), 0, -1),
    ]
    if cues.breakdown is not None:
        m += [Marcador("Breakdown", int(cues.breakdown * 1000), 3, 5),
              Marcador("M-Breakdown", int(cues.breakdown * 1000), 0, -1)]
    if cues.drop is not None:
        m += [Marcador("DROP", int(cues.drop * 1000), 4, 8),
              Marcador("M-DROP", int(cues.drop * 1000), 0, -1)]
    if cues.drop_mid is not None:
        m.append(Marcador("Medio", int(cues.drop_mid * 1000), 5, 2))
    m.append(Marcador("Mix-OUT", int(cues.outro * 1000), 6, 13))
    return m


MIN_TRAMO = 32     # compases: debajo de esto el tramo no necesita un punto mas
FRASE = 16         # los cues caen en frase, nunca en un compas cualquiera
BORDE = 16         # no pegado al principio ni al final del tramo


def _bar_medio(inicio: int, fin: int, bm) -> Optional[int]:
    """El compas donde poner el cue intermedio, o None si el tramo es corto.

    Entre los limites de frase del tramo se elige el que tenga la bajada de
    medios mas marcada —el respiro que casi todo tramo largo tiene— y si
    ninguno baja de forma clara, el mas cercano a la mitad. Siempre en frase: un
    cue a mitad de frase no sirve para entrar mezclando.
    """
    largo = fin - inicio
    if largo < MIN_TRAMO:
        return None
    candidatos = [inicio + k for k in range(FRASE, largo - BORDE + 1, FRASE)]
    if not candidatos:
        return None
    medio = inicio + largo / 2
    ref = float(np.median(bm[inicio:fin])) or 1.0
    def puntaje(b):
        # cuanto baja el medio en la frase que arranca ahi, y cuanto se aleja
        # de la mitad del tramo: la bajada manda, la posicion desempata
        caida = 1.0 - float(np.mean(bm[b:b + 4])) / ref
        return (caida if caida > 0.25 else 0.0) - abs(b - medio) / largo * 0.5
    return max(candidatos, key=puntaje)


def analyze_track(path: str, known_bpm: float = 122.0) -> Optional[CueAnalysis]:
    """Analyze audio file and detect all cue points (v8 algorithm).

    Args:
        path: Absolute path to audio file
        known_bpm: BPM from ID3 tag or Rekordbox

    Returns:
        CueAnalysis or None if track too short
    """
    if known_bpm <= 0:
        known_bpm = 122.0

    y, sr = librosa.load(path, sr=22050, mono=True)
    duration = len(y) / sr
    bar_duration = 60 / known_bpm * 4
    n_bars = int(duration / bar_duration)
    if n_bars < 8:
        return None

    # === First beat: librosa onset detection ===
    onset_times = librosa.onset.onset_detect(y=y, sr=sr, units='time', backtrack=True)
    first_beat = float(onset_times[0]) if len(onset_times) > 0 else 0.0

    # === Bandpass filters: kick (60-200Hz) + mid (500-3000Hz) ===
    nyq = sr / 2
    b_kick, a_kick = butter(4, [60/nyq, 200/nyq], btype='band')
    b_mid, a_mid = butter(4, [500/nyq, 3000/nyq], btype='band')
    kick = filtfilt(b_kick, a_kick, y)
    mid = filtfilt(b_mid, a_mid, y)

    # Per-bar RMS energy
    bk_raw = np.zeros(n_bars)
    bm_raw = np.zeros(n_bars)
    for i in range(n_bars):
        s = int(i * bar_duration * sr)
        e = min(int((i + 1) * bar_duration * sr), len(y))
        if e > s + 100:
            bk_raw[i] = np.sqrt(np.mean(kick[s:e] ** 2))
            bm_raw[i] = np.sqrt(np.mean(mid[s:e] ** 2))

    def normalize(arr: np.ndarray) -> np.ndarray:
        nz = arr[arr > 0]
        if len(nz) == 0:
            return np.zeros_like(arr)
        return np.nan_to_num(arr / (np.percentile(nz, 95) + 1e-9))

    bk = normalize(bk_raw)
    bm = normalize(bm_raw)

    # === Bass IN: primer bar con kick sustained ===
    bass_in_bar = 0
    for i in range(0, n_bars - 4):
        if all(bk[i:i + 4] > 0.5):
            bass_in_bar = i
            break

    # === Outro: 16 bars antes del último kick ===
    last_kick_bar = n_bars - 1
    for i in range(n_bars - 1, bass_in_bar + 16, -1):
        if bk[i] > 0.5:
            last_kick_bar = i
            break
    outro_bar = max(bass_in_bar + 32, last_kick_bar - 16)

    # === Breakdown + Drop ===
    breakdowns = []
    in_break = False
    bs_idx = 0
    for i in range(bass_in_bar + 16, last_kick_bar - 16):
        if not (bk[i] > 0.5) and not in_break:
            in_break = True
            bs_idx = i
        elif (bk[i] > 0.5) and in_break:
            in_break = False
            if i - bs_idx >= 4:
                breakdowns.append({
                    'start': bs_idx,
                    'end': i,
                    'dur': i - bs_idx,
                    'mid': float(np.mean(bm[bs_idx:i]))
                })
    main_bd = max(breakdowns, key=lambda b: b['dur'] + 5 * b['mid']) if breakdowns else None

    # === Medio: un punto donde agarrarse en el tramo final largo ===
    # El tramo va del DROP al Mix-OUT, o del Bass IN al Mix-OUT si el tema no
    # tiene breakdown. Debajo de MIN_TRAMO compases no hace falta nada: se entra
    # por el DROP y se sale por el Mix-OUT.
    inicio = main_bd['end'] if main_bd else bass_in_bar
    drop_mid_bar = _bar_medio(inicio, outro_bar, bm)

    return CueAnalysis(
        first_beat=first_beat,
        bass_in=bass_in_bar * bar_duration,
        breakdown=main_bd['start'] * bar_duration if main_bd else None,
        drop=main_bd['end'] * bar_duration if main_bd else None,
        drop_mid=drop_mid_bar * bar_duration if drop_mid_bar else None,
        outro=outro_bar * bar_duration,
    )


def cue_to_dict(c: DjmdCue) -> dict:
    """Serialize DjmdCue for ContentCue.Cues JSON column."""
    return {
        "ID": c.ID, "ContentID": c.ContentID, "InMsec": c.InMsec,
        "InFrame": c.InFrame or 0, "InMpegFrame": 0, "InMpegAbs": 0,
        "OutMsec": c.OutMsec, "OutFrame": c.OutFrame or 0,
        "OutMpegFrame": 0, "OutMpegAbs": 0, "Kind": c.Kind, "Color": c.Color,
        "ContentUUID": c.ContentUUID, "UUID": c.UUID,
        "BeatLoopSize": c.BeatLoopSize, "ActiveLoop": c.ActiveLoop,
        "Comment": c.Comment,
        "created_at": c.created_at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "+00:00",
        "updated_at": c.updated_at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "+00:00",
    }


def apply_cues_v8(db, content_id: str, cues: CueAnalysis) -> int:
    """Insert v8 cues into the DB for a given track.

    Args:
        db: Active Rekordbox6Database session (within RekordboxDB context)
        content_id: DjmdContent.ID
        cues: Analysis result

    Returns:
        Number of markers inserted
    """
    canonical = db.session.query(DjmdContent).filter_by(ID=content_id).first()
    if not canonical:
        return 0

    # Delete existing cues
    for old in db.session.query(DjmdCue).filter(DjmdCue.ContentID == canonical.ID).all():
        db.session.delete(old)

    now = datetime.now()
    new_objs = []

    for name, in_msec, kind, color in ((x.nombre, x.msec, x.kind, x.color)
                                       for x in layout_v9(cues)):
        cue = DjmdCue(
            ID=str(random.randint(100000000, 999999999)),
            ContentID=canonical.ID, InMsec=int(in_msec),
            InFrame=int(in_msec * 0.150), InMpegFrame=0, InMpegAbs=0,
            OutMsec=-1, OutFrame=0, OutMpegFrame=0, OutMpegAbs=0,
            Kind=kind, Color=color, ColorTableIndex=None, ActiveLoop=None,
            Comment=name, BeatLoopSize=None,
            ContentUUID=canonical.UUID, UUID=str(uuid_lib.uuid4()),
            rb_data_status=0, rb_local_data_status=0,
            rb_local_deleted=0, rb_local_synced=0,
            usn=None, rb_local_usn=None,
            created_at=now, updated_at=now,
        )
        db.session.add(cue)
        new_objs.append(cue)

    # Sin loops: el engine no genera ningun cue con OutMsec/BeatLoopSize.
    # Los loops interferian con el automix de Rekordbox; el usuario loopea a mano
    # en el CDJ cuando lo necesita.

    db.session.flush()

    # Update ContentCue summary row
    cc = db.session.query(ContentCue).filter(ContentCue.ContentID == canonical.ID).first()
    if not cc:
        cc = ContentCue(
            ID=str(random.randint(100000000, 999999999)),
            ContentID=canonical.ID,
            Cues=json.dumps([cue_to_dict(c) for c in new_objs]),
            UUID=str(uuid_lib.uuid4()),
            rb_data_status=0, rb_local_data_status=0,
            rb_local_deleted=0, rb_local_synced=0,
            usn=None, rb_local_usn=None,
            created_at=now, updated_at=now,
        )
        db.session.add(cc)
    else:
        cc.Cues = json.dumps([cue_to_dict(c) for c in new_objs])
        cc.rb_cue_count = len(new_objs)
        cc.updated_at = now

    canonical.CueUpdated = '1'
    canonical.updated_at = now
    db.session.commit()
    return len(new_objs)


def id_de_cue_libre(con, usados: set[str] | None = None) -> str:
    """Un ID de djmdCue al azar que no exista, ni dado de baja, ni ya usado en esta tanda.

    El 2026-11-22 un ID al azar de 9 cifras choco con uno existente (UNIQUE
    constraint failed: djmdCue.ID) y post_import dejo a Mayro - Want You con 6 de
    sus 10 cues. Las filas dadas de baja (rb_local_deleted=1) siguen ocupando su
    ID, asi que hay que preguntar sin filtrar por ese campo.
    """
    usados = usados if usados is not None else set()
    while True:
        candidato = str(random.randint(100_000_000, 999_999_999))
        if candidato in usados:
            continue
        if con.execute("SELECT 1 FROM djmdCue WHERE ID=?", (candidato,)).fetchone():
            continue
        usados.add(candidato)
        return candidato


def id_de_content_cue_libre(con, content_uuid: str | None) -> str:
    """El ID de una fila nueva de ContentCue.

    Las que crea Rekordbox llevan el UUID del tema como ID; se usa ese si esta libre (una fila
    dada de baja lo sigue ocupando) y si no uno al azar de 9 cifras que no exista. Antes llamaba a
    un `new_id()` que no existia: un tema sin ContentCue cortaba el recueo con NameError.
    """
    if content_uuid and not con.execute("SELECT 1 FROM ContentCue WHERE ID=?", (content_uuid,)).fetchone():
        return content_uuid
    while True:
        candidato = str(random.randint(100_000_000, 999_999_999))
        if not con.execute("SELECT 1 FROM ContentCue WHERE ID=?", (candidato,)).fetchone():
            return candidato


def _insertar_cue(con, content_id: str, content_uuid: str, x: Marcador, usn: int, ahora: str,
                  ahora_iso: str, usados: set[str]) -> dict:
    """Una fila de djmdCue con su numero de cambio; devuelve lo que va en el JSON de ContentCue.

    -1 en OutMsec y None en ActiveLoop/BeatLoopSize: eso es lo que hace que un marcador sea un
    punto y no un loop.
    """
    cue_id, cue_uuid, in_frame = id_de_cue_libre(con, usados), str(uuid_lib.uuid4()), int(x.msec * 0.150)
    con.execute("""
        INSERT INTO djmdCue (
            ID, ContentID, InMsec, InFrame, InMpegFrame, InMpegAbs,
            OutMsec, OutFrame, OutMpegFrame, OutMpegAbs,
            Kind, Color, ColorTableIndex, ActiveLoop,
            Comment, BeatLoopSize, ContentUUID, UUID,
            rb_data_status, rb_local_data_status, rb_local_deleted, rb_local_synced,
            usn, rb_local_usn, created_at, updated_at
        ) VALUES (?,?,?,?,0,0, -1,0,0,0, ?,?,NULL,NULL, ?,NULL,?,?, 0,0,0,0, NULL,?,?,?)
    """, (cue_id, content_id, int(x.msec), in_frame, x.kind, x.color, x.nombre, content_uuid, cue_uuid,
          usn, ahora, ahora))
    return {
        "ID": cue_id, "ContentID": content_id,
        "InMsec": int(x.msec), "InFrame": in_frame,
        "InMpegFrame": 0, "InMpegAbs": 0,
        "OutMsec": -1, "OutFrame": 0,
        "OutMpegFrame": 0, "OutMpegAbs": 0,
        "Kind": x.kind, "Color": x.color,
        "ContentUUID": content_uuid, "UUID": cue_uuid,
        "BeatLoopSize": None, "ActiveLoop": None,
        "Comment": x.nombre,
        "created_at": ahora_iso, "updated_at": ahora_iso,
    }


def _escribir_content_cue(con, content_id: str, content_uuid: str, cues_json: str, usn: int, ahora: str) -> None:
    """La copia de los cues que lee Rekordbox (ContentCue.Cues), con su numero de cambio."""
    existente = con.execute("SELECT ID FROM ContentCue WHERE ContentID=? AND rb_local_deleted=0",
                            (content_id,)).fetchone()
    if existente:
        con.execute("UPDATE ContentCue SET Cues=?, rb_local_synced=0, rb_local_usn=?, updated_at=? WHERE ID=?",
                    (cues_json, usn, ahora, existente[0]))
        return
    con.execute("""
        INSERT INTO ContentCue (
            ID, ContentID, Cues, UUID,
            rb_data_status, rb_local_data_status, rb_local_deleted, rb_local_synced,
            usn, rb_local_usn, created_at, updated_at
        ) VALUES (?,?,?,?, 0,0,0,0, NULL,?,?,?)
    """, (id_de_content_cue_libre(con, content_uuid), content_id, cues_json, str(uuid_lib.uuid4()),
          usn, ahora, ahora))


def apply_cues_v8_direct(con, content_id: int, cues: CueAnalysis) -> int:
    """Escribe los cues del layout v9 por sqlcipher3, sin pyrekordbox. No hace commit.

    `con`: conexion sqlcipher3 con la clave puesta. Devuelve cuantos marcadores escribio (0 si el
    tema no esta).

    Cada fila que cambia lleva su numero de cambio, sacado del contador de Rekordbox
    (`rekordbox_db.next_usn`, como pyrekordbox): la baja de los cues viejos, cada cue nuevo, el
    ContentCue y el djmdContent. Antes las filas nuevas quedaban con rb_local_usn NULL y la baja
    sin numerar, y el sync al pen lleva lo que esta por encima del ultimo sync: un recueo podia no
    llegar al pen. Los n numeros de un tema se reservan de una vez.
    """
    cid = str(content_id)
    row = con.execute("SELECT UUID FROM djmdContent WHERE ID=? AND rb_local_deleted=0", (cid,)).fetchone()
    if not row:
        return 0
    content_uuid = row[0]
    now = datetime.now()
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "+00:00"
    marcadores = layout_v9(cues)        # sin loops: ningun cue lleva OutMsec/BeatLoopSize
    hay_viejos = con.execute("SELECT 1 FROM djmdCue WHERE ContentID=? AND rb_local_deleted=0 LIMIT 1",
                             (cid,)).fetchone() is not None
    # uno para la baja (si hay que dar de baja), uno por cue nuevo, uno para ContentCue y otro para djmdContent
    usn = next_usn(con, int(hay_viejos) + len(marcadores) + 2)
    if hay_viejos:
        con.execute("UPDATE djmdCue SET rb_local_deleted=1, rb_local_synced=0, rb_local_usn=?, updated_at=?"
                    " WHERE ContentID=? AND rb_local_deleted=0", (usn, now_str, cid))
        usn += 1
    usados: set[str] = set()
    inserted = []
    for x in marcadores:
        inserted.append(_insertar_cue(con, cid, content_uuid, x, usn, now_str, now_iso, usados))
        usn += 1
    _escribir_content_cue(con, cid, content_uuid, json.dumps(inserted), usn, now_str)
    con.execute("UPDATE djmdContent SET CueUpdated='1', rb_local_synced=0, rb_local_usn=?, updated_at=? WHERE ID=?",
                (usn + 1, now_str, cid))
    return len(inserted)
