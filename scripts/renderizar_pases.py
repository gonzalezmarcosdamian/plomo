"""
Renderiza, de a uno, los pases de unos sets y de su arbol que no estan en data/medidas/pases.json.

POR QUE
-------
Despues de cada cambio a un set habia que buscar a mano que pases eran nuevos, armar una lista por
pase y correr mezclar_lista.py. El revisor freno 3 de 8 compuertas por un pase sin render, y el
17/12 Magma, Crisopea y Lost in My Head se renderizaron con un JSON que despues se perdio: el
registro los seguia dando por no escuchados.

QUE RENDERIZA
-------------
Los pares seguidos de los sets, de los caminos del arbol (que traen los saltos entre ramas) y de sus
puentes que no tienen render en el registro ni sonaron seguidos en el CDJ (data/tandas_pen). Es la
cuenta de revisar_set.py sin los cruces del pool, que no cortan.

Los pases que van uno detras de otro en la misma lista salen en un solo render, una tira (Pulente >
Crisopea > Evo es un render, no dos), con mezclar_lista.py entero y al tempo del set: la mediana del
set, o la del camino si el pase es solo del arbol. Es lo que haria mezclar.py con el set entero: el
pase del tema k al k+1 depende solo de esos dos temas y del tempo (plomo.mezcla_motor.planificar),
y por eso 168 y 169 se mezclan a 123 aunque una tira de dos temas tenga otra mediana. Cada render deja
su JSON en postproduction/mixes y sus pases en el registro (los anota mezclar.py); el WAV se borra.

De a uno: un candado evita dos renderizar_pases a la vez, y antes de cada render se espera a que no
corra ningun otro mezclar.py (dos renders juntos cuelgan la PC y pisan el registro).

USO
---
    python scripts/renderizar_pases.py 168 169 --arbol navidad --dry     # lista lo que falta
    python scripts/renderizar_pases.py 168 169 --arbol navidad           # renderiza, de a uno
    python scripts/renderizar_pases.py 168 169 --arbol navidad --fondo   # lo mismo, en segundo plano

Sale con 0 si todo quedo en el registro, 1 si algun render fallo o no anoto sus pases. Solo lee
master.db (mode=ro). Escribe postproduction/mixes/*.json, data/medidas/pases.json (por mezclar.py) y,
con --fondo, postproduction/mixes/renderizar_pases.log.
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable, Iterator
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

from plomo import pases as registro  # noqa: E402
from plomo.lugares import desplegar, version_de  # noqa: E402

MIXES = RAIZ / "postproduction" / "mixes"
LOG = MIXES / "renderizar_pases.log"
CANDADO = MIXES / ".renderizar_pases.lock"
MEZCLAR_LISTA = RAIZ / "scripts" / "mezclar_lista.py"
ESPERA_S = 15
RENDERS = ("mezclar.py", "mezclar_lista.py")

Par = tuple[str, str]


@dataclasses.dataclass(frozen=True)
class Tira:
    """Temas seguidos cuyos pases faltan todos, para un solo render."""
    contexto: str          # de donde sale el orden: "168v24", "navidad_AAA165", ...
    ids: tuple[str, ...]
    tempo: float

    @property
    def pares(self) -> list[Par]:
        return list(zip(self.ids, self.ids[1:]))


# --- que falta --------------------------------------------------------------------------------

def _slug(texto: str) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", texto)


def _tempo(ids: Iterable[str], bpm: dict[str, float], defecto: float) -> float:
    valores = [bpm[c] for c in ids if c in bpm]
    return float(statistics.median(valores)) if valores else defecto


def secuencias(f, bpm: dict[str, float]) -> list[tuple[str, list[str], float]]:
    """(contexto, orden, tempo) de cada lista donde se tocan pases: los sets primero, despues los
    caminos del arbol y al final los puentes sueltos (al tempo del primer set)."""
    out = []
    for n, r in f.recetas.items():
        ids = [str(t["content_id"]) for t in r["tracks"]]
        out.append((f"{n}{version_de(r.get('_nota')) or ''}", ids, _tempo(ids, bpm, 123.0)))
    principal = out[0][2] if out else 123.0
    arbol = f.arbol or {}
    for nombre, tramos in (arbol.get("caminos") or {}).items():
        ids = desplegar(arbol, tramos)
        out.append((f"{f.arbol_nombre}_{_slug(nombre)}", ids, _tempo(ids, bpm, principal)))
    for p in arbol.get("puentes", []):
        out.append((f"{f.arbol_nombre}_puente", [str(p["sale"]), str(p["entra"])], principal))
    return out


def faltan(pares: Iterable[Par], medidas: dict[Par, dict], cdj: dict[Par, str]) -> set[Par]:
    """Los pares sin render en el registro y que no sonaron seguidos en el CDJ."""
    return {p for p in pares if p not in medidas and p not in cdj}


def tiras(secs: Iterable[tuple[str, list[str], float]], falta: set[Par]) -> list[Tira]:
    """Cada tramo seguido de pases que faltan, en la primera lista donde aparece. Un pase que ya
    salio en una tira no se repite en otra."""
    hechos: set[Par] = set()
    out = []
    for contexto, ids, tempo in secs:
        actual: list[str] = []
        for a, b in zip(ids, ids[1:]):
            if (a, b) in falta and (a, b) not in hechos:
                actual = actual or [a]
                actual.append(b)
                hechos.add((a, b))
                continue
            if actual:
                out.append(Tira(contexto, tuple(actual), tempo))
            actual = []
        if actual:
            out.append(Tira(contexto, tuple(actual), tempo))
    return out


def sin_importar(t: Tira) -> list[str]:
    """Ids que no son de la biblioteca (un muzpa: sin importar): mezclar no los encuentra."""
    return [c for c in t.ids if not c.isdigit()]


def pendientes(sets: list[str], arbol: str | None) -> tuple[list[Tira], dict[str, str]]:
    """Las tiras que faltan renderizar y los nombres de los temas, leyendo recetas y arbol del disco."""
    import revisar_set as R
    from plomo.pool import por_id
    f = R.cargar(R.Lector(), sets, arbol, [])
    pool = por_id(RAIZ / "data")
    bpm = {cid: float(t["bpm"]) for cid, t in pool.items() if t.get("bpm")}
    pares = R.pares_a_escuchar(f, {})
    falta = faltan(pares, registro.ultimo_por_par(registro.leer()), R.pares_del_cdj())
    return tiras(secuencias(f, bpm), falta), R._nombres(f)


# --- renderizar -------------------------------------------------------------------------------

def nombre_de_render(t: Tira, nombres: dict[str, str], carpeta: Path = MIXES) -> str:
    """'pase_168v24_Zanzibar_Inferno', sin pisar un render anterior con el mismo nombre."""
    def palabra(cid: str) -> str:
        return _slug((nombres.get(cid) or cid).split(" (")[0])[:20] or cid
    base = f"pase_{t.contexto}_{palabra(t.ids[0])}_{palabra(t.ids[-1])}"
    nombre, k = base, 2
    while (carpeta / f"{nombre}_mix.json").exists():
        nombre, k = f"{base}_{k}", k + 1
    return nombre


def _otros_renders() -> list[int]:
    import psutil
    yo = os.getpid()
    out = []
    for p in psutil.process_iter(["pid", "cmdline"]):
        try:
            linea = " ".join(p.info["cmdline"] or [])
        except (psutil.Error, TypeError):
            continue
        if p.info["pid"] != yo and "python" in linea.lower() and any(r in linea for r in RENDERS):
            out.append(p.info["pid"])
    return out


def esperar_turno() -> None:
    """Un render por vez en la PC: si corre otro mezclar.py (otra sesion), se espera."""
    avisado = False
    while otros := _otros_renders():
        if not avisado:
            print(f"  esperando: hay otro render corriendo (pid {', '.join(map(str, otros))})", flush=True)
            avisado = True
        time.sleep(ESPERA_S)


def _vivo(pid: int) -> bool:
    import psutil
    try:
        return "renderizar_pases" in " ".join(psutil.Process(pid).cmdline())
    except (psutil.Error, ValueError):
        return False


@contextlib.contextmanager
def candado(ruta: Path = CANDADO) -> Iterator[None]:
    """Dos renderizar_pases no corren a la vez: el segundo espera al primero. Un candado de un
    proceso que ya no existe (un corte) se saca solo."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    avisado = False
    while True:
        try:
            fd = os.open(ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                pid = int(ruta.read_text(encoding="utf-8").strip() or 0)
            except (OSError, ValueError):
                pid = 0
            if not _vivo(pid):
                ruta.unlink(missing_ok=True)
                continue
            if not avisado:
                print(f"  esperando: otro renderizar_pases (pid {pid}) tiene el turno", flush=True)
                avisado = True
            time.sleep(ESPERA_S)
    try:
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        yield
    finally:
        ruta.unlink(missing_ok=True)


def renderizar(t: Tira, nombre: str, carpeta: Path = MIXES) -> int:
    """Corre mezclar_lista.py con la tira entera y borra el WAV. Devuelve el codigo de salida."""
    tmp = Path(tempfile.mkdtemp(prefix="plomo_pase_"))
    try:
        lista = tmp / "lista.json"
        lista.write_text(json.dumps({"orden": [{"content_id": c} for c in t.ids]}), encoding="utf-8")
        cmd = [sys.executable, str(MEZCLAR_LISTA), str(lista), nombre, "--tempo", f"{t.tempo:g}"]
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        r = subprocess.run(cmd, cwd=RAIZ, env=env)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    wav = carpeta / f"{nombre}_mix.wav"
    if wav.exists():
        wav.unlink()
        print(f"  WAV borrado: {wav.name} (queda {wav.with_suffix('.json').name})", flush=True)
    return r.returncode


def lo_que_quedo(t: Tira, nombre: str, carpeta: Path = MIXES) -> tuple[list[dict], list[Par]]:
    """Las entradas del registro de este render, y los pares de la tira que no quedaron."""
    json_render = registro._relativa(carpeta / f"{nombre}_mix.json")
    por_par = {(e["sale"], e["entra"]): e for e in registro.leer() if e.get("render") == json_render}
    return [por_par[p] for p in t.pares if p in por_par], [p for p in t.pares if p not in por_par]


def fila(e: dict) -> str:
    def v(campo: str, unidad: str) -> str:
        return "sin medir" if e.get(campo) is None else f"{e[campo]} {unidad}"
    return (f"{e['sale_tema']} > {e['entra_tema']}: golpe {v('golpe_ms', 'ms')}, volumen {v('volumen_db', 'dB')}, "
            f"pozo {v('pozo_db', 'dB')}  {'ok' if e.get('ok') else 'REVISAR'}")


def correr(lista: list[Tira], nombres: dict[str, str]) -> int:
    """Renderiza las tiras de a una y verifica cada una contra el registro. Devuelve las fallas."""
    fallas, tabla = 0, []
    with candado():
        for k, t in enumerate(lista, 1):
            nombre = nombre_de_render(t, nombres)
            print(f"\n[{k}/{len(lista)}] {nombre}: {' > '.join(nombres.get(c, c) for c in t.ids)} "
                  f"a {t.tempo:g} BPM", flush=True)
            esperar_turno()
            codigo = renderizar(t, nombre)
            entradas, no = lo_que_quedo(t, nombre)
            tabla += entradas
            if codigo or no:
                fallas += 1
                print(f"  FALLO: mezclar_lista salio con {codigo}; sin anotar: "
                      f"{', '.join(f'{nombres.get(a, a)} > {nombres.get(b, b)}' for a, b in no) or 'nada'}", flush=True)
    print("\n== pases renderizados (leidos del registro)")
    for e in tabla:
        print(f"   {fila(e)}")
    print(f"\n{len(tabla)} pases en el registro, {fallas} render(s) con problemas")
    return fallas


# --- en segundo plano -------------------------------------------------------------------------

def comando(sets: list[str], arbol: str | None) -> list[str]:
    return [sys.executable, str(Path(__file__).resolve()), *sets, *(["--arbol", arbol] if arbol else [])]


def lanzar_en_fondo(sets: list[str], arbol: str | None, log: Path = LOG) -> int:
    """Lanza este script desprendido de la consola, con la salida a `log`. Devuelve el pid."""
    log.parent.mkdir(parents=True, exist_ok=True)
    banderas = 0
    if os.name == "nt":
        banderas = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
                    | subprocess.CREATE_NO_WINDOW)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    with open(log, "a", encoding="utf-8") as salida:
        salida.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(sets)} --arbol {arbol}\n")
        salida.flush()
        for extra in ((0x01000000,) if os.name == "nt" else ()) + (0,):   # CREATE_BREAKAWAY_FROM_JOB si se puede
            try:
                p = subprocess.Popen(comando(sets, arbol), cwd=RAIZ, env=env, stdin=subprocess.DEVNULL,
                                     stdout=salida, stderr=subprocess.STDOUT, creationflags=banderas | extra,
                                     close_fds=True)
                return p.pid
            except OSError:
                if not extra:
                    raise
    raise OSError("no se pudo lanzar")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="+", help="numeros de set, ej. 168 169")
    ap.add_argument("--arbol", help="nombre del arbol en data/arboles, ej. navidad")
    ap.add_argument("--dry", action="store_true", help="solo lista lo que falta")
    ap.add_argument("--fondo", action="store_true", help="se lanza en segundo plano y vuelve enseguida")
    a = ap.parse_args()
    lista, nombres = pendientes(a.sets, a.arbol)
    sueltos = [t for t in lista if sin_importar(t)]
    lista = [t for t in lista if not sin_importar(t)]
    print(f"pases sin render: {sum(len(t.pares) for t in lista)} en {len(lista)} render(s)")
    for t in lista:
        print(f"   [{t.contexto}, {t.tempo:g} BPM] {' > '.join(nombres.get(c, c) for c in t.ids)}")
    for t in sueltos:
        print(f"   SIN IMPORTAR, no se renderiza: {' > '.join(nombres.get(c, c) for c in t.ids)}")
    if a.dry or not lista:
        return
    if a.fondo:
        pid = lanzar_en_fondo(a.sets, a.arbol)
        print(f"en segundo plano (pid {pid}); la salida va a {LOG}")
        return
    sys.exit(1 if correr(lista, nombres) else 0)


if __name__ == "__main__":
    main()
