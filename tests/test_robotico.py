"""La medida de robotico (scripts/robotico.py): un loop teselado son todos clones; compases distintos, no."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import robotico  # noqa: E402

SR = robotico.SR
COMPAS = 4 * 60 / 122


def _tema(tmp_path: Path, igual: bool) -> Path:
    rng = np.random.default_rng(0)
    n = int(COMPAS * SR)
    t = np.arange(n) / SR
    def compas(semilla: int) -> np.ndarray:
        r = np.random.default_rng(semilla)
        golpes = np.zeros(n)
        for k in range(16):
            i = int(k * n / 16)
            golpes[i:i + 400] += r.uniform(0.2, 1.0) * np.exp(-np.arange(400) / 60) * r.standard_normal(400)
        return golpes + 0.3 * np.sin(2 * np.pi * r.uniform(80, 800) * t)
    y = np.concatenate([compas(1 if igual else s) for s in range(40)]) + 0.001 * rng.standard_normal(40 * n)
    ruta = tmp_path / ("igual.wav" if igual else "distinto.wav")
    sf.write(ruta, y.astype(np.float32), SR)
    return ruta


def test_un_loop_teselado_son_todos_clones(tmp_path):
    r = robotico.medir(str(_tema(tmp_path, True)), 122.0, 0.0)
    assert r["clones_%"] > 90 and r["repeticion16"] > 0.98


def test_compases_distintos_no_son_clones(tmp_path):
    r = robotico.medir(str(_tema(tmp_path, False)), 122.0, 0.0)
    assert r["clones_%"] < 20
