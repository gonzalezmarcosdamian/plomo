# -*- coding: utf-8 -*-
"""El estado de unos sets en un comando: receta, Spotify, Rekordbox, pases sin escuchar y el pen.

POR QUE (2026-12-18)
--------------------
Saber "donde esta" un set eran cinco comandos sueltos: abrir la receta, comparar Spotify a ojo,
pasar_a_rekordbox --verificar, revisar_set y sync_pen --verificar. Este los junta y no escribe nada.

QUE MIRA
--------
1. La receta: version (la del `_nota`), cuantos temas, el pool si tiene.
2. Spotify: la lista publicada (data/spotify_playlists.json) contra la receta, tema por tema y el
   nombre. Lee con spotify_sync, sin escribir y sin buscar temas (no gasta cuota de busqueda): los
   temas de la receta que no estan en data/spotify_matches.json se cuentan aparte. Sin permiso o
   sin cuota lo dice y sigue.
3. Rekordbox: lo mismo que pasar_a_rekordbox --verificar (master.db en solo lectura).
4. Pases sin escuchar, textos viejos y bitacora: los encabezados de revisar_set.
5. El pen: sync_pen --verificar si esta enchufado (pide Rekordbox cerrado). Si no esta, el pendiente
   (data/pen_pendiente.json): que le falta y que le sobra segun la ultima lectura guardada del pen,
   recalculado contra master.db en solo lectura y sin escribir el archivo.

Uso:
    python scripts/estado_sets.py 168 169 --arbol navidad
    python scripts/estado_sets.py 168 --pool 168 --sin-spotify --sin-pen

`--pool`: los sets cuyo `_pool` tambien se mira; sin el flag, los que tienen un pool con nombre.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

TARGETS = RAIZ / "data" / "set_targets"
ARBOLES = RAIZ / "data" / "arboles"
SPOTIFY_LISTAS = RAIZ / "data" / "spotify_playlists.json"
SPOTIFY_MATCHES = RAIZ / "data" / "spotify_matches.json"
SPOTIFY_PUBLICADO = RAIZ / "data" / "spotify_publicado.json"
_VERSION = re.compile(r"\s*(v\d+)\b")


def _leer(p: Path, si_falta: dict | None = None) -> dict:
    if si_falta is not None and not p.exists():
        return si_falta
    return json.loads(p.read_text(encoding="utf-8"))


def version_de(nota) -> str | None:
    """La version con la que arranca el `_nota` ('v24 (2026-12-17): ...'); si es una lista, la primera."""
    texto = nota[0] if isinstance(nota, list) and nota else nota
    m = _VERSION.match(texto) if isinstance(texto, str) else None
    return m.group(1) if m else None


def pools_por_defecto(recetas: dict[str, dict]) -> set[str]:
    """Los sets que tienen un pool con nombre: esa lista existe en Rekordbox."""
    return {n for n, r in recetas.items() if (r.get("_pool") or {}).get("nombre")}


def linea_receta(n: str, receta: dict, con_pool: bool) -> str:
    pool = receta.get("_pool") or {}
    partes = [version_de(receta.get("_nota")) or "sin version", f"{len(receta['tracks'])} temas"]
    if con_pool and pool.get("tracks"):
        partes.append(f"pool {len(pool['tracks'])}")
    return f"  {n}  {' · '.join(partes)} · {receta['name']}"


# --- Spotify ------------------------------------------------------------------------------------

def uris_de_receta(receta: dict, matches: dict) -> tuple[list[str], list[str]]:
    """(uris en el orden de la receta, temas sin match guardado). Sin buscar: no gasta cuota."""
    uris, sin = [], []
    for t in receta["tracks"]:
        m = matches.get(str(t["content_id"]))
        if m and m.get("uri"):
            uris.append(m["uri"])
        else:
            sin.append(f"{t.get('artist', '?')} - {t.get('title', '?')}")
    return uris, sin


def comparar_spotify(receta: dict, nombre_sp: str, uris_sp: list[str], matches: dict,
                     previo: dict | None) -> tuple[bool, list[str]]:
    """(coincide, lineas) de la lista leida contra la receta. Pura: no llama a Spotify."""
    from spotify_sync import describir, diferencia
    quiero, sin = uris_de_receta(receta, matches)
    nombres = {v["uri"]: v["nombre"] for v in matches.values() if isinstance(v, dict) and v.get("uri")}
    mismo_nombre = nombre_sp == receta["name"]
    iguales = uris_sp == quiero
    resumen = (f"{len(uris_sp)} temas en Spotify, {len(quiero)} de la receta con match"
               + (f" ({len(sin)} sin match guardado: no estan en Spotify o no se buscaron)" if sin else ""))
    lineas = [("coincide: " if iguales and mismo_nombre else "NO coincide: ") + resumen]
    if not mismo_nombre:
        lineas.append(f"  el nombre en Spotify es {nombre_sp!r} y la receta dice {receta['name']!r}")
    if not iguales:
        lineas += ["  " + x for x in describir(diferencia(uris_sp, quiero), uris_sp, quiero, nombres,
                                                "Spotify", "la receta")]
        if previo is not None:
            tocada = uris_sp != list(previo.get("uris") or [])
            lineas.append("  la cambiaron en Spotify desde lo ultimo publicado (Spotify manda: bajarlo a la receta)"
                          if tocada else "  Spotify sigue como se publico: falta publicar la receta")
    return iguales and mismo_nombre, lineas


def estado_spotify(sets: list[str], recetas: dict[str, dict]) -> list[str]:
    """Las lineas de Spotify, o por que no se pudo leer."""
    import requests
    listas = _leer(SPOTIFY_LISTAS, {})
    matches = _leer(SPOTIFY_MATCHES, {})
    publicado = _leer(SPOTIFY_PUBLICADO, {})
    try:
        from spotify_sync import Spotify, _leer as leer_lista, acceso
        sp = Spotify(acceso())
    except SystemExit as e:              # spotify_sync corta asi si falta el permiso de usuario
        return [f"  sin leer: {e}"]
    except KeyError as e:
        return [f"  sin leer: falta {e} en .env"]
    except requests.RequestException as e:
        return [f"  sin leer: {_motivo_http(e)}"]
    out = []
    for n in sets:
        pid = listas.get(n)
        if not pid:
            out.append(f"  {n}  no hay lista publicada (data/spotify_playlists.json): spotify_sync.py {n}")
            continue
        try:
            nombre_sp, temas = leer_lista(sp, pid)
        except requests.RequestException as e:
            out.append(f"  {n}  sin leer: {_motivo_http(e)}")
            continue
        _, lineas = comparar_spotify(recetas[n], nombre_sp, [u for u, _ in temas], matches, publicado.get(pid))
        out += [f"  {n}  {lineas[0]}"] + [f"     {x}" for x in lineas[1:]]
    return out


def _motivo_http(e) -> str:
    codigo = getattr(getattr(e, "response", None), "status_code", None)
    if codigo == 429:
        return "cuota de Spotify agotada (429): vuelve sola en unas horas"
    if codigo in (400, 401):
        return f"Spotify rechazo el permiso ({codigo}): python scripts/spotify_auth.py"
    return f"{type(e).__name__}: {e}"


# --- Rekordbox, revisar_set y pen ---------------------------------------------------------------

def estado_rekordbox(recetas: dict[str, dict], arbol: dict | None, pools: set[str]) -> list[str]:
    from pasar_a_rekordbox import _abrir_ro, comparar, listas_esperadas
    try:
        c = _abrir_ro()
        try:
            listas, total = comparar(c, listas_esperadas(recetas, arbol, pools))
        finally:
            c.close()
    except Exception as e:          # noqa: BLE001 - la base tomada o cualquier otra cosa: se informa
        return [f"  sin leer master.db: {type(e).__name__}: {e}"]
    out = [x.linea() for x in listas]
    out.append(f"  temas: {total['temas']} | sin cues: {total['sin_cues']} | loops: {total['loops']} "
               f"| integridad: {total['integridad']}")
    return out + [resumen_rekordbox(listas)]


def resumen_rekordbox(listas: list) -> str:
    """Separa lo que es solo un nombre por cambiar de lo que tiene otros temas o falta."""
    solo_nombre = sum(1 for x in listas if not x.ok and x.otro_nombre and x.hay == x.esperados)
    distintas = sum(1 for x in listas if not x.ok) - solo_nombre
    if not solo_nombre and not distintas:
        return "  TODO IGUAL A LA RECETA"
    partes = []
    if distintas:
        partes.append(f"{distintas} de {len(listas)} listas con otros temas o sin encontrar")
    if solo_nombre:
        partes.append(f"{solo_nombre} con los temas bien y el nombre viejo (se renombran en la proxima pasada)")
    return "  " + "; ".join(partes)


def comando_revisar(sets: list[str], arbol: str | None, pools: set[str]) -> list[str]:
    cmd = [sys.executable, str(RAIZ / "scripts" / "revisar_set.py"), *sets]
    if arbol:
        cmd += ["--arbol", arbol]
    if pools:
        cmd += ["--pool", *sorted(pools)]
    return cmd + ["--sin-ids"]


def encabezados_revisar(salida: str) -> list[str]:
    """Los encabezados de cada control ('== 1. Pases sin escuchar ...: 76 de 144'): el detalle
    lo da revisar_set solo, y su formato puede cambiar sin romper esto."""
    return ["  " + l.strip() for l in salida.splitlines() if l.lstrip().startswith("== ")]


def estado_pases(sets: list[str], arbol: str | None, pools: set[str]) -> list[str]:
    r = subprocess.run(comando_revisar(sets, arbol, pools), cwd=RAIZ, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = encabezados_revisar(r.stdout)
    if r.returncode not in (0, 1) or not out:
        cola = [l for l in r.stderr.splitlines() if l.strip()][-3:]
        out += [f"  revisar_set salio con {r.returncode}"] + ["  " + l for l in cola]
    out.append("  (el detalle: python scripts/revisar_set.py " + " ".join(comando_revisar(sets, arbol, pools)[2:]) + ")")
    return out


def estado_pen() -> list[str]:
    """Lo de sync_pen --verificar, llamado en el mismo proceso: lee el export.pdb del pen y master.db
    en solo lectura. Con Rekordbox abierto no: el pen se escribe recien cuando Rekordbox se cierra."""
    import sync_pen
    carpeta = sync_pen.CARPETA_PEN
    if not (carpeta / "export.pdb").exists():
        return ["  pen no conectado"] + lineas_pendiente()
    from plomo import rekordbox_app
    if rekordbox_app.esta_abierto():
        return ["  pen enchufado, sin verificar: Rekordbox esta abierto (el pen se escribe al cerrarlo)"]
    try:
        _, plan = sync_pen.informe(carpeta)
    except Exception as e:          # noqa: BLE001 - un pen a medio escribir o la base tomada: se informa
        return [f"  pen enchufado, sin leer: {type(e).__name__}: {e}"]
    return ([f"  pen: {'igual a la compu' if plan.ok else 'distinto de la compu'}"]
            + ["    " + l for l in sync_pen.lineas_informe(plan)])


def lineas_pendiente() -> list[str]:
    """Sin el pen: lo de sync_pen --pendiente, sin escribir data/pen_pendiente.json. Si la base no se
    puede leer, lo ultimo guardado, diciendo que no se recalculo."""
    import sync_pen
    from plomo import pen_pendiente
    extra = []
    try:
        p, _ = sync_pen.pendiente_sin_pen()
    except Exception as e:          # noqa: BLE001 - la base tomada o cualquier otra cosa: se informa
        p = pen_pendiente.leer()
        extra = [f"    (sin recalcular: {type(e).__name__}: {e})"]
    return (["  " + pen_pendiente.resumen(p)] + ["    " + l for l in pen_pendiente.detalle(p)] + extra)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="+", help="numeros de set, ej. 168 169")
    ap.add_argument("--arbol", help="nombre del arbol en data/arboles, ej. navidad")
    ap.add_argument("--pool", nargs="*", help="sets cuyo _pool tambien se mira (sin el flag: los que tienen pool)")
    ap.add_argument("--sin-spotify", action="store_true", help="no lee Spotify")
    ap.add_argument("--sin-pen", action="store_true", help="no mira el pen")
    a = ap.parse_args()
    recetas = {n: _leer(TARGETS / f"set_{n}.json") for n in a.sets}
    arbol = _leer(ARBOLES / f"{a.arbol}.json") if a.arbol else None
    pools = set(a.pool) if a.pool is not None else pools_por_defecto(recetas)
    if pools - set(a.sets):
        sys.exit(f"--pool {' '.join(sorted(pools))}: tiene que ser alguno de los sets")

    secciones = [("Recetas", lambda: [linea_receta(n, r, n in pools) for n, r in recetas.items()]),
                 ("Spotify", lambda: ["  (--sin-spotify)"] if a.sin_spotify else estado_spotify(a.sets, recetas)),
                 ("Rekordbox", lambda: estado_rekordbox(recetas, arbol, pools)),
                 ("Pases y textos (revisar_set)", lambda: estado_pases(a.sets, a.arbol, pools)),
                 ("Pen", lambda: ["  (--sin-pen)"] if a.sin_pen else estado_pen())]
    for titulo, calcular in secciones:
        print(f"\n== {titulo}", flush=True)
        print("\n".join(calcular()), flush=True)


if __name__ == "__main__":
    main()
