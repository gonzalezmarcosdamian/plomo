"""Tests de scripts/fuga_demucs.py con mezclas conocidas: sin Demucs y sin plugins."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import fuga_demucs as fd  # noqa: E402

SR = 22050
N = SR * 3


def _buses() -> dict[str, np.ndarray]:
    t = np.arange(N) / SR
    rng = np.random.default_rng(0)
    grave = 0.5 * np.sin(2 * np.pi * 55 * t) * (1 + 0.5 * np.sin(2 * np.pi * 2 * t))
    agudo = rng.normal(0, 0.1, N) * (np.sin(2 * np.pi * 4 * t) > 0)
    return {"bajo": grave, "melodico": agudo}


class TestMatriz:
    def test_reparte_cada_bus_en_los_stems_que_lo_recibieron(self):
        b = _buses()
        stems = {"bass": 0.9 * b["bajo"], "other": 0.1 * b["bajo"] + b["melodico"],
                 "drums": np.zeros(N)}
        m = fd.matriz_fuga(b, stems, SR, {"30-100": (30, 100), "1k-6k": (1000, 6000)})
        assert m["bajo"]["30-100"]["bass"] == pytest.approx(90, abs=3)
        assert m["bajo"]["30-100"]["other"] == pytest.approx(10, abs=3)
        assert m["melodico"]["1k-6k"]["other"] > 95

    def test_un_bus_sin_energia_en_la_banda_queda_vacio(self):
        b = _buses()
        stems = {"bass": b["bajo"], "other": b["melodico"]}
        m = fd.matriz_fuga(b, stems, SR, {"1k-6k": (1000, 6000)})
        assert m["bajo"]["1k-6k"] == {}

    def test_los_porcentajes_de_un_bus_suman_cien(self):
        b = _buses()
        stems = {"bass": 0.6 * b["bajo"], "other": 0.3 * b["bajo"] + b["melodico"], "drums": 0.1 * b["bajo"]}
        fila = fd.matriz_fuga(b, stems, SR, {"30-100": (30, 100)})["bajo"]["30-100"]
        assert sum(fila.values()) == pytest.approx(100, abs=0.5)
        assert fila["drums"] == pytest.approx(10, abs=3)


class TestCarpeta:
    def test_elige_la_carpeta_de_la_etiqueta_y_no_la_de_otra_que_empieza_igual(self, tmp_path):
        for nombre in ("v0_0_35_111", "v0_textura_0_35_222", "rama_a_0_35_333"):
            (tmp_path / nombre).mkdir()
        assert fd.carpeta_demucs("v0", tmp_path).name == "v0_0_35_111"

    def test_sin_carpeta_es_un_error_claro(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            fd.carpeta_demucs("nada", tmp_path)
