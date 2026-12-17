"""Las piezas del ciclo de cambio de tema que salieron de la carpeta temporal el 2026-12-16:
juez de los pros, parecido por stems, corte por bombo y cambiar_tema."""
import json
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

from cambiar_tema import (  # noqa: E402
    aviso_de_oferta,
    cambiar_en_arbol,
    escribir,
    menciones,
    ofrecido,
    reemplazar,
    renumerar_set,
    sacar,
)
from plomo.corte_bombo import corridas, resumen  # noqa: E402
from plomo.juez_pros import camelot, comparar, medidas  # noqa: E402
from plomo.parecido import Vara  # noqa: E402

RASGOS = {"mel_nivel": -6.0, "acordes_cambio": .2, "mel_sincopa": 1.1, "mel_centroide": 1500.0,
          "mel_1_4k": .3, "hat_contra": 1.8, "bajo_mov": 4.0}


# --- juez de los pros

def test_key_quieta_y_un_paso():
    m = medidas(["9A", "9A", "10A", "11A"], [123, 123, 123, 123])
    assert m["quieta"] == 1 / 3 and m["un_paso"] == 2 / 3 and m["tres_o_mas"] == 0
    assert m["escalera"] == 2


def test_9a_a_8b_son_dos_pasos():
    assert medidas(["9A", "8B"], [123, 123])["dos"] == 1


def test_bpm_y_saltos():
    m = medidas(["9A", "9A", "9A"], [121, 124, 124.5])
    assert m["bpm_salto>2"] == 0.5 and m["bpm_recorrido"] == 3.5 and m["bpm_sube"] == 3.5


def test_comparar_marca_fuera_y_deja_pasar_lo_informativo():
    refs = [{"dos": x, "bpm_sube": 0.0} for x in np.linspace(0, .2, 11)]
    filas = {f.medida: f for f in comparar({"dos": .5, "bpm_sube": 9.0}, refs)}
    assert not filas["dos"].ok
    assert filas["bpm_sube"].ok


def test_camelot_entiende_keys_musicales():
    assert camelot("9a") == "9A" and camelot(None) is None


# --- parecido por stems

def test_un_tramo_contra_si_mismo_da_cero_y_es_simetrico():
    otro = dict(RASGOS, hat_contra=2.4, mel_nivel=-3.0)
    v = Vara({"a": RASGOS, "b": otro}, {"a": {"antes": RASGOS}}, np.ones(7))
    assert v.distancia(RASGOS, RASGOS) == 0
    assert v.distancia(RASGOS, otro) == v.distancia(otro, RASGOS) > 0
    assert v.entra("a", "a") == 0
    assert v.entra("b", "a") is None  # sin final medido no inventa


# --- corte por bombo

def test_corridas_y_resumen():
    sin = [False] * 4 + [True] * 6 + [False] * 2 + [True] * 2 + [False] * 4
    assert corridas(sin, 0, len(sin)) == [(4, 10), (12, 14)]
    r = resumen(sin, 0, len(sin))
    assert r["max"] == 6 and r["total"] == 6 and r["corridas"] == [[4, 10]]


def test_corte_fuera_del_rango_no_cuenta():
    sin = [True] * 8 + [False] * 8
    assert resumen(sin, 8, 16)["max"] == 0


# --- cambiar_tema

def test_reemplazar_no_toca_la_lista_original():
    tracks = [{"content_id": "1"}, {"content_id": "2"}]
    nuevos, veces = reemplazar(tracks, "2", {"content_id": "9"})
    assert veces == 1 and nuevos[1] == {"content_id": "9"} and tracks[1] == {"content_id": "2"}


def test_ofrecido_por_set_y_lugar():
    reg = {"ofrecidos": [{"set": "168", "lugar": 8, "content_id": "5", "elegido": False}]}
    assert ofrecido(reg, "168", 8, "5")
    assert ofrecido(reg, "168", 12, "5") is None


def test_menciones_saltea_tracks():
    d = {"_nota": "sale Deep Jungle", "tracks": [{"title": "Deep Jungle"}], "_pool": {"como_se_lee": "deep jungle 8B"}}
    assert menciones(d, "Deep Jungle") == ["_nota", "_pool.como_se_lee"]


def test_sacar_no_toca_la_lista_original():
    tracks = [{"content_id": "1"}, {"content_id": 2}, {"content_id": "3"}]
    nuevos, veces = sacar(tracks, "2")
    assert veces == 1 and [t["content_id"] for t in nuevos] == ["1", "3"] and len(tracks) == 3


def _t(*ids):
    return [{"content_id": i} for i in ids]


def _of(lugar, cid, **mas):
    return {"set": "9", "lugar": lugar, "content_id": cid, "elegido": False, **mas}


def test_renumerar_set_al_sacar_corre_opciones_y_ofertas():
    receta = {"_nota": "v3 (2026-12-17): x", "tracks": _t("a", "b", "c", "d"),
              "_opciones": {"playlist": "p", "lugares": [{"lugar": 2, "ids": ["o1"]}, {"lugar": 4, "ids": ["o2"]}]}}
    registro = {"ofrecidos": [_of(2, "o1"), _of(4, "o2"), _of(2, "b", elegido=True), _of(4, "o2", set="8")]}
    antes = json.dumps([receta, registro])
    nueva, reg, notas = renumerar_set(receta, registro, "9", _t("a", "c", "d"), "b", None, "sale B", False)
    assert [t["content_id"] for t in nueva["tracks"]] == ["a", "c", "d"]
    assert nueva["_opciones"]["lugares"] == [{"lugar": 3, "ids": ["o2"]}]
    o1, o2, b, otro = reg["ofrecidos"]
    assert o1["lugar"] is None and o1["lugar_original"] == 2 and "sale B" in o1["_lugar_v4"]
    assert o2["lugar"] == 3 and "_renumerado_v4" in o2
    assert b["_salio_v4"] == "sale B" and b["lugar"] is None
    assert otro["lugar"] == 4  # otro set
    assert json.dumps([receta, registro]) == antes  # no toca lo que recibe
    assert notas


def test_renumerar_set_al_cambiar_marca_la_oferta_elegida():
    receta = {"_nota": "v3", "tracks": _t("a", "b", "c"),
              "_opciones": {"playlist": "p", "lugares": [{"lugar": 2, "ids": ["o1", "o2"]}, {"lugar": 3, "ids": ["o3"]}]}}
    registro = {"ofrecidos": [_of(2, "o1", en_lugar_de="b"), _of(2, "o2", en_lugar_de="b")]}
    nueva, reg, _ = renumerar_set(receta, registro, "9", _t("a", "o1", "c"), "b", "o1", "B -> O1", True)
    assert nueva["_opciones"]["lugares"] == [{"lugar": 3, "ids": ["o3"]}]  # las del #2 quedaron resueltas
    elegida, otra = reg["ofrecidos"]
    assert elegida["elegido"] is True and "eligio" in elegida["_elegido_v4"] and elegida["lugar"] == 2
    assert otra["elegido"] is False and otra["lugar"] == 2


def test_renumerar_set_sin_opciones_no_las_inventa():
    receta = {"_nota": "v18", "tracks": _t("a", "b")}
    nueva, reg, _ = renumerar_set(receta, {"ofrecidos": []}, "169", _t("a"), "b", None, "sale B", False)
    assert "_opciones" not in nueva and reg == {"ofrecidos": []}


def test_cambiar_en_arbol_saca_de_la_rama_y_corre_los_caminos():
    arbol = {"ramas": [{"clave": "2B", "tracks": _t("a", "b")}, {"clave": "3B", "tracks": _t("c", "d", "e")}],
             "caminos": {"x": [["2B"], ["3B", 1]], "y": [["3B", 0, 2]], "z": [["2B", 1]]},
             "puentes": [{"sale": "d", "entra": "q"}]}
    antes = json.dumps(arbol)
    nuevo, notas, avisos = cambiar_en_arbol(arbol, "d", None)
    assert [t["content_id"] for t in nuevo["ramas"][1]["tracks"]] == ["c", "e"]
    assert nuevo["caminos"] == {"x": [["2B"], ["3B", 1]], "y": [["3B", 0, 1]], "z": [["2B", 1]]}
    assert any("3B" in n for n in notas) and any("puente" in x for x in avisos)
    assert json.dumps(arbol) == antes


def test_cambiar_en_arbol_reemplaza_sin_mover_caminos():
    arbol = {"ramas": [{"clave": "3B", "tracks": _t("c", "d", "e")}], "caminos": {"y": [["3B", 2]]}, "puentes": []}
    nuevo, _, avisos = cambiar_en_arbol(arbol, "d", {"content_id": "n"})
    assert [t["content_id"] for t in nuevo["ramas"][0]["tracks"]] == ["c", "n", "e"]
    assert nuevo["caminos"] == {"y": [["3B", 2]]} and avisos == []


def test_cambiar_en_arbol_avisa_si_no_esta():
    arbol = {"ramas": [{"clave": "3B", "tracks": _t("c")}], "caminos": {}, "puentes": []}
    _, notas, _ = cambiar_en_arbol(arbol, "d", None)
    assert any("ninguna rama" in n for n in notas)


def test_main_saca_de_los_sets_y_del_arbol_y_relee_lo_escrito(tmp_path, monkeypatch):
    # de punta a punta con datos de juguete en tmp_path: nunca los de data/
    import cambiar_tema as ct
    (tmp_path / "set_targets").mkdir()
    (tmp_path / "arboles").mkdir()

    def poner(nombre, d, sangria):
        (tmp_path / nombre).write_text(json.dumps(d, indent=sangria) + "\n", encoding="utf-8")

    poner("pool.json", [{"id": c, "artist": c, "title": f"T{c} (Original Mix)", "key": "8A", "bpm": 123}
                        for c in "abcdo"], 1)
    poner("set_targets/set_9.json", {"_nota": "v3 (x)", "tracks": _t("a", "b", "c", "d"),
                                     "_opciones": {"playlist": "p", "lugares": [{"lugar": 4, "ids": ["o"]}]}}, 1)
    poner("set_targets/set_10.json", {"_nota": "v1", "tracks": _t("a", "b", "d")}, 2)
    poner("arboles/nav.json", {"ramas": [{"clave": "X", "lista": "X", "tracks": _t("b", "c", "d")}],
                               "caminos": {"k": [["X", 2]]}, "puentes": []}, 1)
    poner("opciones_ofrecidas.json", {"ofrecidos": [_of(4, "o")]}, 1)
    monkeypatch.setattr(ct, "DATA", tmp_path)
    monkeypatch.setattr(ct, "REGISTRO", tmp_path / "opciones_ofrecidas.json")
    monkeypatch.setattr(ct, "pase_nuevo", lambda *a: None)  # sin medidas de stems en tmp_path
    monkeypatch.setattr(ct, "juez", lambda *a: [])
    monkeypatch.setattr(sys, "argv", ["cambiar_tema.py", "9", "--sale", "b", "--tambien", "10",
                                      "--arbol", "nav", "--escribir"])
    ct.main()

    def leido(nombre):
        return json.loads((tmp_path / nombre).read_text(encoding="utf-8"))
    s9, s10, arbol, reg = (leido("set_targets/set_9.json"), leido("set_targets/set_10.json"),
                           leido("arboles/nav.json"), leido("opciones_ofrecidas.json"))
    assert [t["content_id"] for t in s9["tracks"]] == ["a", "c", "d"] and s9["_opciones"]["lugares"][0]["lugar"] == 3
    assert [t["content_id"] for t in s10["tracks"]] == ["a", "d"]
    assert [t["content_id"] for t in arbol["ramas"][0]["tracks"]] == ["c", "d"] and arbol["caminos"]["k"] == [["X", 1]]
    assert reg["ofrecidos"][0]["lugar"] == 3 and "_renumerado_v4" in reg["ofrecidos"][0]
    assert (tmp_path / "set_targets/set_10.json").read_text(encoding="utf-8").startswith('{\n  "_nota"')  # sangria 2


def test_quien_nombra_al_que_sale_no_cuenta_el_registro(tmp_path):
    # las notas que el mismo comando deja en opciones_ofrecidas ("sale Pulente") no son texto a corregir
    from cambiar_tema import REGISTRO, nombran_al_que_sale
    receta = tmp_path / "set_1.json"
    cambios = [(receta, {"_nota": "Pulente quedo", "tracks": []}),
               (REGISTRO, {"ofrecidos": [{"_renumerado_v25": "sale Pulente"}]})]
    assert nombran_al_que_sale(cambios, "Pulente") == ["set_1.json: _nota"]


def test_aviso_de_oferta_no_molesta_si_el_dj_la_eligio():
    reg = {"ofrecidos": [{"set": "168", "lugar": 12, "content_id": "5", "elegido": False, "version": "v18",
                          "fecha": "2026-12-16"}]}
    assert "no lo eligio" in aviso_de_oferta(reg, "168", 12, "5", eligio=False)
    assert aviso_de_oferta(reg, "168", 12, "5", eligio=True) is None
    assert aviso_de_oferta(reg, "168", 16, "5", eligio=False) is None


def test_escribir_respeta_la_sangria(tmp_path):
    for sangria in (1, 2):
        p = tmp_path / f"s{sangria}.json"
        p.write_text(json.dumps({"a": 1}, indent=sangria) + "\n", encoding="utf-8")
        escribir(p, {"a": 2, "b": "ñ"})
        assert p.read_text(encoding="utf-8") == json.dumps({"a": 2, "b": "ñ"}, indent=sangria, ensure_ascii=False) + "\n"


# --- opciones_spotify

from opciones_spotify import armar, descripcion, pasada  # noqa: E402

POOL_OP = {c: {"artist": c.upper(), "title": f"{c.upper()} (Original Mix)"} for c in ("a", "b", "c", "x", "y")}


def _receta_op(lugares):
    return {"_nota": "v24 (2026-12-17): x", "tracks": [{"content_id": c} for c in ("a", "b", "c")],
            "_opciones": {"playlist": "p", "lugares": lugares}}


def test_armar_ordena_y_describe():
    orden, texto, cortes = armar("168", _receta_op([{"lugar": 2, "ids": ["x", "y"]}]), POOL_OP, {"ofrecidos": []})
    assert orden == ["x", "y"] and cortes == []
    assert texto == "Opciones del 168 v24. 1-2: en lugar de B (#2)."


def test_armar_corta_antes_de_publicar_si_los_lugares_no_cierran():
    # un lugar corrido a mano que quedo fuera del set, o una opcion que ya entro: antes era un IndexError
    for lugares, que in (([{"lugar": 4, "ids": ["x"]}], "#4 fuera del set"),
                         ([{"lugar": None, "ids": ["x"]}], "sin numero"),
                         ([{"lugar": 2, "ids": ["c"]}], "ya esta en el set"),
                         ([], "no tiene lugares")):
        orden, _, cortes = armar("168", _receta_op(lugares), POOL_OP, {"ofrecidos": []})
        assert orden == [] and any(que in c for c in cortes), (lugares, cortes)


def test_armar_corta_por_una_opcion_pasada():
    reg = {"ofrecidos": [{"set": "168", "lugar": 2, "content_id": "x", "elegido": False, "en_lugar_de": "z",
                          "version": "v20"}]}
    _, _, cortes = armar("168", _receta_op([{"lugar": 2, "ids": ["x"]}]), POOL_OP, reg)
    assert any("v20" in c and "sin elegirlo" in c for c in cortes)


def test_opcion_pasada_si_el_lugar_cambio_sin_elegirla():
    reg = {"ofrecidos": [{"set": "168", "lugar": 8, "content_id": "5", "elegido": False, "en_lugar_de": "1"}]}
    assert pasada(reg, "168", 8, "5", actual="2")          # el #8 cambio de 1 a 2: la paso
    assert pasada(reg, "168", 8, "5", actual="1") is None  # sigue el mismo: la opcion sigue en pie


def test_opcion_elegida_nunca_queda_pasada():
    reg = {"ofrecidos": [{"set": "168", "lugar": 8, "content_id": "5", "elegido": True, "en_lugar_de": "1"}]}
    assert pasada(reg, "168", 8, "5", actual="2") is None


def test_descripcion():
    txt = descripcion("168", "v21", [(1, 3, 12, "Inferno"), (4, 4, 15, "Evo")])
    assert txt == "Opciones del 168 v21. 1-3: en lugar de Inferno (#12). 4: en lugar de Evo (#15)."


def test_solo_cuentan_los_sets_tocados():
    from plomo.usados import en_sets_tocados
    donde = ["150. Session 02 — 2h", "set 150", "set 143", "151. Los tres sets", "set 159"]
    assert en_sets_tocados(donde) == ["150", "159"]
    assert en_sets_tocados(["set 21", "143. Cumple Zorro"]) == []
