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
