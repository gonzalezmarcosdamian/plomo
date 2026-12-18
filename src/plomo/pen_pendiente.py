# -*- coding: utf-8 -*-
"""Lo que le falta y le sobra al pen, sin tenerlo enchufado; y lo que vio cada corrida de sync_pen.

POR QUE (2026-12-18)
El pen era ~17% del costo de una sesion: el diagnostico se hacia a mano mirando capturas y
export.pdb, y que habia que hacer en el pen se sabia recien con el pen puesto.

1. data/pen_pendiente.json: que falta llevar al pen, que sobra (listas viejas para borrar) y desde
   cuando. Lo escriben sync_pen.py en cada corrida (con lo que leyo del pen), `sync_pen.py
   --pendiente` (master.db en solo lectura contra lo ultimo leido del pen) y marcar_cambio (anota
   las listas marcadas para el Sync Manager, sin abrir la base). Se reescribe solo si cambio algo.
2. outputs/pen_diagnostico/<fecha>_<modo>/ (outputs/ no va a git): lo que vio una corrida. Cada
   lectura del pen (pen_NN.json, con la copia de export.pdb y playlists3.sync), que esperaba y que
   encontro (comparacion_NN.json), las capturas que ya se sacaban para el OCR con lo que leyo
   (capturas/), la salida entera (salida.txt) y un veredicto corto (veredicto.txt).

UNA LISTA RENOMBRADA ENTRA COMO NUEVA
El Sync Manager no borra ni actualiza una lista que ya esta en el pen: la renombrada llega con el
nombre nuevo y la vieja queda. Por eso el pendiente compara por ruta: la nueva va "a llevar" y la
vieja "a borrar" (las 8 ramas de Navidad que pierden los minutos en el nombre, 2026-12-18).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .pen import Informe, Nodo, igual_nombre

RAIZ = Path(__file__).resolve().parents[2]
ARCHIVO = RAIZ / "data" / "pen_pendiente.json"
DIAGNOSTICOS = RAIZ / "outputs" / "pen_diagnostico"
GUARDAR_DIAGNOSTICOS = 15       # corridas que se guardan; la de la ultima lectura del pen, siempre
MAX_NOMBRES = 8                 # en el veredicto; despues, "y N mas"
FORMATO = "%Y-%m-%d %H:%M:%S"
SECCIONES = ("llevar", "borrar", "repetidas")
ORDEN = ("resumen", "cambio", "como", "desde", "pen_leido", *SECCIONES, "marcadas", "ultima_corrida")
COPIAS_DEL_PEN = ("export.pdb", "playlists3.sync")
COLORES_CAPTURA = 64            # la interfaz de Rekordbox tiene pocos colores: el PNG queda chico
# --fondo: consola oculta (los powershell del OCR no abren ventanas encima de Rekordbox), sin el Ctrl+C
# de la terminal que lo lanzo, y afuera del job de esa terminal si Windows lo deja
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000

EN_CURSO: Diagnostico | None = None     # el de la corrida de sync_pen que esta corriendo; None afuera


def ahora() -> str:
    return datetime.now().strftime(FORMATO)


def corta(fecha: str | None) -> str:
    """'2026-12-18 16:05:09' -> '18/12 16:05'."""
    try:
        return datetime.strptime(fecha or "", FORMATO).strftime("%d/%m %H:%M")
    except ValueError:
        return fecha or "?"


def relativa(p: Path) -> str:
    try:
        return Path(p).resolve().relative_to(RAIZ).as_posix()
    except ValueError:
        return Path(p).as_posix()


# ------------------------------------------------------------- lecturas del pen


def nodos_a_json(nodos: Iterable[Nodo]) -> list[dict]:
    return [{"id": n.id, "ruta": list(n.ruta), "carpeta": n.es_carpeta, "temas": list(n.temas)} for n in nodos]


def nodos_de_json(filas: Iterable[dict]) -> tuple[Nodo, ...]:
    return tuple(Nodo(str(f["id"]), tuple(f["ruta"]), bool(f["carpeta"]), tuple(f.get("temas", ()))) for f in filas)


@dataclass(frozen=True)
class Lectura:
    """Lo que tenia el pen en un momento. `leida` False: armada sin leer el pen (sembrada)."""
    cuando: str
    origen: str
    archivo: Path
    nodos: tuple[Nodo, ...]
    leida: bool = True


def guardar_lectura(archivo: Path, nodos: Iterable[Nodo], cuando: str, origen: str, leida: bool = True) -> Lectura:
    nodos = tuple(nodos)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    datos = {"cuando": cuando, "origen": origen, "leida": leida, "nodos": nodos_a_json(nodos)}
    archivo.write_text(json.dumps(datos, ensure_ascii=False, indent=0), encoding="utf-8")
    return Lectura(cuando, origen, archivo, nodos, leida)


def leer_lectura(archivo: Path) -> Lectura:
    d = json.loads(archivo.read_text(encoding="utf-8"))
    return Lectura(d["cuando"], d["origen"], archivo, nodos_de_json(d["nodos"]), bool(d.get("leida", True)))


def _corridas(raiz: Path) -> list[Path]:
    """Las carpetas de diagnostico, de la mas nueva a la mas vieja (el nombre empieza con la fecha)."""
    if not raiz.exists():
        return []
    return sorted((d for d in raiz.iterdir() if d.is_dir()), key=lambda d: d.name, reverse=True)


def _archivo_ultima_lectura(raiz: Path) -> Path | None:
    for carpeta in _corridas(raiz):
        lecturas = sorted(carpeta.glob("pen_*.json"))
        if lecturas:
            return lecturas[-1]
    return None


def ultima_lectura(raiz: Path | None = None) -> Lectura | None:
    """La lectura del pen mas nueva que se guardo, o None."""
    archivo = _archivo_ultima_lectura(raiz or DIAGNOSTICOS)
    return None if archivo is None else leer_lectura(archivo)


# ------------------------------------------------------------- el pendiente (puro)


def items(inf: Informe, como_borrar: dict[str, str]) -> dict[str, list[dict]]:
    """Las tres listas del pendiente desde el pen contra la compu (plomo.pen.comparar)."""
    llevar = [{"lista": n.nombre, "id": n.id, "por": "falta"} for n in inf.faltan]
    llevar += [{"lista": c.nombre, "id": c.id, "por": f"otros temas (compu {len(c.temas)}, pen {len(p.temas)})"}
               for c, p in inf.distintas]
    borrar = [{"lista": n.nombre, "carpeta": n.es_carpeta, "como": como_borrar.get(n.nombre, "a mano")}
              for n in inf.viejas]
    repetidas = [{"lista": d[0].nombre, "veces": len(d)} for d in inf.duplicadas]
    return {"llevar": llevar, "borrar": borrar, "repetidas": repetidas}


def con_desde(nuevos: dict[str, list[dict]], viejo: dict, cuando: str) -> dict[str, list[dict]]:
    """A cada cosa pendiente le pone desde cuando lo esta: la fecha que ya tenia, o `cuando`."""
    antes = {(s, it["lista"]): it.get("desde") for s in SECCIONES for it in viejo.get(s) or []}
    return {s: [{**it, "desde": antes.get((s, it["lista"])) or cuando} for it in nuevos.get(s, [])]
            for s in SECCIONES}


def _desde(p: dict) -> str | None:
    fechas = [it["desde"] for s in SECCIONES for it in p.get(s) or [] if it.get("desde")]
    return min(fechas) if fechas else None


def pen_leido(lectura: Lectura) -> dict:
    return {"cuando": lectura.cuando, "leido": lectura.leida, "origen": lectura.origen,
            "archivo": relativa(lectura.archivo)}


def armar(inf: Informe, como_borrar: dict[str, str], lectura: Lectura, viejo: dict, como: str,
          cuando: str) -> dict:
    """El pendiente nuevo. Las marcas de marcar_cambio anteriores a `cuando` ya estan contadas."""
    marcadas = [m for m in viejo.get("marcadas") or [] if m.get("cuando", "") > cuando]
    out = {"como": como, "pen_leido": pen_leido(lectura), **con_desde(items(inf, como_borrar), viejo, cuando),
           "marcadas": marcadas}
    if viejo.get("ultima_corrida"):
        out["ultima_corrida"] = viejo["ultima_corrida"]
    return out


def hay_pendiente(p: dict) -> bool:
    return any(p.get(s) for s in SECCIONES)


def _estado(p: dict) -> str:
    llevar, borrar, repetidas = (p.get(s) or [] for s in SECCIONES)
    if not (llevar or borrar or repetidas):
        return "al dia"
    partes = [f"llevar {len(llevar)}"] if llevar else []
    if borrar:
        a_mano = sum(1 for b in borrar if str(b.get("como", "")).startswith("a mano"))
        partes.append(f"borrar {len(borrar)} viejas" + (f" ({a_mano} a mano)" if a_mano else ""))
    if repetidas:
        partes.append(f"{len(repetidas)} repetidas")
    return ", ".join(partes) + f" (desde {corta(_desde(p))})"


def resumen(p: dict) -> str:
    """El pendiente en una linea: lo que muestran /sesion y estado_sets."""
    if not p:
        return "pen: sin pendiente calculado (sync_pen.py --verificar con el pen, o --pendiente sin el)"
    corrida = p.get("ultima_corrida") or {}
    if corrida.get("estado") == "corriendo":
        return (f"pen: sync_pen {corrida.get('modo', '')} corriendo desde {corta(corrida.get('inicio'))}; "
                f"el resultado va a {corrida.get('carpeta')}")
    txt = f"pen: {_estado(p)}"
    marcadas = p.get("marcadas") or []
    if marcadas:
        desde = min(m.get("cuando", "") for m in marcadas)
        txt = (f"pen: {len(marcadas)} listas marcadas para el pen desde {corta(desde)}, sin recalcular "
               f"(sync_pen.py --pendiente); antes: {_estado(p)}")
    leido = p.get("pen_leido")
    txt += (f"; pen {'leido' if leido.get('leido') else 'sembrado, sin leer,'} el {corta(leido.get('cuando'))}"
            if leido else "; sin lectura del pen guardada")
    if corrida.get("estado") == "paro":
        txt += f"; la ultima corrida ({corta(corrida.get('fin'))}) paro: {corrida.get('carpeta')}/veredicto.txt"
    return txt


def detalle(p: dict) -> list[str]:
    out = [f"LLEVAR al pen ({it['por']}): {it['lista']}" for it in p.get("llevar") or []]
    out += [f"BORRAR del pen ({it.get('como', 'a mano')}): {it['lista']}" for it in p.get("borrar") or []]
    out += [f"REPETIDA en el pen ({it['veces']} veces): {it['lista']}" for it in p.get("repetidas") or []]
    if p.get("marcadas"):
        out.append(f"marcadas por marcar_cambio sin recalcular: {len(p['marcadas'])} listas")
    return out


# ------------------------------------------------------------- el archivo


def leer(archivo: Path | None = None) -> dict:
    archivo = archivo or ARCHIVO
    try:
        return json.loads(archivo.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


@contextmanager
def _candado(archivo: Path) -> Iterator[None]:
    """Otra sesion o un sync en segundo plano pueden escribir a la vez (leer-cambiar-escribir)."""
    from .candado import candado
    clave = hashlib.sha1(str(archivo.resolve()).encode("utf-8")).hexdigest()[:12]
    with candado(Path(tempfile.gettempdir()) / f"plomo_pen_pendiente_{clave}.lock"):
        yield


def _escribir(p: dict, archivo: Path) -> None:
    ordenado = {k: p[k] for k in ORDEN if k in p} | {k: v for k, v in p.items() if k not in ORDEN}
    archivo.parent.mkdir(parents=True, exist_ok=True)
    tmp = archivo.with_name(f"{archivo.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(ordenado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for intento in range(5):
        try:
            tmp.replace(archivo)
            return
        except PermissionError:
            if intento == 4:
                raise
            time.sleep(0.2)


def _sin_fecha(p: dict) -> dict:
    return {k: v for k, v in p.items() if k != "cambio"}


def con_resumen(p: dict) -> dict:
    return {**p, "desde": _desde(p), "resumen": resumen(p)}


def actualizar(cambio: Callable[[dict], dict], archivo: Path | None = None) -> dict:
    """Lee, aplica `cambio` y escribe solo si cambio algo (asi no ensucia git en cada sesion)."""
    archivo = archivo or ARCHIVO
    with _candado(archivo):
        viejo = leer(archivo)
        nuevo = con_resumen(cambio(viejo))
        if _sin_fecha(nuevo) == _sin_fecha(viejo):
            return viejo
        nuevo["cambio"] = ahora()
        _escribir(nuevo, archivo)
        return nuevo


def anotar_marcadas(ids: Iterable[str], archivo: Path | None = None, cuando: str | None = None) -> dict:
    """Lo llama marcar_cambio: esas listas tienen fecha nueva en el XML y el proximo SYNC las mira.
    No abre la base (se llama mientras build_set o build_arbol escriben): el pendiente completo lo
    calcula `sync_pen.py --pendiente`."""
    cuando = cuando or ahora()

    def cambio(p: dict) -> dict:
        ya = [m for m in p.get("marcadas") or []]
        vistos = {m["id"] for m in ya}
        nuevas = [{"id": i, "cuando": cuando} for i in sorted({str(x) for x in ids} - vistos)]
        return {**p, "marcadas": ya + nuevas} if nuevas else p
    return actualizar(cambio, archivo)


def anotar_corrida(corrida: dict, archivo: Path | None = None) -> dict:
    return actualizar(lambda p: {**p, "ultima_corrida": corrida}, archivo)


# ------------------------------------------------------------- veredicto de una corrida (puro)


def _nombres(titulo: str, nombres: list[str]) -> list[str]:
    if not nombres:
        return []
    mas = f"; y {len(nombres) - MAX_NOMBRES} mas" if len(nombres) > MAX_NOMBRES else ""
    return [f"  {titulo}: " + "; ".join(nombres[:MAX_NOMBRES]) + mas]


def veredicto(inf: Informe | None, a_mano: Iterable[str] = (), error: str | None = None) -> str:
    """Unas lineas: la primera dice como quedo. Lo que manda es lo leido del pen, no la pantalla."""
    lineas = [f"PARO: {error}"] if error else []
    if inf is None:
        lineas.append("SIN LEER: en esta corrida no se leyo el pen")
    elif inf.ok:
        lineas.append(f"OK: el pen igual a la compu ({len(inf.iguales)} listas)")
    else:
        llevar = [n.nombre for n in inf.faltan] + [c.nombre for c, _ in inf.distintas]
        partes = [f"{len(x)} {t}" for x, t in ((llevar, "por llevar"), (inf.viejas, "viejas por borrar"),
                                                (inf.duplicadas, "repetidas")) if x]
        lineas.append("FALTA ARREGLAR: " + ", ".join(partes) + f" ({len(inf.iguales)} iguales)")
        lineas += _nombres("llevar", llevar)
        lineas += _nombres("borrar del pen", [n.nombre for n in inf.viejas])
        lineas += _nombres("repetidas", [d[0].nombre for d in inf.duplicadas])
    lineas += [f"  a mano: {x}" for x in a_mano]
    return "\n".join(lineas)


# ------------------------------------------------------------- diagnostico de una corrida


def carpeta_nueva(modo: str, raiz: Path | None = None) -> Path:
    base = (raiz or DIAGNOSTICOS) / f"{datetime.now():%Y-%m-%d_%H%M%S}_{modo}"
    destino, n = base, 2
    while destino.exists():
        destino, n = base.with_name(f"{base.name}_{n}"), n + 1
    destino.mkdir(parents=True)
    return destino


def _slug(texto: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in igual_nombre(texto)).strip("_")[:30] or "x"


class _Doble:
    """Escribe en la consola y en salida.txt a la vez."""

    def __init__(self, consola, archivo) -> None:
        self.consola, self.archivo = consola, archivo

    def write(self, s: str) -> int:
        self.consola.write(s)
        self.archivo.write(s)
        return len(s)

    def flush(self) -> None:
        self.consola.flush()
        self.archivo.flush()

    def __getattr__(self, nombre: str):
        return getattr(self.consola, nombre)


ArmarPendiente = Callable[[Lectura, Informe, str], Callable[[dict], dict]]   # lo arma sync_pen


class Diagnostico:
    """Lo que vio una corrida de sync_pen. Cuenta lecturas y capturas a medida que pasan."""

    def __init__(self, carpeta: Path, modo: str) -> None:
        self.carpeta, self.modo = carpeta, modo
        self.inicio = ahora()
        self.etapa_actual = "inicio"
        self.lecturas = 0
        self.capturas = 0
        self.ultima: tuple[Lectura, Informe] | None = None

    def etapa(self, nombre: str) -> None:
        self.etapa_actual = nombre

    def lectura(self, carpeta_pen: Path, pen: list[Nodo], compu: list[Nodo], inf: Informe,
                raices: Iterable[str] = ()) -> Lectura:
        """Guarda lo leido del pen, que esperaba y que encontro, y la copia de export.pdb y del mapeo."""
        self.lecturas += 1
        nn = f"{self.lecturas:02d}_{_slug(self.etapa_actual)}"
        lectura = guardar_lectura(self.carpeta / f"pen_{nn}.json", pen, ahora(),
                                  f"sync_pen {self.modo}, {self.etapa_actual}")
        claves = {n.clave[0] for n in pen if n.clave} | {igual_nombre(r) for r in raices}
        esperadas = sorted(n.nombre for n in compu if n.clave and n.clave[0] in claves)
        comparacion = {"etapa": self.etapa_actual, "cuando": lectura.cuando, "esperaba": len(esperadas),
                       "encontro": len(pen), "iguales": len(inf.iguales),
                       "faltan": [n.nombre for n in inf.faltan],
                       "distintas": [c.nombre for c, _ in inf.distintas],
                       "repetidas": [d[0].nombre for d in inf.duplicadas],
                       "sobran": [n.nombre for n in inf.viejas],
                       "esperadas": esperadas, "encontradas": sorted(n.nombre for n in pen)}
        (self.carpeta / f"comparacion_{nn}.json").write_text(
            json.dumps(comparacion, ensure_ascii=False, indent=1), encoding="utf-8")
        for nombre in COPIAS_DEL_PEN:
            origen = carpeta_pen / nombre
            if origen.exists():
                shutil.copy2(origen, self.carpeta / f"{origen.stem}_{nn}{origen.suffix}")
        self.ultima = (lectura, inf)
        return lectura

    def captura(self, img, caja: tuple[int, int, int, int], textos: list, etiqueta: str = "") -> None:
        """Lo llama pen_ui.ocr con cada captura: la imagen y lo que el OCR leyo en ella."""
        from PIL import Image
        self.capturas += 1
        carpeta = self.carpeta / "capturas"
        carpeta.mkdir(exist_ok=True)
        nombre = f"{self.capturas:04d}_{_slug(etiqueta or self.etapa_actual)}"
        img.convert("RGB").quantize(COLORES_CAPTURA, method=Image.Quantize.MEDIANCUT).save(
            carpeta / f"{nombre}.png", optimize=True)
        leido = " | ".join(getattr(t, "texto", str(t)) for t in textos)
        with open(carpeta / "ocr.txt", "a", encoding="utf-8") as f:
            f.write(f"{nombre} {ahora()} caja={tuple(caja)} | {leido}\n")

    def escribir_veredicto(self, texto: str) -> Path:
        destino = self.carpeta / "veredicto.txt"
        destino.write_text(texto + "\n", encoding="utf-8")
        return destino

    def cerrar(self, a_mano: list[str], error: str | None, armar: ArmarPendiente) -> None:
        """Veredicto, pendiente desde la ultima lectura del pen, y poda. Nunca tapa el error de la corrida.
        `armar(lectura, informe, como)`: el cambio del pendiente (sync_pen sabe que se borra solo)."""
        try:
            texto = veredicto(self.ultima[1] if self.ultima else None, a_mano, error)
            self.escribir_veredicto(texto)
            corrida = self.corrida("paro" if error else "termino", texto)
            if self.ultima:
                cambio = armar(*self.ultima, f"sync_pen {self.modo}: pen leido")
                p = actualizar(lambda viejo: {**cambio(viejo), "ultima_corrida": corrida})
            else:
                p = anotar_corrida(corrida)
            podar()
            print(f"\nVEREDICTO ({relativa(self.carpeta)}/veredicto.txt): {texto.splitlines()[0]}")
            print(f"pendiente ({relativa(ARCHIVO)}): {p.get('resumen', '')}")
        except Exception as e:  # noqa: BLE001 — el diagnostico no puede tapar como termino la corrida
            print(f"  aviso: no pude cerrar el diagnostico ({type(e).__name__}: {e})")

    def corrida(self, estado: str, veredicto_: str | None = None) -> dict:
        out = {"carpeta": relativa(self.carpeta), "modo": self.modo, "inicio": self.inicio, "estado": estado}
        if estado != "corriendo":
            out["fin"] = ahora()
        if veredicto_:
            out["veredicto"] = veredicto_.splitlines()[0]
        return out

    @contextmanager
    def copiar_salida(self) -> Iterator[None]:
        """Lo que se imprime va tambien a salida.txt (con --fondo lo hace sin_ventana.py)."""
        with open(self.carpeta / "salida.txt", "a", encoding="utf-8", buffering=1) as f:
            viejos = sys.stdout, sys.stderr
            sys.stdout, sys.stderr = _Doble(viejos[0], f), _Doble(viejos[1], f)
            try:
                yield
            finally:
                sys.stdout, sys.stderr = viejos


def podar(raiz: Path | None = None, guardar: int = GUARDAR_DIAGNOSTICOS) -> list[Path]:
    """Borra las corridas viejas; la de la ultima lectura del pen queda aunque sea vieja."""
    raiz = raiz or DIAGNOSTICOS
    ultima = _archivo_ultima_lectura(raiz)
    queda = ultima.parent if ultima is not None else None
    borradas = [d for d in _corridas(raiz)[guardar:] if d != queda]
    for d in borradas:
        shutil.rmtree(d, ignore_errors=True)
    return borradas


# ------------------------------------------------------------- una corrida por vez


def _vivo(pid: int, creado: float | None) -> bool:
    import psutil
    try:
        p = psutil.Process(pid)
        return creado is None or abs(p.create_time() - creado) < 1
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return False


def corriendo(raiz: Path | None = None) -> dict | None:
    """El sync_pen que esta abriendo Rekordbox ahora, o None (un pid muerto no cuenta)."""
    try:
        d = json.loads(((raiz or DIAGNOSTICOS) / "corriendo.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return d if _vivo(int(d["pid"]), d.get("creado")) else None


def ocupar(carpeta: Path, raiz: Path | None = None, pid: int | None = None) -> None:
    """Dos sync_pen con Rekordbox a la vez se pisan los clicks: el segundo no arranca."""
    import psutil
    raiz = raiz or DIAGNOSTICOS
    pid = pid or os.getpid()
    otro = corriendo(raiz)
    if otro and int(otro["pid"]) != pid:
        raise SystemExit(f"ya hay un sync_pen corriendo (pid {otro['pid']}, desde {corta(otro.get('desde'))}): "
                         f"{otro.get('carpeta')}")
    raiz.mkdir(parents=True, exist_ok=True)
    datos = {"pid": pid, "creado": psutil.Process(pid).create_time(), "desde": ahora(), "carpeta": relativa(carpeta)}
    (raiz / "corriendo.json").write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def liberar(raiz: Path | None = None, pid: int | None = None) -> None:
    f = (raiz or DIAGNOSTICOS) / "corriendo.json"
    try:
        if int(json.loads(f.read_text(encoding="utf-8"))["pid"]) == (pid or os.getpid()):
            f.unlink()
    except (FileNotFoundError, json.JSONDecodeError, KeyError, ValueError):
        pass


# ------------------------------------------------------------- correr y lanzar


def motivo_de_parada(e: BaseException) -> str | None:
    """Por que paro la corrida, o None si termino (SystemExit 0)."""
    if isinstance(e, SystemExit):
        return None if e.code in (None, 0) else str(e.code)
    if isinstance(e, KeyboardInterrupt):
        return "cortado a mano (Ctrl+C)"
    return f"{type(e).__name__}: {e}"


def correr_con_diagnostico(modo: str, correr: Callable[[list[str]], int], armar: ArmarPendiente,
                           carpeta: Path | None = None, abre_rekordbox: bool = False) -> int:
    """Corre `correr(a_mano)` con su diagnostico: guarda lecturas y capturas (EN_CURSO, pen_ui.AL_LEER),
    y al final el veredicto y el pendiente. Con `carpeta` (la pone --fondo) la salida ya va a salida.txt."""
    global EN_CURSO
    from . import pen_ui
    copiar = carpeta is None
    carpeta = carpeta or carpeta_nueva(modo)
    carpeta.mkdir(parents=True, exist_ok=True)
    diag = Diagnostico(carpeta, modo)
    if abre_rekordbox:
        ocupar(carpeta)
    EN_CURSO, pen_ui.AL_LEER = diag, diag.captura
    a_mano: list[str] = []
    error = None
    try:
        with diag.copiar_salida() if copiar else nullcontext():
            print(f"diagnostico: {carpeta}")
            anotar_corrida(diag.corrida("corriendo"))
            try:
                return correr(a_mano)
            except BaseException as e:
                error = motivo_de_parada(e)
                raise
            finally:
                diag.cerrar(a_mano, error, armar)
    finally:
        EN_CURSO, pen_ui.AL_LEER = None, None
        if abre_rekordbox:
            liberar()


def comando_fondo(script: Path, argv: list[str], carpeta: Path) -> list[str]:
    """El mismo pedido sin --fondo, por sin_ventana.py (salida a salida.txt y anotado en en_curso)."""
    resto = [x for x in argv if x != "--fondo"]
    return [sys.executable, str(RAIZ / "scripts" / "sin_ventana.py"), str(carpeta / "salida.txt"),
            str(script), *resto, "--diagnostico", str(carpeta)]


def _popen(cmd: list[str], flags: int) -> subprocess.Popen:
    return subprocess.Popen(cmd, cwd=RAIZ, creationflags=flags, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)


def lanzar_en_fondo(script: Path, argv: list[str], modo: str, abre_rekordbox: bool) -> int:
    """--fondo: lanza y vuelve. El resultado queda en la carpeta del diagnostico y en el pendiente."""
    if "--diagnostico" in argv:
        raise SystemExit("--diagnostico lo pone --fondo solo")
    otro = corriendo()
    if otro and abre_rekordbox:
        raise SystemExit(f"ya hay un sync_pen corriendo (pid {otro['pid']}): {otro.get('carpeta')}")
    carpeta = carpeta_nueva(modo)
    cmd = comando_fondo(script, argv, carpeta)
    base = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    try:
        p = _popen(cmd, base | CREATE_BREAKAWAY_FROM_JOB)
    except OSError:          # el job de la terminal no deja salir: queda adentro
        p = _popen(cmd, base)
    print(f"sync_pen {modo} corriendo en segundo plano (pid {p.pid}); no hace falta mirarlo.")
    print(f"  salida y veredicto: {carpeta}")
    print(f"  el pendiente: {relativa(ARCHIVO)}; lo que corre: python scripts/en_curso.py")
    return 0
