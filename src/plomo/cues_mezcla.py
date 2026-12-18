"""Los cues de un tema puestos con la misma estructura que usa la mezcla.

POR QUE
-------
"Los cues que estamos poniendo, tienen que ser con la misma tecnica que mezclamos los sets no?" y,
de las dos opciones, "1 como el que mezcla que lo veo joya cada vez que escucho" (el DJ, 2026-10-27).
Medido en el 159 y el 157 ese dia: el Mix-IN coincidia siempre, pero 62 a 82% de los Mix-OUT caian
fuera de frase y un tercio de los breakdowns estaba a 8 compases o mas de donde mezcla el motor.
`cue_engine.analyze_track` cuenta compases desde el segundo 0 a BPM fijo, sin la grilla de
Rekordbox; `mezcla.medir` mide compas por compas SOBRE la grilla y lleva todo a frase. Aca los
cues salen de `medir`, asi el CDJ y la mezcla miran los mismos puntos.

Se escribe con el mismo layout (`cue_engine.layout_v9`, `apply_cues_v8_direct`): cambia donde
caen los cues, no cuales son.

CACHE
-----
Medir es decodificar el tema entero: `recuear.py 168 --receta --con-pool --dry` tardaba 66 s para
78 temas que daban todos "igual" (2026-12-18), y pasar_a_rekordbox lo corre dos veces. Lo medido
por compas se guarda: bombo y bajo en el cache de la mezcla (`mezcla.CACHE_ESTRUCTURA`, que asi
comparten los renders, duracion_set y revisar_set) y los medios en `CACHE_MEDIOS`. La huella es la
de la mezcla (tamano y fecha del audio, la grilla leida del ANLZ y el texto del codigo que mide)
mas el texto de `medios_por_compas`: un tema reanalizado, una grilla corregida o un filtro tocado
se vuelven a medir solos. Los cues se calculan siempre de nuevo desde lo guardado.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np

from plomo.cue_engine import CueAnalysis, _bar_medio, layout_v9
from plomo.mezcla import CACHE_ESTRUCTURA, Estructura

# los comentarios que escribe el engine; cualquier otro cue lo puso el DJ a mano
NOMBRES_DEL_ENGINE = frozenset(m.nombre for m in layout_v9(CueAnalysis(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)))

CACHE_MEDIOS = Path(__file__).resolve().parents[2] / "data" / "medidas" / "medios_cues.json"


def _t(compases: np.ndarray, compas: int) -> float:
    return float(compases[min(max(compas, 0), len(compases) - 1)])


def cues_de_estructura(compases: np.ndarray, e: Estructura, medios: np.ndarray | None = None) -> CueAnalysis:
    """Los segundos de cada cue, desde los compases que mide la mezcla sobre la grilla.

    `compases`: el tiempo de cada primer tiempo de compas (Tema.compases).
    `medios`: energia de medios por compas, para el Medio; sin ella no se pone.
    """
    inicio_tramo = e.drop if e.drop is not None else (e.breakdown[1] if e.breakdown else None)
    medio = None
    if medios is not None and inicio_tramo is not None:
        bar = _bar_medio(inicio_tramo, e.mix_out(), medios)
        medio = _t(compases, bar) if bar is not None else None
    return CueAnalysis(
        first_beat=_t(compases, 0),
        bass_in=_t(compases, e.bass_in),
        breakdown=_t(compases, e.breakdown[0]) if e.breakdown else None,
        drop=_t(compases, e.drop) if e.drop is not None else None,
        drop_mid=medio,
        outro=_t(compases, e.mix_out()),
    )


def medios_por_compas(y: np.ndarray, sr: int, compases: np.ndarray) -> np.ndarray:
    """RMS de 300 Hz a 3 kHz por compas de la grilla: el respiro que busca el Medio."""
    from scipy.signal import butter, sosfilt
    m = sosfilt(butter(4, [300, 3000], "bandpass", fs=sr, output="sos"), y)
    bordes = [int(t * sr) for t in compases] + [len(m)]
    return np.array([np.sqrt(np.mean(m[a:b] ** 2)) if b > a else 0.0 for a, b in zip(bordes[:-1], bordes[1:])])


# --- cache --------------------------------------------------------------------------------------

_LEIDAS: dict[str, tuple[tuple[int, int], dict]] = {}


def _tabla(cache: Path) -> dict:
    """El cache leido, sin volver a parsearlo mientras el archivo no cambie (un recueo lo consulta
    una vez por tema). Si otro proceso lo reescribe, cambian la fecha o el tamano y se relee."""
    from plomo.mezcla import _leer_cache
    try:
        st = cache.stat()
    except OSError:
        return {}
    firma = (st.st_mtime_ns, st.st_size)
    guardada = _LEIDAS.get(str(cache))
    if guardada and guardada[0] == firma:
        return guardada[1]
    tabla = _leer_cache(cache)
    _LEIDAS[str(cache)] = (firma, tabla)
    return tabla


@lru_cache(maxsize=1)
def _version_medios() -> str:
    return hashlib.sha1(inspect.getsource(medios_por_compas).encode("utf-8")).hexdigest()[:12]


def _huella_medios(tema) -> str:
    """La huella de la mezcla (audio, grilla, codigo que carga y mide) mas el codigo de los medios."""
    from plomo.mezcla import _huella
    return hashlib.sha1(f"{_huella(tema)}|{_version_medios()}".encode("utf-8")).hexdigest()


def _medios_guardados(tema, tabla: dict) -> np.ndarray | None:
    fila = tabla.get(tema.content_id)
    if not isinstance(fila, dict) or fila.get("huella") != _huella_medios(tema):
        return None
    return np.array(fila["medios"], dtype=np.float64)


def _guardar_medios(cache: Path, tema, medios: np.ndarray) -> None:
    """Como `mezcla._guardar`: se relee antes de escribir, un tema por linea, todos los decimales,
    y se escribe aparte y se reemplaza. Si no se puede (otro proceso lo tiene abierto), se avisa
    y la proxima vez se vuelve a medir."""
    from plomo.mezcla import _leer_cache
    tabla = {**_leer_cache(cache), tema.content_id: {
        "huella": _huella_medios(tema), "tema": f"{tema.artista} - {tema.titulo}", "medios": medios.tolist()}}
    lineas = [f"{json.dumps(cid)}: {json.dumps(fila, ensure_ascii=False)}" for cid, fila in sorted(tabla.items())]
    temporal = cache.with_name(f"{cache.name}.{os.getpid()}.tmp")
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        temporal.write_bytes(("{\n" + ",\n".join(lineas) + "\n}\n").encode("utf-8"))
        os.replace(temporal, cache)
    except OSError as e:
        warnings.warn(f"no se pudo guardar {cache.name} ({e}); la proxima vez se vuelve a medir")
        temporal.unlink(missing_ok=True)


def medir_para_cues(tema, cache_estructura: Path = CACHE_ESTRUCTURA,
                    cache_medios: Path = CACHE_MEDIOS) -> tuple[Estructura, np.ndarray]:
    """La estructura y los medios por compas del tema; lee el audio solo si falta alguno.

    Lo que se mide se guarda ANTES de calcular la estructura: un tema sin bombo (ValueError) no
    vuelve a decodificarse en cada corrida, falla enseguida desde el cache.
    """
    from plomo.mezcla import SR_ANALISIS, _cargar_analisis, _estructura, _estructura_guardada, _guardar, _por_compas
    guardada = _estructura_guardada(tema, _tabla(cache_estructura))
    medios = _medios_guardados(tema, _tabla(cache_medios))
    if guardada is not None and medios is not None:
        return guardada, medios
    y = _cargar_analisis(tema.archivo)
    bombo_bajo = None
    if guardada is None:
        bombo_bajo = _por_compas(tema, y)
        _guardar(cache_estructura, tema, *bombo_bajo)
    if medios is None:
        medios = medios_por_compas(y, SR_ANALISIS, tema.compases)
        _guardar_medios(cache_medios, tema, medios)
    return (guardada if guardada is not None else _estructura(tema, *bombo_bajo)), medios


def analizar(tema, cache_estructura: Path = CACHE_ESTRUCTURA, cache_medios: Path = CACHE_MEDIOS) -> CueAnalysis:
    """Mide el tema como la mezcla y devuelve sus cues. `tema` es un mezcla.Tema."""
    e, medios = medir_para_cues(tema, cache_estructura, cache_medios)
    return cues_de_estructura(tema.compases, e, medios)


def cues_a_mano(con, content_id: str) -> list[str]:
    """Los cues vivos del tema que no escribio el engine: los puso el DJ y no se pisan."""
    filas = con.execute("SELECT Comment, InMsec FROM djmdCue WHERE ContentID=? AND rb_local_deleted=0",
                        (str(content_id),)).fetchall()
    return [f"{c or '(sin nombre)'} @ {ms / 1000:.1f}s" for c, ms in filas if (c or "") not in NOMBRES_DEL_ENGINE]
