"""reparar_mapeo_pen: saca solo los <NODE> pedidos y deja el resto byte a byte."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from reparar_mapeo_pen import sin_nodos  # noqa: E402

XML = ('<?xml version="1.0" encoding="UTF-8"?>\r\n\r\n<Sync DBID="1">\r\n  <Playlists>\r\n'
       '    <NODE Id="0" ParentId="0" Attribute="1" Dev_ID="0"/>\r\n'
       '    <NODE Id="60C0DEF7" ParentId="6428458A" Attribute="0" Dev_ID="280"/>\r\n'
       '    <NODE Id="C709FCDD" ParentId="6428458A" Attribute="0" Dev_ID="252"/>\r\n'
       '  </Playlists>\r\n</Sync>\r\n')


def test_saca_solo_el_pedido_y_conserva_crlf():
    out, n = sin_nodos(XML, {"60C0DEF7"})
    assert n == 1
    assert "60C0DEF7" not in out
    assert '<NODE Id="C709FCDD" ParentId="6428458A" Attribute="0" Dev_ID="252"/>\r\n' in out
    assert out == XML.replace('    <NODE Id="60C0DEF7" ParentId="6428458A" Attribute="0" Dev_ID="280"/>\r\n', "")


def test_sin_coincidencias_no_cambia_nada():
    out, n = sin_nodos(XML, {"FFFFFFFF"})
    assert n == 0 and out == XML
