# -*- coding: utf-8 -*-
"""Lo que se decide leyendo la pantalla de Rekordbox: con renglones reales del OCR del 15/12."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from plomo.pen_ui import (NoSeVe, Texto, abierta, agrupar_filas, buscar, cerrada,  # noqa: E402
                          es_el_nombre, fila_del_pen, flecha_x, nombra, revisar_devices,
                          se_confunden)

# El panel de Devices del 15/12, tal como lo leyo el OCR (x, y, texto)
PANEL = [Texto(x, y, t) for x, y, t in [
    (64, 133, "v Devices"), (79, 162, "v h D:USB"), (157, 191, "Device Library"),
    (104, 220, "v OneLibrary"), (181, 248, "All Tracks"), (129, 277, "v Playlists"),
    (207, 307, "Sessions"), (207, 335, "Pro DJ Library"), (179, 363, "v Sets Armados"),
    (257, 392, "0 Fechas"), (283, 421, "139. Cumple Zorro • 1 a 3 AM — 2h o— 2026-09-21"),
    (257, 564, "E 144. Cumple Zorro • Colorido 3 a 5 AM — 2h — 2026-09-22"),
    (283, 708, "166. NAVIDAD 2026 • Progressive más arriba Ih30"),
    (283, 766, "168. NAVIDAD 2026 — Ih57"), (282, 794, "NAVIDAD 2026 • Árbol"),
    (283, 852, "165 • Pool • NAVIDAD 2026"),
]]


@pytest.mark.unit
class TestLeerNombres:
    def test_ih_es_1h_y_el_punto_gordo_es_el_medio(self):
        assert es_el_nombre("168. NAVIDAD 2026 — Ih57", "168. NAVIDAD 2026 — 1h57")
        assert es_el_nombre("165 • Pool • NAVIDAD 2026", "165 · Pool · NAVIDAD 2026")

    def test_el_icono_leido_como_letra_no_molesta(self):
        assert es_el_nombre("E 144. Cumple Zorro • Colorido 3 a 5 AM — 2h — 2026-09-22",
                            "144. Cumple Zorro · Colorido 3 a 5 AM — 2h — 2026-09-22")
        assert es_el_nombre("v Sets Armados", "Sets Armados")

    def test_otro_numero_no_es_la_misma_lista(self):
        assert not es_el_nombre("166. NAVIDAD 2026 — Ih57", "168. NAVIDAD 2026 — 1h57")
        assert not es_el_nombre("165 • Pool • NAVIDAD 2026", "168 · Pool · NAVIDAD 2026")

    def test_un_nombre_parecido_no_alcanza(self):
        assert not es_el_nombre("NAVIDAD 2026 • Árbol", "Navidad · Árbol viejo")

    def test_el_cartel_puede_partir_el_nombre_en_dos_renglones(self):
        lineas = ["Delete", "Are you sure you want to delete", "'166. NAVIDAD 2026 • Progressive",
                  "más arriba — Ih30'", "OK", "Cancel"]
        assert nombra(lineas, "166. NAVIDAD 2026 · Progressive más arriba — 1h30")
        assert not nombra(lineas, "167. NAVIDAD 2026 · Progressive arriba y colorido — 1h")


@pytest.mark.unit
class TestArbol:
    def test_agrupa_las_palabras_de_una_fila(self):
        filas = agrupar_filas([Texto(300, 400, "Love"), Texto(260, 405, "E"), Texto(100, 500, "Otra")])
        assert [(f.x, f.texto) for f in filas] == [(260, "E Love"), (100, "Otra")]

    def test_la_flecha(self):
        assert flecha_x(Texto(157, 191, "Device Library")) == 109     # medido el 15/12: 109
        assert flecha_x(Texto(104, 220, "v OneLibrary")) == 108

    def test_abierta_mira_solo_la_fila_de_abajo(self):
        i = buscar(PANEL, "Device Library")
        # cerrada: abajo esta OneLibrary, y dos mas abajo el All Tracks de la OTRA biblioteca
        assert not abierta(PANEL, i, {"All Tracks", "Playlists"})
        assert abierta(PANEL, buscar(PANEL, "OneLibrary"), {"All Tracks", "Playlists"})
        assert abierta(PANEL, buscar(PANEL, "Sets Armados"), {"0 Fechas", "4 Peak"})

    def test_la_ultima_fila_no_se_da_por_abierta(self):
        assert not abierta(PANEL, len(PANEL) - 1, {"algo"})

    def test_cerrada_se_ve_en_positivo(self):
        hijas = {"All Tracks", "Playlists", "Hot Cue Bank Lists"}
        i = buscar(PANEL, "Device Library")
        assert cerrada(PANEL, i, hijas, hermana="OneLibrary")
        assert not cerrada(PANEL, buscar(PANEL, "OneLibrary"), hijas)

    def test_una_hija_mal_leida_no_hace_pasar_por_cerrada_a_la_biblioteca(self):
        # "AIl Tracks" no llega al 0.95 de una hija, pero tampoco es "nada parecido": no esta cerrada
        filas = [Texto(157, 191, "Device Library"), Texto(181, 220, "AIl Tracks")]
        hijas = {"All Tracks", "Playlists"}
        assert not abierta(filas, 0, hijas) and not cerrada(filas, 0, hijas, hermana="OneLibrary")

    def test_la_ultima_fila_esta_cerrada(self):
        assert cerrada(PANEL, len(PANEL) - 1, {"algo"})

    def test_buscar_desde_una_altura(self):
        assert buscar(PANEL, "Playlists") == 5
        assert buscar(PANEL, "Playlists", desde_y=300) is None


@pytest.mark.unit
class TestDevices:
    def test_un_pen_y_el_de_esa_letra(self):
        revisar_devices(PANEL, "D")

    def test_otra_letra_para(self):
        with pytest.raises(NoSeVe):
            revisar_devices(PANEL, "E")

    def test_dos_dispositivos_para(self):
        otro = [Texto(79, 900, "v h E:USB"), Texto(157, 929, "Device Library"), Texto(104, 958, "v OneLibrary")]
        with pytest.raises(NoSeVe):
            revisar_devices(PANEL + otro, "D")

    def test_el_pen_desplegado_y_plegado(self):
        # 16/12: Rekordbox mostro el pen plegado, solo "v Devices" y "D:USB"
        plegado = [Texto(64, 133, "v Devices"), Texto(127, 162, "D:USB")]
        assert fila_del_pen(plegado, "D") == 1
        assert not abierta(plegado, 1, {"Device Library", "OneLibrary"})
        assert fila_del_pen(PANEL, "D") == 1
        assert abierta(PANEL, 1, {"Device Library", "OneLibrary"})
        assert fila_del_pen(PANEL, "E") is None


@pytest.mark.unit
def test_poner_encuentra_la_fila_aunque_suba_al_desplegarse(monkeypatch):
    # 16/12, OCR real: al desplegar "Playlists" el OCR lee la flecha y la fila pasa de y=251 a 248.
    # Se buscaba desde 250 y el borrado paraba con "'Playlists' no quedo abierta".
    import plomo.pen_ui as ui
    antes = [Texto(157, 191, "Device Library"), Texto(181, 219, "All Tracks"), Texto(182, 251, "Playlists"),
             Texto(182, 277, "Hot Cue Bank Lists"), Texto(157, 308, "OneLibrary")]
    despues = [Texto(104, 191, "v Device Library"), Texto(181, 219, "All Tracks"), Texto(129, 248, "v Playlists"),
               Texto(207, 277, "Sessions"), Texto(207, 307, "Pro DJ Library"), Texto(182, 392, "Hot Cue Bank Lists")]
    monkeypatch.setattr(ui, "_alternar", lambda fila: despues)
    monkeypatch.setattr(ui, "filas_panel", lambda: despues)
    monkeypatch.setattr(ui.time, "sleep", lambda s: None)
    assert ui._poner("Playlists", {"Sessions", "Pro DJ Library"}, True, antes, 250) == despues


@pytest.mark.unit
def test_se_confunden_los_que_el_ocr_no_separa():
    assert se_confunden("Techno [PEAK]", "Techno (Peak)")
    assert se_confunden("Techno [PEAK+]", "Techno (Peak)")
    assert not se_confunden("168. NAVIDAD 2026 — 1h57", "169. NAVIDAD 2026 — 1h57")


@pytest.mark.unit
def test_el_sync_del_pen_es_el_de_la_derecha():
    from plomo.pen_ui import boton_sync_del_pen
    # OCR del Sync Manager del 15/12 (en 243..1675): SYNC de iTunes y SYNC del pen
    textos = [Texto(694, 455, "SYNC >"), Texto(1184, 455, "SYNC >"), Texto(1487, 873, "Close")]
    assert boton_sync_del_pen(textos, 959).x == 1184
    assert boton_sync_del_pen(textos[:1], 959) is None      # solo el de iTunes: no se aprieta


@pytest.mark.unit
def test_el_sync_del_pen_no_es_el_texto_de_la_casilla():
    from plomo.pen_ui import boton_sync_del_pen
    # OCR del Sync Manager del 21/12: "Synchronize playlists with a device" tambien empieza con "sync" y queda
    # a la derecha del boton. El script le hacia click a ese texto, que destilda la casilla, y no apretaba SYNC.
    casillas = [Texto(318, 208, "Synchronize iTunes playlists"), Texto(1298, 208, "Synchronize playlists with a device")]
    botones = [Texto(694, 455, "SYNC >"), Texto(1184, 455, "SYNC >")]
    assert boton_sync_del_pen(casillas + botones, 959) == botones[1]
    assert boton_sync_del_pen(casillas + botones[:1], 959) is None      # sin el del pen no se aprieta otra cosa
    assert boton_sync_del_pen([*casillas, Texto(1184, 455, "SYNC")], 959).y == 455


@pytest.mark.unit
def test_el_cartel_mal_leido_se_relee_ampliado(monkeypatch):
    # 2026-12-21: con ampliacion 2 el OCR leyo "2h11" como "21-111" y el borrado se cancelo tres veces
    import plomo.pen_ui as ui
    vieja, nueva = "168. NAVIDAD 2026 — 2h11", "168. NAVIDAD 2026 — 2h15"
    mal = [Texto(700, 500, "'168. NAVIDAD 2026 — 21-111'"), Texto(900, 619, "OK")]
    bien = [Texto(700, 500, "'168. NAVIDAD 2026 — 2h11'"), Texto(900, 619, "OK")]
    escalas = []
    monkeypatch.setattr(ui, "_caja", lambda v: (0, 0, 10, 10))
    monkeypatch.setattr(ui, "ocr", lambda caja, escala=ui.ESCALA_OCR: escalas.append(escala) or bien)
    assert ui.releer_si_no_nombra(None, mal, vieja) == bien and escalas == [ui.ESCALA_RELECTURA]
    assert ui.releer_si_no_nombra(None, bien, vieja) == bien and len(escalas) == 1      # ya la nombraba
    # el cartel de la vieja nunca habilita a borrar la nueva, se lea como se lea
    assert not nombra([t.texto for t in ui.releer_si_no_nombra(None, mal, nueva)], nueva)


@pytest.mark.unit
def test_el_cartel_de_confirmar_el_sync_se_contesta_con_yes():
    from plomo.pen_ui import yes_de_confirmar_sync
    # El cartel del 17/12, encima del Sync Manager: sin contestarlo el SYNC no corre y Rekordbox no cierra
    cartel = [Texto(811, 447, "Changes are not synchronized."), Texto(815, 470, "Are you sure you want to start"),
              Texto(930, 492, "sync?"), Texto(854, 515, 'Select "No" to cancel.'),
              Texto(904, 619, "Yes"), Texto(991, 619, "No")]
    assert yes_de_confirmar_sync(cartel).x == 904
    sin_cartel = [Texto(1184, 455, "SYNC >"), Texto(1487, 873, "Close")]
    assert yes_de_confirmar_sync(sin_cartel) is None
    with pytest.raises(NoSeVe):
        yes_de_confirmar_sync(cartel[:4])       # el cartel esta y no se lee el Yes: no se clickea a ciegas


@pytest.mark.unit
@pytest.mark.parametrize("arranco_al_tildar", [False, True])
def test_tildar_la_casilla_no_cuenta_como_sync(monkeypatch, arranco_al_tildar):
    # 2026-12-17: tildar la casilla reescribe playlists3.sync, y esperar_sync tomaba ese cambio de fecha
    # por el SYNC terminado. Si el SYNC lo arranca el boton, la marca de tiempo va despues de tildar.
    import plomo.pen_ui as ui
    reloj, vistos = [1000.0], {}

    def tildar(v):
        reloj[0] += 10          # Rekordbox escribe playlists3.sync al tildar
        return True

    monkeypatch.setattr(ui.time, "time", lambda: reloj[0])
    monkeypatch.setattr(ui, "abrir_sync_manager", lambda: object())
    monkeypatch.setattr(ui, "asegurar_casilla_del_pen", tildar)
    monkeypatch.setattr(ui, "confirmar_sync", lambda v: arranco_al_tildar)
    monkeypatch.setattr(ui, "apretar_sync", lambda v: vistos.setdefault("apreto", True))
    monkeypatch.setattr(ui, "esperar_sync", lambda marca, antes: vistos.setdefault("antes", antes) and "terminado")
    monkeypatch.setattr(ui, "esperar_sin_progreso", lambda segundos=0: True)
    monkeypatch.setattr(ui, "ventana", lambda *a, **k: None)
    assert ui.sincronizar(Path("playlists3.sync")) == "terminado"
    if arranco_al_tildar:       # el Yes del cartel ya lo arranco: se cuenta desde antes de tildar
        assert vistos == {"antes": 1000.0}
    else:
        assert vistos == {"apreto": True, "antes": 1010.0}


@pytest.mark.unit
def test_la_casilla_del_pen_tildada_es_azul():
    from plomo.pen_ui import casilla_del_pen, tildada
    # Colores de la casilla "Synchronize playlists with a device" el 17/12: gris = destildada (el
    # SYNC del pen queda apagado y no hace nada), azul = tildada
    assert not any(tildada(c) for c in [(49, 49, 49), (63, 63, 63), (62, 62, 62), (35, 35, 35)])
    assert any(tildada(c) for c in [(34, 87, 155), (43, 129, 239), (233, 242, 253)])
    textos = [Texto(318, 208, "Synchronize iTunes playlists"), Texto(1298, 208, "Synchronize playlists with a device")]
    assert casilla_del_pen(textos) == (1284, 207)
    assert casilla_del_pen(textos[:1]) is None
