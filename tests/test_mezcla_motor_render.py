# -*- coding: utf-8 -*-
"""Lo que hace mas rapido el render sin cambiar lo que suena.

- Un tema que ya esta al tempo del mix no pasa por Rubber Band (28 de los 47 s por tema).
- Las tres bandas se separan con menos filtros: la suma pasa-bajos^2 + pasa-altos^2 de un
  Linkwitz-Riley ES un pasatodo de segundo orden, asi que da lo mismo con un filtro en vez de cuatro.
"""
import numpy as np
import pytest
from scipy.signal import butter, sosfilt

import plomo.mezcla_motor as MM

SR = MM.SR


@pytest.fixture
def estirados(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Espia de Rubber Band: anota el factor y devuelve el audio sin tocar."""
    llamadas: list[float] = []

    def falso(x, sr, stretch_factor, **_):
        llamadas.append(stretch_factor)
        return x

    monkeypatch.setattr(MM, "time_stretch", falso)
    return llamadas


def _ruido(segundos: float = 3.0) -> np.ndarray:
    return np.random.default_rng(7).standard_normal((int(segundos * SR), 2)).astype(np.float32)


@pytest.mark.unit
def test_factor_uno_no_estira(estirados):
    x = _ruido()
    y = MM._estirar(x, 1.0)
    assert estirados == []
    assert np.array_equal(y, x) and y.dtype == np.float32


@pytest.mark.unit
def test_un_uno_con_ruido_de_coma_flotante_no_estira(estirados):
    # 123 / 123.0 hecho por otro camino: el factor queda a 1e-15 de 1
    MM._estirar(_ruido(), (123 * 0.1 * 10) / 123.00000000000001)
    assert estirados == []


@pytest.mark.unit
def test_un_centesimo_de_bpm_si_estira(estirados):
    # Rekordbox guarda el BPM en centesimos: 122.99 es lo mas cerca de 123 que puede estar un tema
    # que NO esta a tempo, y ese si se estira (corre 39 ms en 8 minutos)
    MM._estirar(_ruido(), 123 / 122.99)
    assert estirados == [pytest.approx(123 / 122.99)]


@pytest.mark.unit
def test_el_umbral_no_corre_la_grilla_ni_un_milisegundo_en_diez_minutos():
    assert MM.FACTOR_SIN_ESTIRAR * 600 < 0.001
    # y queda muy por debajo del factor real mas chico (un centesimo de BPM a 140)
    assert MM.FACTOR_SIN_ESTIRAR < (140.01 / 140 - 1) / 10


def _bandas_referencia(x: np.ndarray):
    """Las bandas como se calculaban hasta el 2026-12-17: doce secciones de filtro."""
    lr = lambda tipo, fc: butter(2, fc, tipo, fs=SR, output="sos")
    dos = lambda sos, s: sosfilt(sos, sosfilt(sos, s, axis=0), axis=0)
    grave = dos(lr("lowpass", MM.CORTE_GRAVE_HZ), x)
    resto = dos(lr("highpass", MM.CORTE_GRAVE_HZ), x)
    medio = dos(lr("lowpass", MM.CORTE_AGUDO_HZ), resto)
    agudo = dos(lr("highpass", MM.CORTE_AGUDO_HZ), resto)
    grave = dos(lr("lowpass", MM.CORTE_AGUDO_HZ), grave) + dos(lr("highpass", MM.CORTE_AGUDO_HZ), grave)
    return grave, medio, agudo


@pytest.mark.unit
def test_las_bandas_dan_lo_mismo_que_antes():
    x = _ruido()
    for nueva, vieja in zip(MM._bandas(x), _bandas_referencia(x)):
        # -200 dB por debajo de la senal: error de redondeo, no de filtro
        assert np.max(np.abs(nueva - vieja)) < 1e-9


@pytest.mark.unit
def test_las_bandas_suman_la_senal_con_fase_de_pasatodo():
    x = _ruido()
    grave, medio, agudo = MM._bandas(x)
    pasatodo = lambda fc, s: sosfilt(MM._pasatodo(fc), s, axis=0)
    esperado = pasatodo(MM.CORTE_AGUDO_HZ, pasatodo(MM.CORTE_GRAVE_HZ, x.astype(np.float64)))
    assert np.max(np.abs(grave + medio + agudo - esperado)) < 1e-9
