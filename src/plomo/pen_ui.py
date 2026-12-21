# -*- coding: utf-8 -*-
"""La interfaz de Rekordbox para el pen: el Sync Manager y borrar listas viejas en Devices.

POR QUE EXISTE (2026-12-15)
El sync al pen se hizo cinco veces (22/11, 11, 13, 14 y 15/12) con scripts sueltos que se
reescribian cada vez buscando coordenadas. Esto junta lo que anduvo; lo usa sync_pen.py.

COMO
Rekordbox dibuja con JUCE y no expone controles: todo es click. Para no clickear a ciegas:
- la pantalla se lee con el OCR de Windows (`ocr.ps1`, al lado de este archivo);
- los botones (SYNC, Close, Delete Playlist, Delete Folder, OK, Cancel) se buscan por texto;
- un click solo sale si el punto cae en una ventana de Rekordbox;
- para borrar, el nombre se lee en la fila Y en el cartel "Delete": si no coinciden, Cancel.
Lo que queda fijo (los dos iconos y la caja del arbol) se midio en la 7.2.14 con la ventana
maximizada, y va relativo a la ventana. Si algo no aparece donde se espera, se para y avisa:
nunca se adivina.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from . import rekordbox_app as rb
from .pen import norm

OCR_PS1 = Path(__file__).with_name("ocr.ps1")
ESCALA_OCR = 2                  # se agranda la captura: el OCR lee mejor la letra chica de Rekordbox
ESCALA_RELECTURA = 3            # el 21/12 leyo "2h11" como "21-111" con 2; con 3, 4 y 5, bien
ICONO_SYNC = (33, -67)          # desde la esquina inferior izquierda de la ventana principal
ICONO_DEVICES = (31, 260)       # desde la superior izquierda
PANEL = (59, 129, 1169, 994)    # la caja del arbol de la izquierda, desde la superior izquierda
X_FILA = 569                    # donde se hace click derecho en una fila del arbol
SALTO_FLECHA = 48               # la flecha de una carpeta queda 48 px a la izquierda del nombre
TOLERANCIA_FILA = 11            # px en y para juntar palabras en una fila
PARECIDO_FILA = 0.95
PARECIDO_CARTEL = 0.93
PARECIDO_FLOJO = 0.7            # para dar una carpeta por cerrada, lo de abajo no se parece ni a esto
SYNC_MANAGER = "Sync Manager"
ALTO_PROGRESO = 400             # la ventana de progreso del SYNC mide 500x180; la grande, 1432x832
BOTON_SYNC_MEDIDO = (961, 362)  # relativo al Sync Manager de 1432x832 (15/12), por si el OCR no lo lee
TAMANO_SYNC_MANAGER = (1432, 832)
ESPERA_SYNC_S = 1200
ESPERA_VENTANA_S = 12
MAX_BAJADAS = 25                # vueltas de rueda buscando una fila
ESPERAS_DESPLIEGUE = 6          # lecturas de 1.5 s esperando que una carpeta muestre sus hijas
LIBRERIAS = ("Device Library", "OneLibrary")

# sync_pen pone aca el guardado del diagnostico (plomo.pen_pendiente.Diagnostico.captura): recibe
# cada captura con lo que leyo el OCR. Desde 2026-12-18; antes las capturas se tiraban al leerlas.
AL_LEER: Callable[..., None] | None = None


class NoSeVe(RuntimeError):
    """Algo que tenia que estar en pantalla no esta: se para antes de clickear mal."""


@dataclass(frozen=True)
class Texto:
    x: int          # pantalla: donde empieza
    y: int          # pantalla: centro del renglon
    texto: str


# ------------------------------------------------------------- funciones puras


def agrupar_filas(textos: list[Texto], tolerancia: int = TOLERANCIA_FILA) -> list[Texto]:
    """Renglones a la misma altura juntos en una fila, de arriba a abajo."""
    grupos: list[tuple[int, list[Texto]]] = []
    for t in sorted(textos, key=lambda t: t.y):
        if grupos and abs(grupos[-1][0] - t.y) <= tolerancia:
            grupos[-1][1].append(t)
        else:
            grupos.append((t.y, [t]))
    return [Texto(min(p.x for p in ps), y, " ".join(p.texto for p in sorted(ps, key=lambda p: p.x)))
            for y, ps in grupos]


def _limpio(s: str) -> str:
    """Lo que el OCR confunde en los nombres de Rekordbox: 1h se lee Ih o lh."""
    return norm(re.sub(r"(?<![a-zA-Z])[Il]h", "1h", s))


def sin_icono(texto: str) -> str:
    """'v Sets Armados' -> 'Sets Armados': el OCR lee la flecha o el icono como una letra suelta."""
    partes = texto.split(" ", 1)
    return partes[1] if len(partes) == 2 and len(partes[0]) == 1 else texto


def parecido(leido: str, nombre: str) -> float:
    """Cuanto se parece lo leido al nombre, con y sin la letra suelta del icono (0 a 1)."""
    objetivo = _limpio(nombre)
    return max(SequenceMatcher(None, _limpio(v.strip(" '\"‘’“”")), objetivo).ratio()
               for v in {leido, sin_icono(leido)})


def es_el_nombre(leido: str, nombre: str, minimo: float = PARECIDO_FILA) -> bool:
    """Lo leido es ese nombre: casi igual letra por letra y con los mismos numeros.

    Es un parecido, no una igualdad: "Techno [PEAK]" y "Techno (Peak)" dan lo mismo. Por eso
    sync_pen.planear_borrado no deja borrar por pantalla un nombre que se confunda con otro.
    """
    objetivo = _limpio(nombre)
    for variante in {leido, sin_icono(leido)}:
        txt = _limpio(variante.strip(" '\"‘’“”"))
        if (SequenceMatcher(None, txt, objetivo).ratio() >= minimo
                and re.findall(r"\d", txt) == re.findall(r"\d", objetivo)):
            return True
    return False


def se_confunden(a: str, b: str) -> bool:
    """Dos nombres que la busqueda por pantalla podria tomar uno por el otro."""
    return es_el_nombre(a, b) or es_el_nombre(b, a)


def nombra(lineas: list[str], nombre: str, minimo: float = PARECIDO_CARTEL) -> bool:
    """El cartel nombra esa lista: algun tramo de 1 a 3 renglones seguidos es el nombre."""
    for largo in (1, 2, 3):
        for i in range(len(lineas) - largo + 1):
            if es_el_nombre(" ".join(lineas[i:i + largo]), nombre, minimo):
                return True
    return False


def flecha_x(fila: Texto) -> int:
    """Donde clickear para abrir o cerrar una carpeta."""
    return fila.x + 4 if fila.texto[:2].lower() in ("v ", "> ") else fila.x - SALTO_FLECHA


def abierta(filas: list[Texto], i: int, hijas: set[str]) -> bool:
    """La carpeta de la fila i esta abierta si la fila de abajo es una de sus hijas.

    Solo la de abajo: con la Device Library cerrada, dos filas mas abajo ya esta el
    "All Tracks" de la OneLibrary, que se llama igual que el suyo.
    """
    return i + 1 < len(filas) and any(es_el_nombre(filas[i + 1].texto, h) for h in hijas)


def cerrada(filas: list[Texto], i: int, hijas: set[str], hermana: str | None = None) -> bool:
    """La carpeta de la fila i esta cerrada, visto en positivo.

    No alcanza con que la fila de abajo no sea una hija: si el OCR lee "AIl Tracks", no pasa el
    0.95 y la biblioteca abierta pareceria cerrada. Cerrada es: abajo esta la hermana esperada
    (la OneLibrary, debajo de la Device Library), o no hay nada, o lo de abajo no se parece ni de
    lejos a ninguna hija.
    """
    if i + 1 >= len(filas):
        return True
    abajo = filas[i + 1].texto
    if hermana is not None and es_el_nombre(abajo, hermana):
        return True
    return all(parecido(abajo, h) < PARECIDO_FLOJO for h in hijas)


def buscar(filas: list[Texto], nombre: str, desde_y: int = -1) -> int | None:
    return next((i for i, f in enumerate(filas) if f.y > desde_y and es_el_nombre(f.texto, nombre)), None)


# ------------------------------------------------------------- pantalla


def consciente_dpi() -> None:
    """Coordenadas reales de pantalla. Llamar una vez, antes de cualquier captura o click."""
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)


def ocr(caja: tuple[int, int, int, int], escala: int = ESCALA_OCR) -> list[Texto]:
    from PIL import ImageGrab
    original = ImageGrab.grab(bbox=caja, all_screens=False)   # la pantalla principal, como se midio
    img = original.resize((original.width * escala, original.height * escala))
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "ocr.png"
        img.save(f)
        salida = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                 str(OCR_PS1), str(f)], capture_output=True, text=True,
                                encoding="utf-8", timeout=60).stdout
    out = []
    for linea in salida.splitlines():
        partes = linea.split("\t", 2)
        if len(partes) == 3 and partes[0].lstrip("-").isdigit() and partes[1].lstrip("-").isdigit():
            out.append(Texto(caja[0] + int(partes[0]) // escala, caja[1] + int(partes[1]) // escala, partes[2]))
    _al_leer(original, caja, out)
    return out


def _al_leer(img, caja: tuple[int, int, int, int], textos: list[Texto], etiqueta: str = "") -> None:
    """Le pasa la captura al diagnostico, si hay uno. Guardarla nunca frena el sync."""
    if AL_LEER is None:
        return
    try:
        AL_LEER(img, caja, textos, etiqueta)
    except Exception as e:  # noqa: BLE001 — el diagnostico es un extra: se avisa y se sigue
        print(f"  aviso: no pude guardar la captura ({type(e).__name__}: {e})")


def foto_de_pantalla(etiqueta: str) -> None:
    """La pantalla entera al diagnostico (cuando algo falla, antes de cerrar Rekordbox)."""
    if AL_LEER is None:
        return
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab(all_screens=False)
    except Exception as e:  # noqa: BLE001 — sin foto se sigue igual
        print(f"  aviso: no pude sacar la foto de la pantalla ({type(e).__name__}: {e})")
        return
    _al_leer(img, (0, 0, img.width, img.height), [], etiqueta)


def es_de_rekordbox(x: int, y: int) -> bool:
    import psutil
    import win32con
    import win32gui
    import win32process
    raiz = win32gui.GetAncestor(win32gui.WindowFromPoint((x, y)), win32con.GA_ROOT)
    _, pid = win32process.GetWindowThreadProcessId(raiz)
    try:
        return psutil.Process(pid).name().lower().startswith("rekordbox")
    except Exception:  # noqa: BLE001 — el proceso se fue en el medio
        return False


def click(x: int, y: int, derecho: bool = False) -> None:
    from pywinauto import mouse
    if not es_de_rekordbox(x, y):
        raise NoSeVe(f"en {x},{y} no hay una ventana de Rekordbox: no clickeo")
    (mouse.right_click if derecho else mouse.click)(coords=(x, y))


def tecla_escape() -> None:
    from pywinauto import keyboard
    keyboard.send_keys("{ESC}")


def ventana(titulo: str, alto_min: int = 0, alto_max: int = 10_000):
    for _, v in rb._ventanas(rb.PROCESO):
        try:
            r = v.rectangle()
            if v.window_text() == titulo and alto_min <= r.height() <= alto_max:
                return v
        except Exception:  # noqa: BLE001 — se cerro mientras se miraba
            continue
    return None


def esperar(condicion: Callable[[], object], segundos: float, cada: float = 0.3):
    fin = time.time() + segundos
    while time.time() < fin:
        r = condicion()
        if r:
            return r
        time.sleep(cada)
    return None


def _principal():
    p = rb.principal()
    if p is None:
        raise NoSeVe("no esta la ventana principal de Rekordbox")
    p.set_focus()
    time.sleep(0.4)
    return p.rectangle()


def _caja(v) -> tuple[int, int, int, int]:
    r = v.rectangle()
    return r.left, r.top, r.right, r.bottom


def _boton(textos: list[Texto], *nombres: str) -> Texto | None:
    return next((t for t in textos for n in nombres if t.texto.strip().lower() == n.lower()), None)


def limpiar_carteles() -> None:
    """Cierra el cartel "Delete" o el menu que haya quedado abierto, y verifica que se fueron.

    Un ESC a ciegas va a la ventana que tenga el foco, que puede no ser el cartel; y un cartel de
    Rekordbox que queda abierto no lo cancela rekordbox_app.cerrar(), que solo conoce los de Windows.
    """
    d = ventana("Delete")
    if d is not None:
        b = _boton(ocr(_caja(d)), "Cancel")
        if b is not None:
            click(b.x + 8, b.y)
        else:
            rb._pedir_cierre(d.handle)
        if esperar(lambda: ventana("Delete") is None, ESPERA_VENTANA_S) is None:
            raise NoSeVe("el cartel Delete quedo abierto")
    m = ventana("menu")
    if m is not None:
        tecla_escape()
        if esperar(lambda: ventana("menu") is None, 3) is None:
            rb._pedir_cierre(m.handle)
            if esperar(lambda: ventana("menu") is None, ESPERA_VENTANA_S) is None:
                raise NoSeVe("el menu quedo abierto")


# ------------------------------------------------------------- Sync Manager


def abrir_sync_manager():
    v = ventana(SYNC_MANAGER, alto_min=ALTO_PROGRESO)
    if v is None:
        r = _principal()
        click(r.left + ICONO_SYNC[0], r.bottom + ICONO_SYNC[1])
        v = esperar(lambda: ventana(SYNC_MANAGER, alto_min=ALTO_PROGRESO), ESPERA_VENTANA_S)
    if v is None:
        raise NoSeVe("el icono de abajo a la izquierda no abrio el Sync Manager")
    v.set_focus()
    time.sleep(1)
    return v


def boton_sync_del_pen(textos: list[Texto], centro_x: int) -> Texto | None:
    """El Sync Manager tiene dos "SYNC >": iTunes -> rekordbox a la izquierda y rekordbox -> Device
    a la derecha (visto el 2026-12-15). El del pen es el de la derecha, pasando el centro.

    "SYNC" como palabra entera: el texto de la casilla, "Synchronize playlists with a device", empieza
    igual y queda mas a la derecha que el boton. Hasta el 2026-12-21 el click iba a ese texto y la
    destildaba en vez de sincronizar."""
    syncs = [t for t in textos if re.match(r"sync\b", t.texto.strip(), re.IGNORECASE)]
    derecho = max(syncs, key=lambda t: t.x, default=None)
    return derecho if derecho is not None and derecho.x > centro_x else None


def apretar_sync(v) -> None:
    """El SYNC del pen por su texto; si el OCR no lo lee, la posicion medida, solo con el mismo tamano."""
    caja = _caja(v)
    b = boton_sync_del_pen(ocr(caja), (caja[0] + caja[2]) // 2)
    if b is not None:
        click(b.x + 12, b.y)
        return
    r = v.rectangle()
    if (r.width(), r.height()) != TAMANO_SYNC_MANAGER:
        raise NoSeVe(f"no leo el boton SYNC y el Sync Manager mide {r.width()}x{r.height()}, no lo medido")
    click(r.left + BOTON_SYNC_MEDIDO[0], r.top + BOTON_SYNC_MEDIDO[1])


CASILLA_DESDE_TEXTO = (-14, -1)   # la casilla queda 14 px a la izquierda del texto (medido el 17/12)


def casilla_del_pen(textos: list[Texto]) -> tuple[int, int] | None:
    """Donde esta la casilla "Synchronize playlists with a device" del Sync Manager."""
    t = next((t for t in textos if "playlists with a device" in t.texto.lower()), None)
    return None if t is None else (t.x + CASILLA_DESDE_TEXTO[0], t.y + CASILLA_DESDE_TEXTO[1])


def tildada(rgb: tuple[int, int, int]) -> bool:
    """Tildada es azul; destildada, gris (17/12)."""
    r, _, b = rgb[:3]
    return b > 140 and b - r > 60


def asegurar_casilla_del_pen(v) -> bool:
    """Tilda "Synchronize playlists with a device" si esta destildada. El 2026-12-17 a la tarde
    estaba destildada: el SYNC del pen queda apagado, no hace nada, y el script lo daba por
    terminado. Devuelve True si la tuvo que tildar."""
    from PIL import ImageGrab
    punto = casilla_del_pen(ocr(_caja(v)))
    if punto is None:
        raise NoSeVe("no leo la casilla 'Synchronize playlists with a device' del Sync Manager")
    x, y = punto
    if any(tildada(c) for c in ImageGrab.grab(bbox=(x - 4, y - 4, x + 5, y + 5)).convert("RGB").getdata()):
        return False
    click(x, y)
    time.sleep(2)
    return True


def yes_de_confirmar_sync(textos: list[Texto]) -> Texto | None:
    """El "Yes" del cartel "Changes are not synchronized. Are you sure you want to start sync?", o None
    si el cartel no esta. Visto el 2026-12-17, despues de marcar listas y repetir el SYNC: sin
    contestarlo el SYNC no corre y Rekordbox no se deja cerrar. Si esta y no se lee el Yes, NoSeVe."""
    if not any("not synchron" in t.texto.lower() for t in textos):
        return None
    b = _boton(textos, "Yes")
    if b is None:
        raise NoSeVe("esta el cartel de confirmar el SYNC y no leo su Yes")
    return b


def confirmar_sync(v) -> bool:
    """Si despues de apretar SYNC aparecio el cartel de confirmar, aprieta Yes."""
    time.sleep(2)
    try:
        caja = _caja(v)
    except Exception:  # noqa: BLE001 — el Sync Manager ya paso a la ventana de progreso: no hubo cartel
        return False
    b = yes_de_confirmar_sync(ocr(caja))
    if b is None:
        return False
    click(b.x + 8, b.y)
    return True


def esperar_sync(marca: Path, antes: float, segundos: float = ESPERA_SYNC_S) -> str:
    """'terminado' cuando la ventana de progreso aparecio y se fue, o el pen se escribio sin progreso
    a la vista; 'sin progreso' si en un minuto no paso ninguna de las dos; '' si no termino a tiempo.

    'terminado' es lo que se vio en pantalla, no que se haya copiado algo: el 2026-12-17 lo dio dos
    veces con la casilla del pen destildada. Lo que haya quedado lo dice despues la verificacion
    contra la compu (sync_pen.describir_sync)."""
    vio_progreso = bool(esperar(lambda: ventana(SYNC_MANAGER, alto_max=ALTO_PROGRESO), 15))
    inicio = time.time()
    while time.time() - inicio < segundos:
        en_progreso = ventana(SYNC_MANAGER, alto_max=ALTO_PROGRESO) is not None
        vio_progreso = vio_progreso or en_progreso
        escrito = marca.exists() and marca.stat().st_mtime > antes
        if not en_progreso and (vio_progreso or escrito):
            time.sleep(3)
            if ventana(SYNC_MANAGER, alto_max=ALTO_PROGRESO) is None:
                return "terminado"
        if not vio_progreso and not escrito and time.time() - inicio > 60:
            return "sin progreso"
        time.sleep(2)
    return ""


def cerrar_sync_manager(v) -> None:
    b = _boton(ocr(_caja(v)), "Close")
    if b is not None:
        click(b.x + 10, b.y)
    else:
        rb._pedir_cierre(v.handle)
    if esperar(lambda: ventana(SYNC_MANAGER) is None, ESPERA_VENTANA_S) is None:
        raise NoSeVe("el Sync Manager no se cerro")


def esperar_sin_progreso(segundos: float = ESPERA_SYNC_S) -> bool:
    """Que no haya un SYNC escribiendo el pen: cerrar Rekordbox en el medio lo deja a medias."""
    return bool(esperar(lambda: ventana(SYNC_MANAGER, alto_max=ALTO_PROGRESO) is None, segundos, cada=2))


def sincronizar(marca: Path) -> str:
    """Abre el Sync Manager, aprieta SYNC (compu -> pen), espera a que termine y lo cierra.

    Devuelve 'terminado' o 'sin progreso': lo que se vio en pantalla. Si se copio algo lo dice la
    lectura del pen despues de cerrar Rekordbox. Solo 'terminado' habilita a borrar lo que sobra.
    """
    v = abrir_sync_manager()
    antes = time.time()
    # al tildar la casilla, Rekordbox puede preguntar si arranca el sync: si se le dijo que si, ya arranco
    arranco = asegurar_casilla_del_pen(v) and confirmar_sync(v)
    if not arranco:
        # Tildar la casilla reescribe playlists3.sync, y esperar_sync tomaba ese cambio de fecha por el
        # SYNC terminado (2026-12-17). Si el SYNC lo arranca el boton, se cuenta desde el boton.
        antes = time.time()
        apretar_sync(v)
        confirmar_sync(v)
    estado = esperar_sync(marca, antes)
    if estado == "sin progreso" and esperar(lambda: ventana(SYNC_MANAGER, alto_max=ALTO_PROGRESO), 15):
        estado = esperar_sync(marca, antes)     # el progreso aparecio tarde: se espera de nuevo
    if not estado or not esperar_sin_progreso(60):
        raise NoSeVe(f"el SYNC no termino en {ESPERA_SYNC_S // 60} minutos")
    v = ventana(SYNC_MANAGER, alto_min=ALTO_PROGRESO)
    if v is not None:
        cerrar_sync_manager(v)
    return estado


# ------------------------------------------------------------- el arbol del pen


def filas_panel() -> list[Texto]:
    r = _principal()
    return agrupar_filas(ocr((r.left + PANEL[0], r.top + PANEL[1], r.left + PANEL[2], r.top + PANEL[3])))


def _rueda(notches: int) -> None:
    from pywinauto import mouse
    r = _principal()
    x, y = r.left + (PANEL[0] + PANEL[2]) // 2, r.top + (PANEL[1] + PANEL[3]) // 2
    if not es_de_rekordbox(x, y):
        raise NoSeVe("el centro del arbol no es de Rekordbox")
    mouse.scroll(coords=(x, y), wheel_dist=notches)
    time.sleep(1.2)


def arriba_de_todo() -> list[Texto]:
    _rueda(60)
    return filas_panel()


def fila_del_pen(filas: list[Texto], letra: str) -> int | None:
    """La fila del pen de esa letra en Devices: "v h D:USB" desplegado, "D:USB" plegado."""
    return next((i for i, f in enumerate(filas) if f"{letra.upper()}:" in f.texto.upper().replace(" ", "")), None)


def revisar_devices(filas: list[Texto], letra: str | None = None) -> None:
    """Un solo pen a la vista, y el de esa letra: con dos, la primera Device Library puede ser la otra."""
    for n in LIBRERIAS:
        k = sum(1 for f in filas if es_el_nombre(f.texto, n))
        if k != 1:
            raise NoSeVe(f"Devices muestra {k} '{n}' (espero 1): {[f.texto for f in filas[:8]]}")
    i = buscar(filas, LIBRERIAS[0])
    if letra and not (i and f"{letra.upper()}:" in filas[i - 1].texto.upper().replace(" ", "")):
        raise NoSeVe(f"arriba de la Device Library no esta el pen {letra}: "
                     f"'{filas[i - 1].texto if i else ''}'")


def abrir_devices(letra: str | None = None) -> list[Texto]:
    r = _principal()
    click(r.left + ICONO_DEVICES[0], r.top + ICONO_DEVICES[1])
    time.sleep(2)
    filas = arriba_de_todo()
    if letra:
        filas = _desplegar_pen(filas, letra)
    revisar_devices(filas, letra)
    return filas


def _desplegar_pen(filas: list[Texto], letra: str) -> list[Texto]:
    """El 2026-12-16 el pen aparecio plegado ("D:USB" sin nada abajo) y el borrado paraba aca.

    Abierto se ve en positivo: la fila de abajo es la Device Library. No se usa `_poner` porque al
    desplegarse la fila cambia de texto ("D:USB" pasa a "v h D:USB") y buscarla por nombre falla.
    """
    hijas = set(LIBRERIAS)
    i = fila_del_pen(filas, letra)
    if i is None:
        raise NoSeVe(f"no veo el pen {letra}: en Devices: {[f.texto for f in filas[:8]]}")
    if abierta(filas, i, hijas):
        return filas
    filas = _alternar(filas[i])
    i = fila_del_pen(filas, letra)
    if i is None or not abierta(filas, i, hijas):
        raise NoSeVe(f"el pen {letra} no quedo desplegado: {[f.texto for f in filas[:8]]}")
    return filas


def _alternar(fila: Texto) -> list[Texto]:
    click(flecha_x(fila), fila.y)
    time.sleep(1.5)
    return filas_panel()


def _poner(nombre: str, hijas: set[str], abrir: bool, filas: list[Texto], desde_y: int = -1,
           hermana: str | None = None) -> list[Texto]:
    """Deja la carpeta `nombre` abierta o cerrada, y lo verifica leyendo la pantalla.

    Las dos cosas se ven en positivo: abierta = la fila de abajo es una hija; cerrada = ver
    `cerrada`. Si no es ni una cosa ni la otra, se para.
    """
    i = buscar(filas, nombre, desde_y)
    if i is None:
        raise NoSeVe(f"no veo '{nombre}' en el arbol")
    if i == len(filas) - 1:
        # Es la ultima fila a la vista: sus hijas, si las tiene abiertas, quedan abajo del borde.
        _rueda(-3)
        filas = filas_panel()
        i = buscar(filas, nombre)
        if i is None:
            raise NoSeVe(f"'{nombre}' se fue de la vista al bajar")
        desde_y = filas[i].y - 1

    def listo(f: list[Texto], j: int) -> bool:
        return abierta(f, j, hijas) if abrir else cerrada(f, j, hijas, hermana)

    if listo(filas, i):
        return filas
    if abrir and not cerrada(filas, i, hijas, hermana):
        raise NoSeVe(f"no se si '{nombre}' esta abierta: abajo dice '{filas[i + 1].texto}'")
    filas = _alternar(filas[i])
    # Al desplegarse aparece la flecha, el OCR la lee ("Playlists" -> "v Playlists") y la fila sube
    # unos pixeles (251 -> 248, 2026-12-16): buscando desde la altura exacta de antes no se la
    # encontraba nunca, y el borrado por pantalla paraba en la primera carpeta. Se busca con la
    # tolerancia de fila. Y si las hijas tardan en aparecer, se espera.
    for _ in range(ESPERAS_DESPLIEGUE):
        i = buscar(filas, nombre, desde_y - TOLERANCIA_FILA)
        if i is not None and listo(filas, i):
            return filas
        time.sleep(1.5)
        filas = filas_panel()
    raise NoSeVe(f"'{nombre}' no quedo {'abierta' if abrir else 'cerrada'}: "
                 f"{[f.texto for f in filas[max(0, (i or 0) - 1):(i or 0) + 3]]}")


def preparar_libreria(libreria: str, hijas_libreria: set[str]) -> list[Texto]:
    """Abre esa biblioteca del pen y cierra la otra, para que todo lo de abajo sea de ella."""
    filas = arriba_de_todo()
    for k, otra in enumerate(LIBRERIAS):
        if otra != libreria:
            hermana = LIBRERIAS[k + 1] if k + 1 < len(LIBRERIAS) else None
            filas = _poner(otra, hijas_libreria, False, filas, hermana=hermana)
    return _poner(libreria, hijas_libreria, True, filas)


def _hasta_ver(nombre: str) -> tuple[list[Texto], int]:
    """Baja la rueda hasta ver la fila; si el panel deja de moverse, no esta."""
    filas = filas_panel()
    for _ in range(MAX_BAJADAS):
        i = buscar(filas, nombre)
        if i is not None:
            return filas, i
        _rueda(-5)
        nuevas = filas_panel()
        if [f.texto for f in nuevas] == [f.texto for f in filas]:
            break
        filas = nuevas
    raise NoSeVe(f"no encuentro '{nombre}' en el arbol del pen")


def mostrar(camino: list[tuple[str, set[str]]]) -> None:
    """Abre en orden las carpetas del camino: (nombre, nombres de sus hijas). Arranca arriba de todo."""
    arriba_de_todo()
    for nombre, hijas in camino:
        filas, i = _hasta_ver(nombre)
        _poner(nombre, hijas, True, filas, filas[i].y - 1)


def cerrar(carpetas: list[tuple[str, set[str]]]) -> None:
    """Cierra esas carpetas, ya a la vista despues de `mostrar`, y verifica en pantalla que quedaron
    cerradas (`cerrada`, con todas sus hijas). Asi una lista con el mismo nombre adentro no se ve y
    borrar_fila no la puede tomar por la de afuera. Si no se puede verificar, NoSeVe: no se borra."""
    for nombre, hijas in carpetas:
        filas, i = _hasta_ver(nombre)
        _poner(nombre, hijas, False, filas, filas[i].y - 1)


def _leer_cartel(titulo: str = "Delete") -> tuple[object, list[Texto]]:
    d = esperar(lambda: ventana(titulo), ESPERA_VENTANA_S)
    if d is None:
        raise NoSeVe(f"no aparecio el cartel '{titulo}'")
    time.sleep(0.6)
    return d, ocr(_caja(d))


def _renglones(textos: list[Texto]) -> list[str]:
    return [t.texto for t in sorted(textos, key=lambda t: t.y)]


def releer_si_no_nombra(cartel, textos: list[Texto], nombre: str) -> list[Texto]:
    """El cartel leido otra vez, mas ampliado, si la primera lectura no nombra la lista. No afloja nada:
    la segunda lectura pasa por el mismo control que la primera, con los mismos numeros."""
    if nombra(_renglones(textos), nombre):
        return textos
    return ocr(_caja(cartel), ESCALA_RELECTURA)


def borrar_fila(nombre: str, es_carpeta: bool, ensayo: bool = False) -> str:
    """Click derecho en la fila, Delete Playlist o Delete Folder, y OK solo si el cartel la nombra.

    Con `ensayo` hace todo y aprieta Cancel: sirve para probar el camino sin borrar.
    """
    filas, i = _hasta_ver(nombre)
    r = _principal()
    click(r.left + X_FILA, filas[i].y, derecho=True)
    menu = esperar(lambda: ventana("menu"), ESPERA_VENTANA_S)
    if menu is None:
        raise NoSeVe(f"no se abrio el menu de '{nombre}'")
    time.sleep(0.5)
    opcion = _boton(ocr(_caja(menu)), "Delete Folder" if es_carpeta else "Delete Playlist")
    if opcion is None:
        tecla_escape()
        raise NoSeVe(f"el menu de '{nombre}' no tiene {'Delete Folder' if es_carpeta else 'Delete Playlist'}")
    click(opcion.x + 20, opcion.y)
    cartel, textos = _leer_cartel()
    textos = releer_si_no_nombra(cartel, textos, nombre)
    leido = _renglones(textos)
    aceptar = nombra(leido, nombre) and not ensayo
    boton = _boton(textos, "OK" if aceptar else "Cancel")
    if boton is None:
        raise NoSeVe(f"el cartel no tiene {'OK' if aceptar else 'Cancel'}: {leido}")
    click(boton.x + 8, boton.y)
    esperar(lambda: ventana("Delete") is None, ESPERA_VENTANA_S)
    if not aceptar:
        return f"{'ensayo' if ensayo else 'CANCELADO'}: el cartel decia {leido}"
    time.sleep(1.5)
    if buscar(filas_panel(), nombre) is not None:
        raise NoSeVe(f"'{nombre}' sigue en el arbol despues de borrarla")
    return "borrada"
