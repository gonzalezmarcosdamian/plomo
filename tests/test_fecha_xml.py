"""La fecha de la lista en masterPlaylists6.xml: sin ella el sync del pen no se entera del cambio."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from plomo.rekordbox_db import con_fecha_nueva  # noqa: E402

XML = ('<PLAYLISTS>\n'
       '    <NODE Id="A8CD7861" ParentId="6A0DB4D6" Attribute="0" Timestamp="100" Lib_Type="0" CheckType="0"/>\n'
       '    <NODE Id="0DB4D612" ParentId="A8CD7861" Attribute="0" Timestamp="200" Lib_Type="0" CheckType="0"/>\n'
       '</PLAYLISTS>\n')


def test_cambia_solo_la_lista_pedida_y_no_sus_hijas():
    texto, n = con_fecha_nueva(XML, {str(0xA8CD7861)}, 999)
    assert n == 1
    assert 'Id="A8CD7861" ParentId="6A0DB4D6" Attribute="0" Timestamp="999"' in texto
    assert 'Timestamp="200"' in texto


def test_encuentra_ids_guardados_con_cero_adelante():
    assert con_fecha_nueva(XML, {str(0x0DB4D612)}, 999)[1] == 1


def test_un_id_que_no_esta_no_toca_nada():
    assert con_fecha_nueva(XML, {"1"}, 999) == (XML, 0)


ARBOL = ('<PLAYLISTS>\n'
         '    <NODE Id="10" ParentId="0" Attribute="1" Timestamp="1" Lib_Type="0" CheckType="0"/>\n'
         '    <NODE Id="20" ParentId="10" Attribute="1" Timestamp="1" Lib_Type="0" CheckType="0"/>\n'
         '    <NODE Id="21" ParentId="20" Attribute="0" Timestamp="1" Lib_Type="0" CheckType="0"/>\n'
         '    <NODE Id="22" ParentId="20" Attribute="1" Timestamp="1" Lib_Type="0" CheckType="0"/>\n'
         '    <NODE Id="0AB" ParentId="22" Attribute="0" Timestamp="1" Lib_Type="0" CheckType="0"/>\n'
         '    <NODE Id="30" ParentId="10" Attribute="0" Timestamp="1" Lib_Type="0" CheckType="0"/>\n'
         '</PLAYLISTS>\n')


def test_una_carpeta_trae_todo_su_contenido_a_cualquier_profundidad():
    from plomo.rekordbox_db import con_hijas
    assert con_hijas(ARBOL, {str(0x20)}) == {str(0x20), str(0x21), str(0x22), str(0xAB)}


def test_una_lista_sola_es_ella_misma_y_la_raiz_no_marca_todo():
    from plomo.rekordbox_db import con_hijas
    assert con_hijas(ARBOL, {str(0x30)}) == {str(0x30)}
    assert con_hijas(ARBOL, {"0"}) == set()


def test_marcar_cambio_de_una_carpeta_le_pone_fecha_a_sus_hijas(tmp_path):
    from plomo.rekordbox_db import marcar_cambio
    xml = tmp_path / "masterPlaylists6.xml"
    xml.write_text(ARBOL, encoding="utf-8")
    assert marcar_cambio([str(0x20)], xml) == 4
    texto = xml.read_text(encoding="utf-8")
    assert texto.count('Timestamp="1"') == 2          # la raiz 10 y la lista 30 quedan igual
    assert marcar_cambio([str(0x20)], xml, hijas=False) == 1
