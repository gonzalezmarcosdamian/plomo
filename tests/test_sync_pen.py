# -*- coding: utf-8 -*-
"""Que borra sync_pen.py solo, que deja para hacer a mano y que marca para el segundo SYNC."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from plomo.pen import Nodo, comparar  # noqa: E402
from sync_pen import Borrado, a_marcar, con_la_ruta, planear_borrado  # noqa: E402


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


# ------------------------------------------------------------- 2026-12-17: seis corridas para un sync

def _mapeo_en(tmp_path: Path, xml: str) -> Path:
    pen = tmp_path / "pen"
    pen.mkdir()
    for f in ("playlists3.sync", "playlists3Plus.sync"):
        (pen / f).write_bytes(xml.encode("utf-8"))
    return pen


def test_soltar_del_mapeo_puede_tocar_solo_la_device_library(tmp_path):
    # la OneLibrary va cifrada: lo que no se puede verificar en ella no se suelta
    from sync_pen import MAPEO_DEVICE_LIBRARY, soltar_del_mapeo
    xml = '<P>\r\n  <NODE Id="C8" Dev_ID="9"/>\r\n</P>\r\n'
    pen = _mapeo_en(tmp_path, xml)
    assert soltar_del_mapeo(pen, ["200"], tmp_path / "copia", mapeos=(MAPEO_DEVICE_LIBRARY,)) == 1
    assert "C8" not in (pen / "playlists3.sync").read_text(encoding="utf-8")
    assert (pen / "playlists3Plus.sync").read_bytes().decode("utf-8") == xml


@pytest.mark.unit
def test_colgadas_son_las_que_faltan_por_nombre_y_apuntan_fuera_del_pen():
    from sync_pen import colgadas
    xml = ('<NODE Id="0" ParentId="0" Attribute="1" Lib_Type="0" Dev_ID="0" Timestamp="0"/>\r\n'
           # 100: falta en el pen pero su Dev_ID esta (la lista con el nombre viejo): no esta colgada
           '<NODE Id="64" ParentId="0" Attribute="0" Lib_Type="0" Dev_ID="287" Timestamp="1"/>\r\n'
           # 200: falta y su Dev_ID ya no esta en el pen: colgada
           '<NODE Id="C8" ParentId="0" Attribute="0" Lib_Type="0" Dev_ID="999" Timestamp="1"/>\r\n'
           # 300: su Dev_ID no esta, pero la lista SI esta en el pen por nombre: soltarla la repetiria
           '<NODE Id="12C" ParentId="0" Attribute="0" Lib_Type="0" Dev_ID="998" Timestamp="1"/>\r\n')
    assert colgadas(xml, en_pen={"287", "41"}, faltan={"100", "200"}) == ["200"]
    assert colgadas(xml, en_pen={"287", "41"}, faltan=set()) == []


def _informe(faltan=(), distintas=(), viejas=()):
    from plomo.pen import Informe
    return Informe((), tuple(faltan), tuple(distintas), (), tuple(viejas))


def _compu(id_: str, ruta: str, *temas: str) -> Nodo:
    return Nodo(id_, tuple(ruta.split("/")), False, temas)


@pytest.fixture
def sin_rekordbox(monkeypatch, tmp_path):
    """preparar_sync con Rekordbox cerrado, sin XML ni pen de verdad: registra lo que haria."""
    from plomo import config, rekordbox_app, rekordbox_db
    import sync_pen
    hecho: dict[str, list] = {"soltar": [], "marcar": []}
    monkeypatch.setattr(rekordbox_app, "esta_abierto", lambda: False)
    monkeypatch.setattr(config, "BACKUP_FOLDER", tmp_path / "outputs")
    monkeypatch.setattr(sync_pen, "soltar_del_mapeo",
                        lambda carpeta, ids, copia, mapeos=sync_pen.MAPEOS_DEL_PEN: hecho["soltar"].append(list(ids)) or len(ids))
    monkeypatch.setattr(rekordbox_db, "marcar_cambio", lambda ids: hecho["marcar"].append(list(ids)) or len(ids))
    return hecho


def test_preparar_sync_suelta_las_que_faltan_y_marca_tambien_las_distintas(sin_rekordbox, tmp_path):
    # 2026-12-17: esto pasaba recien despues del SYNC (1); ahora va antes, con Rekordbox cerrado
    from sync_pen import preparar_sync
    falta, distinta = _compu("200", "Pro/168 — 2h11", "a"), _compu("300", "Pro/169", "b")
    preparar_sync(tmp_path, _informe(faltan=[falta], distintas=[(distinta, _compu("9", "Pro/169", "c"))]))
    # la distinta no se suelta: esta en el pen con otros temas, soltada volveria repetida
    assert sin_rekordbox["soltar"] == [["200"]]
    assert sin_rekordbox["marcar"] == [["200", "300"]]


def test_preparar_sync_sin_nada_pendiente_no_toca_nada(sin_rekordbox, tmp_path):
    from sync_pen import preparar_sync
    preparar_sync(tmp_path, _informe(viejas=[_compu("5", "Pro/vieja")]))
    assert sin_rekordbox == {"soltar": [], "marcar": []}


def test_preparar_sync_con_rekordbox_abierto_no_toca_nada(sin_rekordbox, monkeypatch, tmp_path):
    # con Rekordbox abierto el XML y el mapeo se pisan al cerrarlo
    from plomo import rekordbox_app
    from sync_pen import preparar_sync
    monkeypatch.setattr(rekordbox_app, "esta_abierto", lambda: True)
    with pytest.raises(SystemExit):
        preparar_sync(tmp_path, _informe(faltan=[_compu("200", "Pro/x")]))
    assert sin_rekordbox == {"soltar": [], "marcar": []}


@pytest.mark.unit
class TestDescribirSync:
    """2026-12-17: el script dio "terminado" dos veces sin llevar nada (la casilla del pen estaba
    destildada). Y export.pdb se reescribio igual al cerrar Rekordbox: entre la copia de las 14:13 y la
    de las 14:22 cambio un solo byte, el contador del encabezado. La fecha sola no prueba nada."""

    def test_no_dice_terminado_si_el_pen_quedo_igual(self):
        from sync_pen import describir_sync
        txt = describir_sync("terminado", (100.0, 100.0, 160.0), 3, 3, cambio=False)
        assert "NO copio nada" in txt and "siguen 3" in txt and "terminado" not in txt
        assert "al cerrar Rekordbox" in txt

    def test_cuando_llega_lo_dice_con_cuantas(self):
        from sync_pen import describir_sync
        txt = describir_sync("terminado", (100.0, 130.0, 160.0), 3, 0, cambio=True)
        assert "llegaron 3 de 3" in txt and "durante el SYNC" in txt and "al cerrar Rekordbox" in txt

    def test_export_pdb_sin_tocar(self):
        from sync_pen import describir_sync
        txt = describir_sync("sin progreso", (100.0, 100.0, 100.0), 2, 2, cambio=False)
        assert "no se reescribio" in txt and "NO copio nada" in txt

    def test_sin_nada_por_llevar_no_es_una_falla(self):
        from sync_pen import describir_sync
        txt = describir_sync("terminado", (100.0, 100.0, 160.0), 0, 0, cambio=False)
        assert "no habia nada por llevar" in txt and "NO copio" not in txt

    def test_sin_fecha(self):
        from sync_pen import describir_sync
        assert "no pude leer" in describir_sync("terminado", (None, None, None), 1, 0, cambio=True)


@pytest.mark.unit
def test_cambio_el_pen_mira_nombres_y_temas_no_el_orden_de_las_listas():
    from sync_pen import cambio_el_pen
    a = [nodo("Pro", True), nodo("Pro/168", False, "x", "y")]
    assert not cambio_el_pen(a, list(reversed(a)))
    assert cambio_el_pen(a, [nodo("Pro", True), nodo("Pro/168", False, "y", "x")])
    assert cambio_el_pen(a, [nodo("Pro", True), nodo("Pro/169", False, "x", "y")])


def _borrado(ruta: str) -> Borrado:
    return Borrado(nodo(ruta), (("Playlists", frozenset({"Pro"})),))


@pytest.mark.unit
class TestReintentarBorrado:
    """2026-12-17: '6 · Puentes' no quedo abierta en la Device Library y los dos puentes recien se
    borraron en otra corrida entera. Ahora se reintenta una vez, en otra sesion de Rekordbox."""

    def test_la_device_library_se_mira_en_export_pdb_y_la_onelibrary_en_la_pantalla(self):
        from sync_pen import a_reintentar
        b1, b2 = _borrado("Pro/6 · Puentes/A > B"), _borrado("Pro/6 · Puentes/C > D")
        plan = {"Device Library": [b1, b2], "OneLibrary": [b1, b2]}
        # la pantalla dijo que b1 fallo en la Device Library, pero export.pdb ya no lo tiene: se borro
        fallas = {"Device Library": [b1], "OneLibrary": [b2]}
        out = a_reintentar(plan, fallas, viejas=[b2.nodo])
        assert out == {"Device Library": [b2], "OneLibrary": [b2]}

    def test_sin_fallas_no_hay_reintento(self):
        from sync_pen import a_reintentar
        b1 = _borrado("Pro/vieja")
        assert a_reintentar({"Device Library": [b1], "OneLibrary": [b1]}, {}, viejas=[]) == {}


def test_borrar_en_pen_devuelve_lo_que_no_se_borro_por_biblioteca(monkeypatch, capsys):
    import plomo.pen_ui as ui
    from sync_pen import borrar_en_pen
    b1, b2 = _borrado("Pro/uno"), _borrado("Pro/dos")
    monkeypatch.setattr(ui, "abrir_devices", lambda letra: [])
    monkeypatch.setattr(ui, "mostrar", lambda camino: None)
    monkeypatch.setattr(ui, "cerrar", lambda carpetas: None)
    monkeypatch.setattr(ui, "limpiar_carteles", lambda: None)

    def preparar(libreria, hijas):
        if libreria == "OneLibrary":
            raise ui.NoSeVe("no veo la OneLibrary")
        return []

    def borrar(nombre, es_carpeta, ensayo=False):
        if nombre == "dos":
            raise ui.NoSeVe("'6 · Puentes' no quedo abierta")
        return "borrada"

    monkeypatch.setattr(ui, "preparar_libreria", preparar)
    monkeypatch.setattr(ui, "borrar_fila", borrar)
    fallas = borrar_en_pen({"Device Library": [b1, b2], "OneLibrary": [b1, b2]}, "D")
    assert fallas == {"Device Library": [b2], "OneLibrary": [b1, b2]}
    assert "no pude abrirla" in capsys.readouterr().out     # antes se guardaba y no se mostraba


# ------------------------------------------------------------- sincronizar entero, sin Rekordbox


class Guion:
    """Lo que devuelven el pen y la pantalla en cada paso, y lo que se hizo, en orden."""

    def __init__(self, informes, fallas_borrado=()):
        self.informes = list(informes)
        self.fallas_borrado = list(fallas_borrado)
        self.pasos: list[str] = []
        self.borrados: list[dict] = []


@pytest.fixture
def guion(monkeypatch):
    import plomo.pen_ui as ui
    import sync_pen

    def armar(informes, fallas_borrado=()):
        g = Guion(informes, fallas_borrado)

        def informe(carpeta, esperadas=frozenset()):
            g.pasos.append("leer")
            return g.informes.pop(0)

        def borrar(plan, letra, ensayo=False):
            g.pasos.append("borrar")
            g.borrados.append({k: [b.nodo.nombre for b in v] for k, v in plan.items()})
            return g.fallas_borrado.pop(0) if g.fallas_borrado else {}

        monkeypatch.setattr(sync_pen, "sesion", lambda carpeta, accion: accion())
        monkeypatch.setattr(sync_pen, "informe", informe)
        monkeypatch.setattr(sync_pen, "preparar_sync", lambda carpeta, inf: g.pasos.append("preparar"))
        monkeypatch.setattr(sync_pen, "soltar_colgadas", lambda carpeta, pen, inf: g.pasos.append("colgadas") or 0)
        monkeypatch.setattr(sync_pen, "borrar_en_pen", borrar)
        monkeypatch.setattr(sync_pen, "vaciar_cache", lambda carpeta: True)
        monkeypatch.setattr(sync_pen, "fecha_pdb", lambda carpeta: 100.0)
        monkeypatch.setattr(ui, "consciente_dpi", lambda: None)
        monkeypatch.setattr(ui, "sincronizar", lambda marca: g.pasos.append("sync") or "terminado")
        return g
    return armar


PRO = nodo("Pro", True)
NUEVA, VIEJA = nodo("Pro/168 — 2h11", False, "a"), nodo("Pro/168 — 2h17", False, "a")
PUENTE = nodo("Pro/6 · Puentes", True)
VIEJO = nodo("Pro/6 · Puentes/Control > Infusion", False, "b")


def test_sincronizar_prepara_antes_del_primer_sync_y_reintenta_el_borrado_una_vez(guion, tmp_path):
    from sync_pen import sincronizar
    pen0 = [PRO, VIEJA, PUENTE, VIEJO]
    plan = comparar(pen0, [PRO, NUEVA, PUENTE])
    pen1 = [PRO, VIEJA, NUEVA, PUENTE, VIEJO]
    pen2 = [PRO, NUEVA, PUENTE, VIEJO]        # el puente no se borro: "'6 · Puentes' no quedo abierta"
    pen3 = [PRO, NUEVA, PUENTE]
    compu = [PRO, NUEVA, PUENTE]
    fallo = [b for b in planear_borrado(list(comparar(pen1, compu).viejas), pen1)[0] if b.nodo == VIEJO]
    g = guion([(pen1, comparar(pen1, compu)), (pen2, comparar(pen2, compu)), (pen3, comparar(pen3, compu))],
              fallas_borrado=[{"Device Library": fallo}])
    a_mano: list[str] = []
    assert sincronizar(tmp_path, pen0, plan, True, a_mano) == 0
    assert g.pasos == ["preparar", "sync", "leer", "borrar", "leer", "borrar", "leer"]
    assert len(g.borrados[0]["Device Library"]) == 2 and len(g.borrados[0]["OneLibrary"]) == 2
    # la segunda vuelta: solo el que quedo, y solo donde quedo
    assert g.borrados[1] == {"Device Library": ["Pro / 6 · Puentes / Control > Infusion"]}


def test_sincronizar_sin_lo_nuevo_no_borra_y_suelta_lo_colgado(guion, tmp_path):
    from sync_pen import sincronizar
    pen0 = [PRO, VIEJA]
    compu = [PRO, NUEVA]
    plan = comparar(pen0, compu)
    g = guion([(pen0, plan), (pen0, plan)])
    a_mano: list[str] = []
    assert sincronizar(tmp_path, pen0, plan, True, a_mano) == 1
    assert g.pasos == ["preparar", "sync", "leer", "preparar", "sync", "leer", "colgadas"]
    assert any("no borre" in x for x in a_mano)


def test_sincronizar_no_reintenta_si_el_borrado_se_llevo_algo_vivo(guion, tmp_path):
    from sync_pen import sincronizar
    pen0 = [PRO, NUEVA, VIEJA]
    compu = [PRO, NUEVA]
    plan = comparar(pen0, compu)
    roto = [PRO]                               # se fue la vieja Y la nueva
    g = guion([(pen0, plan), (roto, comparar(roto, compu))],
              fallas_borrado=[{"OneLibrary": planear_borrado(list(plan.viejas), pen0)[0]}])
    a_mano: list[str] = []
    assert sincronizar(tmp_path, pen0, plan, True, a_mano) == 1
    assert g.pasos.count("borrar") == 1
    assert any("no reintento" in x for x in a_mano)


# ------------------------------------------------------------- diagnostico, --pendiente y --fondo (2026-12-18)


@pytest.fixture
def pendiente_en_tmp(monkeypatch, tmp_path):
    """data/pen_pendiente.json y outputs/pen_diagnostico en tmp, y el pen sin enchufar."""
    from plomo import pen_pendiente as pp
    from plomo import rekordbox_app
    import sync_pen
    monkeypatch.setattr(pp, "ARCHIVO", tmp_path / "pen_pendiente.json")
    monkeypatch.setattr(pp, "DIAGNOSTICOS", tmp_path / "diag")
    monkeypatch.setattr(sync_pen, "CARPETA_PEN", tmp_path / "sin_pen")
    monkeypatch.setattr(rekordbox_app, "esta_abierto", lambda: False)
    return pp


def test_pendiente_sin_pen_lista_la_renombrada_para_borrar(pendiente_en_tmp, monkeypatch, capsys):
    # el caso de Navidad: la rama pierde los minutos en la PC; el pen tiene la vieja
    import sync_pen
    pp = pendiente_en_tmp
    pen = [PRO, nodo("Pro/2B · 168 · Fogbows · 23'", False, "a")]
    pp.guardar_lectura(pp.DIAGNOSTICOS / "2026-12-17_143200_sync" / "pen_01_antes.json", pen,
                       "2026-12-17 14:32:00", "sync_pen sync, antes")
    monkeypatch.setattr(sync_pen, "compu", lambda: [PRO, nodo("Pro/2B · 168 · Fogbows", False, "a")])
    assert sync_pen.calcular_pendiente() == 1
    p = pp.leer()
    assert [it["lista"] for it in p["llevar"]] == ["Pro / 2B · 168 · Fogbows"]
    assert [(it["lista"], it["como"]) for it in p["borrar"]] == [("Pro / 2B · 168 · Fogbows · 23'", "la borra sync_pen")]
    assert "contra el pen leido el 2026-12-17 14:32:00" in p["como"]
    assert capsys.readouterr().out.startswith("pen: llevar 1, borrar 1 viejas")
    cambio = p["cambio"]
    assert sync_pen.calcular_pendiente() == 1 and pp.leer()["cambio"] == cambio     # igual: no se reescribe


def test_pendiente_sin_ninguna_lectura_lo_dice_y_no_escribe(pendiente_en_tmp, monkeypatch, capsys):
    import sync_pen
    monkeypatch.setattr(sync_pen, "compu", lambda: pytest.fail("sin lectura del pen no hace falta la base"))
    assert sync_pen.calcular_pendiente() == 2
    assert "no hay ninguna lectura del pen guardada" in capsys.readouterr().out
    assert not pendiente_en_tmp.ARCHIVO.exists()


def test_main_pendiente_no_pide_el_pen(pendiente_en_tmp, monkeypatch):
    import sync_pen
    monkeypatch.setattr(sync_pen, "calcular_pendiente", lambda: 0)
    with pytest.raises(SystemExit) as e:
        sync_pen.main(["--pendiente"])
    assert e.value.code == 0


def test_informe_con_diagnostico_guarda_la_lectura(pendiente_en_tmp, monkeypatch, tmp_path):
    import sync_pen
    pp = pendiente_en_tmp
    pen = [PRO, VIEJA]
    monkeypatch.setattr(sync_pen, "leer_pen", lambda ruta: None)
    monkeypatch.setattr(sync_pen, "nodos_del_pen", lambda p: pen)
    monkeypatch.setattr(sync_pen, "compu", lambda: [PRO, NUEVA])
    diag = pp.Diagnostico(tmp_path / "corrida", "verificar")
    (tmp_path / "corrida").mkdir()
    monkeypatch.setattr(pp, "EN_CURSO", diag)
    diag.etapa("antes")
    _, inf = sync_pen.informe(tmp_path)
    assert diag.ultima[1] == inf and (tmp_path / "corrida" / "pen_01_antes.json").exists()
    assert pp.ultima_lectura(tmp_path).nodos == tuple(pen)


def _args(**kw):
    import sync_pen
    a = sync_pen.argumentos().parse_args([])
    for k, v in kw.items():
        setattr(a, k, v)
    return a


def test_una_corrida_deja_veredicto_y_pendiente(pendiente_en_tmp, monkeypatch, tmp_path, capsys):
    import sync_pen
    pp = pendiente_en_tmp
    pen, compu_ = [PRO, VIEJA], [PRO, NUEVA]

    def correr(a, a_mano):
        pp.EN_CURSO.etapa("final")
        pp.EN_CURSO.lectura(tmp_path, pen, compu_, comparar(pen, compu_))
        a_mano.append("algo para hacer a mano")
        return 1
    monkeypatch.setattr(sync_pen, "correr", correr)
    assert sync_pen.con_diagnostico(_args(verificar=True), "verificar") == 1
    carpeta = next((tmp_path / "diag").iterdir())
    veredicto = (carpeta / "veredicto.txt").read_text(encoding="utf-8")
    assert veredicto.startswith("FALTA ARREGLAR: 1 por llevar, 1 viejas por borrar")
    assert "a mano: algo para hacer a mano" in veredicto
    p = pp.leer()
    assert p["ultima_corrida"]["estado"] == "termino" and [it["lista"] for it in p["borrar"]] == ["Pro / 168 — 2h17"]
    assert "VEREDICTO" in (carpeta / "salida.txt").read_text(encoding="utf-8")
    assert pp.EN_CURSO is None


def test_una_corrida_que_para_lo_dice_en_el_veredicto_y_en_el_pendiente(pendiente_en_tmp, monkeypatch, tmp_path):
    import sync_pen
    from plomo import pen_ui
    pp = pendiente_en_tmp
    monkeypatch.setattr(sync_pen, "correr", lambda a, a_mano: (_ for _ in ()).throw(SystemExit("Rekordbox no se cerro")))
    with pytest.raises(SystemExit):
        sync_pen.con_diagnostico(_args(), "sync")
    carpeta = next(d for d in (tmp_path / "diag").iterdir() if d.is_dir())
    assert (carpeta / "veredicto.txt").read_text(encoding="utf-8").startswith("PARO: Rekordbox no se cerro")
    assert pp.leer()["ultima_corrida"]["estado"] == "paro"
    assert pp.corriendo(tmp_path / "diag") is None and pen_ui.AL_LEER is None     # suelta todo


def test_fondo_lanza_y_vuelve_sin_correr_nada(pendiente_en_tmp, monkeypatch, tmp_path, capsys):
    import sync_pen
    (tmp_path / "pen").mkdir()
    (tmp_path / "pen" / "export.pdb").write_bytes(b"x")
    lanzados = []

    class Proceso:
        pid = 4321
    monkeypatch.setattr(pendiente_en_tmp, "_popen", lambda cmd, flags: lanzados.append((cmd, flags)) or Proceso())
    monkeypatch.setattr(sync_pen, "con_diagnostico", lambda a, m: pytest.fail("--fondo no corre aca"))
    with pytest.raises(SystemExit) as e:
        sync_pen.main(["--carpeta", str(tmp_path / "pen"), "--dry", "--fondo"])
    assert e.value.code == 0
    (cmd, flags), = lanzados
    assert cmd[1].endswith("sin_ventana.py") and cmd[2].endswith("salida.txt")
    assert "--fondo" not in cmd and cmd[-2] == "--diagnostico" and "--dry" in cmd
    assert flags & pendiente_en_tmp.CREATE_NO_WINDOW                    # los powershell del OCR sin ventanas encima
    assert "segundo plano (pid 4321)" in capsys.readouterr().out


def test_fondo_sin_el_pen_avisa_antes_de_lanzar(pendiente_en_tmp, monkeypatch):
    import sync_pen
    monkeypatch.setattr(pendiente_en_tmp, "_popen", lambda cmd, flags: pytest.fail("no tenia que lanzar"))
    with pytest.raises(SystemExit, match="el pen no esta enchufado"):
        sync_pen.main(["--fondo"])


def test_fondo_si_el_job_no_deja_salir_lanza_adentro(pendiente_en_tmp, monkeypatch, tmp_path):
    pp = pendiente_en_tmp
    intentos = []

    class Proceso:
        pid = 1

    def popen(cmd, flags):
        intentos.append(flags)
        if flags & pp.CREATE_BREAKAWAY_FROM_JOB:
            raise PermissionError("acceso denegado")
        return Proceso()
    monkeypatch.setattr(pp, "_popen", popen)
    assert pp.lanzar_en_fondo(tmp_path / "sync_pen.py", ["--pendiente", "--fondo"], "pendiente", False) == 0
    assert len(intentos) == 2 and not intentos[1] & pp.CREATE_BREAKAWAY_FROM_JOB
