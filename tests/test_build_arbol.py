"""Las listas de puentes tienen que quedar iguales a la receta: sin restos de una version anterior."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from build_arbol import asignar_puentes  # noqa: E402


def test_un_puente_que_sigue_conserva_su_lista():
    destino, sobran = asignar_puentes({"1": "Aria > Permission"}, ["Aria > Permission"])
    assert destino == {"Aria > Permission": "1"}
    assert sobran == []


def test_un_puente_nuevo_usa_la_lista_del_que_salio():
    existentes = {"1": "Control > Get Down", "2": "Aria > Permission"}
    destino, sobran = asignar_puentes(existentes, ["Control > Nanda", "Aria > Permission"])
    assert destino == {"Control > Nanda": "1", "Aria > Permission": "2"}
    assert sobran == []


def test_prefiere_la_lista_que_sale_del_mismo_tema():
    existentes = {"1": "A Better Place > Reborn", "2": "Control > Get Down"}
    destino, _ = asignar_puentes(existentes, ["Control > Nanda", "A Better Place > Nanda"])
    assert destino == {"Control > Nanda": "2", "A Better Place > Nanda": "1"}


def test_si_no_hay_lista_libre_se_crea():
    destino, sobran = asignar_puentes({}, ["Control > Nanda"])
    assert destino == {"Control > Nanda": None}
    assert sobran == []


def test_avisa_las_que_sobran():
    existentes = {"1": "Aria > Permission", "2": "Control > Get Down"}
    destino, sobran = asignar_puentes(existentes, ["Aria > Permission"])
    assert destino == {"Aria > Permission": "1"}
    assert sobran == ["Control > Get Down"]


# --- escribir: solo lo que cambia, sin pyrekordbox ------------------------------------------------

import sqlite3  # noqa: E402

import pytest  # noqa: E402

import build_arbol as ba  # noqa: E402
from build_set import rebuild_playlist  # noqa: E402
from plomo import rekordbox_db as rdb  # noqa: E402

ESQUEMA = """
CREATE TABLE agentRegistry (registry_id TEXT, int_1 INTEGER);
INSERT INTO agentRegistry VALUES ('localUpdateCount', 1000);
CREATE TABLE djmdContent (ID TEXT, Length INTEGER, rb_local_usn INTEGER, rb_local_deleted INTEGER DEFAULT 0);
CREATE TABLE djmdPlaylist (ID TEXT, Seq INTEGER, Name TEXT, ImagePath TEXT, Attribute INTEGER, ParentID TEXT,
                           SmartList TEXT, UUID TEXT, rb_data_status INTEGER, rb_local_data_status INTEGER,
                           rb_local_deleted INTEGER, rb_local_synced INTEGER, usn INTEGER, rb_local_usn INTEGER,
                           created_at TEXT, updated_at TEXT);
CREATE TABLE djmdSongPlaylist (ID TEXT, PlaylistID TEXT, ContentID TEXT, TrackNo INTEGER, UUID TEXT,
                               rb_data_status INTEGER, rb_local_data_status INTEGER, rb_local_deleted INTEGER,
                               rb_local_synced INTEGER, usn INTEGER, rb_local_usn INTEGER,
                               created_at TEXT, updated_at TEXT);
"""
CARPETA = "1975667623"     # 75C24BA7
RAMA = "2000000000"        # 77359400


def _xml(tmp_path):
    f = tmp_path / "masterPlaylists6.xml"
    f.write_bytes(('<MASTER_PLAYLIST>\r\n  <PLAYLISTS>\r\n'
                   '    <NODE Id="75C24BA7" ParentId="0" Attribute="1" Timestamp="0" Lib_Type="0" CheckType="0"/>\r\n'
                   '    <NODE Id="77359400" ParentId="75C24BA7" Attribute="0" Timestamp="0" Lib_Type="0" CheckType="0"/>\r\n'
                   '  </PLAYLISTS>\r\n</MASTER_PLAYLIST>\r\n').encode("utf-8"))
    return f


def _con(nombre="2B · 168 · Fogbows · 31'", ids=("1", "2"), seq=1):
    con = sqlite3.connect(":memory:")
    con.executescript(ESQUEMA)
    con.execute("INSERT INTO djmdPlaylist (ID, Seq, Name, Attribute, ParentID, rb_local_deleted, rb_local_usn)"
                " VALUES (?, ?, ?, 0, ?, 0, 5)", (RAMA, seq, nombre, CARPETA))
    rebuild_playlist(con, RAMA, [{"id": i} for i in ids], "ts")
    return con


def _usn_lista(con):
    return con.execute("SELECT rb_local_usn FROM djmdPlaylist WHERE ID=?", (RAMA,)).fetchone()[0]


@pytest.mark.unit
def test_una_rama_igual_no_se_reescribe_ni_se_marca(tmp_path):
    xml = _xml(tmp_path)
    antes_xml = xml.read_bytes()
    con = _con()
    filas, usn = con.execute("SELECT COUNT(*) FROM djmdSongPlaylist").fetchone()[0], rdb.usn_actual(con)
    ba.lista(con, xml, CARPETA, "2B", "2B · 168 · Fogbows · 31'", ["1", "2"], 1)
    assert con.execute("SELECT COUNT(*) FROM djmdSongPlaylist").fetchone()[0] == filas
    assert rdb.usn_actual(con) == usn
    assert xml.read_bytes() == antes_xml


@pytest.mark.unit
def test_una_rama_con_temas_nuevos_se_rearma_y_se_marca(tmp_path):
    xml = _xml(tmp_path)
    con = _con()
    ba.lista(con, xml, CARPETA, "2B", "2B · 168 · Fogbows · 31'", ["1", "3"], 1)
    assert ba.ids_de(con, RAMA) == ["1", "3"]
    assert 'Id="77359400" ParentId="75C24BA7" Attribute="0" Timestamp="0"' not in xml.read_text(encoding="utf-8")


@pytest.mark.unit
def test_un_cambio_de_nombre_sube_el_numero_de_cambio(tmp_path):
    # sin numero de cambio nuevo el sync por USN del pen no ve el nombre nuevo
    xml = _xml(tmp_path)
    con = _con()
    antes = _usn_lista(con)
    ba.lista(con, xml, CARPETA, "2B", "2B · 168 · Fogbows · 33'", ["1", "2"], 1)
    assert con.execute("SELECT Name FROM djmdPlaylist WHERE ID=?", (RAMA,)).fetchone()[0] == "2B · 168 · Fogbows · 33'"
    assert _usn_lista(con) > antes


@pytest.mark.unit
def test_un_cambio_de_orden_en_la_carpeta_sube_el_numero_de_cambio(tmp_path):
    xml = _xml(tmp_path)
    con = _con(seq=1)
    antes = _usn_lista(con)
    ba.lista(con, xml, CARPETA, "2B", "2B · 168 · Fogbows · 31'", ["1", "2"], 4)
    assert con.execute("SELECT Seq FROM djmdPlaylist WHERE ID=?", (RAMA,)).fetchone()[0] == 4
    assert _usn_lista(con) > antes


@pytest.mark.unit
def test_una_rama_nueva_se_crea_con_su_nodo(tmp_path):
    xml = _xml(tmp_path)
    con = _con()
    ba.lista(con, xml, CARPETA, "3A", "3A · 169 · Nanda · 20'", ["5"], 2)
    pl = con.execute("SELECT ID FROM djmdPlaylist WHERE Name LIKE '3A%'").fetchone()[0]
    assert f'Id="{int(pl):08X}" ParentId="75C24BA7"' in xml.read_text(encoding="utf-8")
    assert ba.ids_de(con, pl) == ["5"]


@pytest.mark.unit
def test_un_puente_renombrado_sube_el_numero_de_cambio(tmp_path):
    xml = _xml(tmp_path)
    con = _con(nombre="Control > Get Down")
    antes = _usn_lista(con)
    ba.preparar_puentes(con, CARPETA, ["Control > Nanda"], xml)
    assert con.execute("SELECT Name FROM djmdPlaylist WHERE ID=?", (RAMA,)).fetchone()[0] == "Control > Nanda"
    assert _usn_lista(con) > antes


@pytest.mark.unit
def test_build_arbol_no_abre_pyrekordbox():
    assert "RekordboxDB" not in vars(ba)


# --- las ramas sin minutos en el nombre (2026-12-18) ---------------------------------------------
# con los minutos, cada tema que cambiaba renombraba la rama, y en el pen entra como lista nueva

def _arbol_navidad():
    return {"nombre": "Navidad", "carpeta_padre": "Sets", "carpeta_puentes": "Puentes",
            "ramas": [{"clave": "2B", "lista": "2B · 168 · Fogbows", "tracks": [{"content_id": "1"}]},
                      {"clave": "3A", "lista": "3A · 165 · Olimpo", "tracks": [{"content_id": "5"}]}],
            "puentes": [{"sale": "1", "entra": "5", "sale_titulo": "Control", "entra_titulo": "Nanda"}]}


def _con_carpetas(ramas: dict[str, str], puentes: dict[str, str]):
    con = sqlite3.connect(":memory:")
    con.executescript(ESQUEMA)
    filas = [("10", "Sets", 1, "root"), (CARPETA, "Navidad", 1, "10"), ("30", "Puentes", 1, CARPETA)]
    filas += [(i, n, 0, CARPETA) for i, n in ramas.items()] + [(i, n, 0, "30") for i, n in puentes.items()]
    con.executemany("INSERT INTO djmdPlaylist (ID, Name, Attribute, ParentID, rb_local_deleted, Seq)"
                    " VALUES (?, ?, ?, ?, 0, 1)", filas)
    return con


@pytest.mark.unit
def test_una_rama_vieja_con_minutos_se_encuentra_por_su_clave():
    hijas = [("1", "2B · 168 · Fogbows · 31'"), ("2", "Control > Nanda")]
    assert ba.lista_actual(hijas, "2B") == ("1", "2B · 168 · Fogbows · 31'")
    assert ba.lista_actual(hijas, "Control > Nanda") == ("2", "Control > Nanda")
    assert ba.lista_actual(hijas, "3A") is None


@pytest.mark.unit
def test_en_seco_dice_que_ramas_pierden_los_minutos():
    con = _con_carpetas({"21": "2B · 168 · Fogbows · 31'", "22": "3A · 165 · Olimpo"}, {"31": "Control > Nanda"})
    assert ba.nombres_que_cambian(_arbol_navidad(), con) == [("2B · 168 · Fogbows · 31'", "2B · 168 · Fogbows")]


@pytest.mark.unit
def test_en_seco_un_puente_que_cambia_tambien_se_avisa():
    con = _con_carpetas({"21": "2B · 168 · Fogbows", "22": "3A · 165 · Olimpo"}, {"31": "Control > Get Down"})
    assert ba.nombres_que_cambian(_arbol_navidad(), con) == [("Control > Get Down", "Control > Nanda")]


@pytest.mark.unit
def test_en_seco_sin_la_carpeta_no_hay_nada_que_renombrar():
    con = sqlite3.connect(":memory:")
    con.executescript(ESQUEMA)
    assert ba.nombres_que_cambian(_arbol_navidad(), con) == []


@pytest.mark.unit
def test_escribir_ya_no_pone_minutos_en_las_ramas():
    import inspect
    assert "minutos(" not in inspect.getsource(ba.escribir)
