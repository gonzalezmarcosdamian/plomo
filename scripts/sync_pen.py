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
 4. Abrir Rekordbox, esperar su sync de arranque y apretar SYNC en el Sync Manager.
 5. Cerrar Rekordbox (escribe el pen al cerrarse) y comparar el pen con la compu, tema por tema.
 6. Si falta algo o quedo distinto: marcarlo con todo su contenido y repetir 4 y 5 una vez.
 7. Recien con lo nuevo en el pen y el SYNC terminado: otra sesion para borrar lo que sobra en
    las dos bibliotecas. Solo nombres que no se confunden por pantalla con ningun otro, nunca una
    carpeta de arriba de todo, y con el nombre leido en la fila y en el cartel. Se verifica de nuevo.
 8. Vaciar la cache del pen para poder sacarlo.
Si algo falla en el medio, Rekordbox se cierra igual (esperando que no haya un SYNC escribiendo)
y se informa el pen contra la compu como haya quedado.

La OneLibrary del pen va cifrada y no se puede leer: se verifica la Device Library, que el
Sync Manager escribe a la par.

Uso:
    python scripts/sync_pen.py --dry          # 1 y 3 sin tocar nada (el historial se muestra, no se guarda)
    python scripts/sync_pen.py                # todo
    python scripts/sync_pen.py --sin-borrar   # sincroniza, no borra lo que sobra
    python scripts/sync_pen.py --verificar    # solo el pen contra la compu (Rekordbox cerrado)
    python scripts/sync_pen.py --ensayo "168. NAVIDAD 2026 — 1h57"   # recorre el borrado y aprieta Cancel
"""
from __future__ import annotations

import argparse
import datetime as dt
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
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


MAPEOS_DEL_PEN = ("playlists3.sync", "playlists3Plus.sync")


def soltar_del_mapeo(carpeta: Path, ids: list[str], copia: Path) -> int:
    """Saca esas listas del mapeo de sync del pen (copiandolo antes a `copia`), para que el
    proximo SYNC las cree de nuevo. Con Rekordbox cerrado. Devuelve cuantas entradas saco.

    2026-12-17: tres listas renombradas no llegaban al pen ni marcadas con marcar_cambio,
    porque su entrada del mapeo apuntaba a listas que ya se habian borrado del pen."""
    from reparar_mapeo_pen import sin_nodos
    hex_ids = {f"{int(i):X}" for i in ids}
    copia.mkdir(parents=True, exist_ok=True)
    total = 0
    for nombre in MAPEOS_DEL_PEN:
        f = carpeta / nombre
        if not f.exists():
            continue
        shutil.copy2(f, copia / nombre)
        # en bytes: read_text pasaria los CRLF de Rekordbox a LF
        txt, n = sin_nodos(f.read_bytes().decode("utf-8"), hex_ids)
        f.write_bytes(txt.encode("utf-8"))
        total += n
    return total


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
    """`esperadas`: las raices que tenia el pen al empezar, para que ninguna deje de mirarse."""
    pen = nodos_del_pen(leer_pen(carpeta / "export.pdb"))
    return pen, comparar(pen, compu(), esperadas)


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


def borrar_en_pen(borrables: list[Borrado], letra: str, ensayo: bool = False) -> list[str]:
    """Borra en las dos bibliotecas. Si una fila falla, cierra lo que haya quedado abierto y sigue;
    si no puede cerrarlo, para (limpiar_carteles levanta NoSeVe)."""
    from plomo import pen_ui as ui
    resultados = []
    ui.abrir_devices(letra)
    for libreria in ui.LIBRERIAS:
        try:
            ui.preparar_libreria(libreria, set(HIJAS_LIBRERIA))
        except ui.NoSeVe as e:
            resultados.append(f"{libreria}: no pude abrirla ({e}); lo de ahi va a mano")
            continue
        for b in borrables:
            try:
                ui.mostrar([(n, set(h)) for n, h in b.camino])
                ui.cerrar([(n, set(h)) for n, h in b.cerrar])
                r = ui.borrar_fila(b.nodo.ruta[-1], b.nodo.es_carpeta, ensayo=ensayo)
            except Exception as e:  # noqa: BLE001 — se informa por fila; lo que quedo abierto se cierra
                ui.limpiar_carteles()
                r = f"NO: {type(e).__name__}: {e}"
            resultados.append(f"{libreria}: {b.nodo.nombre} -> {r}")
            print("  " + resultados[-1])
    return resultados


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
    sesion(carpeta, lambda: borrar_en_pen(borrables, carpeta.drive.rstrip(":"), ensayo=True))


def sincronizar(carpeta: Path, esperadas: set[str], borrar: bool, a_mano: list[str]) -> int:
    """Los pasos 4 a 8.

    El borrado va en una sesion aparte, despues de leer el pen: solo si el SYNC termino y lo nuevo
    ya llego. Si no, lo viejo queda (mejor dos versiones que ninguna). Cualquier error para, cierra
    Rekordbox (sesion) y se verifica igual.
    """
    from plomo import pen_ui as ui
    from plomo import rekordbox_db
    ui.consciente_dpi()
    estado, inf = "", None
    try:
        for intento in (1, 2):
            print(f"SYNC ({intento})...")
            estado = sesion(carpeta, lambda: ui.sincronizar(carpeta / "playlists3.sync"))
            print(f"  {estado}")
            pen, inf = informe(carpeta, esperadas)
            ids = a_marcar(inf)
            if not ids or intento == 2:
                break
            print(f"quedaron {len(ids)} listas sin llevar: las suelto del mapeo del pen, las marco con todo su "
                  "contenido y repito el SYNC")
            from plomo import config
            copia = config.BACKUP_FOLDER / f"pen_{dt.datetime.now():%Y%m%d_%H%M%S}_mapeo"
            # solo las que faltan: una lista que esta en el pen con otros temas, soltada, volveria repetida
            faltan = [n.id for n in inf.faltan]
            print(f"  sueltas del mapeo: {soltar_del_mapeo(carpeta, faltan, copia)} entradas (copia en {copia})")
            print(f"  marcadas: {rekordbox_db.marcar_cambio(ids)}")
        if borrar and inf.viejas:
            if estado != "terminado" or inf.faltan or inf.distintas:
                a_mano.append("no borre lo que sobra: el SYNC no termino o no llevo todo, y lo viejo queda "
                              "hasta que llegue lo nuevo")
            else:
                borrables, no = planear_borrado(list(inf.viejas), pen)
                a_mano += no
                if borrables:
                    print("borrando lo que sobra en el pen...")
                    sesion(carpeta, lambda: borrar_en_pen(borrables, carpeta.drive.rstrip(":")))
                    _, inf = informe(carpeta, esperadas)
    except Exception as e:  # noqa: BLE001 — se informa, Rekordbox ya quedo cerrado, y se verifica igual
        print(f"\nPARO: {type(e).__name__}: {e}")
        _, inf = informe(carpeta, esperadas)
    print("\nEL PEN CONTRA LA COMPU, DESPUES DEL SYNC")
    print("\n".join(lineas_informe(inf)))
    for linea in a_mano:
        print(f"  a mano: {linea}")
    print(f"cache del pen vaciada: {'si, se puede sacar' if vaciar_cache(carpeta) else 'NO: no sacarlo todavia'}")
    return 0 if inf.ok else 1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--carpeta", type=Path, default=CARPETA_PEN, help="PIONEER/rekordbox del pen")
    ap.add_argument("--dry", action="store_true", help="historial y plan, sin tocar nada")
    ap.add_argument("--verificar", action="store_true", help="solo el pen contra la compu")
    ap.add_argument("--sin-borrar", action="store_true", help="no borrar lo que sobra en el pen")
    ap.add_argument("--ensayo", metavar="NOMBRE", help="recorrer el borrado de esa lista y apretar Cancel; con nombre repetido, \"0 Fechas/X\"")
    a = ap.parse_args()
    from plomo import rekordbox_app as rb
    if not (a.carpeta / "export.pdb").exists():
        raise SystemExit(f"no esta {a.carpeta / 'export.pdb'}: el pen no esta enchufado")
    if rb.esta_abierto():
        raise SystemExit("Rekordbox esta abierto: cerralo y corre de nuevo (el pen se escribe al cerrarlo)")
    if a.ensayo:
        ensayar(a.carpeta, a.ensayo)
        return
    fecha = dt.date.today().isoformat()
    if not a.verificar:
        historial(a.carpeta, fecha, guardar=not a.dry)
    pen0, plan = informe(a.carpeta)
    print("\nEL PEN CONTRA LA COMPU, ANTES")
    print("\n".join(lineas_informe(plan)))
    borrables, a_mano = planear_borrado(list(plan.viejas), pen0, list(plan.faltan))
    if a.sin_borrar:
        a_mano += [f"{b.nodo.nombre}: no se borra (--sin-borrar)" for b in borrables]
    else:
        print(f"se borrarian solas, despues del SYNC: {len(borrables)}")
    for x in a_mano:
        print(f"  a mano: {x}")
    if a.dry or a.verificar:
        sys.exit(0 if plan.ok else 1)
    print(f"copia del pen: {respaldar(a.carpeta, fecha)}")
    # lo de a mano se vuelve a planear despues del SYNC, contra el pen de ese momento
    a_mano = [x for x in a_mano if x.endswith("(--sin-borrar)")]
    sys.exit(sincronizar(a.carpeta, raices(pen0), not a.sin_borrar, a_mano))


if __name__ == "__main__":
    main()
