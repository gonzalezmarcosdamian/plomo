"""Tests de scripts/medir_capa.py: sin plugins (el render se inyecta) y sin Demucs."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

import medir_capa as mc  # noqa: E402

SR = mc.SR_MEDIDA
BPM = 120.0
SEMI = 60.0 / BPM / 4
COMPASES = 4


def _receta() -> dict:
    return {"nombre": "prueba", "bpm": BPM, "compases": COMPASES,
            "referencia": {"stems": "x", "desde": 10.0, "stems_desde": 0.0},
            "master": {"lufs": -9.0},
            "pistas": {
                "kick": {"bus": "bateria", "fuente": {"tipo": "sample"}, "envios": {"rev": 0.2}},
                "pad": {"bus": "melodico", "fuente": {"tipo": "vst"},
                        "sidechain": {"desde": "kick", "db": 6}},
                "bajo": {"bus": "bajo", "fuente": {"tipo": "vst"}}}}


def _golpes(pasos: list[int], f: float = 2000.0, sr: int = SR) -> np.ndarray:
    n = int(COMPASES * 16 * SEMI * sr) + sr // 4
    y = np.zeros(n)
    t = np.arange(int(0.04 * sr)) / sr
    golpe = 0.5 * np.sin(2 * np.pi * f * t) * np.hanning(t.size)
    for c in range(COMPASES):
        for p in pasos:
            i = int((c * 16 + p) * SEMI * sr)
            y[i:i + golpe.size] += golpe
    return np.vstack([y, y])


class TestRecetaSolo:
    def test_deja_la_pista_y_su_disparador_mudo_y_saca_el_master(self):
        r = mc.receta_solo(_receta(), ["pad"])
        assert set(r["pistas"]) == {"pad", "kick"}
        assert r["pistas"]["kick"]["ganancia_db"] <= -100
        assert "envios" not in r["pistas"]["kick"]
        assert r["master"] == {"omitir": True}

    def test_no_muta_la_receta(self):
        r = _receta()
        copia = copy.deepcopy(r)
        mc.receta_solo(r, ["pad"])
        assert r == copia

    def test_una_pista_que_no_esta_es_un_error(self):
        with pytest.raises(KeyError):
            mc.receta_solo(_receta(), ["lead"])

    def test_los_buses_son_los_de_las_pistas_pedidas(self):
        assert mc.buses_de(_receta(), ["pad", "bajo"]) == {"melodico", "bajo"}


class TestForma:
    def test_contra_si_misma_correlaciona_uno(self):
        y = _golpes([0, 4, 8, 12])
        f = mc.forma(y, SR, BPM, COMPASES, mc.FORMA_BANDAS["other"])
        corr, err = mc.similitud_forma(f, f)
        assert corr == pytest.approx(1.0)
        assert err == pytest.approx(0.0)

    def test_golpes_corridos_no_se_parecen(self):
        b = mc.FORMA_BANDAS["other"]
        a = mc.forma(_golpes([0, 4, 8, 12]), SR, BPM, COMPASES, b)
        c = mc.forma(_golpes([2, 6, 10, 14]), SR, BPM, COMPASES, b)
        assert mc.similitud_forma(a, c)[0] < 0.3

    def test_arma_tres_bandas_por_dos_mitades(self):
        f = mc.forma(_golpes([0]), SR, BPM, COMPASES, mc.FORMA_BANDAS["other"])
        assert len(f) == 6 and all(len(v) == 16 for v in f.values())


class TestSubdistancia:
    def test_lo_mismo_da_cero(self):
        r = mc.rasgos_capa(_golpes([0, 4, 8, 12]), SR, BPM, COMPASES, "other", (150, 8000))
        d, por = mc.subdistancia(r, r, mc.DIMS)
        assert d == pytest.approx(0.0, abs=1e-9)
        assert set(por) == set(mc.DIMS)

    def test_cada_dimension_se_normaliza_por_su_tolerancia_y_se_topa(self):
        ref = {"cresta": 10.0, "cobertura": 0.5}
        assert mc.subdistancia(ref, {"cresta": 12.0, "cobertura": 0.5}, ["cresta"])[0] == pytest.approx(1.0)
        assert mc.subdistancia(ref, {"cresta": 40.0, "cobertura": 0.5}, ["cresta"])[0] == pytest.approx(mc.TOPE)
        assert mc.subdistancia(ref, {"cresta": 12.0, "cobertura": 0.5}, ["cobertura"])[0] == 0.0

    def test_una_dimension_desconocida_es_un_error(self):
        with pytest.raises(ValueError):
            mc.subdistancia({}, {}, ["brillo"])


def test_medir_compara_el_bus_directo_contra_el_stem_de_la_referencia():
    ref = _golpes([0, 4, 8, 12])

    def render_falso(receta: dict, sr: int = 44100) -> dict:
        assert receta["master"] == {"omitir": True}
        return {"stems": {"melodico": _golpes([0, 4, 8, 12], sr=sr)}, "master": None, "info": {}}

    res = mc.medir(_receta(), ["pad"], mc.DIMS, render=render_falso, ref=ref)
    assert res["stem"] == "other"
    assert res["subdistancia"] < 0.5
    assert res["forma_corr"] > 0.95
