from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import fidelidad_forma as ff  # noqa: E402


def test_sumar_curvas_suma_potencias():
    a = np.array([-10.0, -70.0])
    b = np.array([-10.0, -20.0])
    s = ff.sumar(a, b)
    assert abs(s[0] - (-10.0 + 10 * np.log10(2))) < 1e-6
    assert abs(s[1] - (-20.0)) < 0.01


def test_las_voces_se_comparan_contra_las_voces_del_real_y_juntas():
    """2026-11-29: las voces propias iban por el bus melodico y las del real son otro stem de
    Demucs; la correlacion melodica daba 0 porque comparaba cosas distintas."""
    plano = np.array([-6.0, -6.0, -6.0, -6.0])
    voz = np.array([-70.0, 0.0, -70.0, 0.0])
    real = {"drums": plano, "bass": plano, "other": plano, "vocals": voz}
    propio = {"bateria": plano, "bajo": plano, "melodico": plano, "voces": voz}
    r = ff.comparar(real, propio)
    assert r["voces"]["correlacion"] == 1.0
    assert "melodico+voces" in r
    assert r["melodico+voces"]["desvio_db"] == 0.0


def test_sin_stem_de_voces_compara_lo_de_siempre():
    plano = np.array([-6.0, -5.0, -6.0])
    real = {"drums": plano, "bass": plano, "other": plano}
    propio = {"bateria": plano, "bajo": plano, "melodico": plano}
    assert set(ff.comparar(real, propio)) == {"bateria", "bajo", "melodico"}
