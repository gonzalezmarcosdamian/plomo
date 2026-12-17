"""
Juez de los pros: un orden de temas contra ventanas reales de setlists de otros DJs.

Mide como se mueve la key (quieta, un paso, dos, tres o mas, la escalera mas larga en
una direccion) y el BPM, y compara cada medida con el rango p10-p90 de las ventanas de
18 temas de data/setlists (los pros), de Simon Vuarambon aparte y de las tandas del
propio DJ en djmdHistory. El veredicto lo dan solo los pros; lo demas informa.

Vivia como script suelto en una carpeta temporal y se copiaba en cada vuelta
(2026-12-16). Ahora es esto, con tests (tests/test_juez_pros.py).
"""
from __future__ import annotations

import glob
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from plomo.camelot import distance, from_musical, parse

RAIZ = Path(__file__).resolve().parents[2]
SETLISTS = RAIZ / "data" / "setlists"
LARGO_VENTANA = 18
MINIMO_VENTANA = 8
INFORMATIVAS = {"bpm_sube"}  # el set sube a proposito: se muestra, no decide


@dataclass(frozen=True)
class Fila:
    medida: str
    valor: float
    p10: float
    mediana: float
    p90: float
    ok: bool


def camelot(k: str | None) -> str | None:
    """'9A' o una key musical ('F#m') a Camelot; None si no se entiende."""
    if not k:
        return None
    if parse(k):
        return k.upper()
    try:
        return from_musical(k)
    except Exception:
        return None


def _direccion(a: str, b: str) -> int:
    d = (int(b[:-1]) - int(a[:-1])) % 12
    return 0 if d == 0 else (1 if d <= 6 else -1)


def medidas(keys: list[str], bpms: list[float]) -> dict[str, float]:
    """Las medidas de un orden (keys en Camelot, uno por tema)."""
    pasos = [distance(a, b) for a, b in zip(keys, keys[1:])]
    n = len(pasos)
    racha = mejor = 0
    d0 = None
    for a, b in zip(keys, keys[1:]):
        d = _direccion(a, b)
        if d != 0 and d == d0:
            racha += 1
        elif d != 0:
            racha = 1
        else:
            racha = 0
        d0 = d if d != 0 else d0
        mejor = max(mejor, racha)
    saltos = [abs(a - b) for a, b in zip(bpms, bpms[1:])]
    return {"quieta": sum(p == 0 for p in pasos) / n, "un_paso": sum(p == 1 for p in pasos) / n,
            "dos": sum(p == 2 for p in pasos) / n, "tres_o_mas": sum(p >= 3 for p in pasos) / n,
            "escalera": mejor, "bpm_salto>2": sum(x > 2 for x in saltos) / n,
            "bpm_recorrido": max(bpms) - min(bpms), "bpm_sube": bpms[-1] - bpms[0]}


def ventanas(filtro: str | None = None, largo: int = LARGO_VENTANA, carpeta: Path = SETLISTS) -> list[dict]:
    """Medidas de cada ventana de temas consecutivos de los setlists (orden confiable, con key y BPM)."""
    out = []
    for f in sorted(glob.glob(str(carpeta / "*.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        if not d.get("orden_confiable", True) or (filtro and filtro not in Path(f).name):
            continue
        ts = [dict(t, key=camelot(t.get("key"))) for t in d["tracks"] if t.get("bpm")]
        ts = [t for t in ts if t["key"]]
        for i in range(len(ts)):
            v = [ts[i]]
            for t in ts[i + 1:]:
                if t["pos"] != v[-1]["pos"] + 1:
                    break
                v.append(t)
                if len(v) == largo:
                    break
            if len(v) >= MINIMO_VENTANA:
                out.append(medidas([t["key"] for t in v], [float(t["bpm"]) for t in v]))
    return out


def tandas_dj(largo: int = LARGO_VENTANA) -> list[dict]:
    """Ventanas de lo que el DJ toco de verdad (djmdHistory, solo lectura)."""
    import sqlcipher3
    from plomo import config
    ruta = str(config.REKORDBOX_DB_PATH).replace("\\", "/")
    con = sqlcipher3.connect(f"file:{ruta}?mode=ro", uri=True)
    con.execute(f"PRAGMA key='{config.SQLCIPHER_KEY}'")
    con.execute("PRAGMA cipher_compatibility=4")
    filas = con.execute("""SELECT sh.HistoryID, sh.TrackNo, k.ScaleName, c.BPM FROM djmdSongHistory sh
                           JOIN djmdContent c ON c.ID=sh.ContentID LEFT JOIN djmdKey k ON k.ID=c.KeyID
                           WHERE sh.rb_local_deleted=0 ORDER BY sh.HistoryID, sh.TrackNo""").fetchall()
    tandas = defaultdict(list)
    for h, _, k, b in filas:
        if k and parse(k) and b:
            tandas[h].append((k.upper(), b / 100))
    out = []
    for v in tandas.values():
        for i in range(0, max(1, len(v) - 7), 4):
            w = v[i:i + largo]
            if len(w) >= MINIMO_VENTANA:
                out.append(medidas([x[0] for x in w], [x[1] for x in w]))
    return out


def comparar(nuestras: dict[str, float], refs: list[dict]) -> list[Fila]:
    filas = []
    for k, val in nuestras.items():
        arr = np.array([w[k] for w in refs])
        lo, hi = float(np.percentile(arr, 10)), float(np.percentile(arr, 90))
        ok = k in INFORMATIVAS or lo - 1e-9 <= val <= hi + 1e-9
        filas.append(Fila(k, float(val), lo, float(np.median(arr)), hi, ok))
    return filas


def juzgar(keys: list[str], bpms: list[float], con_dj: bool = True) -> tuple[bool, dict[str, list[Fila]]]:
    """(dentro de los pros?, tablas por referencia). Solo los pros deciden."""
    nuestras = medidas(keys, bpms)
    refs = {"pros": ventanas(), "Simon Vuarambon": ventanas("simon-vuarambon")}
    if con_dj:
        refs["el DJ (sus tandas)"] = tandas_dj()
    tablas = {nombre: comparar(nuestras, w) for nombre, w in refs.items()}
    return all(f.ok for f in tablas["pros"]), tablas
