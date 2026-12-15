"""Rekordbox SQLCipher DB wrapper with safety nets.

Encapsula:
- Backup automático antes de cada cambio
- Pre-flight check: rekordbox.exe no debe estar corriendo
- IDs 32-bit safe
- USN incremental
- masterPlaylists6.xml NODE auto-update
- DB integrity check
"""
import random
import re
import shutil
import time
import uuid as uuid_lib
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Optional, List

import psutil
import sqlcipher3
from pyrekordbox.db6 import (
    Rekordbox6Database, DjmdContent, DjmdPlaylist,
    DjmdSongPlaylist, DjmdCue, DjmdKey, ContentCue
)

from . import config


class RekordboxRunningError(Exception):
    """Rekordbox.exe está corriendo - no se puede modificar la DB."""


class RekordboxDB:
    """Context manager seguro para tocar master.db."""

    def __init__(self, db_path: Optional[Path] = None, key: Optional[str] = None):
        self.db_path = db_path or config.REKORDBOX_DB_PATH
        self.xml_path = config.REKORDBOX_XML_PATH
        self.key = key or config.SQLCIPHER_KEY
        self.db: Optional[Rekordbox6Database] = None
        self._backup_path: Optional[Path] = None

    def __enter__(self):
        self._preflight_check()
        self._backup()
        self.db = Rekordbox6Database(path=str(self.db_path), key=self.key)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.db:
            if exc_type is None:
                # Success: just close
                self.db.close()
            else:
                # Error: rollback + restore backup
                try:
                    self.db.session.rollback()
                except Exception:
                    pass
                self.db.close()
                if self._backup_path and self._backup_path.exists():
                    print(f"WARN: Error during DB operation, restoring {self._backup_path.name}")
                    shutil.copy2(self._backup_path, self.db_path)

    def _preflight_check(self) -> None:
        """Verifica que rekordbox.exe NO esté corriendo."""
        for proc in psutil.process_iter(['name']):
            if proc.info['name'] and 'rekordbox' in proc.info['name'].lower():
                raise RekordboxRunningError(
                    f"Rekordbox is running (PID {proc.pid}). "
                    f"Close it via System Tray → Quit before continuing."
                )

    def _backup(self) -> None:
        """Crea backup de DB + XML antes de cualquier write."""
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        self._backup_path = config.BACKUP_FOLDER / f"master.db.backup-{ts}"
        shutil.copy2(self.db_path, self._backup_path)
        if self.xml_path.exists():
            shutil.copy2(self.xml_path, config.BACKUP_FOLDER / f"masterPlaylists6.xml.backup-{ts}")
        self._rotate_backups()

    def _rotate_backups(self) -> None:
        """Mantener últimos N backups (config.BACKUP_RETENTION)."""
        backups = sorted(
            config.BACKUP_FOLDER.glob("master.db.backup-*"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )
        for old in backups[config.BACKUP_RETENTION:]:
            old.unlink()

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

    def get_max_usn(self, table: str = "djmdPlaylist") -> int:
        """Read MAX(rb_local_usn) for incremental USN assignment."""
        con = sqlcipher3.connect(str(self.db_path))
        con.execute(f"PRAGMA key = '{self.key}'")
        result = con.execute(f"SELECT MAX(rb_local_usn) FROM {table}").fetchone()[0]
        con.close()
        return result or 0

    def add_node_to_xml(self, playlist_id_int: int, parent_id_int: int,
                        attribute: int = 0) -> None:
        """Append <NODE> entry to masterPlaylists6.xml.

        Required so Rekordbox UI loads the playlist tracks.
        `attribute`: 0 = playlist, 1 = carpeta.
        """
        if not self.xml_path.exists():
            return
        new_pl_hex = format(playlist_id_int, '08X')
        parent_hex = format(parent_id_int, '08X')
        ts_ms = int(time.time() * 1000)
        new_node = (
            f'    <NODE Id="{new_pl_hex}" ParentId="{parent_hex}" '
            f'Attribute="{attribute}" Timestamp="{ts_ms}" Lib_Type="0" CheckType="0"/>\n'
        )
        xml = self.xml_path.read_text()
        xml = xml.replace("  </PLAYLISTS>", new_node + "  </PLAYLISTS>")
        self.xml_path.write_text(xml)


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
    """Le pone la fecha de ahora a esas listas en el XML, y a lo que tengan adentro. Con Rekordbox CERRADO."""
    xml = xml_path.read_bytes().decode("utf-8")
    pedidas = con_hijas(xml, set(ids)) if hijas else set(ids)
    texto, tocados = con_fecha_nueva(xml, pedidas, int(time.time() * 1000))
    xml_path.write_bytes(texto.encode("utf-8"))
    return tocados
