"""Perfil del bajo, igual para el stem real y para un stem del motor.

Uso: perfil_bajo.py [ruta_wav_motor ...]   (sin argumentos: solo la referencia)
Mide lo mismo que comparar_calco en la capa de bajo (cobertura, sidechain, cresta,
centroide, cresta espectral, ancho medios) y la celula por paso en tres bandas.
"""
import sys
from pathlib import Path

import librosa
import numpy as np

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
from timbre import medir  # noqa: E402
from traducir import _cobertura, _sidechain, _cresta, _ancho, _cola  # noqa: E402
from scipy.signal import butter, sosfiltfilt  # noqa: E402

ST = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049"
SR = 22050
DESDE, DUR, BPM = 10.448, 31.48, 122.0
NEGRA = 60 / BPM
SEMI = NEGRA / 4
T0_REF = float(np.load(Path(__file__).with_name("t0.npy"))[0])


def banda(y, lo, hi):
    sos = butter(4, [lo, hi], "bandpass", fs=SR, output="sos")
    return sosfiltfilt(sos, y)


def celula(y, t0):
    filas = {}
    for nombre, (lo, hi) in {"sub30-60": (30, 60), "d2 60-95": (60, 95), "cuerpo95-400": (95, 400)}.items():
        e = banda(y, lo, hi) ** 2
        te = np.arange(len(e)) / SR
        ii = (((te - t0) / SEMI) % 8).astype(int)
        p = np.bincount(ii, weights=e, minlength=8) / np.bincount(ii, minlength=8)
        filas[nombre] = 10 * np.log10(p / p.max())
    return filas


def perfil(y_est, t0, nombre):
    y = y_est.mean(axis=0)
    t = medir(y, 40, 1200)
    sc, rec = _sidechain(y, SR, 35, 260, t0 % NEGRA, BPM)
    a = _ancho(y_est, SR)
    print(f"\n== {nombre}")
    print(f"  suena {_cobertura(y, SR, 35, 260):.0%}  sidechain {sc:.1f} dB (recupera {rec:.0f} ms)  "
          f"cresta {_cresta(y):.1f}  centroide {t['centroide']:.0f}  cresta esp {t['cresta']:.1f}  "
          f"ancho medios {a.get('medios', 0):.2f} graves {a.get('graves', 0):.2f}  cola {_cola(y, SR, 35, 260):.3f}")
    S = np.abs(librosa.stft(y, n_fft=8192, hop_length=2048)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=8192)
    e = S.mean(axis=1)
    tot = e[(f > 20) & (f < 2000)].sum()
    print("  bandas: " + "  ".join(f"{lo}-{hi}:{10*np.log10(e[(f>=lo)&(f<hi)].sum()/tot):5.1f}"
                                   for lo, hi in [(20, 50), (50, 100), (100, 200), (200, 400), (400, 800), (800, 2000)]))
    for k, v in celula(y, t0).items():
        print(f"  {k:<13}" + " ".join(f"{x:5.0f}" for x in v))


if __name__ == "__main__":
    ref = librosa.load(ST / "bass.wav", sr=SR, mono=False, offset=DESDE, duration=DUR)[0]
    perfil(ref, T0_REF, "referencia (Demucs)")
    for ruta in sys.argv[1:]:
        y = librosa.load(ruta, sr=SR, mono=False, duration=DUR)[0]
        if y.ndim == 1:
            y = np.vstack([y, y])
        perfil(y, 0.0, ruta)
