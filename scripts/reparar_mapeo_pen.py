# -*- coding: utf-8 -*-
"""Repara el mapeo de sync del pen cuando el SYNC no crea listas que faltan.

POR QUE
-------
Rekordbox guarda en el pen, en D:/PIONEER/rekordbox/playlists3.sync (Device Library) y
playlists3Plus.sync (OneLibrary), que lista de la biblioteca corresponde a que lista del
pen (Dev_ID). El 2026-11-28, al mover listas de carpeta en la biblioteca, el pen perdio 11
listas (el 164 y el 165, entre ellas) pero el mapeo las seguia dando por sincronizadas: el
SYNC no las volvia a crear nunca. Tres apuntaban a Dev_ID que Rekordbox ya habia reusado para
otras listas (la reserva del 165, la carpeta "Trabajados y escuchados", el 161).

Una entrada del mapeo cuya lista no esta en el pen se saca: en el proximo SYNC, Rekordbox
la toma como nueva y la crea en su carpeta. El pen (export.pdb, exportLibrary.db) no se
toca. Antes de escribir, copia los dos archivos a C:/Users/gonza/Music/plomo/outputs.

Uso (con Rekordbox CERRADO):
    python scripts/reparar_mapeo_pen.py             # muestra que sacaria
    python scripts/reparar_mapeo_pen.py --aplicar   # backup + saca las entradas
Despues: abrir Rekordbox con el pen, SYNC, cerrar Rekordbox (escribe el pen al cerrarse)
y validar con read_pen_playlists.py.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(RAIZ / "src"))

PEN = Path("D:/PIONEER/rekordbox")
MAPEOS = (PEN / "playlists3.sync", PEN / "playlists3Plus.sync")
BACKUPS = Path("C:/Users/gonza/Music/plomo/outputs")
NODO = re.compile(r'[ \t]*<NODE Id="([0-9A-F]+)" [^>]*/>\r?\n')


def sin_nodos(xml: str, ids: set[str]) -> tuple[str, int]:
    """El XML sin los <NODE> de esos Id (hex). Devuelve el texto y cuantos saco."""
    sacados = 0

    def fuera(m: re.Match) -> str:
        nonlocal sacados
        if m.group(1) in ids:
            sacados += 1
            return ""
        return m.group(0)

    return NODO.sub(fuera, xml), sacados


def nombres_en_pen() -> set[str]:
    out = subprocess.run([sys.executable, str(RAIZ / "scripts" / "read_pen_playlists.py")],
                         capture_output=True, text=True, encoding="utf-8").stdout
    return {re.sub(r"\s+\(\d+\)$", "", l.strip()) for l in out.splitlines()[1:] if l.strip()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()

    import sqlcipher3
    from plomo import config
    from plomo.rekordbox_app import esta_abierto

    if esta_abierto():
        raise SystemExit("Rekordbox esta abierto: cerralo (escribe el pen al cerrarse) y volve a correr.")
    pen = nombres_en_pen()
    con = sqlcipher3.connect(f"file:{config.REKORDBOX_DB_PATH}?mode=ro", uri=True)
    con.execute(f"PRAGMA key='{config.SQLCIPHER_KEY}'")
    con.execute("PRAGMA cipher_compatibility=4")
    mapa = MAPEOS[0].read_text(encoding="utf-8")
    mapeados = set(re.findall(r'<NODE Id="([0-9A-F]+)"', mapa))
    faltan = {}
    for i, n in con.execute("SELECT ID, Name FROM djmdPlaylist WHERE COALESCE(rb_local_deleted,0)=0"):
        h = f"{int(i):X}"
        if h in mapeados and n not in pen:
            faltan[h] = n
    con.close()
    if not faltan:
        print("El mapeo coincide con el pen: no hay nada que sacar.")
        return
    print(f"{len(faltan)} listas mapeadas que no estan en el pen:")
    for h, n in sorted(faltan.items(), key=lambda kv: kv[1]):
        print(f"  {h}  {n}")
    if not a.aplicar:
        print("Sin --aplicar no se escribio nada.")
        return
    destino = BACKUPS / f"pen_sync_{datetime.now():%Y%m%d_%H%M%S}"
    destino.mkdir(parents=True, exist_ok=True)
    for f in MAPEOS:
        shutil.copy2(f, destino / f.name)
        # en bytes: read_text pasaria los CRLF de Rekordbox a LF
        txt, n = sin_nodos(f.read_bytes().decode("utf-8"), set(faltan))
        f.write_bytes(txt.encode("utf-8"))
        print(f"  {f.name}: {n} entradas fuera")
    print(f"Backup en {destino}. Ahora: abrir Rekordbox con el pen, SYNC, cerrar y validar.")


if __name__ == "__main__":
    main()
