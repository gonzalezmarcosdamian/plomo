"""Feel por capa en ms relativo al bombo: momento de maxima subida de la envolvente de cada
banda alrededor de los pasos donde vive la capa, mediana sobre los 16 compases.

uso: python feel.py <wav> <desde_s>
"""
import argparse

import librosa
import numpy as np
from scipy.signal import butter, sosfiltfilt

SR = 44100
BPM = 122.0
SEMI = 60.0 / BPM / 4
CAPAS = {
    "bombo (30-120)": ((30, 120), [0, 4, 8, 12]),
    "bombo click (1-4k)": ((1000, 4000), [0, 8]),
    "clap (600-3k)": ((600, 3000), [4, 12]),
    "perc 6 y 14 (400-1.4k)": ((400, 1400), [6, 14]),
    "hat offbeat (6-16k)": ((6000, 16000), [2, 6, 10, 14]),
    "hat 'a' (6-16k)": ((6000, 16000), [3, 7, 11, 15]),
    "tom/perc 2 (120-250)": ((120, 250), [2]),
}


def env_db(x, lo, hi):
    sos = butter(4, [lo, min(hi, SR / 2 - 200)], "bandpass", fs=SR, output="sos")
    b = sosfiltfilt(sos, x) ** 2
    k = int(0.002 * SR)
    e = np.convolve(b, np.ones(k) / k, mode="same")
    return 10 * np.log10(e + 1e-14)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("desde", type=float)
    ap.add_argument("--dur", type=float, default=31.48)
    a = ap.parse_args()
    y, _ = librosa.load(a.wav, sr=SR, mono=True, offset=a.desde, duration=a.dur + 0.3)
    compases = int(a.dur / (16 * SEMI))
    res = {}
    for nombre, ((lo, hi), pasos) in CAPAS.items():
        e = env_db(y, lo, hi)
        d = np.diff(e)
        k = int(0.003 * SR)
        d = np.convolve(d, np.ones(k) / k, mode="same")
        ts = []
        for c in range(compases):
            for p in pasos:
                t = (c * 16 + p) * SEMI
                i0, i1 = int(max(0, t - 0.035) * SR), int((t + 0.035) * SR)
                if i1 >= len(d):
                    continue
                j = i0 + int(np.argmax(d[i0:i1]))
                ts.append((j / SR - t) * 1000)
        res[nombre] = (float(np.median(ts)), float(np.std(ts)))
    base = res["bombo (30-120)"][0]
    for nombre, (m, s) in res.items():
        print(f"  {nombre:<24} {m - base:+6.1f} ms   (abs {m:+6.1f}, disp {s:4.1f})")


if __name__ == "__main__":
    main()
