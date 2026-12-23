"""
El control mecanico de un set antes de pasarlo a Rekordbox (o de mostrarselo al revisor).

POR QUE
-------
El revisor (.claude/agents/revisor.md) bloqueo 6 de las ultimas 8 compuertas. En las 6 habia texto
viejo que no coincidia con la receta (el nombre, `_nota`, `_pool.como_se_lee`, la hoja del arbol, un
texto en presente sobre un tema que ya habia salido) y en 3 faltaba renderizar un pase o un cruce.
Las dos cosas se leen con un programa; el revisor gasta su vuelta en lo que no se mide.

QUE MIRA
--------
1. Pases sin escuchar: cada par seguido de los sets, de las ramas, caminos y puentes del arbol, del
   camino paralelo del pool, y los cruces de cada tema del pool que tiene lugar (con el tema de antes
   y el de despues del set), que no esten en data/medidas/pases.json. Ese registro lo escribe
   mezclar.py (y mezclar_lista.py) en cada render. Un pase que sono seguido en el CDJ
   (data/tandas_pen) se lista aparte y no corta: el DJ ya lo escucho.
   Los cruces del pool son un aviso y no cortan (eran 66 en el 168 y el DJ elige del pool en el
   momento), salvo los de un lugar que cambio desde el ultimo render: uno cuyo pase de entrada o de
   salida en el set todavia no se escucho (ni render ni CDJ). Ahi el set cambio alrededor del lugar
   y los cruces son nuevos. Los pases para renderizar: scripts/renderizar_pases.py.
2. Textos viejos (plomo.textos_set): `name`, la entrada mas nueva de `_nota`, `_pool.como_se_lee`,
   `_opciones`, el `origen`, el `pendiente` y los `rol` del arbol, y la hoja docs/sets/<arbol>*.md.
3. La ultima entrada de docs/BITACORA.md que nombra cada set: version, cantidad de temas, duracion.
4. Ids no numericos o muertos (pasar_a_rekordbox.chequear_ids).

USO
---
    python scripts/revisar_set.py 168 169 --arbol navidad --pool 168
    python scripts/revisar_set.py 168 169 --arbol navidad --pool 168 --git e900d7b   # como estaba ahi
    python scripts/revisar_set.py --sembrar      # suma al registro los renders de postproduction/mixes

Sale con 0 si no hay nada, 1 si hay hallazgos (o algo que no se pudo chequear), 2 si el uso esta mal.
Solo lee master.db (mode=ro). --sembrar escribe data/medidas/pases.json y nada mas.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import re
import subprocess
import sys
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

from plomo import pases as registro  # noqa: E402
from plomo import textos_set as T  # noqa: E402
from plomo.lugares import desplegar, mapa_lugares, problemas_de_opciones, version_de  # noqa: E402

TARGETS = "data/set_targets"
ARBOLES = "data/arboles"
MIXES = RAIZ / "postproduction" / "mixes"
TANDAS = RAIZ / "data" / "tandas_pen"
_SECCION_PASADA = re.compile(r"\bantes\b|^la v\d+|escuchaste|^historia")
_BASE_POOL = re.compile(r"(?:numeracion|armado sobre)\s+(?:de\s+)?la\s+(v\d+)")
_CRUCE = re.compile(r"^cruce pool (\S+) \d+ en el #(\d+)$")   # lo que escribe _etiqueta_cruce


# --- leer: el arbol de trabajo o un commit -----------------------------------------------------

class Lector:
    """Lee los archivos del repo como estan hoy, o como estaban en un commit (--git)."""

    def __init__(self, raiz: Path = RAIZ, commit: str | None = None):
        self.raiz, self.commit = raiz, commit

    def _git(self, *args: str) -> str | None:
        r = subprocess.run(["git", "-C", str(self.raiz), *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        return r.stdout if r.returncode == 0 else None

    def texto(self, rel: str) -> str | None:
        if self.commit:
            return self._git("show", f"{self.commit}:{rel}")
        p = self.raiz / rel
        return p.read_text(encoding="utf-8") if p.exists() else None

    def json(self, rel: str) -> dict | None:
        t = self.texto(rel)
        return json.loads(t) if t else None

    def titulos_historicos(self, rels: Iterable[str]) -> set[str]:
        """Todos los "title" que tuvieron estos archivos en la historia de git."""
        salida = self._git("log", "-p", "--format=", self.commit or "HEAD", "--", *rels) or ""
        return {json.loads(f'"{x}"') for x in re.findall(r'"title":\s*"((?:[^"\\]|\\.)*)"', salida)}

    def receta_en_version(self, rel: str, version: str) -> dict | None:
        """La receta mas nueva de la historia cuyo `_nota` arranca con esa version."""
        hashes = (self._git("log", "--format=%H", self.commit or "HEAD", "--", rel) or "").split()
        for h in hashes[:80]:
            t = self._git("show", f"{h}:{rel}")
            d = json.loads(t) if t else {}
            if version_de(d.get("_nota")) == version:
                return d
        return None


@dataclasses.dataclass(frozen=True)
class Fuentes:
    recetas: dict[str, dict]        # los sets que se revisan
    fuentes: dict[str, dict]        # los otros sets del arbol (fuentes), solo para lugares y versiones
    arbol: dict | None
    arbol_nombre: str | None
    pools: frozenset[str]
    hoja: tuple[str, str] | None    # (ruta, texto) de docs/sets/<arbol>*.md
    bitacora: str | None
    ofrecidas: dict | None


def _hoja(lector: Lector, arbol: str | None) -> tuple[str, str] | None:
    if not arbol:
        return None
    candidatos = [f"docs/sets/{arbol}_arbol.md", f"docs/sets/{arbol}.md"]
    if not lector.commit:
        candidatos += sorted(p.relative_to(RAIZ).as_posix() for p in (RAIZ / "docs" / "sets").glob(f"*{arbol}*.md"))
    for rel in candidatos:
        t = lector.texto(rel)
        if t:
            return rel, t
    return None


def cargar(lector: Lector, sets: list[str], arbol: str | None, pools: Iterable[str]) -> Fuentes:
    recetas = {n: lector.json(f"{TARGETS}/set_{n}.json") for n in sets}
    faltan = [n for n, r in recetas.items() if r is None]
    if faltan:
        raise SystemExit(f"no hay receta para {faltan} en {TARGETS}")
    a = lector.json(f"{ARBOLES}/{arbol}.json") if arbol else None
    if arbol and a is None:
        raise SystemExit(f"no hay arbol {arbol} en {ARBOLES}")
    fuentes = {}
    for n in (str(x) for x in (a or {}).get("fuentes", [])):
        if n not in recetas and (r := lector.json(f"{TARGETS}/set_{n}.json")):
            fuentes[n] = r
    return Fuentes(recetas, fuentes, a, arbol, frozenset(pools), _hoja(lector, arbol),
                   lector.texto("docs/BITACORA.md"), lector.json("data/opciones_ofrecidas.json"))


# --- 1. pases ----------------------------------------------------------------------------------

def _ids(tracks: Iterable[dict]) -> list[str]:
    return [str(t["content_id"]) for t in tracks]


def _sumar(pares: dict, a: str, b: str, donde: str) -> None:
    if a != b:
        pares.setdefault((a, b), [])
        if donde not in pares[(a, b)]:
            pares[(a, b)].append(donde)


def lugares_del_pool(receta: dict, base: list[str] | None) -> list[tuple[int, str, int | None]]:
    """(N del pool, content_id, lugar de hoy en el set) de cada tema del pool que tiene lugar.

    El 1..paralelo va en lugar del #N de la version `base` (la numeracion sobre la que se armo el
    pool); `segundas` dice el #N de cada segunda opcion, en orden. El lugar de hoy sale de seguir esa
    numeracion hasta la receta (plomo.lugares.mapa_lugares): si el tema de ese lugar salio, None."""
    pool = receta.get("_pool") or {}
    tracks, hoy = pool.get("tracks", []), _ids(receta["tracks"])
    base = base or hoy
    try:
        mapa = mapa_lugares(base, hoy)
    except ValueError:
        return []
    paralelo = int(pool.get("paralelo") or 0)
    out = [(k + 1, str(t["content_id"]), mapa.get(k + 1)) for k, t in enumerate(tracks[:paralelo])]
    titulos = {(t.get("title") or "").strip(): k for k, t in enumerate(tracks)}
    for clave, titulo in (pool.get("segundas") or {}).items():
        k, m = titulos.get((titulo or "").strip()), re.match(r"#(\d+)$", clave)
        if k is not None and m:
            out.append((k + 1, str(tracks[k]["content_id"]), mapa.get(int(m.group(1)))))
    return out


def pares_a_escuchar(f: Fuentes, bases: dict[str, list[str] | None]) -> dict[tuple[str, str], list[str]]:
    """(sale, entra) -> donde aparece ese pase."""
    pares: dict[tuple[str, str], list[str]] = {}
    for n, r in f.recetas.items():
        ids = _ids(r["tracks"])
        for i, (a, b) in enumerate(zip(ids, ids[1:]), 1):
            _sumar(pares, a, b, f"{n} #{i}>#{i + 1}")
    for nombre, tramos in ((f.arbol or {}).get("caminos") or {}).items():
        ids = desplegar(f.arbol, tramos)
        for a, b in zip(ids, ids[1:]):
            _sumar(pares, a, b, f"camino {nombre}")
    for p in (f.arbol or {}).get("puentes", []):
        _sumar(pares, str(p["sale"]), str(p["entra"]), f"puente {p.get('sale_titulo')} > {p.get('entra_titulo')}")
    for n in sorted(f.pools & set(f.recetas)):
        _pares_del_pool(pares, n, f.recetas[n], bases.get(n))
    return pares


def _pares_del_pool(pares: dict, n: str, receta: dict, base: list[str] | None) -> None:
    pool = receta.get("_pool") or {}
    camino = _ids(pool.get("tracks", [])[:int(pool.get("paralelo") or 0)])
    for i, (a, b) in enumerate(zip(camino, camino[1:]), 1):
        _sumar(pares, a, b, f"camino del pool {n} ({i}>{i + 1})")
    hoy = _ids(receta["tracks"])
    for num, cid, lugar in lugares_del_pool(receta, base):
        if lugar is None:
            continue
        if lugar > 1:
            _sumar(pares, hoy[lugar - 2], cid, _etiqueta_cruce(n, num, lugar))
        if lugar < len(hoy):
            _sumar(pares, cid, hoy[lugar], _etiqueta_cruce(n, num, lugar))


def _etiqueta_cruce(n: str, num: int, lugar: int) -> str:
    return f"cruce pool {n} {num} en el #{lugar}"


def cruce_de(donde: str) -> tuple[str, int] | None:
    """(set, lugar de hoy) de una etiqueta de cruce del pool, o None si es otro tipo de pase."""
    m = _CRUCE.match(donde)
    return (m.group(1), int(m.group(2))) if m else None


def lugares_cambiados_desde_render(ids: list[str], escuchados) -> set[int]:
    """Lugares (desde 1) cuyo pase de entrada o de salida en el set todavia no se escucho: el set
    cambio alrededor de ese lugar despues del ultimo render que lo tuvo. `escuchados` es lo que se
    puede preguntar con `in`: los pases con render registrado y los que sonaron en el CDJ."""
    out = set()
    for lugar in range(1, len(ids) + 1):
        vecinos = [(ids[lugar - 2], ids[lugar - 1])] if lugar > 1 else []
        vecinos += [(ids[lugar - 1], ids[lugar])] if lugar < len(ids) else []
        if any(par not in escuchados for par in vecinos):
            out.add(lugar)
    return out


def pares_del_cdj(carpeta: Path = TANDAS) -> dict[tuple[str, str], str]:
    """(sale, entra) -> tanda del pen donde sonaron seguidos."""
    out: dict[tuple[str, str], str] = {}
    for p in sorted(carpeta.glob("*.json")):
        for h in json.loads(p.read_text(encoding="utf-8")).get("historias", []):
            temas = sorted(h.get("temas", []), key=lambda t: t.get("pos", 0))
            for a, b in zip(temas, temas[1:]):
                if b.get("pos", 0) - a.get("pos", 0) == 1 and a.get("content_id") and b.get("content_id"):
                    out[(str(a["content_id"]), str(b["content_id"]))] = p.stem
    return out


@dataclasses.dataclass(frozen=True)
class Pases:
    sin_escuchar: list[tuple[tuple[str, str], list[str]]]       # cortan
    solo_cdj: list[tuple[tuple[str, str], list[str], str]]
    revisar: list[tuple[tuple[str, str], list[str], dict]]
    medidos: int
    cruces_aviso: list[tuple[tuple[str, str], list[str]]] = dataclasses.field(default_factory=list)  # no cortan


def _solo_cruces_quietos(donde: list[str], cambiados: set[tuple[str, int]]) -> bool:
    """El pase aparece solo como cruce del pool, y en lugares que no cambiaron desde su render."""
    cruces = [cruce_de(x) for x in donde]
    return all(c is not None and c not in cambiados for c in cruces)


def clasificar(pares: dict, medidas: dict[tuple[str, str], dict], cdj: dict[tuple[str, str], str],
               cambiados: set[tuple[str, int]] | None = None) -> Pases:
    """`cambiados` son los (set, lugar) que cambiaron desde el ultimo render: sus cruces del pool
    cortan. Sin `cambiados`, todos los cruces del pool cortan (como antes)."""
    sin, solo_cdj, revisar, avisos, medidos = [], [], [], [], 0
    for par, donde in pares.items():
        m = medidas.get(par)
        if m is None:
            if par in cdj:
                solo_cdj.append((par, donde, cdj[par]))
            elif cambiados is not None and _solo_cruces_quietos(donde, cambiados):
                avisos.append((par, donde))
            else:
                sin.append((par, donde))
            continue
        medidos += 1
        if m.get("ok") is False:
            revisar.append((par, donde, m))
    return Pases(sin, solo_cdj, revisar, medidos, avisos)


# --- 2 y 3. textos -----------------------------------------------------------------------------

def _posiciones(recetas: dict[str, dict]) -> dict[str, dict[str, int]]:
    out = {}
    for n, r in recetas.items():
        out[n] = {}
        for i, t in enumerate(r["tracks"], 1):
            out[n].setdefault(T.norma(T.base_titulo(t.get("title", ""))), i)
    return out


def _titulos_vigentes(f: Fuentes) -> set[str]:
    """Lo de las recetas (las que se revisan y las fuentes del arbol) y sus pools. Las ramas del arbol
    no: salen de las recetas, y una rama vieja (e900d7b: Worlds Apart en 2B con la receta en la v18)
    hacia pasar por vigentes los nombres que tenian que saltar en los textos."""
    tracks = [t for r in (*f.recetas.values(), *f.fuentes.values()) for t in r["tracks"]]
    tracks += [t for r in f.recetas.values() for t in (r.get("_pool") or {}).get("tracks", [])]
    return {T.norma(T.base_titulo(t.get("title", ""))) for t in tracks}


def ramas_fuera_de_las_recetas(f: Fuentes) -> list[str]:
    """Temas de una rama que no estan en ninguna receta: la rama quedo de una version anterior."""
    en_recetas = {cid for r in (*f.recetas.values(), *f.fuentes.values()) for cid in _ids(r["tracks"])}
    sets = ", ".join(sorted({*f.recetas, *f.fuentes}))
    return [f"{f.arbol_nombre}.json rama {rama['clave']}: {t.get('title', t['content_id'])} no esta en "
            f"ninguna receta ({sets})"
            for rama in (f.arbol or {}).get("ramas", []) for t in rama["tracks"]
            if str(t["content_id"]) not in en_recetas]


def titulos_juzgados(energia: dict | None, sets: Iterable[str]) -> set[str]:
    """Los temas que el DJ juzgo en esos sets (data/energia_percibida.json, claves como `nota_168`).

    La historia de git no alcanza: Sun Will Rise estuvo en el 168 v18 y salio antes del commit
    siguiente, asi que ninguna receta commiteada lo tiene; su juicio ('es afro el Groove') si."""
    sufijos = tuple(f"_{n}" for n in sets)
    return {t["title"] for t in (energia or {}).values()
            if isinstance(t, dict) and t.get("title") and any(k.endswith(sufijos) for k in t)}


def catalogo(f: Fuentes, historicos: Iterable[str], duracion: Callable[[str], float | None]) -> T.Catalogo:
    todas = {**f.fuentes, **f.recetas}
    vigentes = _titulos_vigentes(f)
    viejos = {}
    for titulo in historicos:
        n = T.norma(T.base_titulo(titulo))
        if n and n not in vigentes:
            viejos.setdefault(n, T.base_titulo(titulo))
    versiones = {n: int(v[1:]) for n, r in todas.items() if (v := version_de(r.get("_nota")))}
    return T.Catalogo(_posiciones(todas), frozenset(vigentes), viejos, versiones,
                      {n: len(r["tracks"]) for n, r in f.recetas.items()}, duracion)


def revisar_nombre(n: str, receta: dict, cat: T.Catalogo) -> list[str]:
    m = re.search(r"(?<= \u2014 )(\d+)h(\d{2})?(?= \u2014 |$)", receta.get("name", ""))
    medido = cat.duracion(n)
    if not m or medido is None:
        return []
    dicho = int(m.group(1)) * 60 + int(m.group(2) or 0)
    # vale la exacta (+-1 min, los nombres de antes) o la redondeada al cuarto de hora (duracion_set)
    if abs(dicho - int(medido // 60)) <= 1 or dicho == T.minutos_del_nombre(medido):
        return []
    return [f"el nombre dice {m.group(0)} y la mezcla mide {T.texto_duracion(medido)}: '{receta['name']}'"]


def revisar_opciones(n: str, receta: dict, ofrecidas: dict | None) -> list[str]:
    """`_opciones` contra el orden de hoy, y cada opcion contra el tema por el que se ofrecio."""
    op = receta.get("_opciones")
    if not op:
        return []
    ids = _ids(receta["tracks"])
    out = problemas_de_opciones(op, ids)
    ofertas = [o for o in (ofrecidas or {}).get("ofrecidos", []) if o.get("set") == n]
    for lug in op.get("lugares", []):
        num = lug.get("lugar")
        if not isinstance(num, int) or not 1 <= num <= len(ids):
            continue
        for cid in map(str, lug.get("ids", [])):
            o = next((o for o in ofertas if str(o.get("content_id")) == cid and o.get("lugar") == num), None) or \
                next((o for o in ofertas if str(o.get("content_id")) == cid), None)
            if o and o.get("en_lugar_de") and str(o["en_lugar_de"]) != ids[num - 1]:
                out.append(f"#{num}: {o.get('titulo', cid)} se ofrecio en lugar de {o['en_lugar_de']}, "
                           f"y el #{num} de hoy es {receta['tracks'][num - 1].get('title', ids[num - 1])}")
    return out


def _rangos_de_rama(f: Fuentes, rama: dict) -> dict[str, list[int]]:
    ids = set(_ids(rama["tracks"]))
    out = {}
    for n, r in {**f.fuentes, **f.recetas}.items():
        lugares = [i for i, cid in enumerate(_ids(r["tracks"]), 1) if cid in ids]
        if lugares:
            out[n] = lugares
    return out


def revisar_arbol(f: Fuentes, cat: T.Catalogo) -> list[str]:
    if not f.arbol:
        return []
    a, nombre = f.arbol, f"{f.arbol_nombre}.json"
    out = ramas_fuera_de_las_recetas(f)
    out += [f"{nombre} origen: {h}" for h in T.revisar_texto(a.get("origen", ""), cat)]
    out += [f"{nombre} pendiente: {h}" for h in T.revisar_texto(T.entrada_mas_nueva(a.get("pendiente")), cat)]
    for rama in a.get("ramas", []):
        rol = rama.get("rol", "")
        hallazgos = T.rango_de_rol(rol, _rangos_de_rama(f, rama)) + T.revisar_texto(rol, cat)
        out += [f"{nombre} rama {rama['clave']} rol: {h}" for h in hallazgos]
    return out


def secciones_vigentes(md: str) -> list[tuple[str, str]]:
    """(titulo, texto) de las secciones '## ' de una hoja que hablan de hoy: el encabezado y las que
    no son historia ('Antes', 'La v22', 'Lo que escuchaste antes')."""
    partes = re.split(r"(?m)^## ", md)
    out = [("encabezado", partes[0])]
    for p in partes[1:]:
        titulo, _, cuerpo = p.partition("\n")
        if not _SECCION_PASADA.search(T.sin_acentos(titulo).lower().strip()):
            out.append((titulo.strip(), cuerpo))
    return out


def revisar_hoja(f: Fuentes, cat: T.Catalogo) -> list[str]:
    if not f.hoja:
        return []
    ruta, md = f.hoja
    return [f"{ruta} ({titulo}): {h}" for titulo, cuerpo in secciones_vigentes(md)
            for h in T.revisar_texto(cuerpo, cat)]


def entrada_de_bitacora(md: str, n: str) -> tuple[str, str] | None:
    """(titulo, texto) de la entrada mas nueva cuyo titulo nombra el set; si ninguna, la que lo nombra
    en el cuerpo (fuera del codigo)."""
    entradas = [p.partition("\n") for p in re.split(r"(?m)^## ", md)[1:]]
    numero = re.compile(rf"(?<!\d){n}(?!\d)")
    for buscar_en_cuerpo in (False, True):
        for titulo, _, cuerpo in entradas:
            donde = T.limpiar(titulo + ("\n" + cuerpo if buscar_en_cuerpo else ""))
            if numero.search(donde):
                return titulo.strip(), titulo + "\n" + cuerpo
    return None


def revisar_bitacora(f: Fuentes, cat: T.Catalogo) -> list[str]:
    if not f.bitacora:
        return ["docs/BITACORA.md no se pudo leer"]
    solo = dataclasses.replace(cat, versiones={n: v for n, v in cat.versiones.items() if n in f.recetas})
    vistas, out = set(), []
    for n in f.recetas:
        e = entrada_de_bitacora(f.bitacora, n)
        if e is None:
            out.append(f"docs/BITACORA.md: ninguna entrada nombra el {n}")
            continue
        if e[0] in vistas:
            continue
        vistas.add(e[0])
        out += [f"docs/BITACORA.md ({e[0][:60]}): {h}" for h in T.revisar_texto(e[1], solo)]
    return out


def revisar_textos(f: Fuentes, cat: T.Catalogo) -> list[str]:
    out = []
    for n, r in f.recetas.items():
        archivo = f"set_{n}.json"
        out += [f"{archivo} name: {h}" for h in revisar_nombre(n, r, cat)]
        nota = T.entrada_mas_nueva(r.get("_nota"))
        out += [f"{archivo} _nota ({version_de(nota) or '?'}): {h}" for h in T.revisar_texto(nota, cat, n)]
        pool = r.get("_pool") or {}
        out += [f"{archivo} _pool.como_se_lee: {h}" for h in T.revisar_texto(pool.get("como_se_lee", ""), cat)]
        out += [f"{archivo} _opciones: {h}" for h in revisar_opciones(n, r, f.ofrecidas)]
    return out + revisar_arbol(f, cat) + revisar_hoja(f, cat)


# --- duracion e ids ----------------------------------------------------------------------------

def medidor_de_duracion(f: Fuentes, avisos: list[str]) -> Callable[[str], float | None]:
    """set -> segundos de la mezcla con la tecnica del DJ (lo mismo que duracion_set.py), medido una
    vez y solo si algun texto dice una duracion. Si no se puede medir, lo anota en `avisos`."""
    cache: dict[str, float | None] = {}

    def medir(n: str) -> float | None:
        if n not in f.recetas:
            return None
        if n not in cache:
            try:
                # sin el tema de entrada (_entrada_mezclando): el nombre dice lo que dura desde cero
                cache[n] = _duracion_de(T.ids_para_el_nombre(f.recetas[n]))
            except (SystemExit, Exception) as err:       # noqa: BLE001 - cualquier falla se informa
                cache[n] = None
                avisos.append(f"la duracion del {n} no se pudo medir ({err}): los textos con minutos quedan sin chequear")
        return cache[n]
    return medir


def _duracion_de(ids: list[str]) -> float:
    from plomo.mezcla import _abrir_db, _tema, medir_cacheado
    from plomo.mezcla_motor import planificar, tempo_mediano
    con = _abrir_db()
    try:
        temas = [_tema(con, cid) for cid in ids]
    finally:
        con.close()
    return planificar(temas, [medir_cacheado(t) for t in temas], tempo_mediano(temas))[-1].hasta


def revisar_ids(f: Fuentes) -> list[str]:
    from pasar_a_rekordbox import chequear_ids, listas_esperadas
    try:
        return chequear_ids(listas_esperadas(f.recetas, f.arbol, set(f.pools)), f.arbol)
    except Exception as err:        # noqa: BLE001 - la base tomada o cualquier otra cosa: no se pudo ver
        return [f"no se pudieron chequear los ids contra Rekordbox: {err}"]


# --- informe -----------------------------------------------------------------------------------

def _nombres(f: Fuentes) -> dict[str, str]:
    tracks = [t for r in f.recetas.values() for t in (*r["tracks"], *(r.get("_pool") or {}).get("tracks", []))]
    tracks += [t for r in f.fuentes.values() for t in r["tracks"]]
    tracks += [t for rama in (f.arbol or {}).get("ramas", []) for t in rama["tracks"]]
    return {str(t["content_id"]): T.base_titulo(t.get("title", "")) or str(t["content_id"]) for t in tracks}


def _par(nombres: dict[str, str], par: tuple[str, str]) -> str:
    return f"{nombres.get(par[0], par[0])} > {nombres.get(par[1], par[1])}"


def _donde(donde: list[str]) -> str:
    return ", ".join(donde[:3]) + (f" y {len(donde) - 3} mas" if len(donde) > 3 else "")


def imprimir_pases(p: Pases, nombres: dict[str, str], total: int, registro_vacio: bool, comando: str = "") -> None:
    print(f"\n== 1. Pases sin escuchar que cortan: {len(p.sin_escuchar)} de {total} ({p.medidos} medidos en un render)")
    if registro_vacio:
        print("   OJO: data/medidas/pases.json esta vacio o no existe: todo figura sin escuchar. "
              "Sembrarlo con --sembrar (los renders de postproduction/mixes) o renderizar.")
    for par, donde in p.sin_escuchar:
        print(f"   {_par(nombres, par)}   [{_donde(donde)}]")
    if p.sin_escuchar and comando:
        print(f"   Para renderizarlos: {comando}  (los cruces del pool que cortan, con mezclar_lista.py)")
    if p.cruces_aviso:
        print(f"\n   Cruces del pool sin render, en lugares que no cambiaron desde su render (aviso, no corta): "
              f"{len(p.cruces_aviso)}")
        for par, donde in p.cruces_aviso:
            print(f"   {_par(nombres, par)}   [{_donde(donde)}]")
    if p.solo_cdj:
        print(f"\n   Sin render pero sonaron seguidos en el CDJ (no corta): {len(p.solo_cdj)}")
        for par, donde, tanda in p.solo_cdj:
            print(f"   {_par(nombres, par)}   [{_donde(donde)}]  ({tanda})")
    if p.revisar:
        print(f"\n   Medidos con REVISAR en su ultimo render (no corta, mirar): {len(p.revisar)}")
        for par, donde, m in p.revisar:
            print(f"   {_par(nombres, par)}  golpe {_medida(m, 'golpe_ms', 'ms')}, volumen {_medida(m, 'volumen_db', 'dB')}, "
                  f"pozo {_medida(m, 'pozo_db', 'dB')}  ({m.get('render')}, {m.get('fecha')})")


def _medida(m: dict, campo: str, unidad: str) -> str:
    return "sin medir" if m.get(campo) is None else f"{m[campo]} {unidad}"


def _seccion(titulo: str, lineas: list[str]) -> None:
    print(f"\n== {titulo}: {len(lineas)}")
    for x in lineas:
        print(f"   {x}")


def revisar(f: Fuentes, lector: Lector, con_ids: bool = True) -> int:
    """Corre todo e imprime el informe. Devuelve la cantidad de hallazgos."""
    avisos: list[str] = []
    bases = {n: _base_del_pool(lector, n, f.recetas[n], avisos) for n in f.pools if n in f.recetas}
    pares = pares_a_escuchar(f, bases)
    lista = registro.leer()
    medidas, cdj = registro.ultimo_por_par(lista), pares_del_cdj()
    escuchados = set(medidas) | set(cdj)
    cambiados = {(n, lugar) for n in f.pools if n in f.recetas
                 for lugar in lugares_cambiados_desde_render(_ids(f.recetas[n]["tracks"]), escuchados)}
    p = clasificar(pares, medidas, cdj, cambiados)
    comando = "python scripts/renderizar_pases.py " + " ".join(f.recetas) + (
        f" --arbol {f.arbol_nombre}" if f.arbol_nombre else "")
    imprimir_pases(p, _nombres(f), len(pares), not lista, comando)

    rels = [f"{TARGETS}/set_{n}.json" for n in (*f.recetas, *f.fuentes)]
    rels += [f"{ARBOLES}/{f.arbol_nombre}.json"] if f.arbol_nombre else []
    historicos = lector.titulos_historicos(rels) | titulos_juzgados(lector.json("data/energia_percibida.json"), f.recetas)
    cat = catalogo(f, historicos, medidor_de_duracion(f, avisos))
    textos = revisar_textos(f, cat)
    _seccion("2. Textos viejos", textos)
    bitacora = revisar_bitacora(f, cat)
    _seccion("3. Bitacora contra la receta", bitacora)
    ids = revisar_ids(f) if con_ids else []
    if con_ids:
        _seccion("4. Ids", ids)
    if avisos:
        _seccion("No se pudo chequear (cuenta como hallazgo)", avisos)
    total = len(p.sin_escuchar) + len(textos) + len(bitacora) + len(ids) + len(avisos)
    print(f"\n{'NADA QUE ARREGLAR' if not total else f'{total} HALLAZGOS'}")
    return total


def _base_del_pool(lector: Lector, n: str, receta: dict, avisos: list[str]) -> list[str] | None:
    """Los ids de la version sobre la que se armo el pool ('sigue armado sobre la numeracion de la v21')."""
    texto = T.sin_acentos((receta.get("_pool") or {}).get("como_se_lee", "")).lower()
    m = _BASE_POOL.search(texto)
    if not m or m.group(1) == version_de(receta.get("_nota")):
        return None
    vieja = lector.receta_en_version(f"{TARGETS}/set_{n}.json", m.group(1))
    if vieja is None:
        avisos.append(f"el pool del {n} esta armado sobre la {m.group(1)} y no la encontre en git: "
                      "sus cruces se calcularon con la numeracion de hoy")
        return None
    return _ids(vieja["tracks"])


# --- sembrar el registro con los renders que ya hay --------------------------------------------

def indice_por_nombre(con) -> Callable[[str], list[str]]:
    """'Artista - Titulo' (como lo escribe mezclar.py en su JSON) -> content_ids vivos."""
    from plomo.tocados import normalizar
    idx: dict[str, list[str]] = {}
    for cid, art, tit in con.execute("SELECT c.ID, a.Name, c.Title FROM djmdContent c LEFT JOIN djmdArtist a "
                                     "ON a.ID = c.ArtistID WHERE c.rb_local_deleted = 0"):
        idx.setdefault(normalizar(f"{(art or '').strip()} - {(tit or '').strip()}"), []).append(str(cid))
    return lambda nombre: idx.get(normalizar(nombre), [])


def sembrar(carpeta: Path = MIXES) -> None:
    from pasar_a_rekordbox import _abrir_ro
    con = _abrir_ro()
    try:
        por_nombre = indice_por_nombre(con)
    finally:
        con.close()
    nuevas, sin_id, informes = [], set(), 0
    for p in sorted(carpeta.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            print(f"[warn] {p.name} no se pudo leer: {err}")
            continue
        if not isinstance(d, dict) or "transiciones" not in d:
            continue
        informes += 1
        fecha = date.fromtimestamp(p.stat().st_mtime).isoformat()
        e, faltan = registro.de_informe(d, por_nombre, p, fecha)
        nuevas += e
        sin_id |= set(faltan)
    n = registro.anotar(nuevas)
    total = len(registro.leer())
    print(f"{informes} renders, {len(nuevas)} pases con id, {n} nuevos en el registro (total {total}).")
    if sin_id:
        print(f"{len(sin_id)} temas de esos renders ya no estan en la biblioteca con ese nombre "
              f"(sus pases no se anotaron): {', '.join(sorted(sin_id)[:8])}{' ...' if len(sin_id) > 8 else ''}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="*", help="numeros de set, ej. 168 169")
    ap.add_argument("--arbol", help="nombre del arbol en data/arboles, ej. navidad")
    ap.add_argument("--pool", nargs="*", default=[], help="sets cuyo _pool tambien se revisa")
    ap.add_argument("--git", metavar="COMMIT", help="revisar los archivos como estaban en ese commit")
    ap.add_argument("--sin-ids", action="store_true", help="no chequear los ids (pasar_a_rekordbox ya lo hace)")
    ap.add_argument("--sembrar", action="store_true", help="sumar al registro los renders de postproduction/mixes")
    a = ap.parse_args()
    if a.sembrar:
        sembrar()
        return
    if not a.sets:
        ap.print_usage()
        sys.exit(2)
    lector = Lector(commit=a.git)
    f = cargar(lector, a.sets, a.arbol, a.pool)
    print(f"revisar_set {' '.join(a.sets)}" + (f" --arbol {a.arbol}" if a.arbol else "")
          + (f" --pool {' '.join(a.pool)}" if a.pool else "") + (f"  (como en {a.git})" if a.git else ""))
    sys.exit(1 if revisar(f, lector, con_ids=not a.sin_ids) else 0)


if __name__ == "__main__":
    main()
