"""barrido._valores: de donde salen los candidatos (lista explicita, regex sobre los patches de Surge)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import barrido  # noqa: E402
from plomo import vst  # noqa: E402


def _args(**kw) -> argparse.Namespace:
    base = {"valores": None, "patches": None, "valores_de": None, "cuantos": 30}
    return argparse.Namespace(**{**base, **kw})


def test_la_lista_explicita_gana():
    assert barrido._valores(_args(valores=["a", "b"], patches="bass")) == ["a", "b"]


@pytest.mark.skipif(not vst.indice_patches(), reason="sin los patches de Surge instalados")
def test_el_regex_filtra_los_patches_sin_distinguir_mayusculas_y_respeta_cuantos():
    todos = barrido._valores(_args(patches="(^|/)basses/", cuantos=10_000))
    assert todos and all("basses/" in k.lower() for k in todos)
    assert len(barrido._valores(_args(patches="(^|/)basses/", cuantos=5))) == 5
