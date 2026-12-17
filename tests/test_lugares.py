"""Los lugares de un set guardados como numero (#N) y como se corren cuando entra o sale un tema.

En la v22, v23 y v24 del 168 se renumeraron a mano y Plasma quedo en el lugar de Inferno cuando
habia sido ofrecido por Metro (docs/BITACORA.md, 2026-12-17 (6)). El test de la historia rehace
esos pasos con plomo.lugares y tiene que dejar cada oferta donde la dejo la correccion a mano."""
import copy
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from plomo.lugares import (  # noqa: E402
    correr_caminos,
    correr_ofertas,
    correr_opciones,
    lugares_cambiados,
    mapa_lugares,
    marcar_elegido,
    marcar_salida,
    menciones_de_lugar,
    problemas_de_opciones,
    version_de,
    version_siguiente,
)


# --- el mapa

def test_sacar_un_tema_borra_su_lugar_y_sube_los_de_despues():
    assert mapa_lugares(["a", "b", "c", "d"], ["a", "c", "d"]) == {1: 1, 2: None, 3: 2, 4: 3}


def test_un_reemplazo_conserva_el_lugar():
    viejo, nuevo = ["a", "b", "c"], ["a", "x", "c"]
    assert mapa_lugares(viejo, nuevo, {"b": "x"}) == {1: 1, 2: 2, 3: 3}
    # sin decir que fue un reemplazo, el lugar de b desaparece: no se adivina
    assert mapa_lugares(viejo, nuevo) == {1: 1, 2: None, 3: 3}


def test_agregar_corre_los_de_despues():
    assert mapa_lugares(["a", "b", "c"], ["a", "m", "b", "c"]) == {1: 1, 2: 3, 3: 4}


def test_ids_numericos_y_texto_son_lo_mismo():
    assert mapa_lugares([1, 2, 3], ["1", "3"]) == {1: 1, 2: None, 3: 2}


def test_repetidos_no_se_adivinan():
    with pytest.raises(ValueError, match="repetido"):
        mapa_lugares(["a", "b", "a"], ["a", "b"])


def test_lugares_cambiados_son_los_que_siguen_con_otro_tema():
    viejo, nuevo = ["a", "b", "c"], ["a", "x", "c"]
    assert lugares_cambiados(viejo, nuevo, mapa_lugares(viejo, nuevo, {"b": "x"})) == frozenset({2})
    assert lugares_cambiados(["a", "b"], ["b"], mapa_lugares(["a", "b"], ["b"])) == frozenset()


# --- _opciones de la receta

OPCIONES = {"playlist": "pl", "lugares": [{"lugar": 8, "ids": ["o1"]}, {"lugar": 13, "ids": ["o2", "o3"]},
                                          {"lugar": 17, "ids": ["o4"]}]}


def test_correr_opciones_mueve_y_saca_los_lugares_que_ya_no_estan():
    original = copy.deepcopy(OPCIONES)
    mapa = {8: None, 13: 12, 17: 16}
    nuevas, notas = correr_opciones(OPCIONES, mapa)
    assert nuevas["lugares"] == [{"lugar": 12, "ids": ["o2", "o3"]}, {"lugar": 16, "ids": ["o4"]}]
    assert nuevas["playlist"] == "pl"
    assert OPCIONES == original  # no toca la receta que recibe
    assert any("#8" in n for n in notas) and any("#13 -> #12" in n for n in notas)


def test_correr_opciones_saca_el_lugar_que_cambio_de_tema():
    # si el DJ eligio una opcion del #13, las otras de ese lugar quedaron resueltas
    nuevas, notas = correr_opciones(OPCIONES, {8: 8, 13: 13, 17: 17}, frozenset({13}))
    assert [x["lugar"] for x in nuevas["lugares"]] == [8, 17]
    assert any("#13" in n and "cambio" in n for n in notas)


def test_correr_opciones_sin_opciones():
    assert correr_opciones(None, {1: 1}) == (None, [])


# --- opciones_ofrecidas

def oferta(lugar, cid, set_="168", **mas):
    return {"set": set_, "lugar": lugar, "content_id": cid, "elegido": False, **mas}


def test_correr_ofertas_mueve_las_del_set_y_deja_nota():
    reg = {"_que_es": "x", "ofrecidos": [oferta(13, "o2"), oferta(13, "o9", set_="169"), oferta(5, "o5")]}
    original = copy.deepcopy(reg)
    nuevo, notas = correr_ofertas(reg, "168", {5: 5, 8: None, 13: 12}, "v24", "sale Earthrise")
    movida, otro_set, quieta = nuevo["ofrecidos"]
    assert movida["lugar"] == 12 and "#13" in movida["_renumerado_v24"] and "Earthrise" in movida["_renumerado_v24"]
    assert otro_set == reg["ofrecidos"][1]  # otro set: no se toca aunque tenga el mismo numero
    assert quieta == reg["ofrecidos"][2] and "_renumerado_v24" not in quieta
    assert reg == original and nuevo["_que_es"] == "x"
    assert len(notas) == 1


def test_correr_ofertas_lugar_que_desaparece_queda_vacio_con_el_original():
    reg = {"ofrecidos": [oferta(8, "o1"), oferta(None, "o0", lugar_original=8)]}
    nuevo, _ = correr_ofertas(reg, "168", {8: None}, "v24", "sale Earthrise")
    caida, ya_caida = nuevo["ofrecidos"]
    assert caida["lugar"] is None and caida["lugar_original"] == 8 and "Earthrise" in caida["_lugar_v24"]
    assert ya_caida == reg["ofrecidos"][1]  # la que ya no tenia lugar no cambia


def test_correr_ofertas_no_pisa_una_nota_de_la_misma_version():
    reg = {"ofrecidos": [oferta(10, "o1", _renumerado_v25="era el #11")]}
    nuevo, _ = correr_ofertas(reg, "168", {10: 9}, "v25", "sale Zero Dark")
    assert nuevo["ofrecidos"][0]["_renumerado_v25"].startswith("era el #11 | ")


def test_marcar_elegido_solo_la_oferta_de_ese_lugar():
    reg = {"ofrecidos": [oferta(12, "o2"), oferta(16, "o2"), oferta(12, "o3"), oferta(12, "o2", set_="169")]}
    nuevo, n = marcar_elegido(reg, "168", 12, "o2", "v25", "lo eligio de Opciones")
    assert n == 1
    assert nuevo["ofrecidos"][0]["elegido"] is True and nuevo["ofrecidos"][0]["_elegido_v25"] == "lo eligio de Opciones"
    assert [o["elegido"] for o in nuevo["ofrecidos"][1:]] == [False, False, False]
    assert reg["ofrecidos"][0]["elegido"] is False


def test_marcar_elegido_no_vuelve_a_marcar():
    reg = {"ofrecidos": [oferta(12, "o2", elegido=True)]}
    assert marcar_elegido(reg, "168", 12, "o2", "v25", "x") == (reg, 0)


def test_marcar_salida_de_un_tema_que_habia_sido_elegido():
    reg = {"ofrecidos": [oferta(8, "e", elegido=True), oferta(8, "e2")]}
    nuevo, n = marcar_salida(reg, "168", "e", "v24", "sale Earthrise")
    assert n == 1 and nuevo["ofrecidos"][0]["_salio_v24"] == "sale Earthrise"
    assert "_salio_v24" not in nuevo["ofrecidos"][1]


# --- la historia del 168 (v16 a v24): Plasma tiene que terminar en el lugar de Evo

def _set_v16():
    ids = [f"t{i}" for i in range(1, 23)]
    ids[7], ids[11], ids[14] = "noo", "infusion", "metro"
    return ids


def _reemplazar(ids, sale, entra):
    return [entra if x == sale else x for x in ids]


def test_la_historia_del_168_deja_cada_oferta_en_su_lugar():
    v16 = _set_v16()
    v17 = _reemplazar(_reemplazar(v16, "noo", "worlds"), "metro", "wanderlust")
    v18 = _reemplazar(_reemplazar(_reemplazar(v17, "worlds", "undertow"), "infusion", "inferno"), "wanderlust", "evo")
    v21 = _reemplazar(v18, "undertow", "earthrise")
    v22 = v21[:11] + ["magma"] + v21[11:]                      # Magma de #12, antes de Inferno
    i = v22.index("evo")
    v23 = v22[:i] + ["crisopea", "evo", "lost"] + v22[i + 1:]  # Crisopea antes de Evo, Lost despues
    v24 = [x for x in v23 if x != "earthrise"]                # sale Earthrise, sin reemplazo
    # (viejo, nuevo, reemplazos, version, ofertas hechas antes de ese paso con el numero de entonces)
    pasos = [
        (v16, v17, {"noo": "worlds", "metro": "wanderlust"}, "v17", [oferta(15, "plasma", en_lugar_de="metro")]),
        (v17, v18, {"worlds": "undertow", "infusion": "inferno", "wanderlust": "evo"}, "v18", []),
        (v18, v21, {"undertow": "earthrise"}, "v21",
         [oferta(12, "redlights", en_lugar_de="inferno"), oferta(8, "opulence", en_lugar_de="undertow")]),
        (v21, v22, {}, "v22", []),
        (v22, v23, {}, "v23", []),
        (v23, v24, {}, "v24", []),
    ]
    reg = {"ofrecidos": []}
    for viejo, nuevo, reemplazos, version, hechas in pasos:
        reg = {"ofrecidos": reg["ofrecidos"] + hechas}
        reg, _ = correr_ofertas(reg, "168", mapa_lugares(viejo, nuevo, reemplazos), version, "paso")
    final = {o["content_id"]: o for o in reg["ofrecidos"]}
    assert final["plasma"]["lugar"] == 16 and v24[15] == "evo"          # el lugar de Metro es el de Evo
    assert final["redlights"]["lugar"] == 12 and v24[11] == "inferno"
    assert final["opulence"]["lugar"] is None and final["opulence"]["lugar_original"] == 8


# --- caminos del arbol

def test_correr_caminos_por_un_tema_que_sale_de_la_rama():
    viejo, nuevo = ["a", "b", "c", "d", "e"], ["a", "b", "d", "e"]   # sale c (indice 2)
    caminos = {"todo": [["1"], ["3B"]], "desde": [["3B", 3]], "hasta": [["3B", 0, 3]],
               "solo_c": [["3B", 2, 3]], "otra": [["3A", 4]]}
    original = copy.deepcopy(caminos)
    nuevos, avisos = correr_caminos(caminos, "3B", mapa_lugares(viejo, nuevo), len(nuevo))
    assert nuevos["todo"] == [["1"], ["3B"]]
    assert nuevos["desde"] == [["3B", 2]]                 # arrancaba en d: sigue arrancando en d
    assert nuevos["hasta"] == [["3B", 0, 2]]              # a, b, c -> a, b
    assert nuevos["solo_c"] == [["3B", 2, 2]] and any("solo_c" in x and "vacio" in x for x in avisos)
    assert nuevos["otra"] == [["3A", 4]]                  # otra rama, mismo numero: no se toca
    assert caminos == original


def test_correr_caminos_con_un_reemplazo_no_mueve_nada():
    viejo, nuevo = ["a", "b", "c"], ["a", "x", "c"]
    caminos = {"c": [["3B", 1, 2]]}
    assert correr_caminos(caminos, "3B", mapa_lugares(viejo, nuevo, {"b": "x"}), 3) == (caminos, [])


# --- numeros en los textos

def test_menciones_de_lugar_desde_un_numero():
    d = {"_nota": "v24: #16 Crisopea", "tracks": [{"title": "#20"}], "rol": "168 #9-#14 (v22)",
         "segundas": {"#8": "Like Waves", "#3": "Knock Knock"}, "otro": "#2 y #7"}
    assert menciones_de_lugar(d, 8, excluir=frozenset({"_nota"})) == ["rol", "segundas.#8"]


def test_menciones_de_lugar_de_un_set_en_textos_que_hablan_de_varios():
    # en el arbol, "165 #11-#16" habla del 165, que no cambio: solo cuenta el texto que nombra al 168
    arbol = {"ramas": [{"rol": "165 #11-#16"}, {"rol": "168 #9-#14 (v22)"}, {"rol": "1168 #20"}]}
    assert menciones_de_lugar(arbol, 8, y_nombra="168") == ["ramas[1].rol"]


# --- versiones

def test_version_de_la_nota():
    assert version_de("v24 (2026-12-17): sale Earthrise") == "v24"
    assert version_de("sin version") is None
    assert version_siguiente("v24 (2026-12-17): x") == "v25"
    assert version_siguiente("") == "v1"


# --- lo que opciones_spotify revisa antes de publicar

def test_problemas_de_opciones():
    ids = ["a", "b", "c"]
    op = {"lugares": [{"lugar": 2, "ids": ["x", "c"]}, {"lugar": 5, "ids": ["y"]}, {"lugar": None, "ids": ["z"]},
                      {"lugar": 3, "ids": ["x"]}]}
    problemas = problemas_de_opciones(op, ids)
    assert any("#5" in p and "3 temas" in p for p in problemas)
    assert any("sin numero" in p for p in problemas)
    assert any("c" in p and "#3" in p and "ya esta" in p for p in problemas)
    assert any("x" in p and "dos lugares" in p for p in problemas)
    assert problemas_de_opciones({"lugares": [{"lugar": 1, "ids": ["x"]}]}, ids) == []
