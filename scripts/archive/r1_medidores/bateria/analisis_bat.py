"""Analisis de la bateria: perfil por paso de semicorchea, ancho y paneo por banda, feel.

uso: python analisis_bat.py <wav> <desde_s> [--dur 31.48]
"""
import argparse
import sys

import librosa
import numpy as np
from scipy.signal import butter, sosfiltfilt

SR = 44100
BPM = 122.0
NEGRA = 60.0 / BPM
SEMI = NEGRA / 4
BANDAS = [(30, 120), (120, 250), (250, 600), (600, 1400), (1400, 3000),
          (3000, 6000), (6000, 10000), (10000, 16000)]


def banda(x, lo, hi):
    sos = butter(4, [lo, min(hi, SR / 2 - 200)], "bandpass", fs=SR, output="sos")
    return sosfiltfilt(sos, x, axis=-1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("desde", type=float)
    ap.add_argument("--dur", type=float, default=31.48)
    ap.add_argument("--fase", type=float, default=None, help="corrimiento de la grilla en s")
    a = ap.parse_args()
    y, _ = librosa.load(a.wav, sr=SR, mono=False, offset=a.desde, duration=a.dur + 0.5)
    y = np.atleast_2d(y)
    if y.shape[0] == 1:
        y = np.vstack([y, y])
    mono = y.mean(axis=0)
    # fase del bombo: onsets en 30-120
    kb = banda(mono, 30, 120)
    env = librosa.onset.onset_strength(y=kb, sr=SR, hop_length=128)
    on = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=128, units="time",
                                    delta=0.3, wait=10)
    if a.fase is None:
        ang = 2 * np.pi * (on % NEGRA) / NEGRA
        fase = (np.arctan2(np.sin(ang).mean(), np.cos(ang).mean()) % (2 * np.pi)) / (2 * np.pi) * NEGRA
        if fase > NEGRA / 2:
            fase -= NEGRA
    else:
        fase = a.fase
    print(f"kicks detectados {len(on)}, fase de la grilla {fase*1000:+.1f} ms")
    compases = int(a.dur / (4 * NEGRA))
    marco = int(0.004 * SR)
    print(f"\nperfil por paso (dB de energia en 0-50ms tras el paso, relativo al max de la banda);"
          f" ancho S/M; L-R dB")
    for lo, hi in BANDAS:
        b = banda(y, lo, hi)
        m, s = (b[0] + b[1]) / 2, (b[0] - b[1]) / 2
        filas = np.zeros((compases, 16))
        lados = np.zeros(16)
        medios = np.zeros(16)
        lr = np.zeros(16)
        for c in range(compases):
            for p in range(16):
                t0 = fase + (c * 16 + p) * SEMI
                i0, i1 = int(max(0, t0) * SR), int(max(0, t0 + 0.05) * SR)
                e = (m[i0:i1] ** 2).mean()
                filas[c, p] = e
                lados[p] += (s[i0:i1] ** 2).mean()
                medios[p] += e
                lr[p] += 10 * np.log10(((b[0, i0:i1] ** 2).mean() + 1e-15) / ((b[1, i0:i1] ** 2).mean() + 1e-15))
        perfil = filas.mean(axis=0)
        db = 10 * np.log10(perfil / perfil.max() + 1e-12)
        anchos = np.sqrt(lados / np.maximum(medios, 1e-15))
        total_ancho = np.sqrt((s ** 2).mean() / max((m ** 2).mean(), 1e-15))
        print(f"\n {lo:>5}-{hi:<5} ancho total {total_ancho:.2f}  rms {10*np.log10((m**2).mean()+1e-15):6.1f} dB")
        print("   dB  " + " ".join(f"{v:5.1f}" for v in db))
        print("   S/M " + " ".join(f"{v:5.2f}" for v in anchos))
        print("   L-R " + " ".join(f"{v/compases:5.1f}" for v in lr))
        # variacion entre compases (cuanto cambia el perfil)
        cv = filas.std(axis=0) / (filas.mean(axis=0) + 1e-15)
        print("   cv  " + " ".join(f"{v:5.2f}" for v in cv))


if __name__ == "__main__":
    main()
