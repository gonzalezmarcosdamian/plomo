"""plomo.pases: el registro de los pases que midio un render (lo escribe mezclar.py, lo lee revisar_set)."""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from plomo import pases  # noqa: E402

CHEQUEO = {"cambio": "1->2", "minuto": "5:59", "flameo_ms": 0.0, "ventanas_ms": [0, 0, 0], "empujon_ms": 0.0,
           "pozo_db": -6.8, "doble_bajo_db": -1.7, "ok": True, "salto_db": 1.4, "blend_db": 1.3}


def test_de_render_anota_lo_que_mide_mezclar_por_content_id():
    temas = [("142248341", "Emi Galvan - Empathy"), ("205860895", "Drunken Kong - Future Heights")]
    [e] = pases.de_render(temas, [CHEQUEO], pases.RAIZ / "postproduction" / "mixes" / "x_mix.json", "2026-12-18")
    assert (e["sale"], e["entra"]) == ("142248341", "205860895")
    assert (e["golpe_ms"], e["volumen_db"], e["pozo_db"], e["ok"]) == (0.0, 1.4, -6.8, True)
    assert e["render"] == "postproduction/mixes/x_mix.json"      # relativa al repo, con barras
    assert "por_nombre" not in e


def test_de_render_no_anota_un_archivo_suelto_sin_id_numerico():
    # mezclar_lista con un tema sin importar: al importarse cambia el id y la entrada no serviria
    temas = [("x", "A - suelto"), ("205860895", "B - importado")]
    assert pases.de_render(temas, [CHEQUEO], "r.json", "2026-12-18") == []


def test_un_nan_queda_como_null_para_que_el_json_sea_estricto():
    [e] = pases.de_render([("1", "a"), ("2", "b")], [{**CHEQUEO, "salto_db": math.nan}], "r.json", "2026-12-18")
    assert e["volumen_db"] is None
    json.loads(pases.volcar([e]), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))


def test_de_informe_resuelve_los_nombres_de_un_json_viejo():
    informe = {"plan": [{"tema": "A - Uno"}, {"tema": "B - Dos"}, {"tema": "C - Tres"}],
               "transiciones": [{**CHEQUEO, "cambio": "2->3"}]}
    ids = {"B - Dos": ["20", "21"], "C - Tres": ["30"]}
    entradas, sin_id = pases.de_informe(informe, lambda n: ids.get(n, []), "r.json", "2026-11-28")
    # el mismo tema importado dos veces: se anotan los dos ids
    assert [(e["sale"], e["entra"]) for e in entradas] == [("20", "30"), ("21", "30")]
    assert all(e["por_nombre"] for e in entradas) and sin_id == []


def test_de_informe_dice_que_nombres_no_encontro():
    informe = {"plan": [{"tema": "A - Uno"}, {"tema": "B - Dos"}], "transiciones": [CHEQUEO]}
    entradas, sin_id = pases.de_informe(informe, lambda n: ["1"] if n == "A - Uno" else [], "r.json", "x")
    assert entradas == [] and sin_id == ["B - Dos"]


def test_volver_a_correr_un_render_pisa_su_medida_y_no_la_duplica():
    vieja = pases.entrada("1", "2", "a", "b", CHEQUEO, "r.json", "2026-12-17")
    nueva = pases.entrada("1", "2", "a", "b", {**CHEQUEO, "salto_db": 0.2}, "r.json", "2026-12-18")
    otra = pases.entrada("1", "2", "a", "b", CHEQUEO, "otro.json", "2026-12-18")
    todas, n = pases.juntar([vieja], [nueva, otra])
    assert n == 1 and len(todas) == 2
    assert todas[0]["volumen_db"] == 0.2


def test_anotar_escribe_relee_y_es_idempotente(tmp_path):
    ruta = tmp_path / "medidas" / "pases.json"
    e = pases.entrada("1", "2", "a", "b", CHEQUEO, "r.json", "2026-12-18")
    assert pases.anotar([e], ruta) == 1
    assert pases.anotar([e], ruta) == 0
    assert pases.leer(ruta) == [e]
    texto = ruta.read_text(encoding="utf-8")
    assert texto.count('"sale"') == 1 and len(texto.splitlines()) == 6      # un pase por renglon
    assert not list(ruta.parent.glob("*.tmp"))


def test_leer_sin_registro_da_vacio(tmp_path):
    assert pases.leer(tmp_path / "no_esta.json") == []


def test_ultimo_por_par_se_queda_con_la_medida_mas_nueva():
    a = pases.entrada("1", "2", "a", "b", {**CHEQUEO, "ok": False}, "viejo.json", "2026-11-28")
    b = pases.entrada("1", "2", "a", "b", CHEQUEO, "nuevo.json", "2026-12-18")
    assert pases.ultimo_por_par([b, a])[("1", "2")]["render"] == "nuevo.json"
