# -*- coding: utf-8 -*-
"""La estructura medida de cada tema se guarda y vuelve igual.

Medirla son ~5 s por tema (decodificar el archivo entero y filtrar el grave) y el render la
medía de nuevo cada vez. Lo guardado tiene que dar EXACTAMENTE lo mismo que medir: el cambio de
bajos se decide con umbrales (bajo >= 0.35) y un redondeo al guardar podia mover un compas.
"""
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

import plomo.mezcla as M

SR = M.SR_ANALISIS
PASO = 0.5                       # 120 BPM
N_COMPASES = 64
LLENOS = set(range(8, 32)) | set(range(44, N_COMPASES))   # intro, groove, breakdown, groove


def _audio_sintetico() -> np.ndarray:
    """Bombo (60 Hz corto) y bajo (80 Hz entre tiempos) en los compases llenos."""
    y = np.zeros(int((N_COMPASES * 4 * PASO + 2) * SR))
    t = np.arange(int(0.05 * SR)) / SR
    golpe = np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.02)
    tb = np.arange(int(0.5 * PASO * SR)) / SR
    bajo = 0.5 * np.sin(2 * np.pi * 80 * tb)
    for c in sorted(LLENOS):
        for b in range(4):
            i = int((c * 4 + b) * PASO * SR)
            y[i:i + len(golpe)] += golpe
            j = i + int(0.35 * PASO * SR)
            y[j:j + len(bajo)] += bajo
    return y.astype(np.float32)


@pytest.fixture
def tema(tmp_path: Path) -> M.Tema:
    archivo = tmp_path / "tema.mp3"
    archivo.write_bytes(b"audio de mentira")
    beats = np.arange(N_COMPASES * 4) * PASO
    numero = np.tile([1, 2, 3, 4], N_COMPASES)
    return M.Tema("111", "Artista", "Titulo", archivo, 120.0, "8A", float(len(beats) * PASO), beats, numero, {})


@pytest.fixture
def cargas(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Cuenta las veces que se decodifica el audio: cada una es una medicion."""
    llamadas: list[str] = []
    audio = _audio_sintetico()

    def cargar(archivo: Path) -> np.ndarray:
        llamadas.append(str(archivo))
        return audio

    monkeypatch.setattr(M, "_cargar_analisis", cargar)
    return llamadas


def _iguales(a: M.Estructura, b: M.Estructura) -> bool:
    return (np.array_equal(a.bombo, b.bombo) and np.array_equal(a.bajo, b.bajo)
            and (a.bass_in, a.fin_bombo, a.breakdown, a.drop, a.crudo)
            == (b.bass_in, b.fin_bombo, b.breakdown, b.drop, b.crudo))


@pytest.mark.unit
def test_el_audio_sintetico_tiene_la_forma_esperada(tema, cargas):
    # sin esto, los demas tests podrian comparar dos estructuras vacias
    e = M.medir(tema)
    assert e.bass_in == 8
    assert e.crudo["breakdown"] == 32 and e.crudo["drop"] == 44


@pytest.mark.unit
def test_la_segunda_vez_no_mide_y_da_lo_mismo(tema, cargas, tmp_path):
    cache = tmp_path / "estructura.json"
    medido = M.medir(tema)
    primera = M.medir_cacheado(tema, cache)
    segunda = M.medir_cacheado(tema, cache)
    assert len(cargas) == 2                     # medir + la primera vez del cache; la segunda no
    assert _iguales(primera, medido)
    assert _iguales(segunda, medido)


@pytest.mark.unit
def test_lo_guardado_vuelve_exacto_desde_el_archivo(tema, cargas, tmp_path):
    cache = tmp_path / "estructura.json"
    medido = M.medir_cacheado(tema, cache)
    leido = M._estructura_guardada(tema, M._leer_cache(cache))
    assert leido is not None and _iguales(leido, medido)


@pytest.mark.unit
def test_otra_grilla_vuelve_a_medir(tema, cargas, tmp_path):
    # el DJ corrige la grilla en Rekordbox: los compases son otros
    cache = tmp_path / "estructura.json"
    M.medir_cacheado(tema, cache)
    M.medir_cacheado(replace(tema, beats=tema.beats + 0.01), cache)
    assert len(cargas) == 2


@pytest.mark.unit
def test_otro_archivo_vuelve_a_medir(tema, cargas, tmp_path):
    cache = tmp_path / "estructura.json"
    M.medir_cacheado(tema, cache)
    tema.archivo.write_bytes(b"otro audio, otro largo")
    M.medir_cacheado(tema, cache)
    assert len(cargas) == 2


@pytest.mark.unit
def test_un_cache_roto_no_frena_el_render(tema, cargas, tmp_path):
    cache = tmp_path / "estructura.json"
    cache.write_text("{ esto no es json", encoding="utf-8")
    with pytest.warns(UserWarning, match="se vuelve a medir"):
        e = M.medir_cacheado(tema, cache)
    assert e.bass_in == 8
    assert "111" in M._leer_cache(cache)        # y queda reescrito, sano


@pytest.mark.unit
def test_guarda_cada_tema_sin_pisar_los_otros(tema, cargas, tmp_path):
    cache = tmp_path / "estructura.json"
    M.medir_cacheado(tema, cache)
    M.medir_cacheado(replace(tema, content_id="222"), cache)
    assert set(M._leer_cache(cache)) == {"111", "222"}
