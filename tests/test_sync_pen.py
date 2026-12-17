# -*- coding: utf-8 -*-
"""Que borra sync_pen.py solo, que deja para hacer a mano y que marca para el segundo SYNC."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from plomo.pen import Nodo, comparar  # noqa: E402
from sync_pen import a_marcar, con_la_ruta, planear_borrado  # noqa: E402


def nodo(ruta: str, carpeta: bool = False, *temas: str) -> Nodo:
    return Nodo(ruta, tuple(ruta.split("/")), carpeta, temas)


PEN = [nodo("Pro DJ Library", True), nodo("Pro DJ Library/0 Fechas", True),
       nodo("Pro DJ Library/0 Fechas/168. After Bibi"), nodo("Pro DJ Library/0 Fechas/Navidad · Árbol", True),
       nodo("Pro DJ Library/0 Fechas/Navidad · Árbol/1 · Tronco"), nodo("Sessions", True)]


@pytest.mark.unit
class TestPlanearBorrado:
    def test_camino_con_las_hijas_de_cada_carpeta(self):
        viejas = [PEN[2]]
        borrables, a_mano = planear_borrado(viejas, PEN)
        assert not a_mano
        camino = borrables[0].camino
        assert [n for n, _ in camino] == ["Playlists", "Pro DJ Library", "0 Fechas"]
        assert camino[0][1] == {"Pro DJ Library", "Sessions"}
        assert camino[2][1] == {"168. After Bibi", "Navidad · Árbol"}

    def test_una_lista_movida_queda_a_mano_porque_el_sync_trae_otra_igual(self):
        movida = [nodo("Pro DJ Library/0 Fechas/168. After Bibi")]
        nueva = [nodo("Pro DJ Library/Trabajados/168. After Bibi")]
        borrables, a_mano = planear_borrado(movida, PEN, vendran=nueva)
        assert not borrables and "se confunde" in a_mano[0]

    def test_demasiadas_no_se_borran(self):
        borrables, a_mano = planear_borrado([PEN[2]] * 41, PEN)
        assert not borrables and "revisar" in a_mano[0]

    def test_lo_de_adentro_de_una_carpeta_cuenta_para_el_tope(self):
        # la carpeta del arbol y su lista son 2; con tope 1 no se borra
        borrables, a_mano = planear_borrado([PEN[3]], PEN, maximo=1)
        assert not borrables and "contando lo de adentro" in a_mano[0]
        assert planear_borrado([PEN[3]], PEN, maximo=2)[0]

    def test_un_nombre_que_se_confunde_por_pantalla_queda_a_mano(self):
        # "[PEAK]" y "(Peak)" son distintos para la compu pero iguales para el OCR: borrar una
        # podia borrar la otra (lo encontro el revisor el 2026-12-15, hay 24 pares asi en el pen)
        pen = PEN + [nodo("Pro DJ Library/Techno [PEAK]"), nodo("Pro DJ Library/Techno (Peak)")]
        borrables, a_mano = planear_borrado([pen[-2]], pen)
        assert not borrables and "Techno (Peak)" in a_mano[0]

    def test_un_nombre_que_se_confunde_con_una_fila_fija_queda_a_mano(self):
        pen = PEN + [nodo("Pro DJ Library/All Tracks")]
        assert not planear_borrado([pen[-1]], pen)[0]

    # El arbol de Navidad se movio a una carpeta nueva al lado (2026-12-16): el viejo quedo en
    # "0 Fechas" y el nuevo, que se llama igual, adentro de "0 Fechas/NAVIDAD 2026".
    MOVIDO = PEN + [nodo("Pro DJ Library/0 Fechas/NAVIDAD 2026", True),
                    nodo("Pro DJ Library/0 Fechas/NAVIDAD 2026/168. NAVIDAD 2026"),
                    nodo("Pro DJ Library/0 Fechas/NAVIDAD 2026/Navidad · Árbol", True),
                    nodo("Pro DJ Library/0 Fechas/NAVIDAD 2026/Navidad · Árbol/1 · Tronco")]

    def test_un_gemelo_adentro_de_una_carpeta_hermana_se_borra_cerrandola(self):
        borrables, a_mano = planear_borrado([PEN[3]], self.MOVIDO)
        assert not a_mano
        assert borrables[0].cerrar == (("NAVIDAD 2026", frozenset({"168. NAVIDAD 2026", "Navidad · Árbol"})),)

    def test_sin_gemelo_no_cierra_nada(self):
        assert planear_borrado([PEN[2]], PEN)[0][0].cerrar == ()

    def test_gemelos_en_dos_carpetas_distintas_quedan_a_mano(self):
        pen = self.MOVIDO + [nodo("Pro DJ Library/0 Fechas/Otra", True),
                             nodo("Pro DJ Library/0 Fechas/Otra/Navidad · Árbol", True)]
        borrables, a_mano = planear_borrado([PEN[3]], pen)
        assert not borrables and "se confunde" in a_mano[0]

    def test_si_la_carpeta_que_tapa_se_confunde_queda_a_mano(self):
        pen = self.MOVIDO + [nodo("Sessions/NAVIDAD 2026")]
        borrables, a_mano = planear_borrado([PEN[3]], pen)
        assert not borrables and "se confunde" in a_mano[0]

    def test_repetida_en_el_mismo_lugar_queda_a_mano(self):
        pen = self.MOVIDO + [nodo("Pro DJ Library/0 Fechas/Navidad · Árbol", True)]
        borrables, a_mano = planear_borrado([PEN[3]], pen)
        assert not borrables and "se confunde" in a_mano[0]

    def test_el_ensayo_elige_por_la_ruta(self):
        assert con_la_ruta(self.MOVIDO, "0 Fechas/Navidad · Árbol") == [PEN[3]]
        assert len(con_la_ruta(self.MOVIDO, "navidad · árbol")) == 2

    def test_una_carpeta_de_arriba_de_todo_nunca_se_borra_sola(self):
        # renombrar "Pro DJ Library" en la compu la deja vieja entera: unas 280 listas
        borrables, a_mano = planear_borrado([PEN[0]], PEN)
        assert not borrables and "arriba de todo" in a_mano[0]


@pytest.mark.unit
def test_a_marcar_son_las_de_la_compu_que_faltan_o_cambiaron():
    compu = [nodo("Pro", True), nodo("Pro/168", False, "a", "b"), nodo("Pro/169", False, "c")]
    compu = [Nodo(f"id{i}", n.ruta, n.es_carpeta, n.temas) for i, n in enumerate(compu)]
    pen = [nodo("Pro", True), nodo("Pro/168", False, "a")]
    assert a_marcar(comparar(pen, compu)) == ["id2", "id1"]


@pytest.mark.unit
class TestComparar:
    def test_una_raiz_renombrada_no_da_ok(self):
        # la compu renombro la raiz: sin las raices esperadas, el pen sin ella daba "ok"
        compu = [nodo("Sessions", True), nodo("Pro 2026", True), nodo("Pro 2026/168", False, "a")]
        pen = [nodo("Sessions", True)]
        assert comparar(pen, compu).ok
        inf = comparar(pen, compu, {"Pro 2026"})
        assert not inf.ok and [n.nombre for n in inf.faltan] == ["Pro 2026", "Pro 2026 / 168"]

    def test_una_carpeta_y_una_lista_del_mismo_nombre_no_son_iguales(self):
        compu = [nodo("Pro", True), nodo("Pro/Navidad", True)]
        pen = [nodo("Pro", True), nodo("Pro/Navidad", False, "a")]
        assert [c.nombre for c, _ in comparar(pen, compu).distintas] == ["Pro / Navidad"]

    def test_con_nombres_repetidos_cada_una_busca_su_par_por_temas(self):
        compu = [nodo("Pro", True), nodo("Pro/X", False, "a"), nodo("Pro/X", False, "b")]
        compu = [Nodo(f"id{i}", n.ruta, n.es_carpeta, n.temas) for i, n in enumerate(compu)]
        pen = [nodo("Pro", True), nodo("Pro/X", False, "b")]
        inf = comparar(pen, compu)
        assert [n.id for n in inf.faltan] == ["id1"] and not inf.distintas


def test_soltar_del_mapeo_saca_solo_las_que_no_llegaron_y_guarda_copia(tmp_path):
    # 2026-12-17: tres listas renombradas no llegaban al pen porque su entrada del mapeo apuntaba a
    # listas que ya se habian borrado del pen; marcar_cambio no alcanzaba, soltarlas del mapeo si
    from sync_pen import soltar_del_mapeo
    xml = ('<PLAYLISTS>\r\n  <NODE Id="AAB0CA7E" Dev_ID="1"/>\r\n  <NODE Id="5B19A0D9" Dev_ID="2"/>\r\n'
           '  <NODE Id="10" Dev_ID="3"/>\r\n</PLAYLISTS>\r\n')
    pen = tmp_path / "pen"
    pen.mkdir()
    for f in ("playlists3.sync", "playlists3Plus.sync"):
        (pen / f).write_bytes(xml.encode("utf-8"))
    copia = tmp_path / "copia"
    assert soltar_del_mapeo(pen, [str(0xAAB0CA7E), str(0x5B19A0D9)], copia) == 4   # dos por archivo
    queda = (pen / "playlists3.sync").read_bytes().decode("utf-8")
    assert 'Id="10"' in queda and "AAB0CA7E" not in queda and "\r\n" in queda
    assert (copia / "playlists3Plus.sync").read_bytes().decode("utf-8") == xml
