"""mover_a_carpeta: el nodo del XML cambia de padre y solo ese."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from mover_a_carpeta import nodo_movido, numero  # noqa: E402


XML = ('<NODE Id="A" ParentId="1" Name="a"/>\n'
       '<NODE Id="B" ParentId="1" Name="b"/>')


def test_mueve_solo_el_nodo_pedido():
    out = nodo_movido(XML, "10", "1", "2")
    assert '<NODE Id="A" ParentId="2" Name="a"/>' in out
    assert '<NODE Id="B" ParentId="1" Name="b"/>' in out


def test_falla_si_el_nodo_no_cuelga_del_padre_dicho():
    with pytest.raises(ValueError):
        nodo_movido(XML, "10", "3", "2")


def test_numero_de_set():
    assert numero("165. After Bibi") == 165
    assert numero("0 Fechas") is None
    assert numero("[POOL] x") is None


def test_numero_de_reserva():
    from mover_a_carpeta import numero_pool
    assert numero_pool("165 · Pool · After Bibi · Navidad") == 165
    assert numero_pool("165. After Bibi") is None
    assert numero_pool("[POOL] x") is None


FILAS = [("1", "165. NAVIDAD 2026 · A", "p", 0), ("2", "165 · Pool · NAVIDAD 2026", "p", 0),
         ("3", "168. NAVIDAD 2026 — 1h57", "p", 0), ("4", "NAVIDAD 2026 · Árbol", "p", 1),
         ("5", "140. Cumple Zorro · Warm", "p", 0), ("6", "NAVIDAD 2026 · Árbol 2", "p", 1)]


def test_elegir_sets_pools_y_carpetas_por_nombre():
    # Navidad entera a su carpeta (2026-12-16): los sets por numero, su pool y el arbol, que es una carpeta
    from mover_a_carpeta import elegir
    ids = [f[0] for f in elegir(FILAS, {165, 168}, con_pool=True, tambien=["NAVIDAD 2026 · Árbol"])]
    assert sorted(ids) == ["1", "2", "3", "4"]


def test_elegir_por_nombre_es_exacto():
    from mover_a_carpeta import elegir
    assert [f[0] for f in elegir(FILAS, set(), con_pool=False, tambien=["NAVIDAD 2026 · Árbol 2"])] == ["6"]


def test_elegir_falla_si_el_nombre_no_esta():
    from mover_a_carpeta import elegir
    with pytest.raises(SystemExit):
        elegir(FILAS, set(), con_pool=False, tambien=["No Existe"])
