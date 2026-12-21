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


def test_mover_marca_la_lista_y_la_anota_para_el_pen(tmp_path, monkeypatch):
    """La corrida entera sobre una base y un XML de mentira: cambia de padre, lleva fecha nueva y
    queda anotada en el pendiente del pen (antes el pendiente seguia diciendo 'al dia')."""
    import sqlite3

    import build_set
    import mover_a_carpeta as M
    from plomo import config, pen_pendiente, rekordbox_app

    base = tmp_path / "base.db"
    con = sqlite3.connect(base)
    con.execute("CREATE TABLE djmdPlaylist (ID, Name, Attribute, ParentID, rb_local_deleted, rb_local_synced, "
                "rb_local_usn, updated_at)")
    con.executemany("INSERT INTO djmdPlaylist (ID, Name, Attribute, ParentID) VALUES (?,?,?,?)",
                    [("1", "Sets Armados", 1, "root"), ("2", "0 Fechas", 1, "1"),
                     ("10", "168. NAVIDAD 2026", 0, "1"), ("11", "150. Otro", 0, "1")])
    con.commit()
    con.close()
    xml = tmp_path / "masterPlaylists6.xml"
    xml.write_text('<NODE Id="1" ParentId="0" Attribute="1" Timestamp="5" />\n'
                   '<NODE Id="2" ParentId="1" Attribute="1" Timestamp="5" />\n'
                   '<NODE Id="A" ParentId="1" Attribute="0" Timestamp="5" />\n'
                   '<NODE Id="B" ParentId="1" Attribute="0" Timestamp="5" />\n', encoding="utf-8")
    anotadas = []
    monkeypatch.setattr(build_set, "db_connect", lambda: sqlite3.connect(base))
    monkeypatch.setattr(build_set, "next_usn", lambda con: 7)
    monkeypatch.setattr(config, "REKORDBOX_XML_PATH", xml)
    monkeypatch.setattr(rekordbox_app, "esta_abierto", lambda: False)
    monkeypatch.setattr(pen_pendiente, "anotar_marcadas", lambda ids: anotadas.append(set(ids)))
    monkeypatch.setattr(sys, "argv", ["mover_a_carpeta.py", "0 Fechas", "168"])

    M.main()

    nodos = xml.read_text(encoding="utf-8").splitlines()
    assert 'Id="A" ParentId="2"' in nodos[2] and 'Timestamp="5"' not in nodos[2]
    assert nodos[3] == '<NODE Id="B" ParentId="1" Attribute="0" Timestamp="5" />'
    assert sqlite3.connect(base).execute("SELECT ParentID FROM djmdPlaylist WHERE ID='10'").fetchone() == ("2",)
    assert anotadas == [{"10"}]
