"""estudio.py --seco: la receta sin reverbs ni delays, para que el color lo ponga Live (live_efectos.py)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import estudio as cli  # noqa: E402


def test_seco_saca_envios_y_retornos_sin_tocar_la_original():
    receta = {"nombre": "arreglo_x", "retornos": {"reverb": {"cadena": []}},
              "pistas": {"pad": {"bus": "melodico", "envios": {"reverb": 0.2}, "ganancia_db": -3}}}
    seca = cli.seco(receta)
    assert seca["nombre"] == "arreglo_x_seco"
    assert seca["retornos"] == {}
    assert "envios" not in seca["pistas"]["pad"]
    assert seca["pistas"]["pad"]["ganancia_db"] == -3
    assert receta["pistas"]["pad"]["envios"] == {"reverb": 0.2}
    assert receta["retornos"]
