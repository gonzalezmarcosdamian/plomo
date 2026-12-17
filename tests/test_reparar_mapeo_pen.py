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


def _nodo(id_: str, ruta: str, carpeta: bool = False, *temas: str):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from plomo.pen import Nodo
    return Nodo(id_, tuple(ruta.split("/")), carpeta, temas)


def test_a_soltar_compara_por_ruta_como_sync_pen():
    # Antes era `nombre not in pen` contra la salida de read_pen_playlists: sin la carpeta y sin
    # normalizar. Ahora es plomo.pen.comparar, el mismo criterio que usa sync_pen.py.
    from reparar_mapeo_pen import a_soltar
    largo = "167. NAVIDAD 2026 · Progressive arriba y colorido — 1h"
    compu = [_nodo("1", "Pro", True), _nodo("2", "Pro/" + largo, False, "a"),
             _nodo("300", "Pro/168 — 2h11", False, "b"), _nodo("4", "Pro/sin mapeo", False, "c"),
             _nodo("5", "Sessions", True), _nodo("6", "Sessions/S01", False, "d")]
    # en el pen, el largo con espacios y mayusculas distintas: es la misma lista
    pen = [_nodo("10", "Pro", True), _nodo("11", "pro/" + largo.upper().replace(" ", "  "), False, "a"),
           _nodo("12", "Pro/168 — 2h17", False, "b")]
    mapeo = "".join(f'<NODE Id="{int(i):X}" ParentId="0" Dev_ID="9"/>\r\n' for i in ("1", "2", "300", "5", "6"))
    # 300 se renombro; 4 falta pero no esta en el mapeo; la raiz Sessions (5) esta mapeada y falta entera
    assert a_soltar(mapeo, pen, compu) == {"12C": "Pro / 168 — 2h11", "5": "Sessions", "6": "Sessions / S01"}
