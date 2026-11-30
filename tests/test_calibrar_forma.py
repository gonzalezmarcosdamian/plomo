"""calibrar_forma: corrige por seccion, no toca lo que esta cerca ni donde un bus calla, y suma a la automatizacion."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import calibrar_forma as C  # noqa: E402


def test_baja_la_seccion_que_sobra_y_no_toca_la_que_esta_bien():
    nuestro = np.array([-6.0] * 16 + [-10.0] * 16)       # primera mitad 4 dB arriba del real
    real = np.array([-10.0] * 32)
    c = C.correccion(nuestro, real)
    assert np.allclose(c[2:14], -4.0) and np.allclose(c[18:30], 0.0)


def test_donde_un_bus_calla_no_se_corrige():
    nuestro, real = np.array([-60.0] * 16), np.array([-10.0] * 16)
    assert np.allclose(C.correccion(nuestro, real), 0.0)


def test_suma_a_la_automatizacion_existente_o_la_crea():
    p = {"automatizacion": [{"objetivo": "volumen", "puntos": [[0.0, -3.0], [4.0, -2.0]]}]}
    C.sumar_volumen(p, np.array([1.0, -1.5]))
    assert p["automatizacion"][0]["puntos"] == [[0.0, -2.0], [4.0, -3.5]]
    q = {}
    C.sumar_volumen(q, np.array([0.5, 0.0]))
    assert q["automatizacion"][0]["puntos"] == [[0.0, 0.5], [4.0, 0.0]]
