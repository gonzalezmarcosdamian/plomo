"""cambiar_tema --agrega: agregar un tema sin sacar otro, con los lugares corridos por plomo.lugares.

El caso real: el 17/12 se agregaron a mano Magma (v22, de #12), Crisopea (v23, #16) y Lost in My Head
(v23, #18) al 168 y a la rama de su arbol. Los tests repiten esas dos vueltas con el comando, desde
los archivos como estaban en git antes de cada una, y comparan con lo que quedo commiteado: el orden,
_opciones, el lugar de cada oferta y los caminos del arbol. La unica diferencia esperada es la
decision de la v22 que no es una cuenta: el camino "A temprano a B" pasaba dos veces por Magma (2A ya
abria con Magma) y se rehizo a mano con un puente; el comando lo avisa.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import cambiar_tema as ct  # noqa: E402
from plomo.lugares import (  # noqa: E402
    correr_caminos,
    desplegar,
    donde_agregar,
    en_tramo,
    mapa_lugares,
    marcar_agregado,
    repetidos_en_caminos,
    sacar_de_opciones,
    tramos_marcados,
)

MAGMA, CRISOPEA, LOST = "200451700", "167579272", "163317399"
ARCHIVOS = {"set_targets/set_168.json": "data/set_targets/set_168.json",
            "set_targets/set_169.json": "data/set_targets/set_169.json",
            "arboles/navidad.json": "data/arboles/navidad.json",
            "opciones_ofrecidas.json": "data/opciones_ofrecidas.json"}


def _git(rev: str, rel: str) -> str:
    r = subprocess.run(["git", "-C", str(RAIZ), "show", f"{rev}:{rel}"], capture_output=True, text=True,
                       encoding="utf-8")
    if r.returncode:
        pytest.skip(f"git no tiene {rev}:{rel} (clon parcial?)")
    return r.stdout


def _ids(tracks):
    return [str(t["content_id"]) for t in tracks]


def _preparar(tmp_path, monkeypatch, rev: str) -> None:
    """Los archivos como estaban en `rev`, en tmp_path, y cambiar_tema apuntando ahi."""
    for destino, rel in ARCHIVOS.items():
        (tmp_path / destino).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / destino).write_text(_git(rev, rel), encoding="utf-8")
    tracks = []
    for destino in ARCHIVOS:
        d = json.loads((tmp_path / destino).read_text(encoding="utf-8"))
        tracks += d.get("tracks", []) + [t for r in d.get("ramas", []) for t in r["tracks"]]
    nuevos = [{"content_id": MAGMA, "artist": "Golan Zocher, Ojeni, NETAAA", "title": "Magma (COQUEIT Extended Mix)"},
              {"content_id": CRISOPEA, "artist": "COQUEIT", "title": "Crisopea (Original Mix)"},
              {"content_id": LOST, "artist": "COQUEIT", "title": "Lost in My Head (Original Mix)"}]
    pool = {str(t["content_id"]): {"id": str(t["content_id"]), "artist": t.get("artist", ""), "title": t["title"],
                                   "key": "8A", "bpm": 123, "genre": "Progressive House"} for t in tracks + nuevos}
    (tmp_path / "pool.json").write_text(json.dumps(list(pool.values())), encoding="utf-8")
    monkeypatch.setattr(ct, "DATA", tmp_path)
    monkeypatch.setattr(ct, "REGISTRO", tmp_path / "opciones_ofrecidas.json")
    monkeypatch.setattr(ct, "chequear", lambda *a, **k: [])    # sin medidas de stems ni corte en tmp_path
    monkeypatch.setattr(ct, "juez", lambda *a: [])
    lanzados = []
    monkeypatch.setattr(ct, "pases_sin_render", lambda *a, **k: lanzados.append(a))


def _correr(monkeypatch, *args: str) -> None:
    monkeypatch.setattr(sys, "argv", ["cambiar_tema.py", "168", *args, "--escribir"])
    ct.main()


def _leido(tmp_path, destino):
    return json.loads((tmp_path / destino).read_text(encoding="utf-8"))


def _esperado(rev, destino):
    return json.loads(_git(rev, ARCHIVOS[destino]))


def _lugares_de_ofertas(reg):
    return [(o["set"], str(o["content_id"]), o.get("lugar"), o.get("elegido")) for o in reg["ofrecidos"]]


def _comparar_set_y_ofertas(tmp_path, rev):
    s, e = _leido(tmp_path, "set_targets/set_168.json"), _esperado(rev, "set_targets/set_168.json")
    assert _ids(s["tracks"]) == _ids(e["tracks"])
    assert s["_opciones"] == e["_opciones"]
    assert _lugares_de_ofertas(_leido(tmp_path, "opciones_ofrecidas.json")) == \
        _lugares_de_ofertas(_esperado(rev, "opciones_ofrecidas.json"))


def test_v22_magma_de_12_igual_que_a_mano(tmp_path, monkeypatch, capsys):
    _preparar(tmp_path, monkeypatch, "096dfae^")
    _correr(monkeypatch, "--agrega", MAGMA, "--en", "12", "--arbol", "navidad")
    salida = capsys.readouterr().out
    _comparar_set_y_ofertas(tmp_path, "096dfae")
    reg = _leido(tmp_path, "opciones_ofrecidas.json")
    plasma = next(o for o in reg["ofrecidos"] if o["content_id"] == "60950819")
    assert plasma["lugar"] == 13 and "_renumerado_v22" in plasma     # como lo dejo la v22 a mano

    arbol, esperado = _leido(tmp_path, "arboles/navidad.json"), _esperado("096dfae", "arboles/navidad.json")
    assert [_ids(r["tracks"]) for r in arbol["ramas"]] == [_ids(r["tracks"]) for r in esperado["ramas"]]
    a_mano = "A temprano a B"
    assert {k: v for k, v in arbol["caminos"].items() if k != a_mano} == \
        {k: v for k, v in esperado["caminos"].items() if k != a_mano}
    assert "camino A temprano a B pasa dos veces por Magma" in salida
    assert repetidos_en_caminos(esperado) == {}                      # el arreglo a mano lo saco


def test_v23_crisopea_y_lost_in_my_head_igual_que_a_mano(tmp_path, monkeypatch, capsys):
    _preparar(tmp_path, monkeypatch, "95e4429^")
    _correr(monkeypatch, "--agrega", CRISOPEA, "--en", "16", "--arbol", "navidad")
    _correr(monkeypatch, "--agrega", LOST, "--en", "18", "--arbol", "navidad")
    salida = capsys.readouterr().out
    _comparar_set_y_ofertas(tmp_path, "95e4429")
    arbol, esperado = _leido(tmp_path, "arboles/navidad.json"), _esperado("95e4429", "arboles/navidad.json")
    assert [_ids(r["tracks"]) for r in arbol["ramas"]] == [_ids(r["tracks"]) for r in esperado["ramas"]]
    assert arbol["caminos"] == esperado["caminos"]
    assert "pasa dos veces" not in salida


def test_agregar_corta_si_un_set_de_tambien_no_tiene_ese_tramo(tmp_path, monkeypatch):
    # el 169 no tiene Zanzibar > Inferno: agregar Magma "tambien" ahi no tiene donde ir
    _preparar(tmp_path, monkeypatch, "096dfae^")
    antes = (tmp_path / "set_targets/set_168.json").read_text(encoding="utf-8")
    with pytest.raises(SystemExit, match="set 169: no tiene seguidos"):
        _correr(monkeypatch, "--agrega", MAGMA, "--en", "12", "--tambien", "169")
    assert (tmp_path / "set_targets/set_168.json").read_text(encoding="utf-8") == antes   # no escribio nada


def test_agregar_un_tema_que_ya_esta_corta(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch, "95e4429^")
    with pytest.raises(SystemExit, match="ya esta en el set"):
        _correr(monkeypatch, "--agrega", MAGMA, "--en", "3")


def test_en_fuera_del_set_corta(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch, "95e4429^")
    with pytest.raises(SystemExit, match="fuera del set"):
        _correr(monkeypatch, "--agrega", CRISOPEA, "--en", "40")


@pytest.mark.parametrize("args", [["--agrega", "1"], ["--en", "3", "--sale", "1"], ["--agrega", "1", "--en", "2",
                                  "--entra", "3"], ["--sale", "1", "--agrega", "2", "--en", "1"], []])
def test_argumentos_que_no_van_juntos(monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["cambiar_tema.py", "168", *args])
    with pytest.raises(SystemExit):
        ct.argumentos()


# --- plomo.lugares: agregar

def test_donde_agregar_entre_los_mismos_dos_temas():
    assert donde_agregar(["a", "b", "c"], "b", "c") == 2
    assert donde_agregar(["x", "b", "c"], "b", "c") == 2          # otra lista, otro numero, mismo lugar
    assert donde_agregar(["a", "c"], "b", "c") is None             # no los tiene seguidos
    assert donde_agregar(["a", "b"], None, "a") == 0 and donde_agregar(["a", "b"], "b", None) == 2
    assert donde_agregar(["a", "b"], None, "b") is None and donde_agregar([], None, None) is None


def test_un_agregado_en_el_borde_de_un_tramo_queda_afuera():
    viejo, nuevo = ["s", "zd", "z", "i", "m"], ["s", "zd", "z", "MAG", "i", "m"]   # Magma entre z e i
    caminos = {"desde_i": [["3B", 3]], "hasta_z": [["3B", 0, 3]], "hasta_m": [["3B", 0, 4]], "toda": [["3B"]],
               "hasta_el_final": [["3B", 1, 5]], "otra": [["2A", 3]]}
    nuevos, avisos = correr_caminos(caminos, "3B", mapa_lugares(viejo, nuevo), len(nuevo))
    assert nuevos["desde_i"] == [["3B", 4]]           # sigue arrancando en Inferno
    assert nuevos["hasta_z"] == [["3B", 0, 3]]        # sigue saliendo despues de Zanzibar (su puente)
    assert nuevos["hasta_m"] == [["3B", 0, 5]]        # Magma en el medio del tramo: entra
    assert nuevos["toda"] == [["3B"]] and nuevos["hasta_el_final"] == [["3B", 1, 6]]
    assert nuevos["otra"] == [["2A", 3]] and avisos == []


def test_desplegar_y_repetidos_en_caminos():
    arbol = {"ramas": [{"clave": "2A", "tracks": [{"content_id": "m"}, {"content_id": "r"}]},
                       {"clave": "3B", "tracks": [{"content_id": "z"}, {"content_id": "m"}, {"content_id": "i"}]}],
             "caminos": {"dos": [["2A"], ["3B"]], "uno": [["2A"], ["3B", 2]], "salteado": [["3B", 0, 1], ["3B", 2]]}}
    assert desplegar(arbol, arbol["caminos"]["dos"]) == ["m", "r", "z", "m", "i"]
    assert repetidos_en_caminos(arbol) == {"dos": ["m"]}


def test_sacar_de_opciones_al_que_entro():
    op = {"playlist": "p", "lugares": [{"lugar": 2, "ids": ["x", "y"]}, {"lugar": 5, "ids": ["y"]}]}
    nuevas, notas = sacar_de_opciones(op, "y")
    assert nuevas["lugares"] == [{"lugar": 2, "ids": ["x"]}] and len(notas) == 2
    assert op["lugares"][1] == {"lugar": 5, "ids": ["y"]}          # no toca lo que recibe
    assert sacar_de_opciones(None, "y") == (None, [])


def test_marcar_agregado_no_lo_da_por_elegido():
    reg = {"ofrecidos": [{"set": "168", "lugar": 16, "content_id": "c", "elegido": False},
                         {"set": "169", "lugar": 3, "content_id": "c", "elegido": False}]}
    nuevo, k = marcar_agregado(reg, "168", "c", "v23", "entro de #16")
    assert k == 1 and nuevo["ofrecidos"][0]["elegido"] is False and nuevo["ofrecidos"][0]["_agregado_v23"]
    assert "_agregado_v23" not in nuevo["ofrecidos"][1] and "_agregado_v23" not in reg["ofrecidos"][0]


def test_renumerar_set_al_agregar_corre_y_saca_de_opciones():
    receta = {"_nota": "v22 (x)", "tracks": [{"content_id": c} for c in "abcd"],
              "_opciones": {"playlist": "p", "lugares": [{"lugar": 2, "ids": ["n", "o"]}, {"lugar": 4, "ids": ["q"]}]}}
    reg = {"ofrecidos": [{"set": "9", "lugar": 4, "content_id": "q", "elegido": False},
                         {"set": "9", "lugar": 2, "content_id": "n", "elegido": False}]}
    tracks = [{"content_id": c} for c in ["a", "b", "n", "c", "d"]]
    nueva, nreg, notas = ct.renumerar_set(receta, reg, "9", tracks, None, None, "entra N", False, agrega="n")
    assert nueva["_opciones"]["lugares"] == [{"lugar": 2, "ids": ["o"]}, {"lugar": 5, "ids": ["q"]}]
    q, n = nreg["ofrecidos"]
    assert q["lugar"] == 5 and n["lugar"] == 2 and n["elegido"] is False and "_agregado_v23" in n
    assert notas


def test_agregar_en_arbol_en_un_salto_de_rama_avisa():
    arbol = {"ramas": [{"clave": "2B", "tracks": [{"content_id": "f"}, {"content_id": "e"}]},
                       {"clave": "3B", "tracks": [{"content_id": "s"}, {"content_id": "z"}]}],
             "caminos": {"x": [["2B"], ["3B"]]}, "puentes": []}
    nuevo, notas, avisos = ct.agregar_en_arbol(arbol, {"content_id": "n"}, "e", "s", "Nuevo")
    assert nuevo["ramas"] == arbol["ramas"] and any("salto de rama 2B > 3B" in x for x in avisos)
    _, _, avisos = ct.agregar_en_arbol(arbol, {"content_id": "n"}, None, "f", "Nuevo")
    assert any("punta del set" in x for x in avisos)


# --- breakdown: aviso solo en el tramo que marco el DJ

TRAMO = {"_tramo_sin_breakdown": {"despues_de": "e", "despues_de_titulo": "Empathy", "antes_de": "m",
                                  "antes_de_titulo": "Mesopotamia", "tope": 16, "fecha": "2026-12-15"}}
IDS = ["a", "e", "x", "y", "m", "z"]


def test_breakdown_sin_tramo_es_dato():
    avisos, dato = ct.breakdown({}, IDS, "x", {"max": 40})
    assert avisos == [] and "40" in dato and "dato" in dato


def test_breakdown_largo_en_el_tramo_avisa_y_afuera_no():
    avisos, _ = ct.breakdown(TRAMO, IDS, "x", {"max": 40})
    assert len(avisos) == 1 and "de Empathy a Mesopotamia" in avisos[0] and "tope 16" in avisos[0]
    assert ct.breakdown(TRAMO, IDS, "y", {"max": 16})[0] == []      # en el tramo pero dentro del tope
    assert ct.breakdown(TRAMO, IDS, "z", {"max": 40})[0] == []      # despues de Mesopotamia: dato
    assert ct.breakdown(TRAMO, IDS, "m", {"max": 40})[0] == []      # Mesopotamia misma no cuenta ("sin tocar")


def test_breakdown_sin_medir_en_el_tramo_avisa_con_el_comando():
    [aviso], _ = ct.breakdown(TRAMO, IDS, "x", None)
    assert "sin medir" in aviso and "medir_y_guardar(['x'])" in aviso
    assert ct.breakdown(TRAMO, IDS, "z", None)[0] == []


def test_breakdown_con_un_borde_que_ya_no_esta_avisa():
    [aviso], _ = ct.breakdown(TRAMO, ["a", "x", "m"], "x", {"max": 8})
    assert "no se puede ubicar" in aviso


def test_en_tramo_por_content_id_no_por_numero():
    t = tramos_marcados(TRAMO)[0]
    assert en_tramo(t, IDS, "x") and en_tramo(t, ["n", *IDS], "x")     # entra uno antes: sigue en el tramo
    assert en_tramo(t, IDS, "a") is False and en_tramo(t, IDS, "q") is None
    assert en_tramo({"antes_de": "m"}, IDS, "a") and en_tramo({"despues_de": "m"}, IDS, "z")
    assert tramos_marcados({}) == [] and len(tramos_marcados({"_tramo_sin_breakdown": [TRAMO["_tramo_sin_breakdown"]] * 2})) == 2


def test_el_tramo_del_168_esta_en_su_receta():
    receta = json.loads((RAIZ / "data/set_targets/set_168.json").read_text(encoding="utf-8"))
    [t] = tramos_marcados(receta)
    ids = _ids(receta["tracks"])
    assert t["tope"] == 16 and t["fecha"] == "2026-12-15" and "breackdown tan largos" in t["textual"]
    assert ids[ids.index(t["despues_de"]) + 1] == "156657583"          # Shimo Kitazawa: el primero del tramo
    assert en_tramo(t, ids, "12342979") and not en_tramo(t, ids, "126903064")   # Inferno si, Pulente no
