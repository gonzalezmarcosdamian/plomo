"""Candado entre procesos (Windows), para lo que varios agentes tocan a la vez.

Dos usos: que Demucs corra de a uno en la GPU (la RTX 4050 ya colgo la PC con cargas
superpuestas) y que dos agentes que registran experimentos al mismo tiempo no se pisen
el `experimentos.json` (leer-modificar-escribir sin candado pierde la escritura del
primero, sin error).
"""
from __future__ import annotations

import msvcrt
import time
from contextlib import contextmanager
from pathlib import Path

ESPERA_S = 1.0


@contextmanager
def candado(ruta: Path):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "a+b") as f:
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(ESPERA_S)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
