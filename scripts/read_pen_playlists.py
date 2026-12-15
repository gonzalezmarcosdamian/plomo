# -*- coding: utf-8 -*-
"""Lee el arbol de listas del pen desde export.pdb (la Device Library).

export.pdb es DeviceSQL de Pioneer (spec rekordbox_pdb.ksy): no es SQLite y
pyrekordbox no lo lee. exportLibrary.db (OneLibrary) va cifrado con otra clave
que master.db. Rekordbox escribe los dos RECIEN AL CERRARSE: leer despues de
cerrarlo, o se ve el pen de antes.

Uso:
    python scripts/read_pen_playlists.py                  # el arbol, con temas por lista
    python scripts/read_pen_playlists.py Session Sunset   # y los temas de esas listas
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from plomo.pen import PDB_PEN as PDB, RAIZ, cadena, filas, leer_pen  # noqa: E402,F401

MAX_NIVEL = 20


def leer(ruta: Path) -> tuple[dict, dict, dict]:
    """(titulos {tid: titulo}, listas {pid: (nombre, padre, es_carpeta, orden)}, entradas {pid: [(i, tid)]})."""
    pen = leer_pen(ruta)
    titulos = {t.id: t.titulo for t in pen.temas.values()}
    listas = {x.id: (x.nombre, x.padre, x.es_carpeta, x.orden) for x in pen.listas.values()}
    entradas = {pid: [(i, tid) for i, tid in enumerate(ts, 1)] for pid, ts in pen.entradas.items()}
    return titulos, listas, entradas


def arbol(listas: dict, entradas: dict, padre: int = RAIZ, nivel: int = 0) -> list[str]:
    """Lineas indentadas del arbol en el orden del pen; cada lista con su cantidad de temas."""
    if nivel > MAX_NIVEL:
        return []
    lineas = []
    for pid in sorted((p for p, l in listas.items() if l[1] == padre and p != padre), key=lambda p: listas[p][3]):
        nombre, _, carpeta, _ = listas[pid]
        lineas.append("  " * nivel + nombre + ("" if carpeta else f"  ({len(entradas.get(pid, []))})"))
        if carpeta:
            lineas += arbol(listas, entradas, pid, nivel + 1)
    return lineas


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("prefijos", nargs="*", help="listas cuyos temas mostrar")
    ap.add_argument("--pdb", type=Path, default=PDB)
    args = ap.parse_args()
    if not args.pdb.exists():
        raise SystemExit(f"no esta {args.pdb}: el pen no esta enchufado o no tiene export de Rekordbox")

    titulos, listas, entradas = leer(args.pdb)
    print(f"{args.pdb}: {len(titulos)} temas, {len(listas)} listas y carpetas\n")
    print("\n".join(arbol(listas, entradas)))
    for pid, (nombre, padre, carpeta, _) in listas.items():
        if carpeta or not any(nombre.startswith(p) for p in args.prefijos):
            continue
        print(f"\n{nombre}  [en {listas.get(padre, ('la raiz',))[0]}]")
        for i, tid in sorted(entradas.get(pid, [])):
            print(f"  {i:2d}. {titulos.get(tid, '?')}")


if __name__ == "__main__":
    main()
