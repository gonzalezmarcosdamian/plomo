"""Lo que el motor de mezcla necesita saber de cada tema: audio, grilla, cues y estructura medida.

POR QUE MEDIR LA ESTRUCTURA Y NO USAR LOS CUES
----------------------------------------------
"Los cues no son 100% precisos" (el DJ, 2026-10-01). Los cues los puso
`cue_engine.py` con heuristicas sobre la envolvente; una transicion que entra en
el compas equivocado se escucha enseguida. Aca la estructura se mide compas por
compas SOBRE LA GRILLA DE REKORDBOX (que el DJ usa y corrige en el CDJ): en cada
compas, si hay bombo en los cuatro tiempos y si hay bajo sostenido entre ellos.
De eso salen la entrada del bajo, el breakdown y el ultimo bombo, y se comparan
con los cues: donde no coinciden, manda lo medido y la diferencia se reporta.

Solo lectura: la DB se abre con `mode=ro` y los ANLZ se parsean, no se escriben.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import warnings
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import librosa
import numpy as np
import sqlcipher3
from scipy.signal import butter, sosfilt

from plomo import config

SR_ANALISIS = 22050
COMPASES_FRASE = 8            # los cambios caen en multiplos de 8 compases
UMBRAL_BOMBO = 0.55           # fraccion del p90 del golpe de grave en el tiempo
UMBRAL_BAJO = 0.35            # fraccion del p90 del grave entre tiempos
BREAKDOWN_MIN = 8             # compases sin bombo para que sea breakdown
PARCIALES_MAX = 3             # compases seguidos con algo de bombo que no cortan un breakdown
KIND_CUE = {1: "mix_in", 2: "bass_in", 3: "breakdown", 4: "drop", 5: "mix_out", 6: "mix_out"}


@dataclass(frozen=True)
class Tema:
    content_id: str
    artista: str
    titulo: str
    archivo: Path
    bpm: float
    key: str
    duracion: float
    beats: np.ndarray           # tiempo de cada beat (s)
    numero: np.ndarray          # 1..4 dentro del compas
    cues: dict[str, float] = field(default_factory=dict)   # nombre -> segundos

    @property
    def compases(self) -> np.ndarray:
        """Tiempo de cada primer tiempo de compas."""
        return self.beats[self.numero == 1]


def _abrir_db():
    uri = "file:///" + quote(str(config.REKORDBOX_DB_PATH).replace("\\", "/")) + "?mode=ro"
    con = sqlcipher3.connect(uri, uri=True, timeout=5)
    con.execute("PRAGMA key = " + repr(config.SQLCIPHER_KEY))
    return con


def _grilla(analysis_path: str) -> tuple[np.ndarray, np.ndarray]:
    from pyrekordbox.anlz import AnlzFile
    ruta = Path(os.environ["APPDATA"]) / "Pioneer" / "rekordbox" / "share" / analysis_path.lstrip("/")
    tag = AnlzFile.parse_file(str(ruta)).get_tag("PQTZ")
    return tag.get_times().astype(float), tag.get_beats().astype(int)


TARGETS = Path(__file__).resolve().parents[2] / "data" / "set_targets"


def leer_set(prefijo: str) -> list[Tema]:
    """Los temas del set `prefijo`, en orden: la playlist `prefijo.` de Rekordbox si existe, y si
    no el target que arma el selector (data/set_targets/set_NNN.json).

    El target existe para poder mezclar un set propuesto antes de escribirlo en Rekordbox: el
    2026-10-19 la Session 03 estaba lista para mezclar y otra sesion tenia la base tomada."""
    con = _abrir_db()
    fila = con.execute("select ID from djmdPlaylist where Name like ? and rb_local_deleted = 0",
                       (f"{prefijo}.%",)).fetchone()
    if not fila:
        if not (TARGETS / f"set_{prefijo}.json").exists():
            raise SystemExit(f"no hay playlist {prefijo}. ni set_{prefijo}.json")
        return leer_receta(prefijo)
    ids = [cid for (cid,) in con.execute("select ContentID from djmdSongPlaylist where PlaylistID = ? "
                                          "and rb_local_deleted = 0 order by TrackNo", (fila[0],))]
    return [_tema(con, cid) for cid in ids]


def leer_receta(prefijo: str) -> list[Tema]:
    """Los temas de la receta (data/set_targets/set_NNN.json), en su orden, aunque la lista exista
    en Rekordbox.

    La receta es la que manda y Rekordbox se actualiza despues: mientras no se pasa, la lista de
    Rekordbox es la version vieja. Con `leer_set`, `mezclar.py 168 --plan` daba la duracion de la
    v23 con la receta ya en la v24."""
    objetivo = TARGETS / f"set_{prefijo}.json"
    if not objetivo.exists():
        raise SystemExit(f"no hay receta {objetivo.name} en {objetivo.parent}")
    ids = [str(t["content_id"]) for t in json.loads(objetivo.read_text(encoding="utf-8"))["tracks"]]
    # lo bajado de Muzpa vive como muzpa:NNN hasta importarse: sin audio en la biblioteca ni grilla
    provisorios = [cid for cid in ids if not cid.isdigit()]
    if provisorios:
        raise SystemExit(f"{objetivo.name} tiene ids provisorios {provisorios}: importarlos antes de mezclar")
    con = _abrir_db()
    return [_tema(con, cid) for cid in ids]


def _tema(con: sqlcipher3.Connection, cid: str) -> Tema:
    fila = con.execute("""select c.ID, a.Name, c.Title, c.BPM, k.ScaleName, c.Length, c.FolderPath, c.AnalysisDataPath
                          from djmdContent c left join djmdArtist a on a.ID = c.ArtistID
                          left join djmdKey k on k.ID = c.KeyID
                          where c.ID = ? and c.rb_local_deleted = 0""", (cid,)).fetchone()
    if not fila:
        raise SystemExit(f"el tema {cid} no esta en la biblioteca")
    cid, art, tit, bpm, key, ln, fp, anlz = fila
    beats, numero = _grilla(anlz)
    cues = {}
    for kind, ms in con.execute("select Kind, InMsec from djmdCue where ContentID = ? and rb_local_deleted = 0 "
                                "and Kind > 0", (cid,)):
        if kind in KIND_CUE:
            cues[KIND_CUE[kind]] = ms / 1000
    return Tema(str(cid), (art or "").strip(), (tit or "").strip(), Path(fp), bpm / 100, key or "",
                float(ln), beats, numero, cues)


@dataclass(frozen=True)
class Estructura:
    bombo: np.ndarray           # por compas, fraccion de tiempos con golpe de grave
    bajo: np.ndarray            # por compas, grave sostenido entre tiempos (0..1)
    bass_in: int                # primer compas con bombo y bajo llenos (en frase)
    fin_bombo: int              # compas donde termina la frase del ultimo bombo (exclusivo)
    breakdown: tuple[int, int] | None   # el tramo sin bombo mas largo en el medio (en frase)
    drop: int | None            # vuelta del bombo despues del breakdown (en frase)
    crudo: dict[str, int] = field(default_factory=dict)   # lo medido antes de llevarlo a frase

    def mix_out(self) -> int:
        """16 compases antes de que termine el bombo: donde empieza el ultimo tramo con bombo."""
        return max(self.bass_in, self.fin_bombo - 16)


def _frase_cercana(compas: int) -> int:
    """La frase mas cercana; a mitad de frase, la de antes.

    `round` de Python redondea al par: un drop en el 156 iba al 160 (cuatro compases despues del
    drop, Fogbows y Opus) y uno en el 132 al 128. El cue que llega antes deja escuchar venir el drop;
    el que llega tarde se lo pierde.
    """
    resto = compas % COMPASES_FRASE
    return compas - resto if resto <= COMPASES_FRASE // 2 else compas + COMPASES_FRASE - resto


def _a_frase(compas: int, hacia_abajo: bool = True) -> int:
    resto = compas % COMPASES_FRASE
    if resto == 0:
        return compas
    return compas - resto if hacia_abajo else compas + COMPASES_FRASE - resto


def _breakdown(bombo: np.ndarray, desde: int, hasta: int,
               bajo: np.ndarray | None = None) -> tuple[int, int] | None:
    """El tramo mas largo sin bombo entre `desde` y `hasta` (compases, sin llevar a frase).

    Sin bombo es menos de la mitad de los tiempos con golpe. Hasta PARCIALES_MAX compases seguidos
    con golpe en la mitad o mas, pero no en todos, quedan adentro si de los dos lados sigue sin
    bombo: son percusion grave suelta, no la vuelta del bombo. Partido en pedazos, el breakdown de
    Daedalu (88-120) perdia contra un hueco de 11 compases cerca del final; con 2 de tolerancia, el
    de Permission terminaba en el 80 y el bombo vuelve en el 88. Un compas lleno corta. Con dos del
    mismo largo gana el ultimo: un corte de 8 temprano no es el breakdown principal (Jodi Rush).

    Con `bajo`, un compas con bombo lleno pero sin bajo tambien cuenta como parcial: es un golpe del
    build, no la vuelta. En Nobody Knows el bombo pega solo en el 124 y el 128 y vuelve con el bajo
    en el 136; sin mirar el bajo el DROP caia en el 128.
    """
    mejor, inicio, fin, parciales = None, None, None, 0

    def cerrar() -> None:
        nonlocal mejor
        if inicio is not None and fin - inicio >= BREAKDOWN_MIN and (mejor is None or fin - inicio >= mejor[1] - mejor[0]):
            mejor = (inicio, fin)

    for c in range(desde, hasta):
        if bombo[c] < 0.5:
            inicio, fin, parciales = (c if inicio is None else inicio), c + 1, 0
        elif (bombo[c] < 0.75 or (bajo is not None and bajo[c] < UMBRAL_BAJO)) \
                and inicio is not None and parciales < PARCIALES_MAX:
            parciales += 1
        else:
            cerrar()
            inicio, fin, parciales = None, None, 0
    cerrar()
    return mejor


def _cargar_analisis(archivo: Path) -> np.ndarray:
    """El tema entero, mono a 22050: lo que mira la medida de estructura."""
    return librosa.load(str(archivo), sr=SR_ANALISIS, mono=True)[0]


def _por_compas(tema: Tema, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Bombo y bajo por compas sobre la grilla de Rekordbox: la parte cara de medir.

    Es lo unico que se guarda en el cache (`medir_cacheado`): todo lo que sale de aca (entrada
    del bajo, breakdown, drop) se vuelve a calcular cada vez, asi que cambiar un umbral o el
    detector de breakdown no deja nada viejo guardado."""
    grave = sosfilt(butter(4, [35, 130], "bandpass", fs=SR_ANALISIS, output="sos"), y)
    env = np.abs(grave)
    beats = tema.beats[tema.beats < len(y) / SR_ANALISIS - 0.6]
    numero = tema.numero[:len(beats)]
    # golpe: pico de grave en los 60 ms siguientes al tiempo; bajo: grave medio en el
    # tramo entre 35% y 85% del intervalo, donde el bombo ya se apago
    paso = np.median(np.diff(beats))
    golpe, entre = [], []
    for t in beats:
        i = int(t * SR_ANALISIS)
        golpe.append(env[i: i + int(0.06 * SR_ANALISIS)].max(initial=0))
        a, b = int((t + 0.35 * paso) * SR_ANALISIS), int((t + 0.85 * paso) * SR_ANALISIS)
        entre.append(np.sqrt(np.mean(grave[a:b] ** 2)) if b > a else 0)
    golpe, entre = np.array(golpe), np.array(entre)
    hay_golpe = golpe > UMBRAL_BOMBO * np.percentile(golpe, 90)
    nivel_bajo = np.clip(entre / (np.percentile(entre, 90) + 1e-9), 0, 1)
    inicios = np.where(numero == 1)[0]
    bombo = np.array([hay_golpe[i:i + 4].mean() for i in inicios])
    bajo = np.array([nivel_bajo[i:i + 4].mean() for i in inicios])
    return bombo, bajo


def _estructura(tema: Tema, bombo: np.ndarray, bajo: np.ndarray) -> Estructura:
    """Entrada del bajo, breakdown, drop y fin del bombo, desde lo medido por compas."""
    lleno = (bombo >= 0.75) & (bajo >= UMBRAL_BAJO)
    llenos = np.where(lleno)[0]
    if len(llenos) == 0:
        raise ValueError(f"{tema.titulo}: no se encontro ningun compas con bombo y bajo")
    bass_in = _a_frase(int(llenos[0]), hacia_abajo=False)
    ultimo = int(np.where(bombo >= 0.75)[0][-1])
    mejor = _breakdown(bombo, bass_in, ultimo, bajo)
    crudo = {"bass_in": int(llenos[0]), "ultimo_bombo": ultimo}
    if mejor:
        crudo.update(breakdown=mejor[0], drop=mejor[1])
        mejor = (_frase_cercana(mejor[0]), _frase_cercana(mejor[1]))
    fin = min(_a_frase(ultimo + 1, hacia_abajo=False), len(bombo))
    return Estructura(bombo, bajo, bass_in, fin, mejor, mejor[1] if mejor else None, crudo)


def medir(tema: Tema, audio: np.ndarray | None = None) -> Estructura:
    """Bombo y bajo por compas sobre la grilla de Rekordbox, y la estructura que sale de eso."""
    y = audio if audio is not None else _cargar_analisis(tema.archivo)
    return _estructura(tema, *_por_compas(tema, y))


# --- cache de la medida por compas ------------------------------------------------------------
# Medir es decodificar el tema entero y filtrar el grave: ~5 s por tema, y el render lo hacia en
# cada corrida (24 temas del 168 = 2 minutos antes de empezar a mezclar). Se guarda lo medido por
# compas, no la estructura, y vale mientras no cambie nada de lo que lo produce: el archivo (largo
# y fecha), la grilla (el DJ la corrige en Rekordbox) y el codigo que mide (su texto entra en la
# huella: tocar el filtro o las ventanas invalida todo sin acordarse de nada). La ruta no entra:
# un archivo que se mueve de carpeta (Inbox -> Nuevos, la mudanza de OneDrive) mide lo mismo.
CACHE_ESTRUCTURA = Path(__file__).resolve().parents[2] / "data" / "medidas" / "estructura_mezcla.json"


@lru_cache(maxsize=1)
def _version_medida() -> str:
    fuente = inspect.getsource(_por_compas) + inspect.getsource(_cargar_analisis)
    return hashlib.sha1((fuente + repr((SR_ANALISIS, UMBRAL_BOMBO))).encode("utf-8")).hexdigest()[:12]


def _huella(tema: Tema) -> str:
    st = tema.archivo.stat()
    h = hashlib.sha1(f"{st.st_size}|{st.st_mtime_ns}|{_version_medida()}".encode("utf-8"))
    h.update(np.ascontiguousarray(tema.beats, dtype=np.float64).tobytes())
    h.update(np.ascontiguousarray(tema.numero, dtype=np.int64).tobytes())
    return h.hexdigest()


def _leer_cache(cache: Path) -> dict:
    if not cache.exists():
        return {}
    try:
        tabla = json.loads(cache.read_text(encoding="utf-8"))
        return tabla if isinstance(tabla, dict) else {}
    except (OSError, ValueError) as e:
        # un cache roto no frena un render: se mide de nuevo y se reescribe sano
        warnings.warn(f"{cache.name} no se pudo leer ({e}); se vuelve a medir")
        return {}


def _estructura_guardada(tema: Tema, tabla: dict) -> Estructura | None:
    fila = tabla.get(tema.content_id)
    if not isinstance(fila, dict) or fila.get("huella") != _huella(tema):
        return None
    return _estructura(tema, np.array(fila["bombo"], dtype=np.float64), np.array(fila["bajo"], dtype=np.float64))


def _guardar(cache: Path, tema: Tema, bombo: np.ndarray, bajo: np.ndarray) -> None:
    """Agrega el tema al cache. Se relee antes de escribir (otra corrida pudo agregar temas) y se
    escribe aparte y se reemplaza: un corte a mitad no deja el archivo por la mitad. Un tema por
    linea, para que el diff diga que temas cambiaron. Los valores van con todos sus decimales: el
    bajo se compara contra 0.35 y redondearlo podria mover un compas."""
    tabla = _leer_cache(cache)
    tabla[tema.content_id] = {"huella": _huella(tema), "tema": f"{tema.artista} - {tema.titulo}",
                              "bombo": bombo.tolist(), "bajo": bajo.tolist()}
    lineas = [f"{json.dumps(cid)}: {json.dumps(fila, ensure_ascii=False)}" for cid, fila in sorted(tabla.items())]
    texto = "{\n" + ",\n".join(lineas) + "\n}\n"
    temporal = cache.with_name(f"{cache.name}.{os.getpid()}.tmp")
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        temporal.write_bytes(texto.encode("utf-8"))
        os.replace(temporal, cache)
    except OSError as e:
        # Windows no deja reemplazar un archivo que otro proceso tiene abierto: se pierde el
        # cache de este tema, no el render
        warnings.warn(f"no se pudo guardar {cache.name} ({e}); la proxima vez se vuelve a medir")
        temporal.unlink(missing_ok=True)


def medir_cacheado(tema: Tema, cache: Path = CACHE_ESTRUCTURA) -> Estructura:
    """Lo mismo que `medir(tema)`, sin volver a medir si el tema ya se midio tal como esta."""
    guardada = _estructura_guardada(tema, _leer_cache(cache))
    if guardada is not None:
        return guardada
    bombo, bajo = _por_compas(tema, _cargar_analisis(tema.archivo))
    _guardar(cache, tema, bombo, bajo)
    return _estructura(tema, bombo, bajo)


def en_compases(tema: Tema, segundos: float) -> float:
    """Posicion en compases (fraccionaria) de un tiempo del tema."""
    c = tema.compases
    return float(np.interp(segundos, c, np.arange(len(c))))
