"""
Juez de los pros v2 (2026-12-18): un orden de temas contra ventanas reales de sets.

Mide como se mueve la key (quieta, un paso, dos, tres o mas, la escalera mas larga en una
direccion) y el BPM, y compara cada medida con el p10-p90 de las ventanas de hasta 18 temas
CONSECUTIVOS de dos referencias:

  pros   data/setlists. Key y BPM de Rekordbox (data/pool.json, cruzado por
         plomo.matching.clave) cuando el tema esta en la biblioteca; si no, los de la tienda.
         Muzpa da el modo paralelo en 14 de 75 temas que se pudieron cruzar (19%), y simulado
         sobre los pases con key de Rekordbox eso sube "tres o mas" de 34% a 46%: lo que queda
         con key de tienda tiene ese sesgo y no hay como corregirlo tema por tema.
  el DJ  lo que toco: djmdHistory (solo lectura) y las tandas del pen que Rekordbox todavia
         no importo (data/tandas_pen/).

Simon Vuarambon va aparte y solo informa.

Que cambio en la v2 y por que:
- La v1 daba FUERA si UNA de las siete medidas salia de su p10-p90. Contra las ventanas reales
  de los pros (cada una contra las de los otros setlists) eso marcaba FUERA al 58% (n=536): un
  juez que rechaza a la mayoria de los sets reales no juzga, y por eso daba FUERA al 150 y al
  159. Ahora cada referencia se calibra con sus propias ventanas: un set queda fuera de una
  referencia si tiene tantas medidas fuera como menos del 10% de sus ventanas reales (la misma
  convencion del p10-p90).
- FUERA es fuera de los pros Y fuera de lo que toca el DJ. Fuera de una sola es un dato.
- Informa, no bloquea. Al lado van los controles (data/juez_controles.json): el 150, el 159 y
  el 168 v24, que el DJ toco y le gustan.

Cuanto ve (medido el 2026-12-18): de 300 sets al azar del pool da FUERA el 14%, y de 300 ordenes
al azar del 168 el 0%. El 168 en escalera queda fuera de UNA sola referencia (ordenado: fuera de
lo que toca el DJ; +1 en cada paso: fuera de los pros). OK quiere decir "no se distingue de los
pros ni de lo que tocas", no "esta bien armado": la key de los pros se mueve casi como al azar
(36% de saltos de 3 o mas) y estas medidas no separan un orden con criterio de uno sin criterio.
La v1 "cazaba" mas porque rechazaba a casi todo, sets reales incluidos.

Tests: tests/test_juez_pros.py.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import numpy as np

from plomo.camelot import distance, from_musical, parse
from plomo.matching import clave

RAIZ = Path(__file__).resolve().parents[2]
DATA = RAIZ / "data"
SETLISTS = DATA / "setlists"
TANDAS_PEN = DATA / "tandas_pen"
CONTROLES = DATA / "juez_controles.json"
LARGO_VENTANA = 18
MINIMO_VENTANA = 8
INFORMATIVAS = {"bpm_sube"}  # el set sube a proposito: se muestra, no decide
BPM_MIN, BPM_MAX = 105.0, 135.0  # afuera es un error de carga (122122) o half/double time
ALFA = 0.10  # fuera de una referencia: mas raro que 9 de cada 10 de sus ventanas reales
PROS, DJ, SIMON = "pros", "el DJ (sus tandas)", "Simon Vuarambon"


@dataclass(frozen=True)
class Fila:
    medida: str
    valor: float
    p10: float
    mediana: float
    p90: float
    ok: bool


@dataclass(frozen=True)
class Ventana:
    origen: str                # setlist o tanda: al calibrar se deja afuera su propio origen
    medidas: Mapping[str, float]
    fuente: str                # "rekordbox", "tienda" o "mezcla"


@dataclass(frozen=True)
class Referencia:
    nombre: str
    ventanas: tuple[Ventana, ...]
    rarezas: tuple[int, ...]   # medidas fuera de cada ventana real contra los otros origenes

    def fuentes(self) -> dict[str, int]:
        return dict(Counter(v.fuente for v in self.ventanas))

    def p(self, n_fuera: int) -> float:
        """Fraccion de ventanas reales con tantas o mas medidas fuera que n_fuera."""
        if not self.rarezas:
            return 1.0
        return sum(r >= n_fuera for r in self.rarezas) / len(self.rarezas)


@dataclass(frozen=True)
class Referencias:
    por_nombre: Mapping[str, Referencia]
    sin_dj: str | None = None  # por que faltan las tandas del DJ, si faltan


@dataclass(frozen=True)
class Juicio:
    referencia: str
    filas: tuple[Fila, ...]
    p: float

    @property
    def medidas_fuera(self) -> list[str]:
        return [f.medida for f in self.filas if not f.ok]

    @property
    def dentro(self) -> bool:
        return self.p >= ALFA


@dataclass(frozen=True)
class Veredicto:
    juicios: Mapping[str, Juicio]
    sin_dj: str | None = None

    @property
    def pros(self) -> Juicio:
        return self.juicios[PROS]

    @property
    def dj(self) -> Juicio | None:
        return self.juicios.get(DJ)

    @property
    def fuera(self) -> bool:
        """FUERA solo si cae fuera de los pros Y fuera de lo que toca el DJ."""
        return not self.pros.dentro and self.dj is not None and not self.dj.dentro

    @property
    def ok(self) -> bool:
        return self.pros.dentro and self.dj is not None and self.dj.dentro

    @property
    def texto(self) -> str:
        if self.dj is None:
            lado = "dentro de los pros" if self.pros.dentro else "fuera de los pros"
            return f"{lado} (sin tus tandas para comparar: {self.sin_dj})"
        if self.fuera:
            return "FUERA (de los pros y de lo que tocas)"
        if self.ok:
            return "OK"
        if self.pros.dentro:
            return "dentro de los pros, fuera de lo que tocas"
        return "fuera de los pros, dentro de lo que tocas"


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


def bpm_valido(b: object) -> float | None:
    """El BPM si es un numero creible para el genero; None si no (122122, 74, vacio)."""
    try:
        x = float(b)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return x if BPM_MIN <= x <= BPM_MAX else None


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


# -- ventanas -------------------------------------------------------------------------------
def indice_biblioteca(data: Path = DATA) -> dict[str, dict]:
    """{clave(artista, titulo): tema} de pool.json y pool_sin_energia.json."""
    from plomo.pool import por_id
    indice: dict[str, dict] = {}
    for t in por_id(data).values():
        indice.setdefault(clave(t.get("artist") or "", t.get("title") or ""), t)
    return indice


def en_biblioteca(t: dict, indice: Mapping[str, dict]) -> dict | None:
    """El tema de la biblioteca que es este tema de un setlist (por nombre con remixer)."""
    p = indice.get(clave(t.get("artist") or "", t.get("title") or ""))
    completo = t.get("muzpa_fullname") or ""
    if p is None and " - " in completo:
        artista, titulo = completo.split(" - ", 1)
        p = indice.get(clave(artista, titulo))
    return p


def pistas_setlist(tracks: list[dict], indice: Mapping[str, dict]) -> list[dict]:
    """pos, key, bpm y de donde salieron: Rekordbox si el tema esta en la biblioteca, si no la
    tienda. Un tema sin key o sin BPM creible no entra (y corta la ventana: es un hueco)."""
    out = []
    for t in sorted(tracks, key=lambda x: x["pos"]):
        p = None if t.get("es_id") else en_biblioteca(t, indice)
        k, b, fuente = (camelot(p.get("key")), bpm_valido(p.get("bpm")), "rekordbox") if p else (None, None, "")
        if not (k and b):
            k, b, fuente = camelot(t.get("key")), bpm_valido(t.get("bpm")), "tienda"
        if k and b:
            out.append({"pos": t["pos"], "key": k, "bpm": b, "fuente": fuente})
    return out


def cortar(pistas: list[dict], largo: int = LARGO_VENTANA) -> list[list[dict]]:
    """Ventanas de temas en posiciones CONSECUTIVAS: un hueco no es una transicion."""
    out = []
    for i in range(len(pistas)):
        v = [pistas[i]]
        for t in pistas[i + 1:]:
            if len(v) == largo or t["pos"] != v[-1]["pos"] + 1:
                break
            v.append(t)
        if len(v) >= MINIMO_VENTANA:
            out.append(v)
    return out


def _ventana(origen: str, v: list[dict]) -> Ventana:
    fuentes = {t["fuente"] for t in v}
    fuente = next(iter(fuentes)) if len(fuentes) == 1 else "mezcla"
    return Ventana(origen, MappingProxyType(medidas([t["key"] for t in v], [t["bpm"] for t in v])), fuente)


def ventanas_pros(filtro: str | None = None, carpeta: Path = SETLISTS,
                  indice: Mapping[str, dict] | None = None) -> list[Ventana]:
    """Ventanas de los setlists de orden confiable (filtro: parte del nombre del archivo)."""
    indice = indice_biblioteca() if indice is None else indice
    out: list[Ventana] = []
    for f in sorted(Path(carpeta).glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("orden_confiable", True) or (filtro and filtro not in f.name):
            continue
        out += [_ventana(f.name, v) for v in cortar(pistas_setlist(d["tracks"], indice))]
    return out


def leer_historial() -> dict[str, list[dict]]:
    """{HistoryID: [{id, key, bpm}]} de djmdSongHistory en orden, solo lectura (mode=ro)."""
    import sqlcipher3
    from plomo import config
    ruta = str(config.REKORDBOX_DB_PATH).replace("\\", "/")
    con = sqlcipher3.connect(f"file:{ruta}?mode=ro", uri=True)
    try:
        con.execute(f"PRAGMA key='{config.SQLCIPHER_KEY}'")
        con.execute("PRAGMA cipher_compatibility=4")
        filas = con.execute("""SELECT sh.HistoryID, sh.ContentID, k.ScaleName, c.BPM FROM djmdSongHistory sh
                               JOIN djmdContent c ON c.ID=sh.ContentID LEFT JOIN djmdKey k ON k.ID=c.KeyID
                               WHERE sh.rb_local_deleted=0 ORDER BY sh.HistoryID, sh.TrackNo""").fetchall()
    finally:
        con.close()
    tandas: dict[str, list[dict]] = defaultdict(list)
    for h, cid, k, b in filas:
        tandas[str(h)].append({"id": str(cid), "key": camelot(k) if k and parse(k) else None,
                               "bpm": bpm_valido((b or 0) / 100)})
    return dict(tandas)


def tandas_pen(ya: Mapping[str, list[dict]], pool: Mapping[str, dict],
               carpeta: Path = TANDAS_PEN) -> dict[str, list[dict]]:
    """Las tandas del CDJ que no estan ya en el historial (Rekordbox las importa al abrir con el
    pen, y el 2026-12-03 no lo habia hecho). Las ya importadas se reconocen por la secuencia."""
    vistas = [f",{','.join(x['id'] for x in v)}," for v in ya.values()]
    out: dict[str, list[dict]] = {}
    for f in sorted(Path(carpeta).glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for i, h in enumerate(d.get("historias", []), 1):
            ids = [str(t.get("content_id") or "") for t in h.get("temas", [])]
            firma = f",{','.join(x for x in ids if x)},"
            if firma == ",," or any(firma in s for s in vistas):
                continue
            out[f"{f.stem}#{i}"] = [{"id": x, "key": camelot((pool.get(x) or {}).get("key")),
                                     "bpm": bpm_valido((pool.get(x) or {}).get("bpm"))} for x in ids]
    return out


def ventanas_dj(historial: Mapping[str, list[dict]] | None = None, pool: Mapping[str, dict] | None = None,
                carpeta_pen: Path = TANDAS_PEN) -> list[Ventana]:
    """Ventanas de lo que el DJ toco de verdad: el historial y las tandas del pen sin importar."""
    from plomo.pool import por_id
    historial = leer_historial() if historial is None else historial
    pool = por_id() if pool is None else pool
    tandas = {**historial, **tandas_pen(historial, pool, carpeta_pen)}
    out: list[Ventana] = []
    for origen, v in tandas.items():
        pistas = [{"pos": i, "key": x["key"], "bpm": x["bpm"], "fuente": "rekordbox"}
                  for i, x in enumerate(v) if x["key"] and x["bpm"]]
        out += [_ventana(origen, w) for w in cortar(pistas)]
    return out


# -- calibracion y juicio ---------------------------------------------------------------------
def _matriz(ms: list[Mapping[str, float]], deciden: list[str]) -> np.ndarray:
    return np.array([[m[k] for k in deciden] for m in ms], dtype=float).reshape(len(ms), len(deciden))


def rarezas(ventanas: list[Ventana]) -> tuple[int, ...]:
    """Cuantas medidas que deciden quedan fuera del p10-p90 en cada ventana real, contra las
    ventanas de los OTROS origenes. Las de su mismo set se solapan con ella: con ellas adentro
    cada ventana se pareceria a si misma y el juez saldria mas blando de lo que es."""
    if not ventanas:
        return ()
    deciden = [k for k in ventanas[0].medidas if k not in INFORMATIVAS]
    m = _matriz([v.medidas for v in ventanas], deciden)
    origen = np.array([v.origen for v in ventanas])
    if len(set(origen)) < 2:
        return ()
    out = np.zeros(len(ventanas), dtype=int)
    for o in set(origen):
        propio = origen == o
        lo, hi = np.percentile(m[~propio], 10, axis=0), np.percentile(m[~propio], 90, axis=0)
        out[propio] = ((m[propio] < lo - 1e-9) | (m[propio] > hi + 1e-9)).sum(axis=1)
    return tuple(int(x) for x in out)


def referencia(nombre: str, ventanas: list[Ventana]) -> Referencia:
    return Referencia(nombre, tuple(ventanas), rarezas(ventanas))


def comparar(nuestras: Mapping[str, float], refs: list[Mapping[str, float]]) -> list[Fila]:
    filas = []
    for k, val in nuestras.items():
        arr = np.array([w[k] for w in refs])
        lo, hi = float(np.percentile(arr, 10)), float(np.percentile(arr, 90))
        ok = k in INFORMATIVAS or lo - 1e-9 <= val <= hi + 1e-9
        filas.append(Fila(k, float(val), lo, float(np.median(arr)), hi, ok))
    return filas


@lru_cache(maxsize=2)
def referencias(con_dj: bool = True) -> Referencias:
    """Las referencias cargadas una vez por proceso: cambiar_tema juzga varios sets y los tres
    controles contra las mismas, y cargarlas es lo unico que tarda."""
    indice = indice_biblioteca()
    crudas = {PROS: ventanas_pros(indice=indice), SIMON: ventanas_pros("simon-vuarambon", indice=indice)}
    sin_dj = None
    if con_dj:
        try:
            crudas[DJ] = ventanas_dj()
        except Exception as e:  # sin la base no hay tandas: se dice, no se inventa
            sin_dj = f"no se pudo leer el historial ({type(e).__name__}: {e})"
    else:
        sin_dj = "no se pidieron"
    refs = {n: referencia(n, w) for n, w in crudas.items() if w}
    return Referencias(MappingProxyType(refs), sin_dj)


def juzgar_contra(nuestras: Mapping[str, float], ref: Referencia) -> Juicio:
    filas = tuple(comparar(nuestras, [v.medidas for v in ref.ventanas]))
    return Juicio(ref.nombre, filas, ref.p(sum(not f.ok for f in filas)))


def juzgar(keys: list[str], bpms: list[float], con_dj: bool = True,
           refs: Referencias | None = None) -> Veredicto:
    """El veredicto de un orden contra los pros, lo que toca el DJ y Simon (que solo informa)."""
    refs = referencias(con_dj) if refs is None else refs
    nuestras = medidas(keys, bpms)
    juicios = {n: juzgar_contra(nuestras, r) for n, r in refs.por_nombre.items()}
    return Veredicto(MappingProxyType(juicios), refs.sin_dj)


def resumen(v: Veredicto) -> str:
    """Una linea: el veredicto y, por referencia, que medidas quedaron fuera y que tan raro es."""
    partes = []
    for nombre in (PROS, DJ):
        j = v.juicios.get(nombre)
        if j is None:
            continue
        fuera = ", ".join(f"{f.medida} {f.valor:.2f}" for f in j.filas if not f.ok)
        etiqueta = "pros" if nombre == PROS else "tus tandas"
        partes.append(f"{etiqueta}: {fuera}; {j.p:.0%} de sus ventanas igual o mas raras" if fuera
                      else f"{etiqueta}: nada fuera")
    return f"{v.texto} ({' | '.join(partes)})"


def controles(ruta: Path = CONTROLES) -> dict[str, dict]:
    """Los ordenes congelados que el DJ toco y le gustan: {nombre: {keys, bpms, ...}}."""
    return json.loads(Path(ruta).read_text(encoding="utf-8"))["controles"]


@lru_cache(maxsize=1)
def juzgar_controles() -> Mapping[str, Veredicto]:
    """Los controles contra las mismas referencias del proceso: cuestan milisegundos."""
    refs = referencias(True)
    return MappingProxyType({n: juzgar(c["keys"], c["bpms"], refs=refs) for n, c in controles().items()})
