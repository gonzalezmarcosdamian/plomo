# -*- coding: utf-8 -*-
"""Ningun script de scripts/ saca el numero de cambio de MAX(rb_local_usn) de una tabla.

El sync al pen lleva lo que esta por encima del contador de Rekordbox
(agentRegistry.localUpdateCount). El 2026-10-20 el 157 quedo en 102485 con el contador en 105981,
y tres Sync Manager seguidos dejaron el pen con la version vieja. El numero sale de
plomo.rekordbox_db.next_usn, que ademas sube el contador. El 2026-12-18 quedaban doce scripts asi.

Cuenta solo el codigo: los comentarios y los docstrings que cuentan la historia no.
scripts/archive/ no se mira: son one-offs ya corridos.
"""
import ast
import re
import warnings
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
PATRON = re.compile(r"MAX\s*\(\s*rb_local_usn\s*\)", re.I)


def usos(src: str) -> list[int]:
    """Lineas donde un string que se ejecuta (no un docstring ni un string suelto) usa el patron."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", (DeprecationWarning, SyntaxWarning))
        arbol = ast.parse(src)
    sueltos = {id(n.value) for n in ast.walk(arbol)
               if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    return sorted({n.lineno for n in ast.walk(arbol)
                   if isinstance(n, ast.Constant) and isinstance(n.value, str)
                   and id(n) not in sueltos and PATRON.search(n.value)})


@pytest.mark.unit
def test_ningun_script_saca_el_usn_del_max_de_una_tabla():
    encontrados = {}
    for ruta in sorted((RAIZ / "scripts").glob("*.py")):
        lineas = usos(ruta.read_text(encoding="utf-8", errors="replace"))
        if lineas:
            encontrados[ruta.name] = lineas
    assert not encontrados, (
        "Estos scripts sacan rb_local_usn de MAX(rb_local_usn) y el sync al pen no ve el cambio "
        f"(el 157). Usar plomo.rekordbox_db.next_usn(con, n): {encontrados}")


@pytest.mark.unit
@pytest.mark.parametrize("src,lineas", [
    ('con.execute("SELECT MAX(rb_local_usn) FROM djmdContent")', [1]),
    ('x = 1\ncon.execute(f"SELECT max( rb_local_usn ) FROM {tabla}")', [2]),
    ('q = ("SELECT MAX(rb_local_usn) "\n     "FROM djmdSongPlaylist")', [1]),
    ('# MAX(rb_local_usn) en un comentario\nx = 1', []),
    ('"""MAX(rb_local_usn) en el docstring del modulo"""', []),
    ('def f():\n    """Antes leia MAX(rb_local_usn)."""\n    return 1', []),
])
def test_el_detector_ve_el_codigo_y_no_la_historia(src, lineas):
    assert usos(src) == lineas
