# -*- coding: utf-8 -*-
"""Sincroniza el pen con la compu en un comando, y verifica que quedo igual.

POR QUE EXISTE (2026-12-15)
Cada sync se hacia a mano con seis scripts sueltos (11, 13, 14 y 15/12), y cada vez aparecia
algo: listas renombradas que entran como nuevas y dejan la vieja al lado, una carpeta que llega
con 2 de sus 15 ramas, un historial del CDJ que Rekordbox borra al sincronizar.

PASOS
 1. El historial del CDJ a data/tandas_pen/ (antes de abrir Rekordbox, que lo borra).
 2. Copia de la base del pen y del XML de listas en outputs/pen_<fecha>_antes_sync/.
 3. El pen contra la compu: que falta, que cambio, que sobra.
 4. Con Rekordbox cerrado: soltar del mapeo del pen las listas que faltan (con copia) y marcar en el
    XML las que faltan o cambiaron, con todo su contenido. Abrir Rekordbox, esperar su sync de
    arranque y apretar SYNC en el Sync Manager (tildando la casilla del pen si esta gris).
 5. Cerrar Rekordbox (escribe el pen al cerrarse) y comparar el pen con la compu, tema por tema.
    Se informa lo que cambio en el pen, no lo que dijo la pantalla.
 6. Si falta algo o quedo distinto: repetir 4 y 5 una vez (la red).
 7. Recien con lo nuevo en el pen y el SYNC terminado: otra sesion para borrar lo que sobra en
    las dos bibliotecas. Solo nombres que no se confunden por pantalla con ningun otro, nunca una
    carpeta de arriba de todo, y con el nombre leido en la fila y en el cartel. Se verifica de nuevo,
    y lo que quedo se reintenta una vez en otra sesion.
 8. Si algo sigue faltando: soltar del mapeo de la Device Library las entradas que apuntan a listas
    que ya no estan en el pen. Vaciar la cache del pen para poder sacarlo.
Si algo falla en el medio, Rekordbox se cierra igual (esperando que no haya un SYNC escribiendo)
y se informa el pen contra la compu como haya quedado.

La OneLibrary del pen va cifrada y no se puede leer: se verifica la Device Library, que el
Sync Manager escribe a la par.

DIAGNOSTICO Y PENDIENTE (2026-12-18)
Cada corrida con el pen deja en outputs/pen_diagnostico/<fecha>_<modo>/ lo que leyo del pen (pen_NN.json
y la copia de export.pdb y playlists3.sync), que esperaba y que encontro (comparacion_NN.json), las
capturas del OCR con lo leido (capturas/), la salida (salida.txt) y un veredicto corto (veredicto.txt).
Y deja en data/pen_pendiente.json que falta llevar, que sobra en el pen y desde cuando
(plomo.pen_pendiente). `--pendiente` lo calcula sin el pen: master.db en solo lectura contra la
ultima lectura guardada. Asi una lista renombrada en la PC aparece como "a borrar del pen" antes de
enchufarlo.

Uso:
    python scripts/sync_pen.py --dry          # 1 y 3 sin tocar nada (el historial se muestra, no se guarda)
    python scripts/sync_pen.py                # todo
    python scripts/sync_pen.py --sin-borrar   # sincroniza, no borra lo que sobra
    python scripts/sync_pen.py --verificar    # solo el pen contra la compu (Rekordbox cerrado)
    python scripts/sync_pen.py --ensayo "168. NAVIDAD 2026 — 1h57"   # recorre el borrado y aprieta Cancel
    python scripts/sync_pen.py --pendiente    # sin el pen: que le falta y que le sobra (solo lee)
    python scripts/sync_pen.py --fondo        # lanza cualquiera de los de arriba en segundo plano y vuelve
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from plomo.pen import Informe, Nodo, comparar, igual_nombre, leer_pen, nodos_del_pen  # noqa: E402

CARPETA_PEN = Path("D:/PIONEER/rekordbox")
HIJAS_LIBRERIA = frozenset({"All Tracks", "Playlists", "Hot Cue Bank Lists", "Histories"})
# Las filas del arbol de Devices que no son listas: una lista que se confunda con ellas no se busca
FILAS_FIJAS = ("Devices", "Device Library", "OneLibrary", *sorted(HIJAS_LIBRERIA))
MAX_BORRAR = 40             # listas y carpetas, contando lo que cuelga de cada carpeta: mas no es un renombre
QUIETO_S = 20               # el pen sin escribirse este tiempo = termino el sync de arranque
ESPERA_QUIETO_S = 300
ABREN_REKORDBOX = ("sync", "ensayo")


@dataclass(frozen=True)
class Borrado:
    nodo: Nodo
    camino: tuple[tuple[str, frozenset[str]], ...]     # carpetas a abrir: (nombre, nombres de sus hijas)
    cerrar: tuple[tuple[str, frozenset[str]], ...] = ()  # carpetas a cerrar antes de buscar la fila


# ------------------------------------------------------------- funciones puras


def _adentro(v: Nodo, pen: list[Nodo]) -> int:
    """Cuantas listas y carpetas del pen cuelgan de v."""
    return sum(1 for n in pen if len(n.clave) > len(v.clave) and n.clave[:len(v.clave)] == v.clave)


def _carpeta_que_tapa(v: Nodo, todos: list[Nodo], nombres: list[str]) -> tuple[str, ...] | None:
    """La ruta de la carpeta que, cerrada, deja a v como la unica fila con su nombre a la vista.

    Pasa cuando se mueve el arbol de una fecha a una carpeta nueva al lado (2026-12-16): el viejo
    queda en "0 Fechas" y el nuevo, con el mismo nombre, en "0 Fechas/NAVIDAD 2026". Cerrando
    "NAVIDAD 2026" el nuevo no se ve. Todos los gemelos tienen que vivir adentro de esa misma
    carpeta hermana, y la carpeta no se puede confundir con nada. Si no, None: va a mano.
    """
    from plomo.pen_ui import se_confunden
    x, padre = v.ruta[-1], v.clave[:-1]
    if sum(n.clave == v.clave for n in todos) > 1:      # repetida en el mismo lugar: no hay como elegir
        return None
    gemelos = [n for n in todos if n.clave != v.clave and se_confunden(x, n.ruta[-1])]
    if not gemelos or any(se_confunden(x, f) for f in FILAS_FIJAS):
        return None
    if not all(len(n.ruta) > len(padre) + 1 and n.clave[:len(padre)] == padre for n in gemelos):
        return None
    tapas = {n.ruta[:len(padre) + 1] for n in gemelos}
    if len(tapas) != 1:
        return None
    tapa = tapas.pop()
    if sum(se_confunden(tapa[-1], y) for y in nombres) != 1:
        return None
    return tapa


def planear_borrado(viejas: list[Nodo], pen: list[Nodo], vendran: list[Nodo] = (),
                    maximo: int = MAX_BORRAR) -> tuple[list[Borrado], list[str]]:
    """Que se puede borrar por pantalla y que no.

    Por pantalla se busca por nombre y con parecido (pen_ui.es_el_nombre: "Techno [PEAK]" y
    "Techno (Peak)" dan lo mismo). Asi que el nombre de la lista y el de cada carpeta del camino
    no se pueden confundir con ningun otro del pen, ni con lo que el SYNC va a crear (`vendran`:
    una lista movida queda dos veces), ni con las filas fijas del arbol.
    Una excepcion: si el nombre de la lista solo se repite adentro de una carpeta hermana, se cierra
    esa carpeta antes de buscar la fila (`_carpeta_que_tapa`, y pen_ui.cerrar lo verifica).
    Una carpeta de arriba de todo no se borra sola: si se renombro en la compu, se lleva todo.
    """
    from plomo.pen_ui import se_confunden
    total = sum(1 + _adentro(v, pen) for v in viejas)
    if total > maximo:
        return [], [f"se borrarian {total} listas y carpetas del pen (contando lo de adentro de cada "
                    f"carpeta), mas de {maximo}: revisar antes de borrar"]
    todos = [*pen, *vendran]
    nombres = [n.ruta[-1] for n in todos] + list(FILAS_FIJAS)
    hijas: dict[tuple[str, ...], set[str]] = {}
    for n in todos:
        hijas.setdefault(n.ruta[:-1], set()).add(n.ruta[-1])
    borrables, a_mano = [], []
    for v in viejas:
        if len(v.ruta) == 1:
            a_mano.append(f"{v.nombre}: esta arriba de todo en el pen ({_adentro(v, pen)} adentro); "
                          f"si se renombro en la compu, se borra a mano")
            continue
        confusa = next((x for x in v.ruta if sum(se_confunden(x, y) for y in nombres) > 1), None)
        cerrar = ()
        if confusa == v.ruta[-1] and (tapa := _carpeta_que_tapa(v, todos, nombres)) and hijas.get(tapa):
            cerrar, confusa = ((tapa[-1], frozenset(hijas[tapa])),), None
        if confusa is not None:
            otros = [y for y in nombres if se_confunden(confusa, y)]
            a_mano.append(f"{v.nombre}: '{confusa}' se confunde por pantalla con {otros}")
            continue
        camino = [("Playlists", frozenset(hijas.get((), set())))]
        camino += [(v.ruta[k - 1], frozenset(hijas.get(v.ruta[:k], set()))) for k in range(1, len(v.ruta))]
        borrables.append(Borrado(v, tuple(camino), cerrar))
    return borrables, a_mano


def lineas_informe(inf: Informe) -> list[str]:
    out = [f"  iguales: {len(inf.iguales)}"]
    out += [f"  FALTA en el pen: {n.nombre}" for n in inf.faltan]
    out += [f"  DISTINTA: {c.nombre} (compu {len(c.temas)} temas, pen {len(p.temas)})" for c, p in inf.distintas]
    out += [f"  REPETIDA en el pen ({len(d)} veces): {d[0].nombre}" for d in inf.duplicadas]
    out += [f"  SOBRA en el pen: {n.nombre}" for n in inf.viejas]
    return out


def a_marcar(inf: Informe) -> list[str]:
    """Los IDs de la compu que el Sync Manager tiene que volver a mirar."""
    return [n.id for n in inf.faltan] + [c.id for c, _ in inf.distintas]


def describir_sync(pantalla: str, pdb: tuple[float | None, float | None, float | None],
                   pendientes_antes: int, pendientes_despues: int, cambio: bool) -> str:
    """Lo que se vio de un SYNC, sin decir "terminado" si el pen quedo igual.

    `pdb`: la fecha de export.pdb antes de apretar SYNC, al terminar el SYNC y con Rekordbox cerrado.
    `pendientes`: listas que faltan o cambiaron en el pen, antes y despues. `cambio`: cambio_el_pen.

    2026-12-17: dio "terminado" en las dos vueltas y no llevo nada (la casilla del pen estaba
    destildada), porque la pantalla y la fecha de playlists3.sync no dicen si se copio algo. La fecha
    de export.pdb tampoco: esa vez se reescribio igual al cerrar Rekordbox, y entre la copia de las
    14:13 y la de las 14:22 cambio un solo byte (0x14, el contador del encabezado). Lo que manda es
    el contenido del pen; la fecha se informa como dato.
    """
    antes, durante, cerrado = pdb
    if antes is None or cerrado is None:
        escrito = "no pude leer la fecha de export.pdb"
    else:
        al_terminar = durante if durante is not None else antes
        cuando = [q for q, si in (("durante el SYNC", al_terminar > antes),
                                  ("al cerrar Rekordbox", cerrado > al_terminar)) if si]
        escrito = (f"export.pdb reescrito {' y '.join(cuando)} ({_hora(cerrado)})" if cuando
                   else f"export.pdb no se reescribio (sigue {_hora(antes)})")
    corrio = "en pantalla el SYNC corrio" if pantalla == "terminado" else "en pantalla no se vio el progreso del SYNC"
    if cambio and pendientes_antes:
        llegaron = max(pendientes_antes - pendientes_despues, 0)
        quedan = f", quedan {pendientes_despues}" if pendientes_despues else ""
        return f"copio al pen: llegaron {llegaron} de {pendientes_antes} por llevar{quedan}; {escrito}"
    if cambio:
        return f"el pen cambio aunque no habia nada por llevar; {escrito}"
    if pendientes_antes:
        return f"NO copio nada: el pen quedo igual y siguen {pendientes_despues} por llevar ({escrito}; {corrio})"
    return f"no habia nada por llevar y el pen quedo igual ({escrito}; {corrio})"


def _hora(t: float) -> str:
    return dt.datetime.fromtimestamp(t).strftime("%H:%M:%S")


def cambio_el_pen(antes: list[Nodo], despues: list[Nodo]) -> bool:
    """Si cambio alguna lista o carpeta del pen (ruta, tipo o temas), sin importar el orden."""
    def firma(ns: list[Nodo]) -> Counter:
        return Counter((n.clave, n.es_carpeta, tuple(map(igual_nombre, n.temas))) for n in ns)
    return firma(antes) != firma(despues)


def a_reintentar(plan: dict[str, list[Borrado]], fallas: dict[str, list[Borrado]],
                 viejas: Iterable[Nodo]) -> dict[str, list[Borrado]]:
    """Que se vuelve a intentar borrar, y en que biblioteca.

    La Device Library se lee en export.pdb: se repite lo que sigue ahi, diga lo que diga la pantalla.
    La OneLibrary va cifrada y no se puede leer: se repite lo que la pantalla no dio por borrado.
    2026-12-17: "'6 · Puentes' no quedo abierta" dejo dos puentes en la Device Library y hizo falta
    otra corrida entera de sync_pen.py; en la segunda salieron sin tocar nada.
    """
    from plomo.pen_ui import LIBRERIAS
    quedan = {n.clave for n in viejas}
    out = {}
    for libreria, borrables in plan.items():
        if libreria == LIBRERIAS[0]:           # la Device Library
            otra_vez = [b for b in borrables if b.nodo.clave in quedan]
        else:
            otra_vez = [b for b in borrables if b in fallas.get(libreria, ())]
        if otra_vez:
            out[libreria] = otra_vez
    return out


MAPEO_DEVICE_LIBRARY = "playlists3.sync"
MAPEO_ONELIBRARY = "playlists3Plus.sync"
MAPEOS_DEL_PEN = (MAPEO_DEVICE_LIBRARY, MAPEO_ONELIBRARY)
NODO_MAPEO = re.compile(r'<NODE Id="([0-9A-F]+)"[^>]*\bDev_ID="(\d+)"')


def colgadas(xml: str, en_pen: Iterable[str], faltan: Iterable[str]) -> list[str]:
    """IDs de la compu (decimal) cuya entrada del mapeo apunta a una lista que ya no esta en el pen
    (su Dev_ID no esta en export.pdb) Y que faltan en el pen por ruta (plomo.pen.comparar).

    Las dos cosas: una lista que esta en el pen con otro Dev_ID, soltada, volveria repetida. Solo
    sirve para el mapeo de la Device Library (playlists3.sync): los Dev_ID de playlists3Plus.sync
    son de la OneLibrary, que va cifrada (el 17/12, 26 de ellos no estaban en export.pdb).
    """
    ids_pen, pedidas = {int(i) for i in en_pen}, {int(i) for i in faltan}
    out = []
    for m in NODO_MAPEO.finditer(xml):
        compu, dev = int(m.group(1), 16), int(m.group(2))
        if compu and dev and dev not in ids_pen and compu in pedidas:
            out.append(str(compu))
    return out


def soltar_del_mapeo(carpeta: Path, ids: list[str], copia: Path,
                     mapeos: tuple[str, ...] = MAPEOS_DEL_PEN) -> int:
    """Saca esas listas del mapeo de sync del pen (copiandolo antes a `copia`), para que el
    proximo SYNC las cree de nuevo. Con Rekordbox cerrado. Devuelve cuantas entradas saco.

    2026-12-17: tres listas renombradas no llegaban al pen ni marcadas con marcar_cambio. Su
    entrada del mapeo apuntaba a las listas del pen con el nombre de la manana (Dev_ID 287, 44 y 41,
    que seguian en el pen); soltarlas las hizo llegar. Esa vez la casilla del pen tambien estaba
    destildada, asi que no esta probado que soltar fuera necesario: es inofensivo para las que
    faltan por nombre, y Rekordbox hace lo mismo con una lista renombrada (crea otra)."""
    from reparar_mapeo_pen import sin_nodos
    hex_ids = {f"{int(i):X}" for i in ids}
    copia.mkdir(parents=True, exist_ok=True)
    total = 0
    for nombre in mapeos:
        f = carpeta / nombre
        if not f.exists():
            continue
        shutil.copy2(f, copia / nombre)
        # en bytes: read_text pasaria los CRLF de Rekordbox a LF
        txt, n = sin_nodos(f.read_bytes().decode("utf-8"), hex_ids)
        f.write_bytes(txt.encode("utf-8"))
        total += n
    return total


def _copia_del_mapeo(motivo: str) -> Path:
    """Una carpeta nueva en outputs para la copia del mapeo: dos en el mismo segundo no se pisan."""
    from plomo import config
    base = config.BACKUP_FOLDER / f"pen_{dt.datetime.now():%Y%m%d_%H%M%S}_mapeo_{motivo}"
    destino, n = base, 2
    while destino.exists():
        destino, n = base.with_name(f"{base.name}_{n}"), n + 1
    return destino


def _rekordbox_cerrado(que: str) -> None:
    from plomo import rekordbox_app as rb
    if rb.esta_abierto():
        raise SystemExit(f"Rekordbox esta abierto: no toco {que} (lo pisaria al cerrarse)")


def preparar_sync(carpeta: Path, inf: Informe) -> None:
    """Con Rekordbox cerrado y antes de abrirlo: suelta del mapeo del pen las listas que faltan (con
    copia) y marca en el XML las que faltan o cambiaron, con todo su contenido.

    Las que estan en el pen con otros temas (distintas) se marcan pero no se sueltan: soltadas,
    volverian repetidas. 2026-12-17: esto pasaba recien despues del SYNC (1) y costaba un ciclo
    entero (abrir, sync de arranque, SYNC, cerrar) cada vez que habia algo renombrado.
    """
    from plomo import rekordbox_db
    ids = a_marcar(inf)
    if not ids:
        return
    _rekordbox_cerrado("el mapeo del pen ni el XML de listas")
    faltan = [n.id for n in inf.faltan]
    if faltan:
        copia = _copia_del_mapeo("antes_sync")
        print(f"  sueltas del mapeo del pen: {soltar_del_mapeo(carpeta, faltan, copia)} entradas, "
              f"de {len(faltan)} listas que faltan (copia en {copia})")
    print(f"  marcadas en el XML: {rekordbox_db.marcar_cambio(ids)} (las {len(ids)} que faltan o cambiaron, "
          "con todo su contenido)")


def soltar_colgadas(carpeta: Path, pen: list[Nodo], inf: Informe) -> int:
    """Al final, con Rekordbox cerrado: suelta del mapeo de la Device Library las entradas `colgadas`
    (apuntan a una lista que ya no esta en el pen, y su lista de la compu falta por ruta), para que el
    proximo SYNC, de este script o a mano, las cree. La OneLibrary no se toca: no se puede leer."""
    f = carpeta / MAPEO_DEVICE_LIBRARY
    if not inf.faltan or not f.exists():
        return 0
    ids = colgadas(f.read_bytes().decode("utf-8"), {n.id for n in pen}, {n.id for n in inf.faltan})
    if not ids:
        return 0
    from plomo import rekordbox_app as rb
    if rb.esta_abierto():
        print(f"  mapeo de la Device Library: {len(ids)} entradas colgadas, pero Rekordbox esta abierto: no lo toco")
        return 0
    copia = _copia_del_mapeo("colgadas")
    n = soltar_del_mapeo(carpeta, ids, copia, mapeos=(MAPEO_DEVICE_LIBRARY,))
    print(f"  mapeo de la Device Library: {n} entradas colgadas sueltas (copia en {copia})")
    return n


# ------------------------------------------------------------- diagnostico


def _diag():
    """El diagnostico de la corrida en curso (plomo.pen_pendiente.EN_CURSO), o None."""
    from plomo import pen_pendiente
    return pen_pendiente.EN_CURSO


def _etapa(nombre: str) -> None:
    """Nombra lo que viene en el diagnostico: las lecturas y capturas quedan con ese nombre."""
    if _diag() is not None:
        _diag().etapa(nombre)


def _foto(motivo: str) -> None:
    if _diag() is not None:
        from plomo import pen_ui as ui
        ui.foto_de_pantalla(motivo)


# ------------------------------------------------------------- compu y pen


def compu() -> list[Nodo]:
    import sqlcipher3
    from plomo import config
    from plomo.pen import nodos_de_la_compu
    con = sqlcipher3.connect(f"file:{config.REKORDBOX_DB_PATH}?mode=ro", uri=True)
    con.execute(f"PRAGMA key='{config.SQLCIPHER_KEY}'")
    con.execute("PRAGMA cipher_compatibility=4")
    try:
        return nodos_de_la_compu(con)
    finally:
        con.close()


def raices(pen: list[Nodo]) -> set[str]:
    return {n.ruta[0] for n in pen if n.ruta}


def informe(carpeta: Path, esperadas: set[str] = frozenset()) -> tuple[list[Nodo], Informe]:
    """`esperadas`: las raices que tenia el pen al empezar, para que ninguna deje de mirarse.
    Con un diagnostico en curso, la lectura queda guardada en su carpeta."""
    pen = nodos_del_pen(leer_pen(carpeta / "export.pdb"))
    de_la_compu = compu()
    inf = comparar(pen, de_la_compu, esperadas)
    if (diag := _diag()) is not None:
        try:
            diag.lectura(carpeta, pen, de_la_compu, inf, esperadas)
        except Exception as e:  # noqa: BLE001 — el diagnostico es un extra: no frena el sync
            print(f"  aviso: no pude guardar la lectura del pen en el diagnostico ({type(e).__name__}: {e})")
    return pen, inf


def como_borrar(pen: list[Nodo], inf: Informe) -> dict[str, str]:
    """Por cada lista que sobra en el pen: si la borra sync_pen sola o va a mano, y por que."""
    borrables, a_mano = planear_borrado(list(inf.viejas), pen, list(inf.faltan))
    solas = {b.nodo.nombre for b in borrables}
    out = {}
    for v in inf.viejas:
        if v.nombre in solas:
            out[v.nombre] = "la borra sync_pen"
            continue
        motivo = next((x[len(v.nombre) + 2:] for x in a_mano if x.startswith(f"{v.nombre}: ")),
                      a_mano[0] if a_mano else "no se puede borrar por pantalla")
        out[v.nombre] = f"a mano: {motivo}"
    return out


def _armar_pendiente(lectura, inf: Informe, como: str, cuando: str | None = None) -> Callable[[dict], dict]:
    """El cambio del pendiente desde una lectura del pen; `cuando`, si no es la hora de la lectura."""
    from plomo import pen_pendiente as pp
    borrar = como_borrar(list(lectura.nodos), inf)
    return lambda viejo: pp.armar(inf, borrar, lectura, viejo, como, cuando or lectura.cuando)


def pendiente_sin_pen() -> tuple[dict, Callable[[dict], dict] | None]:
    """(pendiente recalculado sin escribir, el cambio para guardarlo). Lee master.db en solo lectura y
    la ultima lectura del pen guardada; sin lectura guardada, el pendiente como esta y None."""
    from plomo import pen_pendiente as pp
    lectura = pp.ultima_lectura()
    viejo = pp.leer()
    if lectura is None:
        return viejo, None
    cuando = pp.ahora()
    inf = comparar(list(lectura.nodos), compu(), raices(list(lectura.nodos)))
    estado = "leido" if lectura.leida else "sembrado (sin leer)"
    cambio = _armar_pendiente(lectura, inf, f"sync_pen --pendiente: master.db en solo lectura contra el pen "
                                            f"{estado} el {lectura.cuando}", cuando)
    return pp.con_resumen(cambio(viejo)), cambio


def calcular_pendiente() -> int:
    """--pendiente: sin el pen. 0 si no falta ni sobra nada, 1 si hay pendiente, 2 sin lectura guardada."""
    from plomo import pen_pendiente as pp
    from plomo import rekordbox_app as rb
    p, cambio = pendiente_sin_pen()
    if cambio is None:
        print(f"no hay ninguna lectura del pen guardada en {pp.relativa(pp.DIAGNOSTICOS)}: enchufar el pen y "
              "correr sync_pen.py --verificar")
        print(pp.resumen(p))
        return 2
    p = pp.actualizar(cambio)
    print(p["resumen"])
    for linea in pp.detalle(p):
        print("  " + linea)
    print(f"en {pp.relativa(pp.ARCHIVO)} (ultimo cambio: {pp.corta(p.get('cambio'))})")
    if rb.esta_abierto():
        print("  ojo: Rekordbox esta abierto; lo que cambie al cerrarse no esta contado")
    if (CARPETA_PEN / "export.pdb").exists():
        print("  el pen esta enchufado: sync_pen.py --verificar lo lee de verdad")
    return 1 if pp.hay_pendiente(p) else 0


def respaldar(carpeta: Path, fecha: str) -> Path:
    from plomo import config
    destino = config.BACKUP_FOLDER / f"pen_{fecha}_antes_sync"
    n = 2
    while destino.exists():
        destino = config.BACKUP_FOLDER / f"pen_{fecha}_antes_sync_{n}"
        n += 1
    destino.mkdir(parents=True)
    archivos = [f for f in carpeta.iterdir() if f.suffix in (".pdb", ".db", ".sync")] + [config.REKORDBOX_XML_PATH]
    for f in archivos:
        shutil.copy2(f, destino / f.name)
        if (destino / f.name).stat().st_size != f.stat().st_size:
            raise SystemExit(f"la copia de {f.name} no salio del mismo tamano: paro")
    return destino


def historial(carpeta: Path, fecha: str, guardar: bool) -> None:
    from historial_cdj import guardar as guardar_tandas, resumen, tandas_nuevas
    pen = leer_pen(carpeta / "export.pdb")
    nuevas = tandas_nuevas(pen)
    print(f"historial del CDJ: {len(pen.historias)} tandas en el pen, {len(nuevas)} sin guardar")
    for linea in resumen(nuevas):
        print("  " + linea)
    if nuevas and guardar:
        print(f"  guardado: {guardar_tandas(nuevas, carpeta / 'export.pdb', fecha)}")


def esperar_pen_quieto(carpeta: Path) -> None:
    """Rekordbox sincroniza solo al arrancar con el pen puesto: esperar a que deje de escribirlo."""
    def firma() -> tuple:
        return tuple(f.stat().st_mtime for f in sorted(carpeta.iterdir()) if f.suffix in (".pdb", ".db", ".sync"))
    inicio, ultima, desde = time.time(), firma(), time.time()
    while time.time() - inicio < ESPERA_QUIETO_S:
        time.sleep(2)
        actual = firma()
        if actual != ultima:
            ultima, desde = actual, time.time()
        elif time.time() - desde >= QUIETO_S:
            return
    print(f"  aviso: el pen se siguio escribiendo {ESPERA_QUIETO_S // 60} minutos; sigo igual")


def abrir_rekordbox(carpeta: Path) -> None:
    from plomo import rekordbox_app as rb
    print("abriendo Rekordbox...")
    rb.abrir()
    rb.esperar_lista()
    esperar_pen_quieto(carpeta)


def cerrar_rekordbox() -> None:
    from plomo import rekordbox_app as rb
    print("cerrando Rekordbox (escribe el pen al cerrarse)...")
    if not rb.cerrar():
        raise SystemExit("Rekordbox no se cerro: no se puede verificar el pen")


def en_las_dos(borrables: list[Borrado]) -> dict[str, list[Borrado]]:
    from plomo import pen_ui as ui
    return {libreria: list(borrables) for libreria in ui.LIBRERIAS} if borrables else {}


def borrar_en_pen(plan: dict[str, list[Borrado]], letra: str, ensayo: bool = False) -> dict[str, list[Borrado]]:
    """Borra lo de cada biblioteca. Si una fila falla, cierra lo que haya quedado abierto y sigue;
    si no puede cerrarlo, para (limpiar_carteles levanta NoSeVe). Devuelve lo que no quedo borrado,
    por biblioteca (con `ensayo`, todo: se aprieta Cancel)."""
    from plomo import pen_ui as ui
    fallas: dict[str, list[Borrado]] = {}
    ui.abrir_devices(letra)
    for libreria, borrables in plan.items():
        if not borrables:
            continue
        try:
            ui.preparar_libreria(libreria, set(HIJAS_LIBRERIA))
        except ui.NoSeVe as e:
            # hasta el 17/12 este aviso se guardaba en una lista que nadie mostraba
            print(f"  {libreria}: no pude abrirla ({e})")
            fallas[libreria] = list(borrables)
            continue
        for b in borrables:
            try:
                ui.mostrar([(n, set(h)) for n, h in b.camino])
                ui.cerrar([(n, set(h)) for n, h in b.cerrar])
                r = ui.borrar_fila(b.nodo.ruta[-1], b.nodo.es_carpeta, ensayo=ensayo)
            except Exception as e:  # noqa: BLE001 — se informa por fila; lo que quedo abierto se cierra
                _foto(f"fallo {libreria} {b.nodo.ruta[-1]}")
                ui.limpiar_carteles()
                r = f"NO: {type(e).__name__}: {e}"
            print(f"  {libreria}: {b.nodo.nombre} -> {r}")
            if r != "borrada":
                fallas.setdefault(libreria, []).append(b)
    return fallas


def fecha_pdb(carpeta: Path) -> float | None:
    """La fecha de export.pdb del pen, o None si no se puede leer."""
    try:
        return (carpeta / "export.pdb").stat().st_mtime
    except OSError:
        return None


def vaciar_cache(carpeta: Path) -> bool:
    letra = carpeta.drive.rstrip(":")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", f"Write-VolumeCache {letra}"],
                       capture_output=True, text=True)
    return r.returncode == 0


# ------------------------------------------------------------- main


def sesion(carpeta: Path, accion: Callable[[], object]) -> object:
    """Abre Rekordbox, hace `accion` y lo cierra pase lo que pase. Antes de cerrarlo espera que no
    haya un SYNC escribiendo el pen y cierra el menu o el cartel que haya quedado abierto."""
    from plomo import pen_ui as ui
    from plomo import rekordbox_app as rb
    try:
        abrir_rekordbox(carpeta)
        return accion()
    except BaseException:
        _foto("al fallar, antes de cerrar Rekordbox")
        raise
    finally:
        if rb.esta_abierto():
            try:
                ui.esperar_sin_progreso()
                ui.limpiar_carteles()
            finally:
                cerrar_rekordbox()


def con_la_ruta(pen: list[Nodo], nombre: str) -> list[Nodo]:
    """Los nodos cuya ruta termina en `nombre`, que puede traer carpetas: "0 Fechas/X" elige la X
    de "0 Fechas" y no la de "0 Fechas/NAVIDAD 2026/X"."""
    cola = tuple(igual_nombre(p) for p in nombre.split("/"))
    return [n for n in pen if n.clave[-len(cola):] == cola]


def ensayar(carpeta: Path, nombre: str) -> None:
    from plomo import pen_ui as ui
    pen, _ = informe(carpeta)
    nodo = con_la_ruta(pen, nombre)
    if len(nodo) != 1:
        raise SystemExit(f"'{nombre}' tiene que estar una vez en el pen, esta {len(nodo)}: "
                         f"agregale las carpetas de arriba con '/'")
    borrables, a_mano = planear_borrado(nodo, pen, maximo=1 + _adentro(nodo[0], pen))
    if a_mano:
        raise SystemExit(a_mano[0])
    ui.consciente_dpi()
    sesion(carpeta, lambda: borrar_en_pen(en_las_dos(borrables), carpeta.drive.rstrip(":"), ensayo=True))


def _sync_observado(carpeta: Path) -> tuple[str, float | None, float | None]:
    """Dentro de la sesion: lo que dijo la pantalla, y la fecha de export.pdb antes y despues del SYNC."""
    from plomo import pen_ui as ui
    antes = fecha_pdb(carpeta)
    pantalla = ui.sincronizar(carpeta / MAPEO_DEVICE_LIBRARY)
    return pantalla, antes, fecha_pdb(carpeta)


def sync_con_red(carpeta: Path, esperadas: set[str], pen: list[Nodo],
                 inf: Informe) -> tuple[str, list[Nodo], Informe]:
    """Pasos 4 a 6: preparar, SYNC y leer el pen; si falta algo, una vez mas. Devuelve lo que dijo la
    pantalla en el ultimo SYNC y el pen leido despues."""
    pantalla = ""
    for intento in (1, 2):
        pendientes = a_marcar(inf)
        if intento == 2:
            if not pendientes:
                break
            print(f"quedaron {len(pendientes)} listas sin llevar: repito el SYNC una vez")
        preparar_sync(carpeta, inf)
        print(f"SYNC ({intento})...")
        _etapa(f"sync {intento}")
        pantalla, antes, durante = sesion(carpeta, lambda: _sync_observado(carpeta))
        pen_despues, inf = informe(carpeta, esperadas)
        print("  " + describir_sync(pantalla, (antes, durante, fecha_pdb(carpeta)), len(pendientes),
                                    len(a_marcar(inf)), cambio_el_pen(pen, pen_despues)))
        pen = pen_despues
    return pantalla, pen, inf


def _sesion_de_borrado(carpeta: Path, plan: dict[str, list[Borrado]]) -> dict[str, list[Borrado]]:
    try:
        return sesion(carpeta, lambda: borrar_en_pen(plan, carpeta.drive.rstrip(":")))
    except Exception as e:  # noqa: BLE001 — una falla de pantalla que no se ataja por fila: todo cuenta como no borrado
        print(f"  el borrado paro: {type(e).__name__}: {e}")
        return plan


def borrar_lo_que_sobra(carpeta: Path, esperadas: set[str], pen: list[Nodo], inf: Informe,
                        a_mano: list[str]) -> tuple[list[Nodo], Informe]:
    """Paso 7: borra lo que sobra en las dos bibliotecas y relee el pen. Lo que quedo se reintenta UNA
    vez, en otra sesion de Rekordbox (`a_reintentar`). Si despues de borrar falta o cambio algo que
    estaba bien, no se insiste: se borro de mas y hay que mirarlo."""
    borrables, no = planear_borrado(list(inf.viejas), pen)
    a_mano += no
    plan = en_las_dos(borrables)
    for vuelta in (1, 2):
        if not plan:
            return pen, inf
        print("borrando lo que sobra en el pen..." if vuelta == 1 else
              "reintento en otra sesion de Rekordbox, una sola vez: "
              + "; ".join(f"{lib}: {', '.join(b.nodo.nombre for b in bs)}" for lib, bs in plan.items()))
        _etapa(f"borrado {vuelta}")
        fallas = _sesion_de_borrado(carpeta, plan)
        pen, inf = informe(carpeta, esperadas)
        if inf.faltan or inf.distintas:
            a_mano.append("despues de borrar falta o cambio algo en el pen: no reintento, revisar a mano")
            return pen, inf
        plan = a_reintentar(plan, fallas, inf.viejas)
    a_mano += [f"{lib}: quedo sin borrar despues de dos sesiones: {', '.join(b.nodo.nombre for b in bs)}"
               for lib, bs in plan.items()]
    return pen, inf


def sincronizar(carpeta: Path, pen0: list[Nodo], plan: Informe, borrar: bool, a_mano: list[str]) -> int:
    """Los pasos 4 a 8, desde el pen leido al empezar (`pen0`, `plan`).

    El borrado va en una sesion aparte, despues de leer el pen: solo si el SYNC termino y lo nuevo
    ya llego. Si no, lo viejo queda (mejor dos versiones que ninguna). Cualquier error para, cierra
    Rekordbox (sesion) y se verifica igual.
    """
    from plomo import pen_ui as ui
    ui.consciente_dpi()
    esperadas = raices(pen0)
    try:
        pantalla, pen, inf = sync_con_red(carpeta, esperadas, pen0, plan)
        if borrar and inf.viejas:
            if pantalla != "terminado" or inf.faltan or inf.distintas:
                a_mano.append("no borre lo que sobra: el SYNC no termino o no llevo todo, y lo viejo queda "
                              "hasta que llegue lo nuevo")
            else:
                pen, inf = borrar_lo_que_sobra(carpeta, esperadas, pen, inf, a_mano)
    except Exception as e:  # noqa: BLE001 — se informa, Rekordbox ya quedo cerrado, y se verifica igual
        print(f"\nPARO: {type(e).__name__}: {e}")
        a_mano.append(f"la corrida paro en el medio: {type(e).__name__}: {e}")
        _etapa("despues de parar")
        pen, inf = informe(carpeta, esperadas)
    if inf.faltan:
        try:
            soltar_colgadas(carpeta, pen, inf)
        except Exception as e:  # noqa: BLE001 — el mapeo queda como estaba; se informa
            print(f"  no pude revisar el mapeo de la Device Library: {type(e).__name__}: {e}")
    print("\nEL PEN CONTRA LA COMPU, DESPUES DEL SYNC")
    print("\n".join(lineas_informe(inf)))
    for linea in a_mano:
        print(f"  a mano: {linea}")
    print(f"cache del pen vaciada: {'si, se puede sacar' if vaciar_cache(carpeta) else 'NO: no sacarlo todavia'}")
    return 0 if inf.ok else 1


def argumentos() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--carpeta", type=Path, default=CARPETA_PEN, help="PIONEER/rekordbox del pen")
    ap.add_argument("--dry", action="store_true", help="historial y plan, sin tocar nada")
    ap.add_argument("--verificar", action="store_true", help="solo el pen contra la compu")
    ap.add_argument("--sin-borrar", action="store_true", help="no borrar lo que sobra en el pen")
    ap.add_argument("--ensayo", metavar="NOMBRE", help="recorrer el borrado de esa lista y apretar Cancel; con nombre repetido, \"0 Fechas/X\"")
    ap.add_argument("--pendiente", action="store_true",
                    help="sin el pen: que le falta y que le sobra, desde master.db en solo lectura contra la "
                         "ultima lectura del pen; lo guarda en data/pen_pendiente.json")
    ap.add_argument("--fondo", action="store_true",
                    help="lanzar en segundo plano y volver; el resultado queda en el diagnostico y en el pendiente")
    ap.add_argument("--diagnostico", type=Path, help=argparse.SUPPRESS)     # lo pone --fondo
    return ap


def modo(a: argparse.Namespace) -> str:
    """El nombre de la corrida: va en la carpeta del diagnostico y en el pendiente."""
    return next(m for m, si in (("pendiente", a.pendiente), ("ensayo", a.ensayo), ("verificar", a.verificar),
                                ("dry", a.dry), ("sync", True)) if si)


def chequear_arranque(carpeta: Path) -> None:
    from plomo import rekordbox_app as rb
    if not (carpeta / "export.pdb").exists():
        raise SystemExit(f"no esta {carpeta / 'export.pdb'}: el pen no esta enchufado "
                         "(sin el pen: sync_pen.py --pendiente)")
    if rb.esta_abierto():
        raise SystemExit("Rekordbox esta abierto: cerralo y corre de nuevo (el pen se escribe al cerrarlo)")


def correr(a: argparse.Namespace, a_mano: list[str]) -> int:
    """Lo que hace cada modo con el pen enchufado. `a_mano` junta lo que queda para hacer a mano."""
    if a.ensayo:
        ensayar(a.carpeta, a.ensayo)
        return 0
    fecha = dt.date.today().isoformat()
    if not a.verificar:
        historial(a.carpeta, fecha, guardar=not a.dry)
    _etapa("antes")
    pen0, plan = informe(a.carpeta)
    print("\nEL PEN CONTRA LA COMPU, ANTES")
    print("\n".join(lineas_informe(plan)))
    borrables, no = planear_borrado(list(plan.viejas), pen0, list(plan.faltan))
    a_mano += no
    if a.sin_borrar:
        a_mano += [f"{b.nodo.nombre}: no se borra (--sin-borrar)" for b in borrables]
    else:
        print(f"se borrarian solas, despues del SYNC: {len(borrables)}")
    for x in a_mano:
        print(f"  a mano: {x}")
    if a.dry or a.verificar:
        return 0 if plan.ok else 1
    print(f"copia del pen: {respaldar(a.carpeta, fecha)}")
    # lo de a mano se vuelve a planear despues del SYNC, contra el pen de ese momento
    a_mano[:] = [x for x in a_mano if x.endswith("(--sin-borrar)")]
    return sincronizar(a.carpeta, pen0, plan, not a.sin_borrar, a_mano)


def con_diagnostico(a: argparse.Namespace, modo_: str) -> int:
    """`correr` con su diagnostico: lecturas y capturas guardadas, veredicto y pendiente al final."""
    from plomo import pen_pendiente as pp
    return pp.correr_con_diagnostico(modo_, lambda a_mano: correr(a, a_mano), _armar_pendiente,
                                     carpeta=a.diagnostico, abre_rekordbox=modo_ in ABREN_REKORDBOX)


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    a = argumentos().parse_args(argv)
    modo_ = modo(a)
    if a.pendiente and not a.fondo:
        sys.exit(calcular_pendiente())
    if not a.pendiente:
        chequear_arranque(a.carpeta)
    if a.fondo:
        from plomo import pen_pendiente as pp
        sys.exit(pp.lanzar_en_fondo(Path(__file__).resolve(), argv, modo_, modo_ in ABREN_REKORDBOX))
    sys.exit(con_diagnostico(a, modo_))


if __name__ == "__main__":
    main()
