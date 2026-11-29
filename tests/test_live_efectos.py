"""live_efectos.alinear: la toma de Live arranca tarde (cuantizacion de la escena) y se alinea por correlacion."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import live_efectos  # noqa: E402


def test_la_toma_corrida_queda_alineada_y_del_largo_de_la_referencia():
    sr = 8000
    rng = np.random.default_rng(3)
    ref = rng.standard_normal((2, 30 * sr)).astype(np.float32)
    corrimiento = int(1.37 * sr)
    toma = np.concatenate([np.zeros((2, corrimiento), np.float32), 0.8 * ref, np.zeros((2, sr), np.float32)], axis=1)
    alineada = live_efectos.alinear(toma, ref, sr)
    assert alineada.shape == ref.shape
    assert np.allclose(alineada, 0.8 * ref, atol=1e-5)
