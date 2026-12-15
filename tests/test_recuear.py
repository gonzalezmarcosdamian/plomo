# -*- coding: utf-8 -*-
"""Que temas recuea recuear.py cuando lee la receta y no Rekordbox."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from recuear import ids_de_receta  # noqa: E402


@pytest.mark.unit
def test_la_receta_con_su_pool_sin_repetir_y_en_orden(tmp_path):
    receta = {"tracks": [{"content_id": "1"}, {"content_id": 2}],
              "_pool": {"tracks": [{"content_id": "3"}, {"content_id": "1"}]}}
    (tmp_path / "set_168.json").write_text(json.dumps(receta), encoding="utf-8")
    assert ids_de_receta("168", carpeta=tmp_path) == ["1", "2"]
    assert ids_de_receta("168", con_pool=True, carpeta=tmp_path) == ["1", "2", "3"]


@pytest.mark.unit
def test_sin_pool_en_la_receta(tmp_path):
    (tmp_path / "set_1.json").write_text(json.dumps({"tracks": [{"content_id": "9"}]}), encoding="utf-8")
    assert ids_de_receta("1", con_pool=True, carpeta=tmp_path) == ["9"]


@pytest.mark.unit
def test_los_que_no_estan_en_rekordbox_se_separan(tmp_path):
    receta = {"tracks": [{"content_id": "1"}, {"content_id": "muzpa:77"}, {"content_id": "2"}]}
    (tmp_path / "set_5.json").write_text(json.dumps(receta), encoding="utf-8")
    assert ids_de_receta("5", carpeta=tmp_path) == ["1", "2"]
    assert ids_de_receta("5", carpeta=tmp_path, sin_importar=True) == ["muzpa:77"]
