"""Mide las reglas de curaduria contra evidencia en vez de contra el criterio.

Cada regla dura de `rules/curaduria.json` se traduce a una pregunta medible:
"que porcentaje de transiciones la viola". Se mide sobre tres corpus, que valen
cosas distintas:

  PROPIO      - los sets armados (data/set_targets/). Los produjo el solver, que
                impone las reglas: medirlas ahi es circular y no prueba nada.
  TOCADO      - el historial real de Rekordbox (data/tocados/), via
                scripts/ingest_history.py. No lo produjo el solver: es donde uno
                se desvia del plan arriba del escenario. Muestra si la regla
                describe la practica propia.
  REFERENCIA  - setlists de otros DJs (data/setlists/), via
                scripts/ingest_setlist.py. Es el unico que puede refutar: si
                Digweed viola la regla seguido y sus sets funcionan, la regla es
                una restriccion autoimpuesta y no una ley de la musica.

Key, BPM y energia de TOCADO y REFERENCIA se releen de la biblioteca (data/pool.json y
pool_sin_energia.json, por plomo.matching.clave) cuando el tema esta ahi (2026-12-18). Antes se
tomaban del archivo tal cual: la key de la tienda (Muzpa da el modo paralelo en ~19% de los
temas), BPM imposibles (122122) y 22 energias 1.4 del bug viejo. Un BPM fuera de 105-135 y una
energia exacta 1.4 se descartan. Los pases con key de Rekordbox en los dos temas se reportan
aparte. `--crudo` repite la lectura vieja, para comparar.

Desde la v1.23.1 de las reglas (2026-12-18):
- Una transicion es un par de posiciones CONSECUTIVAS del setlist: un hueco no es una
  transicion (antes se emparejaban los temas que quedaban a los lados del hueco).
- Una regla con `duro: false` no se juzga como tope (REFUTADA/SOSTENIDA): si tiene tabla
  de costo (la rueda: armonia.costo_por_distancia) se mide si la tabla sigue la
  distribucion de los pros, distancia por distancia, con su error de muestreo.
- Se mide la separacion entre temas del mismo productor (repeticion.separacion_minima):
  cuantos sets pegan dos del mismo productor y cuantos repiten a menos de 3 temas, en los
  tres corpus. En la referencia no cuentan las producciones del propio DJ del set (ni las
  del otro en un b2b), y la cifra principal es sin los b2b.

Uso:
    python scripts/backtest_rules.py                # todo lo que haya
    python scripts/backtest_rules.py --solo-propio
    python scripts/backtest_rules.py --json informe.json
    python scripts/backtest_rules.py --crudo        # como antes del 2026-12-18
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from plomo.camelot import distance as cam_dist, from_musical  # noqa: E402
from plomo.juez_pros import bpm_valido, camelot, en_biblioteca, indice_biblioteca  # noqa: E402
from plomo.matching import clave as _clave  # noqa: E402
from plomo.rules import R  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
_COBERTURA = [0, 0, 0]
COBERTURA_MINIMA = 0.80  # debajo de esto el veredicto no vale
UMBRAL_REFUTACION = 0.15  # >15% de violaciones en sets reales refuta una regla dura
# Piso de muestra para animarse a refutar. Sin esto el backtest daba REFUTADA la
# regla de energia con n=9: nueve transiciones no refutan nada, y un veredicto
# falso es peor que ninguno porque despues se usa para cambiar una regla.
N_MINIMO_PARA_REFUTAR = 40
ENERGIA_DEL_BUG = 1.4  # el valor que daba el bug viejo de energia (resuelto el 2026-12-17)
# Cuantos errores estandar puede apartarse un costo de la tabla del que sale de los pros
# antes de decir que hay que ajustarlo. Con 2, una distancia rara (la 7 aparece una vez en
# 320 pases) no pide ajuste por ruido; una comun (la 1, ~70 pases) si, si se aparta.
ERRORES_ESTANDAR_TOLERADOS = 2.0
# Lo que se redondea al escribir la tabla (un decimal): menos que esto no es un desvio.
REDONDEO_TABLA = 0.05
# Artistas que no son nadie: un tema sin identificar no es una repeticion de productor.
NO_SON_PRODUCTORES = frozenset({"id", "unknown", "?", ""})
# Un b2b se reconoce en el nombre del DJ del setlist ("Guy J b2b Guy Mantzur").
B2B = re.compile(r"\s+b2b\s+", re.I)


# -- carga de corpus --------------------------------------------------------
def energia_valida(e: object) -> float | None:
    """La energia si es un numero y no es el 1.4 del bug viejo."""
    return float(e) if isinstance(e, (int, float)) and e != ENERGIA_DEL_BUG else None


def releer(t: dict, indice: dict[str, dict] | None) -> tuple[dict, Counter]:
    """Key, BPM y energia de un tema de TOCADO o REFERENCIA, y que se hizo para obtenerlos.

    De la biblioteca si el tema esta (la key de Rekordbox manda); si no, los del archivo. Sin
    indice (`--crudo`) se toman del archivo tal cual, como antes del 2026-12-18.
    """
    key_archivo = from_musical(t["key"]) if t.get("key") else None
    if indice is None:
        return {"key": key_archivo, "bpm": t.get("bpm"), "energy": t.get("energy"),
                "key_fuente": None, "bpm_fuente": None}, Counter()
    p = None if t.get("es_id") else en_biblioteca(t, indice)
    key_rb, bpm_rb = (camelot(p.get("key")), bpm_valido(p.get("bpm"))) if p else (None, None)
    bpm = bpm_rb or bpm_valido(t.get("bpm"))
    hecho = +Counter(releidos=1 if p else 0,   # el + saca los ceros
                     bpm_descartado=int(not bpm_rb and t.get("bpm") is not None and bpm is None),
                     **{"energia_1.4_descartada": int(p is None and t.get("energy") == ENERGIA_DEL_BUG)})
    key = key_rb or key_archivo
    return {"key": key, "bpm": bpm,
            "energy": energia_valida(p.get("energy")) if p else energia_valida(t.get("energy")),
            "key_fuente": (key_rb and "rekordbox") or (key and "archivo") or None,
            "bpm_fuente": (bpm_rb and "rekordbox") or (bpm and "archivo") or None}, hecho


def _corpus_releido(tracks: list[dict], indice: dict[str, dict] | None) -> tuple[list[dict], Counter]:
    out, limpieza = [], Counter()
    for t in tracks:
        datos, hecho = releer(t, indice)
        limpieza += hecho
        out.append({"artist": t.get("artist", ""), "title": t.get("title", ""), **datos,
                    "label": t.get("label", ""), "pos": t.get("pos"), "es_id": bool(t.get("es_id"))})
    return out, limpieza
def _pool_indices() -> tuple[dict[str, dict], dict[str, dict]]:
    """Pool indexado por ContentID y por artista+titulo.

    El indice por nombre no es un lujo: los ContentID de Rekordbox CAMBIAN
    cuando se reconstruye la biblioteca, y este proyecto la reconstruyo despues
    de la corrupcion de junio. Los `set_targets` guardan los IDs viejos, asi que
    matchear solo por ID descarta el 68% de los tracks — y lo que queda no es
    una muestra al azar, son los sets armados despues de la reconstruccion.
    """
    p = RAIZ / "data" / "pool.json"
    if not p.exists():
        return {}, {}
    pool = json.loads(p.read_text(encoding="utf-8"))
    return ({t["id"]: t for t in pool},
            {_clave(t["artist"], t["title"]): t for t in pool})


def corpus_propio(incluir_pools: bool = False) -> list[dict]:
    """Sets propios: data/set_targets/set_*.json + datos del pool.

    Los `[POOL]` se excluyen: son material de referencia sin orden de ejecucion,
    y medirles transiciones inventa violaciones que nadie va a tocar nunca.
    """
    por_id, por_nombre = _pool_indices()
    sets = []
    global _COBERTURA
    _COBERTURA = [0, 0, 0]  # [total, por id, por nombre]
    for f in sorted((RAIZ / "data" / "set_targets").glob("set_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not incluir_pools and str(d.get("name", "")).strip().startswith("[POOL]"):
            continue
        tracks = []
        for t in d.get("tracks", []):
            m = por_id.get(str(t.get("content_id")))
            _COBERTURA[0] += 1
            if m:
                _COBERTURA[1] += 1
            else:
                m = por_nombre.get(_clave(t.get("artist", ""), t.get("title", "")))
                if m:
                    _COBERTURA[2] += 1
            tracks.append({
                "artist": t.get("artist", ""), "title": t.get("title", ""),
                "pos": len(tracks) + 1,
                "key": m["key"] if m else None,
                "bpm": m["bpm"] if m else None,
                "energy": m["energy"] if m else None,
                "label": (m or {}).get("label", ""),
            })
        if tracks:
            sets.append({"nombre": d.get("name", f.stem), "origen": f.name,
                         "tracks": tracks})
    return sets


def corpus_tocado(indice: dict[str, dict] | None = None) -> list[dict]:
    """Sets que Gonzalo toco de verdad, del historial de Rekordbox.

    Es el corpus que rompe la circularidad sin depender de nadie: los
    `set_targets` los produjo el solver, que impone las reglas, asi que medirlas
    ahi siempre da que se cumplen. Lo tocado es donde se desvio del plan arriba
    del escenario, con key y BPM que salen de la misma DB — cobertura 100%, sin
    matcheo por nombre. La energia es la de cuando se ingesto: con `indice` se
    relee de la biblioteca (la de hoy), igual que key y BPM.

    Lo genera scripts/ingest_history.py.
    """
    sets = []
    for f in sorted((RAIZ / "data" / "tocados").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        tracks, limpieza = _corpus_releido(d.get("tracks", []), indice)
        # todo lo tocado tiene key y BPM de Rekordbox: no hay nada que separar
        tracks = [{**t, "key_fuente": None, "bpm_fuente": None} for t in tracks]
        if tracks:
            sets.append({"nombre": d.get("evento", f.stem), "origen": f.name,
                         "tracks": tracks, "limpieza": limpieza})
    return sets


def corpus_referencia(indice: dict[str, dict] | None = None) -> list[dict]:
    """Setlists de otros DJs cargados con ingest_setlist.py.

    Con `indice` (la biblioteca por clave) key, BPM y energia salen de Rekordbox cuando el
    tema esta en la biblioteca; si no, del setlist. Sin indice, del setlist tal cual.
    """
    sets = []
    for f in sorted((RAIZ / "data" / "setlists").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("orden_confiable", True):
            continue
        tracks, limpieza = _corpus_releido(d.get("tracks", []), indice)
        if tracks:
            sets.append({
                "nombre": f"{d.get('dj')} - {d.get('evento', '')}".strip(" -"),
                "origen": f.name, "tracks": tracks, "limpieza": limpieza,
                "dj": d.get("dj") or ""})
    return sets


# -- metricas ---------------------------------------------------------------
def _consecutivos(a: dict, b: dict) -> bool:
    """Si a y b son posiciones seguidas del set. Sin posicion (corpus viejos), se asume que si."""
    pa, pb = a.get("pos"), b.get("pos")
    return pa is None or pb is None or pb == pa + 1


def _pares(sets: list[dict], campo: str):
    """Transiciones consecutivas donde ambos tracks tienen el campo cargado.

    Un hueco no es una transicion: si entre a y b falta una posicion del setlist, el par
    no se cuenta (antes se contaba como si se hubieran mezclado).
    """
    for s in sets:
        ts = s["tracks"]
        for a, b in zip(ts, ts[1:]):
            if a.get(campo) is not None and b.get(campo) is not None and _consecutivos(a, b):
                yield s, a, b


def _camelot(ds: list[int]) -> dict:
    return {
        "n": len(ds),
        "dist": dict(sorted(Counter(ds).items())),
        "viol_pct": sum(d > R.get("armonia.max_camelot_dist") for d in ds) / len(ds),
        "media": round(statistics.mean(ds), 2),
    }


def _bpm(js: list[float]) -> dict:
    return {
        "n": len(js),
        "viol_pct": sum(j > R.get("bpm.max_salto") for j in js) / len(js),
        "media": round(statistics.mean(js), 2),
        "p90": round(sorted(js)[int(len(js) * 0.9)], 2),
        "max": round(max(js), 2),
    }


def _productores_del_dj(dj: str, names) -> set[str]:
    """Los nombres del DJ del set, y los dos de un b2b, como los cuenta names()."""
    return {n for parte in B2B.split(dj or "") for n in names(parte, "")} if dj else set()


def separacion(sets: list[dict], separacion_minima: int | None = None) -> dict:
    """Cuanto separan los sets dos temas del mismo productor (contando remixers).

    Mismo criterio que select_set.py: `names()` de artista y titulo. Una repeticion es cada
    vez que un productor vuelve; su distancia, cuantas posiciones hay desde la vez anterior
    (1 = pegados). Los temas sin identificar ocupan su lugar pero no son nadie. El MISMO tema
    listado dos veces tampoco es una repeticion de productor: en los setlists de referencia
    hay 226 temas repetidos dentro de su set, 73 pegados a si mismos, que son artefactos del
    tracklist (un ID largo partido en dos) y no dos temas del mismo productor. Contarlos
    inflaba la medida: 44.5% de sets que pegan contra 33.6% sin ellos. En un setlist de
    referencia tampoco cuentan las producciones del propio DJ (ni del otro en un b2b): que
    un DJ toque tres temas suyos es otra pregunta.

    Devuelve el % de sets que pegan dos del mismo productor, el % que repite a menos de 3
    temas (lo que prohibia el MIN_GAP=3 del codigo hasta la v1.22.0), y de todas las
    repeticiones, que % esta a menos de 3 y de 5 (el 5 escrito hasta la v1.22.0).
    `viol_pct` es el % de repeticiones a menos de `separacion_minima`: con 1 no hay ninguna.
    """
    from select_set import names  # import aca: select_set carga indices al importarse
    from plomo.matching import clave
    if separacion_minima is None:
        separacion_minima = R.get("repeticion.separacion_minima")
    n_sets = pegan = menos3 = 0
    distancias: list[int] = []
    for s in sets:
        propios = _productores_del_dj(s.get("dj", ""), names)
        ultima: dict[str, int] = {}
        temas: set[str] = set()
        ds_set: list[int] = []
        for i, t in enumerate(s["tracks"], 1):
            if t.get("es_id"):
                continue
            tema = clave(t.get("artist") or "", t.get("title") or "")
            if tema in temas:
                continue
            temas.add(tema)
            pos = t.get("pos") or i
            for prod in names(t.get("artist") or "", t.get("title") or "") - NO_SON_PRODUCTORES - propios:
                if prod in ultima:
                    ds_set.append(pos - ultima[prod])
                ultima[prod] = pos
        n_sets += 1
        pegan += any(d == 1 for d in ds_set)
        menos3 += any(d < 3 for d in ds_set)
        distancias += ds_set
    if not n_sets:
        return {"n_sets": 0}
    n = len(distancias)
    return {
        "n_sets": n_sets,
        "sets_pegan_pct": pegan / n_sets,
        "sets_menos_de_3_pct": menos3 / n_sets,
        "n": n,
        "rep_pegadas_pct": sum(d == 1 for d in distancias) / n if n else 0.0,
        "rep_menos_de_3_pct": sum(d < 3 for d in distancias) / n if n else 0.0,
        "rep_menos_de_5_pct": sum(d < 5 for d in distancias) / n if n else 0.0,
        "viol_pct": sum(d < separacion_minima for d in distancias) / n if n else 0.0,
        "separacion_minima": separacion_minima,
    }


def ajuste_costo(dist: dict[int, int], tabla: dict) -> dict:
    """Si una tabla de costo por distancia sigue la distribucion de los pros.

    La tabla de la rueda es -ln(p_d / p_0): lo raro que es la distancia d comparada con
    quedarse en la key. Se recalcula con los conteos de hoy (+1 por distancia, como la
    tabla) y se compara costo por costo. El error estandar de ln(n_0/n_d) es
    sqrt(1/n_0 + 1/n_d): una distancia con pocos pases tiene mucho margen, una comun poco.
    Una distancia pide ajuste si se aparta mas de ERRORES_ESTANDAR_TOLERADOS errores (y mas
    que el redondeo a un decimal con que se escribe la tabla).
    """
    filas = []
    n0 = dist.get(0, 0) + 1
    costos = {int(k): float(v) for k, v in tabla.items()}
    for d, costo in sorted(costos.items()):
        nd = dist.get(d, 0) + 1
        medido = math.log(n0 / nd)
        ee = math.sqrt(1 / n0 + 1 / nd)
        filas.append({"d": d, "pases": nd - 1, "tabla": costo, "pros": round(medido, 2), "ee": round(ee, 2),
                      "ok": abs(costo - medido) <= max(ERRORES_ESTANDAR_TOLERADOS * ee, REDONDEO_TABLA)})
    return {"n": sum(dist.values()), "filas": filas, "ok": all(f["ok"] for f in filas)}


def medir(sets: list[dict]) -> dict:
    if not sets:
        return {"n_sets": 0}
    out: dict = {"n_sets": len(sets),
                 "n_tracks": sum(len(s["tracks"]) for s in sets)}
    limpieza = sum((s.get("limpieza", Counter()) for s in sets), Counter())
    if limpieza:
        out["limpieza"] = dict(limpieza)

    pares_key = [(a, b) for _, a, b in _pares(sets, "key") if cam_dist(a["key"], b["key"]) < 99]
    if pares_key:
        out["camelot"] = _camelot([cam_dist(a["key"], b["key"]) for a, b in pares_key])
    # La key de la tienda da el modo paralelo en ~19% de los temas: los pases con key de
    # Rekordbox en los dos temas son la medida limpia, aunque sean menos.
    if any(t.get("key_fuente") == "archivo" for s in sets for t in s["tracks"]):
        rb = [cam_dist(a["key"], b["key"]) for a, b in pares_key
              if a.get("key_fuente") == b.get("key_fuente") == "rekordbox"]
        if rb:
            out["camelot_rb"] = _camelot(rb)

    pares_bpm = [(a, b) for _, a, b in _pares(sets, "bpm")]
    if pares_bpm:
        out["bpm"] = _bpm([abs(b["bpm"] - a["bpm"]) for a, b in pares_bpm])
    if any(t.get("bpm_fuente") == "archivo" for s in sets for t in s["tracks"]):
        rb = [abs(b["bpm"] - a["bpm"]) for a, b in pares_bpm
              if a.get("bpm_fuente") == b.get("bpm_fuente") == "rekordbox"]
        if rb:
            out["bpm_rb"] = _bpm(rb)

    es = [abs(b["energy"] - a["energy"]) for _, a, b in _pares(sets, "energy")]
    if es:
        out["escalon_energia"] = {
            "n": len(es),
            "viol_pct": sum(e > R.get("energia.max_escalon") for e in es) / len(es),
            "media": round(statistics.mean(es), 2),
            "p90": round(sorted(es)[int(len(es) * 0.9)], 2),
        }

    # forma del set: donde cae el pico y como cierra.
    #
    # Aca habia un instrumento roto. La condicion era
    #     ens[-1] > max(ens) - R.get("energia.baja_minima_al_cierre")
    # y esa regla paso a 0.0 en la v1.12.0, asi que quedo en `ens[-1] > max(ens)`:
    # falsa por definicion. `cierra_arriba_pct` daba 0% para cualquier corpus y el
    # reporte lo imprimia como una medicion, con veredicto "COMPATIBLE CON LO
    # TOCADO" incluido. El hallazgo viejo de que el 15% de los sets reales
    # terminan arriba dejo de ser reproducible con la herramienta del proyecto.
    #
    # Las dos medidas de abajo no dependen de ninguna regla que pueda apagarse:
    # CERCA_DEL_PICO es un umbral explicito del medidor, y "termina abajo del
    # arranque" es exactamente lo que el DJ dijo que no quiere.
    CERCA_DEL_PICO = 0.3
    picos, cierres_arriba, cierres_abajo, n_forma = [], 0, 0, 0
    for s in sets:
        ens = [t["energy"] for t in s["tracks"] if t.get("energy") is not None]
        if len(ens) < 5:
            continue
        n_forma += 1
        picos.append(ens.index(max(ens)) / (len(ens) - 1))
        if ens[-1] >= max(ens) - CERCA_DEL_PICO:
            cierres_arriba += 1
        if ens[-1] < ens[0]:
            cierres_abajo += 1
    if n_forma:
        out["forma"] = {
            "n_sets": n_forma,
            "pico_pct_medio": round(statistics.mean(picos), 3),
            "pico_pct_mediana": round(statistics.median(picos), 3),
            "cierra_arriba_pct": cierres_arriba / n_forma,
            "cerca_del_pico": CERCA_DEL_PICO,
            "cierra_abajo_del_inicio_pct": cierres_abajo / n_forma,
        }

    por_artista, por_sello = [], []
    for s in sets:
        c = Counter(t["artist"].split(",")[0].strip().lower()
                    for t in s["tracks"] if t["artist"])
        if c:
            por_artista.append(max(c.values()))
        cl = Counter((t.get("label") or "").strip().lower()
                     for t in s["tracks"] if t.get("label"))
        if cl:
            por_sello.append(max(cl.values()))
    if por_artista:
        out["repeticion"] = {
            "max_artista_observado": max(por_artista),
            "media_max_artista": round(statistics.mean(por_artista), 2),
            "max_sello_observado": max(por_sello) if por_sello else None,
        }

    # separacion entre temas del mismo productor; en la referencia, la cifra principal es
    # sin los b2b (dos DJs se pasan temas del mismo productor a proposito) y aparte con ellos
    sin_b2b = [s for s in sets if not B2B.search(s.get("dj", ""))]
    out["separacion"] = separacion(sin_b2b)
    if len(sin_b2b) < len(sets):
        out["separacion_con_b2b"] = separacion(sets)
    return out


# -- veredictos -------------------------------------------------------------
def _pct(m: dict | None, campo: str = "viol_pct") -> str:
    return f"{m[campo]:.0%}" if m and m.get(campo) is not None else "s/d"


def _veredicto_costo(ruta: str, metrica: str, texto: str, v: object, tabla: str | None,
                     prop: dict, ref: dict, toc: dict) -> dict:
    """Una regla con duro=false no es un tope: no se refuta ni se sostiene como tal.

    Si tiene tabla de costo, la pregunta es si la tabla sigue a los pros. La fuente es la de
    la tabla: los pases con key de Rekordbox en los dos temas, si los hay.
    """
    m = ref.get(f"{metrica}_rb") or ref.get(metrica)
    fuente = "con key de Rekordbox en los dos temas" if ref.get(f"{metrica}_rb") else "de referencia"
    pasan = (f"Pasan de {v}: pros {_pct(m)} (n={m['n'] if m else 0}), lo tocado {_pct(toc.get(metrica))}, "
             f"lo propio {_pct(prop.get(metrica))} (circular: lo armo el solver).")
    if not m:
        return {"veredicto": "SIN DATOS", "detalle": "regla de costo sin pases de referencia para medirla."}
    if tabla is None or not m.get("dist"):
        return {"veredicto": "COSTO, NO TOPE",
                "detalle": f"duro=false: no filtra, asi que no se juzga como tope. En sets reales el "
                           f"{m['viol_pct']:.0%} de las transiciones " + texto.format(v=v) + f" (n={m['n']})."}
    aj = ajuste_costo(m["dist"], R.get(tabla))
    fuera = [f for f in aj["filas"] if not f["ok"]]
    filas = ", ".join(f"{f['d']}: {f['tabla']:.1f}/{f['pros']:.2f}+-{f['ee']:.2f}" for f in aj["filas"])
    if m["n"] < N_MINIMO_PARA_REFUTAR:
        veredicto = "MUESTRA INSUFICIENTE"
    else:
        veredicto = "COSTO QUE SIGUE A LOS PROS" if not fuera else "COSTO A AJUSTAR"
    detalle = (f"duro=false: no se juzga como tope. {tabla} contra los pases {fuente} (n={aj['n']}), "
               f"distancia: tabla/pros+-error: {filas}. ")
    detalle += ("Todas dentro de " + f"{ERRORES_ESTANDAR_TOLERADOS:g} errores. " if not fuera else
                "Se apartan: " + ", ".join(str(f["d"]) for f in fuera) + ". ")
    return {"veredicto": veredicto, "detalle": detalle + pasan, "ajuste_costo": aj,
            "tabla": tabla, "referencia_fuente": fuente}


def veredictos(prop: dict, ref: dict, toc: dict | None = None) -> list[dict]:
    """Confronta cada regla con lo que hacen los sets reales: las duras como tope, las de costo
    contra la distribucion de los pros."""
    pruebas = [
        ("armonia.max_camelot_dist", "camelot", "salta la rueda mas de {v}", "armonia.costo_por_distancia"),
        ("bpm.max_salto", "bpm", "salta mas de {v} BPM", None),
        ("energia.max_escalon", "escalon_energia", "escalon de energia mayor a {v}", None),
        ("repeticion.separacion_minima", "separacion",
         "repite un productor a menos de {v} temas de la vez anterior", None),
    ]
    out = []
    for ruta, metrica, texto, tabla in pruebas:
        v = R.get(ruta)
        m_ref, m_pro = ref.get(metrica), prop.get(metrica)
        item = {
            "regla": ruta, "valor": v, "dura": R.es_dura(ruta),
            "porque": R.porque(ruta),
            "propio_viol_pct": m_pro["viol_pct"] if m_pro else None,
            "tocado_viol_pct": (toc or {}).get(metrica, {}).get("viol_pct"),
            "referencia_viol_pct": m_ref["viol_pct"] if m_ref else None,
            "n_referencia": m_ref["n"] if m_ref else 0,
        }
        m_toc = (toc or {}).get(metrica)
        if not R.es_dura(ruta):
            item.update(_veredicto_costo(ruta, metrica, texto, v, tabla, prop, ref, toc or {}))
            out.append(item)
            continue
        if not m_ref and m_toc:
            # Lo tocado no es circular — no lo produjo el solver — pero es la
            # practica propia, no la de un DJ de referencia. Puede mostrar que
            # la regla no describe lo que uno hace; no puede probar que la regla
            # este mal. Por eso matiza y nunca refuta.
            item["veredicto"] = ("CONTRADICHA POR LO TOCADO"
                                 if m_toc["viol_pct"] > UMBRAL_REFUTACION
                                 else "COMPATIBLE CON LO TOCADO")
            item["detalle"] = (
                f"sin setlists de referencia todavia. En los sets que SI se "
                f"tocaron, el {m_toc['viol_pct']:.0%} de las transiciones "
                + texto.format(v=v) + f" (n={m_toc['n']}, cobertura 100%). "
                "Eso dice que la regla no describe la practica propia — no que "
                "la regla este mal. Para eso hacen falta setlists de otros DJs.")
        elif not m_ref:
            item["veredicto"] = "SIN DATOS"
            item["detalle"] = (
                "no hay setlists de referencia ni historial con este campo. "
                "Cargar con scripts/ingest_setlist.py o scripts/ingest_history.py")
        elif m_ref["n"] < N_MINIMO_PARA_REFUTAR:
            item["veredicto"] = "MUESTRA INSUFICIENTE"
            item["detalle"] = (
                f"solo {m_ref['n']} transiciones de referencia con este dato "
                f"(hacen falta {N_MINIMO_PARA_REFUTAR}). Se viola el "
                f"{m_ref['viol_pct']:.0%} pero con esa n no se decide nada. "
                "Cargar mas setlists con scripts/buscar_setlists.py.")
        elif m_ref["viol_pct"] > UMBRAL_REFUTACION:
            item["veredicto"] = "REFUTADA"
            item["detalle"] = (
                f"en sets reales el {m_ref['viol_pct']:.0%} de las transiciones "
                + texto.format(v=v)
                + f" (n={m_ref['n']}). Si esos sets funcionan, la regla dura sobra: "
                  "deberia pasar a penalizacion con peso, no a filtro.")
        elif m_ref["viol_pct"] > 0.05:
            item["veredicto"] = "MATIZADA"
            item["detalle"] = (
                f"se viola el {m_ref['viol_pct']:.0%} de las veces en sets reales "
                f"(n={m_ref['n']}): es una regla con excepciones, no absoluta. "
                "Vale como default con escape explicito.")
        else:
            item["veredicto"] = "SOSTENIDA"
            item["detalle"] = (f"los sets reales tambien la cumplen "
                               f"({m_ref['viol_pct']:.0%} de violaciones, "
                               f"n={m_ref['n']}).")
        m_rb = ref.get(f"{metrica}_rb")
        if m_rb:
            # Dato aparte, no cambia el veredicto: es una submuestra sesgada (los temas de los pros
            # que el DJ tiene en su biblioteca), no la version limpia del numero de arriba.
            dato = "key" if metrica == "camelot" else "BPM"
            item["referencia_rb_viol_pct"], item["n_referencia_rb"] = m_rb["viol_pct"], m_rb["n"]
            item["detalle"] += (f" Con {dato} de Rekordbox en los dos temas (los que el DJ tiene): "
                                f"{m_rb['viol_pct']:.0%} (n={m_rb['n']}).")
        if metrica == "separacion":
            item["detalle"] += " " + _detalle_separacion(prop, ref, toc or {})
        out.append(item)

    fuente = ref if ref.get("forma") else (toc or {})
    etiqueta = "sets de referencia" if ref.get("forma") else "los sets tocados"
    if fuente.get("forma"):
        obs = fuente["forma"]["pico_pct_mediana"]
        decl = R.get("energia.pico_en_pct")
        out.append({
            "regla": "energia.pico_en_pct", "valor": decl, "dura": False,
            "porque": R.porque("energia.pico_en_pct"),
            "veredicto": "AJUSTAR" if abs(obs - decl) > 0.08 else "SOSTENIDA",
            "detalle": (f"en {etiqueta} el pico cae a la mediana del {obs:.0%} "
                        f"del set; la regla dice {decl:.0%}."),
            "n_referencia": fuente["forma"]["n_sets"],
        })
        # La regla que se mide es la que CORRE: `cierre_no_baja_del_inicio`.
        # `baja_minima_al_cierre` esta en 0.0 desde la v1.12.0, o sea apagada, y
        # reportarla como dura era afirmar que rige algo que no rige.
        arriba = fuente["forma"]["cierra_arriba_pct"]
        abajo = fuente["forma"]["cierra_abajo_del_inicio_pct"]
        out.append({
            "regla": "energia.cierre_no_baja_del_inicio",
            "valor": R.get("energia.cierre_no_baja_del_inicio"),
            "dura": R.es_dura("energia.cierre_no_baja_del_inicio"),
            "porque": R.porque("energia.cierre_no_baja_del_inicio"),
            # Es una decision del DJ, asi que la referencia no la refuta: se
            # reporta el numero y se dice de quien es la decision.
            "veredicto": ("DECISION DEL DJ - la referencia no la refuta"
                          if R.es_decision_del_dj("energia.cierre_no_baja_del_inicio")
                          else "CONTRADICHA POR LO TOCADO" if abajo > UMBRAL_REFUTACION
                          else "COMPATIBLE CON LO TOCADO"),
            "detalle": (f"el {abajo:.0%} de {etiqueta} termina POR DEBAJO de donde "
                        f"arranco, y el {arriba:.0%} termina a menos de "
                        f"{fuente['forma']['cerca_del_pico']} de su propio pico."),
            "n_referencia": fuente["forma"]["n_sets"],
        })
    return out


def _detalle_separacion(prop: dict, ref: dict, toc: dict) -> str:
    """Lo que hace cada corpus con dos temas del mismo productor, en una frase."""
    partes = []
    for nombre, m in (("pros", ref.get("separacion")), ("lo tocado", toc.get("separacion")),
                      ("lo propio", prop.get("separacion"))):
        if m and m.get("n_sets"):
            partes.append(f"{nombre} {_pct(m, 'sets_pegan_pct')} de los sets pega dos y "
                          f"{_pct(m, 'sets_menos_de_3_pct')} repite a menos de 3 "
                          f"({m['n_sets']} sets; de {m['n']} repeticiones, {_pct(m, 'rep_pegadas_pct')} pegadas, "
                          f"{_pct(m, 'rep_menos_de_3_pct')} a menos de 3 y {_pct(m, 'rep_menos_de_5_pct')} a menos de 5)")
    con = ref.get("separacion_con_b2b")
    extra = (f" Con los b2b ({con['n_sets']} sets): {_pct(con, 'sets_pegan_pct')} y "
             f"{_pct(con, 'sets_menos_de_3_pct')}.") if con else ""
    return ("Sin b2b ni las producciones del propio DJ: " + "; ".join(partes) + "." + extra
            + " Lo propio es circular: lo armo el solver.")


def sin_lector() -> list[str]:
    """Reglas que existen en el JSON y que ningun `R.get()` del repo pide.

    Una regla sin lector es peor que no tenerla: alguien la edita esperando que
    cambie algo y no cambia nada. Aparecieron 21 asi, y dos con dano concreto:
    `estilo.peso_mezcla_genero` en 8.0 al lado de `genero.peso_mezcla` en 1.5,
    que es la que corre, y `detonantes.umbral_energia` en 7.5 mientras el mismo
    7.5 esta hardcodeado en exportar_copia.py.

    Busca el texto de la ruta en `scripts/` y `src/`. Una ruta armada por
    concatenacion no la ve y da un falso positivo; preferible eso a dar por
    leida una regla muerta.
    """
    codigo = []
    for d in ("scripts", "src"):
        for f in (RAIZ / d).rglob("*.py"):
            if "archive" in f.parts or "__pycache__" in f.parts:
                continue
            codigo.append(f.read_text(encoding="utf-8", errors="replace"))
    todo = chr(10).join(codigo)
    fuera = []
    for ruta in sorted(R.todas()):
        if ruta.split(".")[-1].startswith("_"):
            continue                      # _estado, _comentario: son notas
        if (chr(34) + ruta + chr(34)) in todo or (chr(39) + ruta + chr(39)) in todo:
            continue
        fuera.append(ruta)
    return fuera


# -- salida -----------------------------------------------------------------
def imprimir(nombre: str, m: dict) -> None:
    print(f"\n{'=' * 72}\nCORPUS {nombre}")
    if not m.get("n_sets"):
        print("  vacio")
        return
    print(f"  {m['n_sets']} sets, {m['n_tracks']} tracks")
    if m.get("cobertura"):
        c = m["cobertura"]
        marca = "" if c["pct"] >= COBERTURA_MINIMA else "   <-- MUESTRA INSUFICIENTE"
        print(f"  cobertura {c['pct']:.0%}  ({c['por_id']} por ContentID + "
              f"{c['por_nombre']} por nombre de {c['total']}){marca}")
    if m.get("limpieza"):
        lp = m["limpieza"]
        print(f"  releidos de la biblioteca: {lp.get('releidos', 0)} temas; descartados: "
              f"{lp.get('bpm_descartado', 0)} BPM fuera de 105-135, "
              f"{lp.get('energia_1.4_descartada', 0)} energias 1.4")
    # una regla de costo no se "viola": se pasa del valor y paga
    rueda = ("viola>" if R.es_dura("armonia.max_camelot_dist") else "pasa de ") + str(R.get("armonia.max_camelot_dist"))
    if "camelot" in m:
        c = m["camelot"]
        print(f"  Camelot   n={c['n']:4d}  {rueda}: "
              f"{c['viol_pct']:6.1%}  media={c['media']}  dist={c['dist']}")
    if "camelot_rb" in m:
        c = m["camelot_rb"]
        print(f"   key RB en los dos temas  n={c['n']:4d}  {rueda}: "
              f"{c['viol_pct']:6.1%}  media={c['media']}  dist={c['dist']}")
    if "bpm" in m:
        b = m["bpm"]
        print(f"  BPM       n={b['n']:4d}  viola>{R.get('bpm.max_salto')}: "
              f"{b['viol_pct']:6.1%}  media={b['media']}  p90={b['p90']}  max={b['max']}")
    if "bpm_rb" in m:
        b = m["bpm_rb"]
        print(f"   BPM RB en los dos temas  n={b['n']:4d}  viola>{R.get('bpm.max_salto')}: "
              f"{b['viol_pct']:6.1%}  media={b['media']}  p90={b['p90']}  max={b['max']}")
    if "escalon_energia" in m:
        e = m["escalon_energia"]
        print(f"  Energia   n={e['n']:4d}  viola>{R.get('energia.max_escalon')}: "
              f"{e['viol_pct']:6.1%}  media={e['media']}  p90={e['p90']}")
    if "forma" in m:
        f = m["forma"]
        print(f"  Forma     {f['n_sets']} sets  pico mediana={f['pico_pct_mediana']:.0%}  "
              f"cierran arriba={f['cierra_arriba_pct']:.0%}")
    if "repeticion" in m:
        r = m["repeticion"]
        print(f"  Repeticion  max artista en un set={r['max_artista_observado']}  "
              f"media={r['media_max_artista']}  max sello={r['max_sello_observado']}")
    for clave_sep, etiqueta in (("separacion", "Separacion"), ("separacion_con_b2b", " con b2b")):
        sp = m.get(clave_sep)
        if sp and sp.get("n_sets"):
            print(f"  {etiqueta:10s}{sp['n_sets']:4d} sets  pegan dos del mismo productor: {sp['sets_pegan_pct']:.1%}  "
                  f"repiten a menos de 3: {sp['sets_menos_de_3_pct']:.1%}  | {sp['n']} repeticiones: "
                  f"pegadas {sp['rep_pegadas_pct']:.1%}  <3 {sp['rep_menos_de_3_pct']:.1%}  "
                  f"<5 {sp['rep_menos_de_5_pct']:.1%}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-propio", action="store_true")
    ap.add_argument("--incluir-pools", action="store_true",
                    help="mide tambien los [POOL], que no tienen orden de ejecucion")
    ap.add_argument("--json", type=Path, help="guarda el informe completo")
    ap.add_argument("--crudo", action="store_true",
                    help="key, BPM y energia de TOCADO y REFERENCIA tal cual vienen (como antes del 2026-12-18)")
    args = ap.parse_args()

    print(f"reglas v{R.version}  -  umbral de refutacion {UMBRAL_REFUTACION:.0%}"
          + ("  -  CRUDO: sin releer de la biblioteca ni descartar" if args.crudo else ""))
    sets_propios = corpus_propio(args.incluir_pools)
    prop = medir(sets_propios)
    total, por_id, por_nombre = _COBERTURA
    if total:
        prop["cobertura"] = {"total": total, "por_id": por_id,
                             "por_nombre": por_nombre,
                             "pct": (por_id + por_nombre) / total}
    indice = None if args.crudo else indice_biblioteca()
    toc = medir(corpus_tocado(indice))
    ref = {} if args.solo_propio else medir(corpus_referencia(indice))
    imprimir("PROPIO — armado por el solver (data/set_targets)", prop)
    imprimir("TOCADO — historial real de Rekordbox (data/tocados)", toc)
    imprimir("REFERENCIA — otros DJs (data/setlists)", ref)

    print(f"\n{'=' * 72}\nVEREDICTOS")
    vs = veredictos(prop, ref, toc)
    for v in vs:
        print(f"\n  [{v['veredicto']}] {v['regla']} = {v['valor']}")
        print(f"    {v['detalle']}")

    print(f"\n{'=' * 72}\nHIGIENE DE LAS REGLAS")
    for ruta, msg in R.conflictos():
        print(f"  [CONFLICTO] {ruta}: {msg}")
    sin = R.sin_evidencia()
    if sin:
        print(f"  [SIN EVIDENCIA] reglas duras que nadie midio: {', '.join(sin)}")
    huerfanas = sin_lector()
    if huerfanas:
        print(f"  [SIN LECTOR] {len(huerfanas)} reglas que ningun codigo lee "
              f"(editarlas no cambia nada):")
        for r in huerfanas:
            print(f"      {r}")

    if args.json:
        args.json.write_text(json.dumps(
            {"version_reglas": R.version, "crudo": args.crudo, "propio": prop, "referencia": ref,
             "tocado": toc, "veredictos": vs, "conflictos": R.conflictos()},
            ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n  informe -> {args.json}")


if __name__ == "__main__":
    main()
