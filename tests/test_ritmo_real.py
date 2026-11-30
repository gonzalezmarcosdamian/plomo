"""ritmo_real: encuentra los golpes en su semicorchea y detecta una grilla corrida."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ritmo_real as R  # noqa: E402

SR, BPM = 22050, 120.0
S16 = 60 / BPM / 4


def _tren(posiciones: list[int], compases: int, grilla: float) -> np.ndarray:
    """Clicks graves en las semicorcheas dadas de cada compas."""
    y = np.zeros(int((grilla + compases * 16 * S16 + 1) * SR))
    n = int(0.03 * SR)
    golpe = np.sin(2 * np.pi * 60 * np.arange(n) / SR) * np.exp(-np.arange(n) / (0.01 * SR))
    for c in range(compases):
        for k in posiciones:
            i = int((grilla + (16 * c + k) * S16) * SR)
            y[i: i + n] += golpe
    return y


def _matriz(y: np.ndarray, grilla: float, compases: int) -> np.ndarray:
    env, fr = R.envolvente_ataque(R.filtrar(y, SR, 0, 400), SR)
    return R.matriz(env, fr, grilla, BPM, 0, compases)


def test_los_golpes_caen_en_su_semicorchea():
    patron = [1, 3, 6, 9, 11, 14]
    m = _matriz(_tren(patron, 4, 0.2), 0.2, 4)
    g = R.golpes(m)
    assert all(list(np.flatnonzero(f)) == patron for f in g)


def test_mide_cuanto_empuja_cada_golpe():
    grilla = 0.2
    y = _tren([2, 6, 10, 14], 4, grilla + 0.012)          # los contratiempos 12 ms tarde
    env, fr = R.envolvente_ataque(R.filtrar(y, SR, 0, 400), SR)
    d = R.desvios_ms(env, fr, grilla, BPM, 0, 4)
    assert abs(float(np.median(d[:, [2, 6, 10, 14]])) - 12) < 6


def test_la_grilla_corrida_no_pasa_la_verificacion():
    bombo = _tren([0, 4, 8, 12], 4, 0.2)
    assert R.grilla_valida(_matriz(bombo, 0.2, 4))
    assert not R.grilla_valida(_matriz(bombo, 0.2 + S16 * 0.9, 4))    # el error de KML: 0.9 semicorcheas


def test_el_nivel_ve_el_acento_que_la_fuerza_de_ataque_confunde():
    grilla = 0.2
    fuerte, suave = _tren([2, 6, 10, 14], 4, grilla), 0.1 * _tren([1, 5, 9, 13], 4, grilla)   # suave: -20 dB
    n = R.niveles_db(R.filtrar(fuerte + suave, SR, 0, 400), SR, grilla, BPM, 0, 4)
    assert abs(float(np.median(n[:, 1]) - np.median(n[:, 2])) + 20) < 3
