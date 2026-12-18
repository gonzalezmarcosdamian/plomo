"""Rekordbox SQLCipher DB wrapper with safety nets.

Encapsula:
- Backup automático antes de cada cambio
- Pre-flight check: rekordbox.exe no debe estar corriendo
- IDs 32-bit safe
- USN incremental (el contador de Rekordbox, agentRegistry.localUpdateCount)
- masterPlaylists6.xml NODE auto-update
- DB integrity check
- Guardia de disco: no se escribe con menos de 5 GB libres

pyrekordbox se importa recien al abrir RekordboxDB. build_set y build_arbol importan este modulo
por marcar_cambio y agregar_nodo_xml mientras escriben con sqlcipher3, y las dos librerias juntas
sobre la misma base son el "database locked" de la memoria (feedback_db_lock.md).
"""
import random
import re
import shutil
import time
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Optional

import psutil
import sqlcipher3

from . import config

# Debajo de esto no se escribe: el 2026-12-17 el disco C: estaba al 96% (21 GB libres) con 18 GB
# de backups, y una copia a medias por disco lleno es un backup falso o una base cortada.
MINIMO_LIBRE = 5 * 1024 ** 3
COMPANEROS = ("-wal", "-shm")   # la base esta en WAL: sin el -wal el backup es un estado anterior
BACKUP_AUTO = re.compile(r"^master\.db\.backup-(\d{8}-\d{6})$")


class PocoEspacioError(Exception):
    """Queda menos de MINIMO_LIBRE en el disco de la base o del backup."""


def exigir_espacio(rutas: Iterable[Path], minimo: int = MINIMO_LIBRE) -> None:
    """Corta si en el disco de alguna de esas rutas quedan menos de `minimo` bytes libres.

    Una ruta que todavia no existe se mide en su carpeta existente mas cercana.
    """
    faltan = []
    for ruta in rutas:
        r = Path(ruta)
        while not r.exists() and r.parent != r:
            r = r.parent
        libre = shutil.disk_usage(r).free
        if libre < minimo:
            faltan.append(f"{ruta}: {libre / 1024 ** 3:.1f} GB libres")
    if faltan:
        raise PocoEspacioError(
            f"Quedan menos de {minimo / 1024 ** 3:.0f} GB libres, no se escribe:\n  " + "\n  ".join(faltan)
            + f"\nLiberar espacio antes de seguir (los backups viejos estan en {config.BACKUP_FOLDER}).")


def instrucciones_restaurar(db_path: Path, backup_path: Optional[Path]) -> str:
    """Como volver al backup a mano. No se hace solo (ver RekordboxDB.__exit__)."""
    if not backup_path:
        return (f"No hay backup de esta corrida. {db_path} quedo como estaba despues del rollback: "
                "correr PRAGMA integrity_check antes de seguir.")
    return (
        "Si la base quedo mal (PRAGMA integrity_check no da 'ok'), restaurar a mano:\n"
        "  1. Rekordbox cerrado (System Tray > Quit) y ningun script con la base abierta.\n"
        f"  2. Borrar {db_path}-wal y {db_path}-shm: son del estado roto y se aplicarian encima del backup.\n"
        f"  3. Copiar {backup_path} encima de {db_path}"
        " (y sus -wal/-shm si el backup los tiene, con el mismo nombre que la base).\n"
        "  4. PRAGMA integrity_check sobre la base restaurada.")


def rotar_backups(carpeta: Path, retencion: int) -> list[Path]:
    """Deja los `retencion` backups automaticos mas nuevos; con cada uno que se va, sus companeros.

    El orden sale del timestamp del nombre y no del mtime: copy2 copia el mtime de la base, asi que el
    backup recien hecho podia ordenar como viejo. Devuelve lo borrado.
    """
    backups = sorted((p for p in carpeta.glob("master.db.backup-*") if BACKUP_AUTO.match(p.name)),
                     key=lambda p: p.name, reverse=True)
    borrados = []
    for viejo in backups[retencion:]:
        ts = BACKUP_AUTO.match(viejo.name).group(1)
        for p in [viejo, *(Path(str(viejo) + s) for s in COMPANEROS),
                  carpeta / f"masterPlaylists6.xml.backup-{ts}"]:
            if p.exists():
                p.unlink()
                borrados.append(p)
    return borrados


class RekordboxRunningError(Exception):
    """Rekordbox.exe está corriendo - no se puede modificar la DB."""


class RekordboxDB:
    """Context manager seguro para tocar master.db."""

    def __init__(self, db_path: Optional[Path] = None, key: Optional[str] = None):
        self.db_path = Path(db_path or config.REKORDBOX_DB_PATH)
        self.xml_path = config.REKORDBOX_XML_PATH
        self.key = key or config.SQLCIPHER_KEY
        self.db = None          # Rekordbox6Database, recien en __enter__
        self._backup_path: Optional[Path] = None

    def __enter__(self):
        from pyrekordbox.db6 import Rekordbox6Database
        self._preflight_check()
        self._backup()
        self.db = Rekordbox6Database(path=str(self.db_path), key=self.key)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """Cierra. Si hubo un error: rollback, cerrar y decir como restaurar, pero NO restaurar solo.

        Antes copiaba el backup encima de master.db con la conexion abierta y sin tocar el -wal ni el
        -shm. Con la base en WAL eso deja un .db viejo con un -wal nuevo al lado, que SQLite aplica
        encima al abrir: la receta de una base corrupta, en el momento en que ya algo fallo. El
        rollback ya deshace lo que no se commiteo; restaurar es una decision que se toma mirando.
        """
        if not self.db:
            return False
        if exc_type is None:
            self.db.close()
            return False
        try:
            self.db.session.rollback()
        except Exception as err:            # noqa: BLE001 - se informa y se sigue cerrando
            print(f"WARN: el rollback fallo: {err}")
        try:
            self.db.close()
        except Exception as err:            # noqa: BLE001
            print(f"WARN: cerrar la base fallo: {err}")
        print(f"ERROR durante la escritura ({exc_type.__name__}: {exc_val}). No se restauro nada.")
        print(instrucciones_restaurar(self.db_path, self._backup_path))
        return False

    def _preflight_check(self) -> None:
        """Verifica que rekordbox.exe NO esté corriendo."""
        for proc in psutil.process_iter(['name']):
            if proc.info['name'] and 'rekordbox' in proc.info['name'].lower():
                raise RekordboxRunningError(
                    f"Rekordbox is running (PID {proc.pid}). "
                    f"Close it via System Tray → Quit before continuing."
                )

    def _backup(self) -> None:
        """Crea backup de DB (con su -wal y -shm) + XML antes de cualquier write."""
        exigir_espacio([self.db_path.parent, config.BACKUP_FOLDER])
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        self._backup_path = config.BACKUP_FOLDER / f"master.db.backup-{ts}"
        shutil.copy2(self.db_path, self._backup_path)
        for suf in COMPANEROS:
            src = Path(str(self.db_path) + suf)
            if src.exists():
                shutil.copy2(src, Path(str(self._backup_path) + suf))
        if self.xml_path.exists():
            shutil.copy2(self.xml_path, config.BACKUP_FOLDER / f"masterPlaylists6.xml.backup-{ts}")
        self._rotate_backups()

    def _rotate_backups(self) -> None:
        """Mantener últimos N backups (config.BACKUP_RETENTION), con sus -wal/-shm y su XML."""
        rotar_backups(config.BACKUP_FOLDER, config.BACKUP_RETENTION)

    def integrity_check(self) -> str:
        """PRAGMA integrity_check. Returns 'ok' if all good."""
        con = sqlcipher3.connect(str(self.db_path))
        con.execute(f"PRAGMA key = '{self.key}'")
        result = con.execute("PRAGMA integrity_check").fetchone()[0]
        con.close()
        return result

    @staticmethod
    def safe_id() -> str:
        """Generate 32-bit safe ID (Rekordbox UI compatibility)."""
        return str(random.randint(1500000000, 4000000000))

    def get_max_usn(self) -> int:
        """El ultimo numero de cambio usado: el contador de Rekordbox o lo que haya mas arriba en las tablas.

        Solo lee. Para reservar numeros nuevos se usa `next_usn(con)`, que ademas sube el contador.
        Antes leia MAX(rb_local_usn) de una tabla: el 2026-10-20 el 157 quedo en 102485 con el
        contador en 105981 y el sync al pen no se entero del cambio.
        """
        con = sqlcipher3.connect(str(self.db_path))
        try:
            con.execute(f"PRAGMA key = '{self.key}'")
            return usn_actual(con)
        finally:
            con.close()

    def add_node_to_xml(self, playlist_id_int: int, parent_id_int: int,
                        attribute: int = 0) -> None:
        """Append <NODE> entry to masterPlaylists6.xml. Ver `agregar_nodo_xml`.

        Required so Rekordbox UI loads the playlist tracks.
        `attribute`: 0 = playlist, 1 = carpeta.
        """
        agregar_nodo_xml(playlist_id_int, parent_id_int, attribute, xml_path=self.xml_path)


TABLAS_USN = ("djmdPlaylist", "djmdSongPlaylist", "djmdContent")


def usn_actual(con) -> int:
    """El ultimo numero de cambio usado, sin tocar nada.

    Rekordbox numera cada cambio con agentRegistry.localUpdateCount y la fila cambiada guarda ese
    numero en rb_local_usn (asi lo hace pyrekordbox: increment_local_usn). Se toma tambien lo que
    haya mas arriba en las tablas, que algun script dejo por encima del contador (djmdContent
    llegaba a 108134).
    """
    contador = con.execute("SELECT int_1 FROM agentRegistry WHERE registry_id='localUpdateCount'").fetchone()[0]
    return max([contador or 0] + [con.execute(f"SELECT MAX(rb_local_usn) FROM {t}").fetchone()[0] or 0
                                  for t in TABLAS_USN])


def next_usn(con, n: int = 1) -> int:
    """El primero de `n` numeros de cambio nuevos; deja el contador de Rekordbox al dia.

    El sync al pen lleva lo que esta por encima del ultimo sync. Con el MAX(rb_local_usn) de una
    tabla, el 2026-10-20 el 157 quedo en 102485-102500 con el contador en 105981, y dos syncs
    seguidos dejaron el pen con la version vieja (las listas NUEVAS si entraban).
    """
    techo = usn_actual(con)
    con.execute("UPDATE agentRegistry SET int_1=? WHERE registry_id='localUpdateCount'", (techo + n,))
    return techo + 1


NODO_ID = re.compile(r'<NODE Id="([0-9A-Fa-f]+)"')
CIERRE_PLAYLISTS = re.compile(r"^[ \t]*</PLAYLISTS>", re.MULTILINE)


def agregar_nodo(xml: str, playlist_id: int, parent_id: int, attribute: int, ts_ms: int) -> str:
    """El XML con el <NODE> de esa lista o carpeta, antes del cierre de <PLAYLISTS>.

    Sin el nodo Rekordbox muestra la lista vacia. Usa el fin de linea del archivo (el de Rekordbox
    es CRLF), no duplica un nodo que ya esta, y corta si el id no entra en 8 hex (32 bits: uno
    mayor tampoco lo carga la interfaz) o si el XML no tiene donde ponerlo, en vez de no hacer nada.
    """
    for i in (playlist_id, parent_id):
        if not 0 <= int(i) < 2 ** 32:
            raise ValueError(f"id {i} fuera de 32 bits: Rekordbox no lo muestra")
    if int(playlist_id) in {int(h, 16) for h in NODO_ID.findall(xml)}:
        return xml
    cierres = list(CIERRE_PLAYLISTS.finditer(xml))
    if not cierres:
        raise ValueError("el XML no tiene </PLAYLISTS>: no se puede agregar el nodo")
    fin = "\r\n" if "\r\n" in xml else "\n"
    nodo = (f'    <NODE Id="{int(playlist_id):08X}" ParentId="{int(parent_id):08X}" '
            f'Attribute="{attribute}" Timestamp="{ts_ms}" Lib_Type="0" CheckType="0"/>{fin}')
    donde = cierres[-1].start()
    return xml[:donde] + nodo + xml[donde:]


def agregar_nodo_xml(playlist_id: int, parent_id: int, attribute: int = 0,
                     xml_path: Optional[Path] = None) -> bool:
    """Agrega el nodo al masterPlaylists6.xml sin abrir pyrekordbox. Con Rekordbox CERRADO.

    Devuelve si lo agrego (False si el nodo ya estaba o si no hay XML, como hacia el metodo viejo).
    Lee y escribe bytes en UTF-8 para no cambiarle los fines de linea al archivo.
    """
    xml_path = Path(xml_path or config.REKORDBOX_XML_PATH)
    if not xml_path.exists():
        print(f"  [warn] no existe {xml_path}: la lista {playlist_id} queda sin nodo en el XML")
        return False
    viejo = xml_path.read_bytes().decode("utf-8")
    nuevo = agregar_nodo(viejo, playlist_id, parent_id, attribute, int(time.time() * 1000))
    if nuevo == viejo:
        return False
    xml_path.write_bytes(nuevo.encode("utf-8"))
    return True


NODO_XML = re.compile(r'<NODE Id="([0-9A-F]+)" [^>]*/>')


def con_fecha_nueva(xml: str, ids: set[str], ts_ms: int) -> tuple[str, int]:
    """El masterPlaylists6.xml con el Timestamp de esas listas (ID decimal) en `ts_ms`.

    El Sync Manager compara ese Timestamp con el de `playlists3.sync` del pen: si son iguales
    da la lista por sincronizada, aunque en la base hayan cambiado el nombre y los temas. El
    2026-12-13 dos ramas y tres puentes del arbol de Navidad quedaron viejos en el pen por eso.
    Devuelve el texto y cuantos nodos toco.
    """
    hexa = {format(int(i), "X") for i in ids}
    tocados = 0

    def cambiar(m: re.Match) -> str:
        nonlocal tocados
        if m.group(1).lstrip("0") not in hexa:
            return m.group(0)
        tocados += 1
        return re.sub(r'Timestamp="\d+"', f'Timestamp="{ts_ms}"', m.group(0))

    return NODO_XML.sub(cambiar, xml), tocados


NODO_PADRE = re.compile(r'<NODE Id="([0-9A-F]+)" ParentId="([0-9A-F]+)"')


def con_hijas(xml: str, ids: set[str]) -> set[str]:
    """Esas listas (ID decimal) y todo lo que cuelga de ellas en el XML, a cualquier profundidad.

    El 2026-12-15 la carpeta del arbol renombrada llego al pen con 2 de sus 15 ramas: las
    otras seguian colgadas en el mapeo de la carpeta vieja y el SYNC no las creo hasta que
    se marcaron una por una. Una carpeta cambiada se marca con todo su contenido.
    """
    hijas: dict[int, list[int]] = {}
    for m in NODO_PADRE.finditer(xml):
        hijas.setdefault(int(m.group(2), 16), []).append(int(m.group(1), 16))
    todas: set[int] = set()
    pendientes = [int(i) for i in ids if int(i) != 0]      # 0 es la raiz: no se marca todo
    while pendientes:
        i = pendientes.pop()
        if i not in todas:
            todas.add(i)
            pendientes.extend(hijas.get(i, []))
    return {str(i) for i in todas}


def marcar_cambio(ids: Iterable[str], xml_path: Path = config.REKORDBOX_XML_PATH,
                  hijas: bool = True) -> int:
    """Le pone la fecha de ahora a esas listas en el XML, y a lo que tengan adentro. Con Rekordbox CERRADO.

    Si es el XML de Rekordbox (no una copia), lo anota en data/pen_pendiente.json: esas listas van a
    viajar en el proximo SYNC (plomo.pen_pendiente, desde 2026-12-18)."""
    xml = xml_path.read_bytes().decode("utf-8")
    pedidas = con_hijas(xml, set(ids)) if hijas else set(ids)
    texto, tocados = con_fecha_nueva(xml, pedidas, int(time.time() * 1000))
    xml_path.write_bytes(texto.encode("utf-8"))
    _anotar_para_el_pen(xml_path, pedidas)
    return tocados


def _anotar_para_el_pen(xml_path: Path, ids: Iterable[str]) -> None:
    """Sin abrir la base (el que llama esta escribiendo): solo los IDs. Nunca frena la escritura."""
    try:
        if Path(xml_path).resolve() != Path(config.REKORDBOX_XML_PATH).resolve():
            return
        from . import pen_pendiente
        pen_pendiente.anotar_marcadas(ids)
    except Exception as e:  # noqa: BLE001 — el XML ya se escribio: anotar es un extra
        print(f"  aviso: no pude anotarlo en data/pen_pendiente.json ({type(e).__name__}: {e})")
