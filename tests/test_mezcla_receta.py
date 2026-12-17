# -*- coding: utf-8 -*-
"""mezclar.py N --receta mezcla la receta aunque exista la lista de Rekordbox.

leer_set prefiere Rekordbox, y si la receta cambio despues de pasarla, --plan daba la duracion
de la version vieja (el nombre del 168 se calculaba armando un JSON a mano por eso).
"""
import json

import pytest

import plomo.mezcla as M


@pytest.fixture
def sin_db(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(M, "_abrir_db", lambda: "con")
    monkeypatch.setattr(M, "_tema", lambda con, cid: f"tema {cid}")


@pytest.mark.unit
def test_lee_los_temas_de_la_receta_en_orden(tmp_path, monkeypatch, sin_db):
    receta = {"name": "168. NAVIDAD 2026 — 2h11",
              "tracks": [{"content_id": "3"}, {"content_id": 1}, {"content_id": "2"}]}
    (tmp_path / "set_168.json").write_text(json.dumps(receta, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(M, "TARGETS", tmp_path)
    assert M.leer_receta("168") == ["tema 3", "tema 1", "tema 2"]


@pytest.mark.unit
def test_sin_receta_corta_con_el_nombre_del_archivo(tmp_path, monkeypatch, sin_db):
    monkeypatch.setattr(M, "TARGETS", tmp_path)
    with pytest.raises(SystemExit, match="set_999.json"):
        M.leer_receta("999")


@pytest.mark.unit
def test_un_id_provisorio_corta_antes_de_abrir_la_base(tmp_path, monkeypatch, sin_db):
    # lo bajado de Muzpa vive como muzpa:NNN hasta importarse: no tiene audio medido ni grilla
    receta = {"tracks": [{"content_id": "1"}, {"content_id": "muzpa:55"}]}
    (tmp_path / "set_170.json").write_text(json.dumps(receta), encoding="utf-8")
    monkeypatch.setattr(M, "TARGETS", tmp_path)
    with pytest.raises(SystemExit, match="muzpa:55"):
        M.leer_receta("170")
