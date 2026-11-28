"""Tests de scripts/inventario.py con audio sintetico: sin plugins, sin Demucs, rapidos."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

import inventario as inv  # noqa: E402

SR = 22050
BPM = 120.0
SEMI = 60.0 / BPM / 4          # 0.125 s
COMPASES = 2


def _seno(f: float, dur: float, amp: float = 0.5) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    return amp * np.sin(2 * np.pi * f * t)


def _estereo(x: np.ndarray) -> np.ndarray:
    return np.vstack([x, x])


def _clicks(pasos: list[int], banda_hz: float, corrimiento_s: float = 0.0) -> np.ndarray:
    """Golpes cortos de un seno en los pasos pedidos de cada compas."""
    n = int(COMPASES * 16 * SEMI * SR) + SR // 4
    y = np.zeros(n)
    golpe = _seno(banda_hz, 0.03) * np.hanning(int(0.03 * SR))
    for c in range(COMPASES):
        for p in pasos:
            i = int(((c * 16 + p) * SEMI + corrimiento_s) * SR)
            y[i:i + golpe.size] += golpe
    return y


class TestBandas:
    def test_un_seno_de_100_hz_cae_en_la_banda_del_bajo(self):
        niveles = inv.nivel_bandas(_estereo(_seno(100, 2.0)), SR)
        assert max(niveles, key=niveles.get) == "bajo 60-150"

    def test_mono_no_tiene_lados(self):
        ms = inv.ms_bandas(_estereo(np.random.default_rng(0).normal(0, 0.1, SR * 2)), SR)
        assert ms["pres 3-6k"] < 0.01

    def test_ruido_independiente_tiene_lados_y_no_coherencia(self):
        rng = np.random.default_rng(1)
        y = rng.normal(0, 0.1, (2, SR * 2))
        assert inv.ms_bandas(y, SR)["pres 3-6k"] > 0.8
        assert abs(inv.coherencia_lr(y, SR, 3000, 6000)) < 0.1

    def test_iguales_tienen_coherencia_uno(self):
        y = _estereo(np.random.default_rng(2).normal(0, 0.1, SR * 2))
        assert inv.coherencia_lr(y, SR, 3000, 6000) > 0.99

    def test_el_ruido_es_mas_plano_que_un_seno(self):
        ruido = np.random.default_rng(3).normal(0, 0.1, SR * 2)
        assert inv.planitud(ruido, SR, 1000, 3000) > 5 * inv.planitud(_seno(2000, 2.0), SR, 1000, 3000)


class TestTiempo:
    def test_golpes_en_negras_dan_perfil_con_picos_en_0_4_8_12(self):
        y = _clicks([0, 4, 8, 12], 2000)
        perfil = inv.golpes_por_paso(y, SR, BPM, 1000, 3000, COMPASES)
        assert len(perfil) == 16
        assert all(perfil[p] > -1.0 for p in (0, 4, 8, 12))
        assert all(perfil[p] < -20.0 for p in (2, 6, 10, 14))

    def test_por_compas_da_un_valor_por_compas(self):
        assert len(inv.por_compas(_clicks([0], 2000), SR, BPM, 1000, 3000, COMPASES)) == COMPASES

    def test_el_piso_p10_ve_el_ruido_entre_golpes_y_no_los_golpes(self):
        piso = np.random.default_rng(4).normal(0, 0.001, int(COMPASES * 16 * SEMI * SR) + SR // 4)
        con_golpes = piso + _clicks([0, 4, 8, 12], 2000)
        assert abs(inv.piso_p10(con_golpes, SR, 1000, 3000) - inv.piso_p10(piso, SR, 1000, 3000)) < 2.0

    def test_el_feel_mide_el_adelanto_contra_la_primera_capa(self):
        # dos capas agudas sobre un piso de ruido: sobre silencio digital, la subida en dB
        # la marca el filtro (fase cero), no el golpe
        piso = np.random.default_rng(5).normal(0, 1e-4, int(COMPASES * 16 * SEMI * SR) + SR // 4)
        y = piso + _clicks([0, 4, 8, 12], 2000) + _clicks([2, 6, 10, 14], 8000, corrimiento_s=-0.005)
        capas = {"ref": ((1000, 3000), [0, 4, 8, 12]), "hat": ((6000, 10000), [2, 6, 10, 14])}
        res = inv.feel(y, SR, BPM, COMPASES, capas)
        assert res["ref"]["ms"] == 0.0
        assert -8.0 < res["hat"]["ms"] < -2.0


class TestAltura:
    @staticmethod
    def _serie(f0: float, niveles_db: list[float], dur: float = 3.0) -> np.ndarray:
        return sum(_seno(f0 * (k + 1), dur, 0.3 * 10 ** (d / 20)) for k, d in enumerate(niveles_db))

    def test_d1_con_el_segundo_armonico_dominante_no_se_lee_como_d2(self):
        # la trampa del bajo de la ronda 1: manda 73 Hz pero estan 37, 110 y 183
        y = self._serie(36.71, [-7, 0, -6, -6, -11, -12])
        res = inv.f0_parciales(y, SR)
        assert res["nota"].startswith("D1")
        assert abs(res["f0"] - 36.71) < 1.0

    def test_d2_sin_impares_se_lee_como_d2(self):
        res = inv.f0_parciales(self._serie(73.42, [0, -6, -9]), SR)
        assert res["nota"].startswith("D2")

    def test_el_quinto_armonico_de_re_queda_abajo_de_la_fa_sostenido_temperada(self):
        # armonia, ronda 1: la "F#" de 183 Hz es el 5to armonico de D, -14 cents de F#3
        res = inv.f0_parciales(self._serie(36.71, [-7, 0, -6, -6, -6, -12]), SR)
        quinto = next(p for p in res["parciales"] if p["armonico"] == 5)
        assert quinto["nota"].startswith("F#3")
        assert -20 < quinto["cents"] < -8


class TestInventario:
    def test_arma_una_fila_por_stem_con_todas_las_medidas(self):
        stems = {"drums": _estereo(_clicks([0, 4, 8, 12], 60)),
                 "bass": _estereo(_seno(73.42, COMPASES * 16 * SEMI + 0.25, 0.2))}
        res = inv.inventario(stems, SR, BPM, COMPASES)
        assert set(res["stems"]) == {"drums", "bass"}
        fila = res["stems"]["bass"]
        for clave in ("rms_db", "vs_drums_db", "bandas", "participacion", "ms", "coherencia",
                      "planitud", "piso_p10", "por_paso", "por_compas", "altura"):
            assert clave in fila
        assert fila["participacion"]["bajo 60-150"] > 90
        assert "feel" in res["stems"]["drums"]

    def test_diferencia_resta_bandas_stem_por_stem(self):
        a = {"stems": {"bass": {"bandas": {"sub 20-60": -10.0}}}}
        b = {"stems": {"bass": {"bandas": {"sub 20-60": -14.0}}}}
        assert inv.diferencia(a, b) == {"bass": {"sub 20-60": -4.0}}

    def test_no_muta_los_stems(self):
        y = _estereo(_seno(100, 1.0))
        copia = y.copy()
        inv.inventario({"bass": y}, SR, BPM, 1)
        assert np.array_equal(y, copia)


def test_cargar_un_wav_desde_un_segundo(tmp_path):
    import soundfile as sf
    y = np.vstack([np.arange(SR * 3) / (SR * 3), np.zeros(SR * 3)]).T
    sf.write(tmp_path / "x.wav", y, SR, subtype="FLOAT")
    cargado = inv.cargar(tmp_path / "x.wav", desde=1.0, dur=1.0, sr=SR)
    assert cargado.shape == (2, SR)
    assert cargado[0, 0] == pytest.approx(1 / 3, abs=1e-3)
