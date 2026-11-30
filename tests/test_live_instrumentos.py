"""live_instrumentos: el pulso 0 de las tomas sale del rim de la Marca, y las notas de una pista se recortan y corren."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import live_instrumentos as LI  # noqa: E402


def test_el_inicio_es_el_ataque_del_rim_aunque_haya_ruido_de_fondo(tmp_path):
    sr = 8000
    x = np.random.default_rng(1).normal(0, 1e-4, (sr * 2, 2)).astype(np.float32)
    x[int(0.731 * sr): int(0.731 * sr) + 200] += 0.5
    sf.write(tmp_path / "Marca.wav", x, sr)
    assert abs(LI.inicio_marca(tmp_path / "Marca.wav") - 0.731) < 1 / sr * 2


def test_las_notas_de_una_ventana_arrancan_en_cero():
    arreglo = {"bpm": 122, "pistas": {"bajo": {"notas": [[0.0, 1, 36, 100], [656.5, 0.5, 34, 90], [700.0, 1, 36, 90]]}}}
    notas = LI.notas_pista(arreglo, "bajo", desde_c=164, compases=8)
    assert notas == [(0.5, 0.5, 34, 90)]
    assert len(LI.notas_pista(arreglo, "bajo")) == 3
