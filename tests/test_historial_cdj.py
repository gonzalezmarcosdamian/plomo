# -*- coding: utf-8 -*-
"""El historial del CDJ cruzado con la compu: que tema es, de que set salio y que se salteo."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from historial_cdj import (EnCompu, amplia, armar_historia, cruzar, huella, indexar,  # noqa: E402
                           salteados, set_de_referencia, ya_guardadas)
from plomo.pen import Tema  # noqa: E402

COMPU = [
    EnCompu("1", "Fogbows", "Maze 28", "Maze 28 - Fogbows [Balkan Connection].mp3"),
    EnCompu("2", "Aura (Original Mix)", "Kamilo Sanclemente", "Kamilo Sanclemente - Aura (Original Mix) [Sud].mp3"),
    EnCompu("3", "Aura (Original Mix)", "Kamilo Sanclemente", "Kamilo Sanclemente - Aura (Original Mix) [Mov].mp3"),
    EnCompu("4", "Impossible (Extended Mix)", "Nanda", "Nanda - Impossible (Extended Mix).mp3"),
    EnCompu("5", "Love It (Original Mix)", "D-Nox, Elan Myles", "D-Nox, Elan Myles - Love It (Original Mix).mp3"),
]
INDICE = indexar(COMPU)


def tema(titulo: str, artista: str, ruta: str = "/Contents/x/y/z.mp3") -> Tema:
    return Tema(0, titulo, artista, ruta)


@pytest.mark.unit
class TestCruzar:
    def test_un_candidato(self):
        assert cruzar(tema("Fogbows", "Maze 28"), *INDICE).content_id == "1"

    def test_dos_candidatos_desempata_el_archivo_recortado(self):
        recortado = "/Contents/K/A/Kamilo Sanclemente - Aura (Original Mix) [Mo.mp3"
        t = tema("Aura (Original Mix)", "Kamilo Sanclemente", recortado)
        assert cruzar(t, *INDICE).content_id == "3"

    def test_dos_candidatos_sin_desempate_queda_ambiguo(self):
        c = cruzar(tema("Aura (Original Mix)", "Kamilo Sanclemente"), *INDICE)
        assert c.content_id is None and c.ambiguo == ("2", "3")

    def test_otro_artista_cae_al_titulo_si_el_archivo_lo_confirma(self):
        t = tema("Fogbows", "Maze28 & Friends", "/Contents/M/F/Maze 28 - Fogbows [Balkan.mp3")
        assert cruzar(t, *INDICE).content_id == "1"

    def test_solo_el_titulo_sin_el_archivo_queda_ambiguo(self):
        # otro artista con un tema del mismo nombre: no es este
        c = cruzar(tema("Fogbows", "Otro Artista", "/Contents/O/F/Otro Artista - Fogbows.mp3"), *INDICE)
        assert c.content_id is None and c.ambiguo == ("1",)

    def test_no_esta(self):
        c = cruzar(tema("Nada", "Nadie"), *INDICE)
        assert c.content_id is None and c.ambiguo is None


SETS = {
    "100": ("165. NAVIDAD 2026 · Progressive bien arriba — 1h50", ["1", "9"]),
    "200": ("168. NAVIDAD 2026 — 1h57", ["7", "1", "4", "5"]),
    "300": ("169. 168 x 150", ["1", "4", "5"]),
}


@pytest.mark.unit
class TestSet:
    def test_el_que_mas_comparte(self):
        assert set_de_referencia(["1", "4", "5"], SETS) == "300"   # empate 200/300: el mas nuevo

    def test_sin_temas_cruzados_no_hay_set(self):
        assert set_de_referencia([None, None], SETS) is None

    def test_salteados_dentro_del_tramo(self):
        assert salteados([4, 5, 6, 7, 8, 10]) == [9]
        assert salteados([None, 3, 1]) == [2]
        assert salteados([None]) == []


@pytest.mark.unit
def test_armar_historia_marca_el_salteado():
    temas = [tema("Fogbows", "Maze 28"), tema("Love It (Original Mix)", "D-Nox, Elan Myles")]
    sets = {"200": SETS["200"]}
    h = armar_historia("HISTORY 001", temas, *INDICE, sets, {c.id: c.titulo for c in COMPU})
    assert [t["pos_en_set"] for t in h["temas"]] == [2, 4]
    assert h["set"]["salteados"] == [{"pos": 3, "title": "Impossible (Extended Mix)"}]


@pytest.mark.unit
def test_una_tanda_ya_guardada_se_reconoce(tmp_path):
    h = {"nombre_en_pen": "HISTORY 001",
         "temas": [{"title": "Fogbows", "content_id": "1"}, {"title": "Aura", "content_id": None}]}
    (tmp_path / "pen_2026-12-15.json").write_text(json.dumps({"historias": [h]}), encoding="utf-8")
    assert huella(h) in ya_guardadas(tmp_path)


@pytest.mark.unit
def test_la_huella_no_depende_del_cruce_con_la_compu():
    a = {"temas": [{"title": "Fogbows", "content_id": "1"}, {"title": "Aura", "content_id": None}]}
    b = {"temas": [{"title": "Fogbows", "content_id": "77"}, {"title": "Aura", "content_id": "2"}]}
    assert huella(a) == huella(b)


@pytest.mark.unit
def test_una_tanda_que_el_cdj_alargo_se_marca():
    vistas = {huella({"temas": [{"title": "Fogbows"}, {"title": "Aura"}]})}
    assert amplia(huella({"temas": [{"title": "Fogbows"}, {"title": "Aura"}, {"title": "Love It"}]}), vistas)
    assert not amplia(huella({"temas": [{"title": "Fogbows"}, {"title": "Aura"}]}), vistas)
