"""scripts/entrenar_criterio.py (2026-12-18): los objetivos de los pros se miden sobre posiciones
CONSECUTIVAS con los dos temas en la biblioteca, y el salto de groove sale de los setlists, no del
campo `referencia_salto_mediano` del indice (que perfilar_gusto llena con la tolerancia, 1.25)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import entrenar_criterio as E  # noqa: E402

BIBLIOTECA = {"A": {"id": "1"}, "B": {"id": "2"}, "C": {"id": "3"}, "D": {"id": "4"}, "E": {"id": "5"}}


def buscar(t: dict) -> dict | None:
    return BIBLIOTECA.get(t["title"])


def _t(pos: int, titulo: str, es_id: bool = False) -> dict:
    return {"pos": pos, "artist": "x", "title": titulo, "es_id": es_id}


@pytest.mark.unit
class TestTramos:
    def test_un_tema_fuera_de_la_biblioteca_corta_el_tramo(self) -> None:
        # antes se lo salteaba y A quedaba emparejado con C, que no eran vecinos
        tracks = [_t(1, "A"), _t(2, "B"), _t(3, "AJENO"), _t(4, "C"), _t(5, "D"), _t(6, "E")]
        tramos = E.tramos_en_biblioteca(tracks, buscar)
        assert [[t["title"] for t, _ in tr] for tr in tramos] == [["A", "B"], ["C", "D", "E"]]

    def test_un_hueco_del_setlist_corta_el_tramo(self) -> None:
        tracks = [_t(1, "A"), _t(2, "B"), _t(4, "C"), _t(5, "D")]
        assert [len(tr) for tr in E.tramos_en_biblioteca(tracks, buscar)] == [2, 2]

    def test_un_id_sin_identificar_corta_el_tramo(self) -> None:
        tracks = [_t(1, "A"), _t(2, "A", es_id=True), _t(3, "B"), _t(4, "C")]
        assert [len(tr) for tr in E.tramos_en_biblioteca(tracks, buscar)] == [2]

    def test_cada_tema_viene_con_el_de_la_biblioteca(self) -> None:
        (tramo,) = E.tramos_en_biblioteca([_t(1, "A"), _t(2, "B")], buscar)
        assert [p["id"] for _, p in tramo] == ["1", "2"]


@pytest.mark.unit
class TestObjetivoGroove:
    def test_el_salto_de_groove_sale_de_los_pares_del_setlist(self, tmp_path, monkeypatch) -> None:
        import json
        import refrescar_energia_setlists as RE
        carpeta = tmp_path / "data" / "setlists"
        carpeta.mkdir(parents=True)
        tracks = [_t(1, "A"), _t(2, "B"), _t(3, "C")]
        (carpeta / "x.json").write_text(json.dumps({"orden_confiable": True, "tracks": tracks}), encoding="utf-8")
        biblioteca = {"A": {"id": "1", "energy": 5.0, "bpm": 122.0, "key": "8A"},
                      "B": {"id": "2", "energy": 6.0, "bpm": 122.0, "key": "8A"},
                      "C": {"id": "3", "energy": 6.5, "bpm": 123.0, "key": "9A"}}
        monkeypatch.setattr(E, "RAIZ", tmp_path)
        monkeypatch.setattr(RE, "buscador_biblioteca", lambda: lambda t: biblioteca.get(t["title"]))
        # el indice dice 99 en el campo viejo: si el objetivo lo leyera, saldria 99
        monkeypatch.setattr(E.S, "_GROOVE", {"referencia_salto_mediano": 99.0,
                                             "tracks": {"1": [10, 50], "2": [12, 50], "3": [16, 60]}})
        monkeypatch.setattr(E.S, "_GR_SD", [2.0, 10.0])
        obj = E.objetivos()
        # saltos: (12-10)/2 = 1.0 y (16-12)/2 + (60-50)/10 = 3.0 -> mediana 2.0
        assert obj["salto_groove"] == pytest.approx(2.0)
        assert obj["paso_energia"] == pytest.approx(0.75) and obj["_n_tramos_groove"] == 1
