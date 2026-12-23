"""plomo.textos_set: lo que un texto afirma (#N Titulo, vNN, 2h11, 24 temas) contra la receta de hoy.

Los casos salen de lo que el revisor bloqueo el 2026-12-16 y el 2026-12-17 (docs/BITACORA.md) y de los
textos reales del 168 v24, que hablan mucho del pasado sin estar viejos."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from plomo import textos_set as T  # noqa: E402

SET_168 = ["Astronauts Nightmares", "Simulator Reset", "Molicocha", "Fogbows", "Love Made Me Do It",
           "Looking For You", "Empathy", "Shimo Kitazawa", "Zero Dark", "Zanzibar", "Magma", "Inferno",
           "Mesopotamia", "Pulente", "Crisopea", "Evo", "Lost in My Head", "Grey Area"]
SET_169 = ["Astronauts Nightmares", "Simulator Reset", "Molicocha", "Fogbows", "Love Made Me Do It",
           "Looking For You", "Empathy", "Future Heights", "Abundance"]
VIEJOS = ["Earthrise", "Sun Will Rise", "Worlds Apart", "Infusion", "Wanderlust", "Sirio", "Slowly"]


def _posiciones(titulos):
    return {T.norma(t): i for i, t in enumerate(titulos, 1)}


@pytest.fixture
def cat():
    return T.Catalogo(
        posiciones={"168": _posiciones(SET_168), "169": _posiciones(SET_169)},
        actuales=frozenset(T.norma(t) for t in SET_168 + SET_169 + ["Get Lost", "Macula"]),
        viejos={T.norma(t): t for t in VIEJOS},
        versiones={"168": 24, "169": 18},
        cantidades={"168": 24, "169": 19},
        duracion={"168": 7885.8, "169": 6184.3}.get,
    )


def _r(texto, cat, por_defecto=None):
    return T.revisar_texto(texto, cat, por_defecto)


# --- lo basico

def test_base_titulo_saca_los_parentesis_de_la_version():
    assert T.base_titulo("Shimo Kitazawa (Original Mix)") == "Shimo Kitazawa"
    assert T.base_titulo("Crisopea (Ilias Katelanos & Plecta Remix) [Clubsonica]") == "Crisopea"
    assert T.base_titulo("Get Lost ") == "Get Lost"


def test_sin_acentos_conserva_el_largo():
    assert T.sin_acentos("salió Cámbiala") == "salio Cambiala"


def test_entrada_mas_nueva_es_lo_de_antes_del_primer_separador():
    assert T.entrada_mas_nueva("v24 (x): a || v23 (y): b") == "v24 (x): a"
    assert T.entrada_mas_nueva(None) == ""


def test_un_parentesis_es_su_propia_clausula():
    [cl] = T.clausulas("Empathy > Shimo mide 1.09 por stems (con Earthrise eran 0.95 y 0.93)")
    assert not cl.historica
    assert cl.historica_en(cl.texto.index("Earthrise"))


def test_el_punto_y_coma_parte_un_parentesis():
    [cl] = T.clausulas("el N reemplaza al #N (armado sobre la v16; en la v17 quedan Worlds Apart 8A)")
    assert cl.historica_en(cl.texto.index("armado"))
    assert not cl.historica_en(cl.texto.index("Worlds"))


def test_un_parrafo_cortado_en_renglones_es_una_oracion():
    md = "porque Earthrise (9A) entre Empathy (9A) y Future\nHeights (8A) cortaba la seguidilla."
    assert len(T.clausulas(md)) == 1
    assert T.clausulas("- uno.\n- dos.")[1].texto.strip() == "- dos"


# --- temas que ya no estan

@pytest.mark.parametrize("texto", [
    "v24 (2026-12-17): sale Earthrise (#8).",                       # el que sale
    "Salen Worlds Apart (#8), Infusion (#12) y Wanderlust (#15).",  # una enumeracion despues de salen
    "168 v24 y 169 v18 sin Earthrise, en Spotify.",
    "en la v21 el #8 era Earthrise 9A, el #12 Inferno 9B y el #15 Evo 3A.",
    "Entra a 1.06 de como TERMINA Zanzibar (abajo de la zona de Sirio, 1.1).",
    "Slowly no entra: 'es muy afro'.",
    "Empathy > Future Heights (1.13 por stems; Earthrise > Future Heights era 1.00).",
    "Empathy > Shimo 1.09 (Infusion 0.94 y 1.32), 5.9 de Worlds Apart.",
    "Earthrise queda en energia_percibida como no le gusta.",
    "El DJ dijo 'el #8 es Earthrise' y despues lo saco.",           # palabras del DJ: no se leen
])
def test_lo_que_habla_del_pasado_no_esta_viejo(texto, cat):
    assert _r(texto, cat, "168") == []


def test_un_tema_que_salio_nombrado_en_presente_es_viejo(cat):
    [h] = _r("Se entra por Shimo Kitazawa desde Sun Will Rise o A Better Place.", cat)
    assert "Sun Will Rise" in h


def test_el_texto_del_pool_que_seguia_diciendo_que_el_8_es_earthrise(cat):
    # el bloqueo del 2026-12-17 (6): "el texto del pool seguia diciendo en presente que el #8 era Earthrise"
    hallazgos = _r("el N reemplaza al #N (armado sobre la v16; desde la v21 el #8 es Earthrise 9A, "
                   "el #12 Inferno 9B y el #15 Evo 3A)", cat)
    assert any("#8 Earthrise" in h for h in hallazgos)
    assert any("#15 para Evo" in h and "#16" in h for h in hallazgos)
    assert not any("Inferno" in h.split(":")[0] for h in hallazgos)    # el #12 Inferno esta bien


# --- lugares

@pytest.mark.parametrize("texto", ["con Magma (#11), Crisopea (#15) y Lost in My Head (#17)",
                                   "Magma es el #11, Crisopea el #15, Evo el #16",
                                   "| 9 | Shimo Kitazawa (#8) | Tantum - Unblur |",
                                   "#7 Empathy y #8 Future Heights del 169"])
def test_lugares_que_coinciden(texto, cat):
    assert _r(texto, cat) == []


def test_un_lugar_corrido(cat):
    [h] = _r("Entra Magma (#12), entre Zanzibar e Inferno", cat)
    assert "#12" in h and "#11 del 168" in h


def test_un_lugar_dicho_entre_parentesis_con_es_el(cat):
    [h] = _r("el 15 (Evo) es el #17 del 168", cat)
    assert "#16" in h


# --- versiones

def test_la_version_vieja_dicha_como_la_de_hoy(cat):
    hallazgos = _r("168 #9-#14 (v22): Shimo Kitazawa, Zero Dark", cat)
    assert hallazgos and "v22" in hallazgos[0] and "v24" in hallazgos[0]
    assert _r("esta hoja es la del 168 v24", cat) == []
    assert _r("esta hoja es la del 168 v23", cat)


@pytest.mark.parametrize("texto", ["el pool sigue armado sobre la numeracion de la v21",
                                   "los cinco del 168 v13 ('mejoro guardalos')",
                                   "Rekordbox y el pen siguen en la v23 del 168",
                                   "OK en el 168 y el 169 (saltos 0.19; la v17 daba FUERA con 0.14)"])
def test_una_version_nombrada_como_cosa_no_esta_vieja(texto, cat):
    assert not [h for h in _r(texto, cat) if "v" in h.split("dice ")[-1][:4]]


def test_una_version_que_todavia_no_existe(cat):
    [h] = _r("el 168 v25 ya esta en Spotify", cat)
    assert "v25" in h


# --- duraciones y cantidades

def test_duracion_y_cantidad_que_coinciden(cat):
    assert _r("Sin reemplazo. 24 temas, 131:25 de mezcla. Juez OK.", cat, "168") == []
    assert _r("El 169 queda en 19 temas y 1h43, sin escuchar.", cat) == []
    assert _r("(168 — 2h11, 169 — 1h43, 2B · 23')", cat) == []


def test_duracion_vieja(cat):
    [h] = [h for h in _r("25 temas, 2h17 con su tecnica.", cat, "168") if h.startswith("dice 2h17")]
    assert "2h11" in h


def test_la_duracion_redondeada_del_nombre_no_esta_vieja(cat):
    assert _r("en el pen el 168 '— 2h15' queda bien", cat) == []
    assert [h for h in _r("el 168 dura 2h30", cat) if h.startswith("dice 2h30")]


def test_minutos_del_nombre_al_cuarto_de_hora():
    from plomo.textos_set import minutos_del_nombre
    assert [minutos_del_nombre(m * 60) for m in (131, 103, 125, 127.5, 112)] == [135, 105, 120, 135, 105]


def test_cantidad_vieja(cat):
    [h] = _r("El 168 queda en 25 temas.", cat)
    assert "25 temas" in h and "24" in h


def test_no_se_toma_una_hora_ni_lo_que_era_por_duracion(cat):
    [h] = _r("se corrio a las 21:20; 2h17 (antes 2h05)", cat, "168")
    assert h.startswith("dice 2h17")
    assert _r("se corrio a las 21:20", cat, "168") == []


def test_una_duracion_de_un_set_sin_medir_no_se_juzga(cat):
    assert _r("A · A · A (= el 165) | 20 | 1h48", cat) == []


# --- el rol de una rama

def test_rango_de_rol_contra_los_lugares_de_hoy():
    [h] = T.rango_de_rol("168 #9-#14 (v22): Shimo Kitazawa", {"168": [8, 9, 10, 11, 12, 13]})
    assert "#8-#13" in h
    assert T.rango_de_rol("168 #4-#7 (v24): Fogbows", {"168": [4, 5, 6, 7]}) == []
    assert T.rango_de_rol("165 #4-#10", {}) == []


# --- el tema de entrada no cuenta para el nombre (2026-12-23) -------------------------------------

def _receta(ids, entrada=None):
    r = {"tracks": [{"content_id": c} for c in ids]}
    if entrada is not None:
        r["_entrada_mezclando"] = entrada
    return r


def test_sin_tema_de_entrada_cuentan_todos():
    assert T.ids_para_el_nombre(_receta(["1", "2", "3"])) == ["1", "2", "3"]


def test_el_tema_de_entrada_no_cuenta_para_el_nombre():
    # Inner Motion antes de Astronauts: es para entrar mezclando; desde cero el set arranca en el #2
    r = _receta(["205464452", "117129270", "206315618"], {"content_id": "205464452", "lugar": 1})
    assert T.ids_para_el_nombre(r) == ["117129270", "206315618"]


def test_una_entrada_que_ya_no_esta_primera_no_saca_a_nadie():
    # si el tema se movio o salio, la marca quedo vieja: se cuentan todos en vez de sacar otro
    r = _receta(["117129270", "205464452"], {"content_id": "205464452", "lugar": 1})
    assert T.ids_para_el_nombre(r) == ["117129270", "205464452"]


def test_los_ids_se_comparan_como_texto():
    r = _receta([205464452, 117129270], {"content_id": "205464452", "lugar": 1})
    assert T.ids_para_el_nombre(r) == ["117129270"]
