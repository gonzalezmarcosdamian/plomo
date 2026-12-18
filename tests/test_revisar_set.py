"""revisar_set: los pases sin escuchar, los textos viejos y la bitacora, antes de pasar un set a Rekordbox.

Los dos ultimos tests leen recetas de commits reales (sin la base): e900d7b es el 168 v18 que el revisor
bloqueo porque "como_se_lee y la hoja del arbol seguian en la v17", y e92fc7d es la v24, donde lo unico
viejo eran el origen y dos rol del arbol."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import pasar_a_rekordbox as P  # noqa: E402
import revisar_set as R  # noqa: E402


def _t(cid, title="T"):
    return {"content_id": cid, "title": title, "artist": "A"}


def _fuentes(recetas, arbol=None, pools=(), fuentes=None, ofrecidas=None, hoja=None, bitacora=None):
    return R.Fuentes(recetas, fuentes or {}, arbol, "navidad" if arbol else None, frozenset(pools), hoja,
                     bitacora, ofrecidas)


# --- el pool y sus lugares

def test_lugares_del_pool_sigue_la_numeracion_sobre_la_que_se_armo():
    # armado sobre una version con 4 temas; despues entro X de #2 y salio C (#3 de la base)
    base = ["A", "B", "C", "D"]
    receta = {"tracks": [_t(c) for c in ["A", "X", "B", "D"]],
              "_pool": {"paralelo": 4, "tracks": [_t(c, c) for c in ["pA", "pB", "pC", "pD", "sB"]],
                        "segundas": {"#2": "sB"}}}
    assert R.lugares_del_pool(receta, base) == [(1, "pA", 1), (2, "pB", 3), (3, "pC", None), (4, "pD", 4),
                                                (5, "sB", 3)]


def test_sin_base_el_pool_va_sobre_la_receta_de_hoy():
    receta = {"tracks": [_t("A"), _t("B")], "_pool": {"paralelo": 2, "tracks": [_t("pA"), _t("pB")]}}
    assert R.lugares_del_pool(receta, None) == [(1, "pA", 1), (2, "pB", 2)]


def test_pares_a_escuchar_junta_sets_caminos_puentes_y_pool():
    recetas = {"168": {"tracks": [_t("A"), _t("B"), _t("C")],
                       "_pool": {"paralelo": 2, "tracks": [_t("pA"), _t("pB")]}},
               "169": {"tracks": [_t("A"), _t("B"), _t("Z")]}}
    arbol = {"ramas": [{"clave": "1", "tracks": [_t("A")]}, {"clave": "2", "tracks": [_t("B"), _t("C")]}],
             "caminos": {"X": [["1"], ["2"]]},
             "puentes": [{"sale": "A", "entra": "C", "sale_titulo": "a", "entra_titulo": "c"}]}
    pares = R.pares_a_escuchar(_fuentes(recetas, arbol, pools={"168"}), {"168": None})
    assert pares[("A", "B")][:3] == ["168 #1>#2", "169 #1>#2", "camino X"]
    assert ("B", "Z") in pares and ("A", "C") in pares
    assert pares[("pA", "pB")] == ["camino del pool 168 (1>2)"]
    assert "cruce pool 168 1 en el #1" in pares[("pA", "B")]       # pA en lugar de A: entra a B
    assert ("A", "pB") in pares and ("pB", "C") in pares          # pB en lugar de B: de A y a C


def test_clasificar_separa_sin_render_cdj_y_revisar():
    pares = {("1", "2"): ["168 #1>#2"], ("2", "3"): ["168 #2>#3"], ("3", "4"): ["168 #3>#4"]}
    medidas = {("1", "2"): {"ok": False, "golpe_ms": 50.0}}
    p = R.clasificar(pares, medidas, {("2", "3"): "pen_2026-12-17"})
    assert [x[0] for x in p.sin_escuchar] == [("3", "4")]
    assert p.solo_cdj[0][2] == "pen_2026-12-17"
    assert p.revisar[0][0] == ("1", "2") and p.medidos == 1


def test_pares_del_cdj_solo_cuenta_los_seguidos(tmp_path):
    tanda = {"historias": [{"temas": [{"pos": 1, "content_id": "1"}, {"pos": 2, "content_id": "2"},
                                      {"pos": 4, "content_id": "4"}]}]}
    (tmp_path / "pen_2026-12-17.json").write_text(json.dumps(tanda), encoding="utf-8")
    assert R.pares_del_cdj(tmp_path) == {("1", "2"): "pen_2026-12-17"}


# --- textos de la receta y del arbol

def test_opciones_contra_el_tema_por_el_que_se_ofrecieron():
    receta = {"tracks": [_t("A", "Uno"), _t("B", "Dos"), _t("C", "Tres")],
              "_opciones": {"lugares": [{"lugar": 2, "ids": ["o1"]}, {"lugar": 3, "ids": ["o2"]}]}}
    ofrecidas = {"ofrecidos": [{"set": "168", "content_id": "o1", "lugar": 2, "en_lugar_de": "B", "titulo": "X"},
                               {"set": "168", "content_id": "o2", "lugar": 3, "en_lugar_de": "B", "titulo": "Y"}]}
    [h] = R.revisar_opciones("168", receta, ofrecidas)
    assert h.startswith("#3: Y") and "Tres" in h


def test_una_rama_con_un_tema_que_no_esta_en_ninguna_receta():
    recetas = {"168": {"tracks": [_t("A"), _t("B")]}}
    arbol = {"ramas": [{"clave": "2B", "tracks": [_t("A"), _t("W", "Worlds Apart")]}]}
    [h] = R.ramas_fuera_de_las_recetas(_fuentes(recetas, arbol))
    assert "rama 2B" in h and "Worlds Apart" in h


def test_secciones_vigentes_saltea_la_historia_de_la_hoja():
    md = "# Arbol\n> Al 17/12\n## Lo último (17/12)\nhoy\n## Antes (17/12, 2)\nx\n## La v22 (17/12)\ny\n" \
         "## Lo que escuchaste antes\nz\n## Los puentes\np\n"
    assert [t for t, _ in R.secciones_vigentes(md)] == ["encabezado", "Lo último (17/12)", "Los puentes"]


def test_entrada_de_bitacora_es_la_mas_nueva_que_nombra_el_set_en_el_titulo():
    md = "# B\n## 2026-12-17 (9) — Energia\n`duracion_set.py 168` da 2h11\n" \
         "## 2026-12-17 (7) — 168 v24 en Rekordbox\ncuerpo\n## 2026-12-17 (6) — 168 v24 sale Earthrise\nx\n"
    assert R.entrada_de_bitacora(md, "168")[0] == "2026-12-17 (7) — 168 v24 en Rekordbox"
    assert R.entrada_de_bitacora(md, "170") is None


def test_titulos_juzgados_por_el_dj_en_el_set():
    energia = {"1": {"title": "Sun Will Rise (Original Mix)", "nota_168": "es afro el Groove"},
               "2": {"title": "Otro", "nota_150": "x"}}
    assert R.titulos_juzgados(energia, ["168", "169"]) == {"Sun Will Rise (Original Mix)"}


def test_el_nombre_contra_la_mezcla_medida():
    cat = R.T.Catalogo({}, frozenset(), {}, {}, {}, {"168": 7885.8}.get)
    assert R.revisar_nombre("168", {"name": "168. NAVIDAD 2026 \u2014 2h11"}, cat) == []
    [h] = R.revisar_nombre("168", {"name": "168. NAVIDAD 2026 \u2014 2h17"}, cat)
    assert "2h17" in h and "2h11" in h


def test_el_nombre_redondeado_al_cuarto_de_hora_no_frena():
    # 2h11 medidos: duracion_set --escribir pone 2h15; 1h58 pone 2h, sin minutos
    cat = R.T.Catalogo({}, frozenset(), {}, {}, {}, {"168": 7885.8, "169": 7090.0}.get)
    assert R.revisar_nombre("168", {"name": "168. NAVIDAD 2026 \u2014 2h15"}, cat) == []
    assert R.revisar_nombre("169", {"name": "169. Otro \u2014 2h \u2014 2026-12-18"}, cat) == []
    [h] = R.revisar_nombre("168", {"name": "168. NAVIDAD 2026 \u2014 2h"}, cat)
    assert "2h11" in h


# --- pasar_a_rekordbox corta con el informe

def test_pasar_corre_revisar_con_los_mismos_sets_y_sin_ids():
    cmd = P.comando_revisar(["168", "169"], "navidad", {"168"})
    assert Path(cmd[1]).name == "revisar_set.py"
    assert cmd[2:] == ["168", "169", "--arbol", "navidad", "--pool", "168", "--sin-ids"]
    assert P.comando_revisar(["170"], None, set())[2:] == ["170", "--sin-ids"]


@pytest.mark.parametrize("codigo,forzar,corta", [(0, False, False), (1, False, True), (1, True, False),
                                                 (2, False, True)])
def test_pasar_corta_si_revisar_encuentra_algo_salvo_forzar(monkeypatch, capsys, codigo, forzar, corta):
    monkeypatch.setattr(P.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, codigo, "2 HALLAZGOS", "Traceback"))
    if corta:
        with pytest.raises(SystemExit) as e:
            P.correr_revisar(["168"], "navidad", {"168"}, forzar)
        assert "CORTA" in str(e.value) and "--forzar" in str(e.value)
    else:
        P.correr_revisar(["168"], "navidad", {"168"}, forzar)
    assert "2 HALLAZGOS" in capsys.readouterr().out


# --- contra commits reales (solo git, sin la base)

def _textos_en(commit: str) -> list[str]:
    lector = R.Lector(commit=commit)
    f = R.cargar(lector, ["168", "169"], "navidad", ["168"])
    rels = [f"data/set_targets/set_{n}.json" for n in (*f.recetas, *f.fuentes)] + ["data/arboles/navidad.json"]
    historicos = lector.titulos_historicos(rels) | R.titulos_juzgados(lector.json("data/energia_percibida.json"),
                                                                      f.recetas)
    cat = R.catalogo(f, historicos, lambda _n: None)       # sin medir duraciones: no abre la base
    return R.revisar_textos(f, cat) + R.revisar_bitacora(f, cat)


@pytest.mark.integration
def test_e900d7b_ve_lo_que_vio_el_revisor():
    textos = _textos_en("e900d7b")
    assert any("como_se_lee" in t and "Worlds Apart" in t for t in textos)
    assert any("navidad_arbol.md (encabezado)" in t and "v17" in t for t in textos)
    assert any("rama 2B: Worlds Apart" in t for t in textos)
    assert not any("_nota" in t for t in textos)              # la _nota de la v18 hablaba del pasado


@pytest.mark.integration
def test_e92fc7d_solo_lo_que_estaba_viejo_de_verdad():
    textos = _textos_en("e92fc7d")
    assert len(textos) == 6, textos
    assert all(t.startswith("navidad.json") for t in textos)
    assert any("rama 3B rol" in t and "Sun Will Rise" in t for t in textos)
    assert any("rama 4B rol: dice 168 #15-#23" in t for t in textos)


# --- los cruces del pool: aviso, salvo en un lugar que cambio desde el ultimo render

def test_un_lugar_cambio_si_su_pase_de_entrada_o_salida_no_se_escucho():
    ids = ["a", "b", "M", "c", "d"]                 # M entro entre b y c; b>M y M>c sin render
    escuchados = {("a", "b"), ("c", "d")}
    assert R.lugares_cambiados_desde_render(ids, escuchados) == {2, 3, 4}
    assert R.lugares_cambiados_desde_render(ids, escuchados | {("b", "M"), ("M", "c")}) == set()


def test_cruce_de_lee_la_etiqueta_que_escribe_el_pool():
    assert R.cruce_de(R._etiqueta_cruce("168", 12, 13)) == ("168", 13)
    assert R.cruce_de("168 #1>#2") is None and R.cruce_de("camino del pool 168 (1>2)") is None


def test_clasificar_deja_los_cruces_quietos_como_aviso():
    pares = {("a", "p"): ["cruce pool 168 1 en el #2"],                     # lugar quieto: aviso
             ("q", "c"): ["cruce pool 168 2 en el #3"],                     # lugar que cambio: corta
             ("p", "b"): ["cruce pool 168 1 en el #2", "168 #4>#5"],        # tambien es del set: corta
             ("x", "y"): ["camino del pool 168 (1>2)"]}                     # camino del pool: corta
    p = R.clasificar(pares, {}, {}, cambiados={("168", 3)})
    assert [par for par, _ in p.cruces_aviso] == [("a", "p")]
    assert sorted(par for par, _ in p.sin_escuchar) == [("p", "b"), ("q", "c"), ("x", "y")]
    sin_cambiados = R.clasificar(pares, {}, {})                               # como antes: todos cortan
    assert len(sin_cambiados.sin_escuchar) == 4 and sin_cambiados.cruces_aviso == []


def test_revisar_cuenta_solo_lo_que_corta(monkeypatch, capsys):
    receta = {"tracks": [_t(c, c.upper()) for c in "abc"], "_nota": "v2 (x)",
              "_pool": {"paralelo": 3, "tracks": [_t("pa", "PA"), _t("pb", "PB"), _t("pc", "PC")]}}
    f = _fuentes({"168": receta}, pools={"168"}, bitacora="## 2026-12-18 168 v2\n")
    medidas = [{"sale": s, "entra": e, "render": "r", "fecha": "2026-12-18", "ok": True}
               for s, e in (("a", "b"), ("b", "c"), ("pa", "pb"), ("pb", "pc"))]
    monkeypatch.setattr(R.registro, "leer", lambda: medidas)
    monkeypatch.setattr(R, "pares_del_cdj", lambda: {})
    monkeypatch.setattr(R, "_base_del_pool", lambda *a: None)
    monkeypatch.setattr(R, "revisar_textos", lambda *a: [])
    monkeypatch.setattr(R, "revisar_bitacora", lambda *a: [])
    lector = R.Lector()
    monkeypatch.setattr(lector, "titulos_historicos", lambda rels: set())
    assert R.revisar(f, lector, con_ids=False) == 0
    salida = capsys.readouterr().out
    assert "aviso, no corta): 4" in salida and "NADA QUE ARREGLAR" in salida
