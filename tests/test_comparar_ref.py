"""comparar_ref: la mezcla, el timbre y la forma contra una referencia, con senales sinteticas."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import aprender  # noqa: E402
import comparar_ref as cr  # noqa: E402

SR = cr.SR
BPM = 120.0                       # compas = 2 s
VENTANAS = {"a": (1, 3), "b": (3, 5)}


def _ruido(n: int, semilla: int) -> np.ndarray:
    return np.random.default_rng(semilla).standard_normal(n)


def _con_banda(y: np.ndarray, lo: float, hi: float, db: float) -> np.ndarray:
    """La misma senal con la banda [lo, hi) subida `db` dB, exacta en frecuencia."""
    Y = np.fft.rfft(y)
    f = np.fft.rfftfreq(len(y), 1 / SR)
    Y[(f >= lo) & (f < hi)] *= 10 ** (db / 20)
    return np.fft.irfft(Y, n=len(y))


def _stems_sinteticos(segundos: float) -> dict[str, np.ndarray]:
    """Cuatro stems estereo con ruido propio (sin ruido, un loop perfecto no tiene un solo lugar donde calzar)."""
    n = int(segundos * SR)
    t = np.arange(n) / SR
    golpe = np.exp(-((t % 0.5) * 30))
    drums = golpe * np.sin(2 * np.pi * 60 * t) + 0.2 * _ruido(n, 1) * np.exp(-((t % 0.25) * 60))
    bass = 0.4 * np.sin(2 * np.pi * 110 * t) * (1 + 0.3 * _ruido(n, 2).cumsum() / np.sqrt(n))
    other = 0.2 * (np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 660 * t)) + 0.05 * _ruido(n, 3)
    vocals = 0.05 * _ruido(n, 4)
    return {k: np.vstack([v, v * 0.8 + 0.01 * _ruido(n, 9)]) for k, v in
            {"drums": drums, "bass": bass, "other": other, "vocals": vocals}.items()}


def _escribir(tmp: Path, stems: dict[str, np.ndarray], desde_stems: float, carpeta: str) -> tuple[Path, Path]:
    """La mezcla (suma de los stems) y una carpeta de stems que empieza en `desde_stems`."""
    mezcla = sum(stems.values())
    audio = tmp / f"{carpeta}.wav"
    sf.write(audio, mezcla.T * 0.2, SR)
    dir_stems = tmp / carpeta
    dir_stems.mkdir()
    i = int(desde_stems * SR)
    for nombre, y in stems.items():
        sf.write(dir_stems / f"{nombre}.wav", y[:, i:].T * 0.2, SR)
    return audio, dir_stems


def _ref(audio: Path, stems: Path, stems_desde: float = 0.0) -> cr.Referencia:
    return cr.Referencia(nombre="REF", archivo=audio, corrimiento=0.0, bpm=BPM, ventanas=VENTANAS, seccion="b",
                         stems=stems, stems_desde=stems_desde)


def test_la_referencia_contra_si_misma_da_cero_en_las_tres_mediciones(tmp_path):
    audio, stems = _escribir(tmp_path, _stems_sinteticos(12.0), 0.0, "propio_0_12")
    res = cr.comparar(audio, _ref(audio, stems), stems=stems, stems_desde=0.0)
    for sec in VENTANAS:
        assert np.allclose(res["mezcla"][sec]["dif_db"], 0.0, atol=1e-9)
        assert res["mezcla"][sec]["fuera"] == 0
        assert res["mezcla"][sec]["lufs_dif"] == pytest.approx(0.0, abs=1e-9)
    assert res["timbre"]["total"] == pytest.approx(0.0, abs=1e-9)
    for v in res["forma"]["stems"].values():
        assert np.allclose(v["dif"], 0.0, atol=1e-9)
    assert res["stems_desde_detectado"] == pytest.approx(0.0, abs=0.01)
    assert all(v == pytest.approx(0, abs=1e-9) for k, v in res["dimensiones"].items() if "corr" not in k)


def test_un_exceso_de_6_db_en_una_octava_aparece_en_esa_octava_y_solo_ahi():
    est = np.vstack([_ruido(4 * SR, 5), _ruido(4 * SR, 6)])
    con = np.vstack([_con_banda(c, 125, 250, 6.0) for c in est])
    v = cr.comparar_ventana(cr.espectro_mezcla(con), cr.espectro_mezcla(est))
    i = cr.BANDAS_MEZCLA.index(125)
    assert v["dif_db"][i] == pytest.approx(6.0, abs=0.1)
    assert np.abs(np.delete(v["dif_db"], i)).max() < 0.1
    assert v["fuera"] == 1


def test_la_normalizacion_de_la_mezcla_es_por_la_octava_de_1_a_2_khz():
    est = np.vstack([_ruido(4 * SR, 7), _ruido(4 * SR, 8)])
    con = np.vstack([_con_banda(c, 1000, 2000, 6.0) for c in est])     # subir la de referencia baja todas las otras
    dif = cr.comparar_ventana(cr.espectro_mezcla(con), cr.espectro_mezcla(est))["dif_db"]
    i = cr.BANDAS_MEZCLA.index(1000)
    assert dif[i] == pytest.approx(0.0, abs=1e-9)
    assert np.allclose(np.delete(dif, i), -6.0, atol=0.1)


def test_la_forma_se_normaliza_por_la_octava_mas_fuerte_y_no_depende_del_nivel():
    t = np.arange(4 * SR) / SR
    y = np.sin(2 * np.pi * 80 * t) + 10 ** (-12 / 20) * np.sin(2 * np.pi * 1500 * t)
    f = cr.forma(y)
    assert f.max() == 0.0
    assert int(np.argmax(f)) == cr.BANDAS_FORMA.index(63)                 # 80 Hz cae en 63-125
    assert f[cr.BANDAS_FORMA.index(1000)] == pytest.approx(-12.0, abs=0.2)
    audible = f > -60                                                   # abajo de eso es redondeo de la FFT
    assert np.allclose(cr.forma(0.01 * y)[audible], f[audible], atol=1e-6)


def test_el_inicio_de_los_stems_se_detecta_y_un_desde_corrido_10_s_corta(tmp_path):
    audio, stems = _escribir(tmp_path, _stems_sinteticos(30.0), 13.0, "propio_23_10")
    assert cr.inicio_por_nombre(stems) == 13.0
    assert cr.detectar_inicio(stems, audio) == pytest.approx(13.0, abs=0.01)
    assert cr.resolver_inicio(stems, audio, None)[0] == pytest.approx(13.0, abs=0.01)
    with pytest.raises(SystemExit, match="empiezan en 13.00"):
        cr.resolver_inicio(stems, audio, 23.0)                             # el 'desde' de traducir, sin el margen
    assert cr.resolver_inicio(stems, audio, 23.0, forzar=True)[0] == 23.0


def test_una_carpeta_de_stems_que_no_cubre_la_ventana_corta(tmp_path):
    audio, stems = _escribir(tmp_path, _stems_sinteticos(12.0), 6.0, "propio_16_6")
    with pytest.raises(SystemExit, match="antes que los stems"):         # la ventana b arranca en 6 s, antes de 6.5
        cr.comparar(audio, _ref(audio, stems, 6.0), stems=stems, stems_desde=6.5, mezcla=False,
                    forzar_desde=True)


def test_el_nombre_de_la_carpeta_da_desde_menos_el_margen():
    assert cr.inicio_por_nombre(Path("kml17L_322_35_1795988557_s0")) == 312.0
    assert cr.inicio_por_nombre(Path("Tantum__Hyunji-A_-_Keep_My_Letters__Simo_0_446_1792419586_s0")) == 0.0
    assert cr.inicio_por_nombre(Path("v2_164-179_0_35")) == 0.0
    assert cr.inicio_por_nombre(Path("sin_numeros")) is None


def test_el_json_pisa_a_kml_y_los_argumentos_pisan_al_json(tmp_path):
    audio = tmp_path / "ref.wav"
    sf.write(audio, np.zeros((SR, 2)), SR)
    cfg = tmp_path / "ajustes.json"
    cfg.write_text(json.dumps({"comparar_ref": {"nombre": "X", "bpm": 128, "referencia": {
        "archivo": str(audio), "corrimiento": 0.1}, "ventanas": {"drop": [8, 16], "intro": [0, 8]}}}))
    a = argparse.Namespace(ref=None, nombre_ref=None, ref_corrimiento=None, bpm=None, ventana=[["drop", "9", "17"]],
                           seccion=None, ref_stems=None, ref_stems_desde=None)
    ref = cr.referencia_de(cr.leer_config(cfg), a)
    assert (ref.nombre, ref.bpm, ref.corrimiento) == ("X", 128.0, 0.1)
    assert ref.ventanas == {"drop": (9, 17), "intro": (0, 8)}
    assert ref.seccion == "intro"                       # sin seccion_stems: la ultima ventana
    assert cr.leer_config(None) is cr.REF_KML and cr.REF_KML["referencia"]["corrimiento"] == 0.32


def test_los_observados_los_lee_aprender():
    base = {"drop 125 vs KML": 7.2, "timbre total vs KML": 10.5, "solo en la base": 1.0}
    rama = {"drop 125 vs KML": 6.7, "timbre total vs KML": 9.77}
    textos = cr.observados(base, rama)
    assert textos == ["drop 125 vs KML=7.2:6.7", "timbre total vs KML=10.5:9.77"]
    b, r = aprender._observados(textos)
    assert b["drop 125 vs KML"]["propio"] == 7.2 and r["timbre total vs KML"]["propio"] == 9.77
