"""Las piezas del ciclo de cambio de tema que salieron de la carpeta temporal el 2026-12-16:
juez de los pros, parecido por stems, corte por bombo y cambiar_tema."""
import json
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

from cambiar_tema import escribir, menciones, ofrecido, reemplazar  # noqa: E402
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


def test_escribir_respeta_la_sangria(tmp_path):
    for sangria in (1, 2):
        p = tmp_path / f"s{sangria}.json"
        p.write_text(json.dumps({"a": 1}, indent=sangria) + "\n", encoding="utf-8")
        escribir(p, {"a": 2, "b": "ñ"})
        assert p.read_text(encoding="utf-8") == json.dumps({"a": 2, "b": "ñ"}, indent=sangria, ensure_ascii=False) + "\n"


# --- opciones_spotify

from opciones_spotify import descripcion, numeros_de_sets, pasada  # noqa: E402


def test_opcion_pasada_si_el_lugar_cambio_sin_elegirla():
    reg = {"ofrecidos": [{"set": "168", "lugar": 8, "content_id": "5", "elegido": False, "en_lugar_de": "1"}]}
    assert pasada(reg, "168", 8, "5", actual="2")          # el #8 cambio de 1 a 2: la paso
    assert pasada(reg, "168", 8, "5", actual="1") is None  # sigue el mismo: la opcion sigue en pie


def test_opcion_elegida_nunca_queda_pasada():
    reg = {"ofrecidos": [{"set": "168", "lugar": 8, "content_id": "5", "elegido": True, "en_lugar_de": "1"}]}
    assert pasada(reg, "168", 8, "5", actual="2") is None


def test_numeros_de_sets_sin_repetidos_ni_los_de_ahora():
    donde = ["131. Prime Time · Nuevo — 2h — 2026-09-20", "set 131", "set 168", "set 43"]
    assert numeros_de_sets(donde, {"168", "169"}) == ["43", "131"]


def test_descripcion():
    txt = descripcion("168", "v21", [(1, 3, 12, "Inferno"), (4, 4, 15, "Evo")], {"The Landing": ["45"]})
    assert txt == ("Opciones del 168 v21. 1-3: en lugar de Inferno (#12). 4: en lugar de Evo (#15). "
                   "Ya en sets tuyos: The Landing (45).")
