"""barrido: de donde salen los candidatos (lista explicita, regex, COLGADOS y --saltar) y el timeout por
candidato en un proceso hijo."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import barrido  # noqa: E402
from plomo import vst  # noqa: E402


def _args(**kw) -> argparse.Namespace:
    base = {"valores": None, "patches": None, "valores_de": None, "cuantos": 30, "saltar": None}
    return argparse.Namespace(**{**base, **kw})


def test_la_lista_explicita_gana():
    assert barrido._valores(_args(valores=["a", "b"], patches="bass")) == ["a", "b"]


@pytest.mark.skipif(not vst.indice_patches(), reason="sin los patches de Surge instalados")
def test_el_regex_filtra_los_patches_sin_distinguir_mayusculas_y_respeta_cuantos():
    todos = barrido._valores(_args(patches="(^|/)basses/", cuantos=10_000))
    assert todos and all("basses/" in k.lower() for k in todos)
    assert len(barrido._valores(_args(patches="(^|/)basses/", cuantos=5))) == 5


def test_los_colgados_y_saltar_no_se_prueban_sin_distinguir_mayusculas():
    colgado = barrido.COLGADOS[0]
    a = _args(valores=["Pads/Ghost Pad", colgado, "Basses/Sub 1"], saltar=["basses/sub 1"])
    assert barrido._valores(a) == ["Pads/Ghost Pad"]
    assert "Black-Sided Sun/Pads/Early Electronic 1" in barrido.COLGADOS


# --- el timeout por candidato. Las funciones van a nivel de modulo: el hijo arranca con spawn y las importa.
def _dormir(rama: dict, bus: str):
    import time

    import numpy as np
    if rama.get("falla"):
        raise ValueError("patch roto")
    time.sleep(rama.get("dormir", 0.0))
    return np.full(4, float(rama.get("valor", 0.0)), dtype=np.float32)


def test_un_candidato_colgado_se_corta_en_el_timeout_y_el_siguiente_anda():
    import time
    with barrido.Renderizador(timeout_s=2.0, funcion=_dormir, arranque_s=60.0) as r:
        assert r({"valor": 1.0}, "bus")[0] == 1.0                    # arranca el hijo (con gracia)
        t0 = time.perf_counter()
        with pytest.raises(barrido.CandidatoColgado):
            r({"dormir": 600.0}, "bus")
        assert time.perf_counter() - t0 < 10.0
        assert r.reinicios == 1
        assert r({"valor": 2.0}, "bus")[0] == 2.0                    # hijo nuevo


def test_una_falla_del_render_no_mata_al_hijo_y_timeout_0_corre_aca():
    with barrido.Renderizador(timeout_s=30.0, funcion=_dormir) as r:
        with pytest.raises(barrido.FallaRender, match="patch roto"):
            r({"falla": True}, "bus")
        assert r({"valor": 3.0}, "bus")[0] == 3.0
        assert r.reinicios == 0
    with pytest.raises(ValueError):
        barrido.Renderizador(timeout_s=0, funcion=_dormir)({"falla": True}, "bus")
