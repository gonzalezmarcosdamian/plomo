"""La vara de un estilo (vara_estilo.py) y el perfil de un tema contra ella (perfil_estilo.py)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import perfil_estilo  # noqa: E402
import vara_estilo  # noqa: E402


class TestBandas:
    def test_normaliza_a_1_2_khz_y_encuentra_el_pico_grave(self):
        sr = vara_estilo.SR
        t = np.arange(4 * sr) / sr
        y = np.sin(2 * np.pi * 49 * t) + 0.1 * np.sin(2 * np.pi * 1500 * t)
        e, pico = vara_estilo.bandas(y)
        assert e[7] == 0.0                              # la banda 1-2 kHz es la referencia
        assert abs(pico - 49) < 1
        assert e[1] > 15                                # 40-63 Hz, 20 dB arriba de la referencia


class TestRasgos:
    def test_forma_del_breakdown_y_compases_flojos(self):
        receta = {"compases": 100, "lufs": -9, "rango_dinamico_db": 6,
                  "balance": {"sub": 50, "bajo": 40, "medio": 6, "aire": 4},
                  "ancho": {"sub": 1, "bajo": 0.99, "medio": 0.6, "aire": 0.7},
                  "secciones": [{"tipo": "groove", "compas_inicio": 1, "compases": 55, "energia": 0.3},
                                {"tipo": "breakdown", "compas_inicio": 56, "compases": 20, "energia": 0.1},
                                {"tipo": "drop", "compas_inicio": 76, "compases": 25, "energia": 0.3}],
                  "curva_energia": [0.9] * 55 + [0.3] * 20 + [0.9] * 25}
        r = perfil_estilo.rasgos({"referencia": receta})
        assert r["bd_mayor_comp"] == 20 and r["bd_mayor_pos"] == 0.56
        assert r["drop_final_comp"] == 25 and r["compases_bajo_0.5"] == 20
        assert r["bd_energia_re_drop"] == 0.33
        assert "ancho_sub" not in r
