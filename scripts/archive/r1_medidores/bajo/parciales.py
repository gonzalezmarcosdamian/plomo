"""Nivel de cada parcial candidato por paso del ciclo de medio compas (D1 contra A1)."""
from pathlib import Path

import librosa
import numpy as np

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
ST = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049"
SR = 22050
DESDE, DUR, BPM = 10.448, 31.48, 122.0
SEMI = 60 / BPM / 4
T0 = float(np.load(Path(__file__).with_name("t0.npy"))[0])
import sys
if len(sys.argv) > 1:
    y = librosa.load(sys.argv[1], sr=SR, mono=True, duration=DUR)[0]
else:
    y = librosa.load(ST / "bass.wav", sr=SR, mono=True, offset=DESDE + T0, duration=DUR)[0]
N = 4096
NF = 65536
win = np.hanning(N)
fz = np.fft.rfftfreq(NF, 1 / SR)
PARC = {"D1 36.7": 36.7, "A1 55": 55.0, "D2 73.4": 73.4, "E2 82": 82.4, "A2 110": 110.0,
        "D3 147": 146.8, "E3 165": 164.8, "F#3 183": 183.5, "A3 220": 220.0, "kick 48": 48.0}
filas = []
for k in range(16):  # medias semicorcheas... uso pasos enteros y medios
    pos = k / 2
    acum = np.zeros(fz.size)
    for c in range(32):
        centro = int(((c * 8) * SEMI + pos * SEMI + SEMI / 2) * SR)
        a = centro - N // 2
        if a < 0 or a + N > len(y):
            continue
        acum += np.abs(np.fft.rfft(y[a:a + N] * win, NF)) ** 2
    filas.append((pos, {n: acum[(fz > f - 2) & (fz < f + 2)].max() for n, f in PARC.items()}))
mx = max(max(d.values()) for _, d in filas)
print("paso  " + " ".join(f"{n:>8}" for n in PARC))
for pos, d in filas:
    print(f"{pos:4.1f}  " + " ".join(f"{10*np.log10(d[n]/mx):8.1f}" for n in PARC))
