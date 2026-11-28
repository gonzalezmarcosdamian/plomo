"""Grilla del bombo y celula del bajo, por semicorchea, en los 16 compases."""
from pathlib import Path

import librosa
import numpy as np
from scipy.signal import butter, sosfiltfilt

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
ST = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049"
SR = 22050
DESDE, DUR, BPM = 10.448, 31.48, 122.0
NEGRA = 60 / BPM
SEMI = NEGRA / 4
MARGEN = 0.5  # leo un poco antes para ver el compas previo

bass = librosa.load(ST / "bass.wav", sr=SR, mono=True, offset=DESDE - MARGEN, duration=DUR + 2 * MARGEN)[0]
drums = librosa.load(ST / "drums.wav", sr=SR, mono=True, offset=DESDE - MARGEN, duration=DUR + 2 * MARGEN)[0]


def banda(y, lo, hi):
    sos = butter(4, [lo, hi], "bandpass", fs=SR, output="sos")
    return sosfiltfilt(sos, y)


def env(y, lo, hi, hop=32):
    b = banda(y, lo, hi) ** 2
    n = len(b) // hop
    return np.sqrt(b[: n * hop].reshape(n, hop).mean(axis=1)), hop


# fase del bombo: plegar la envolvente 30-120 de drums sobre una negra
ek, hop = env(drums, 30, 120)
t = np.arange(len(ek)) * hop / SR - MARGEN
dentro = (t >= 0) & (t < DUR)
fase = (t[dentro] % NEGRA)
nb = 64
idx = (fase / NEGRA * nb).astype(int)
plg = np.bincount(idx, weights=ek[dentro], minlength=nb) / np.bincount(idx, minlength=nb)
# el golpe: subida mas fuerte
d = np.diff(np.r_[plg, plg[0]])
k_on = np.argmax(np.r_[plg[1:], plg[0]] - plg)
k_pk = np.argmax(plg)
print(f"bombo: pico en la negra a {k_pk / nb * NEGRA * 1000:.0f} ms, subida a {k_on / nb * NEGRA * 1000:.0f} ms (negra {NEGRA*1000:.0f})")
T0 = (k_on + 1) / nb * NEGRA  # inicio del golpe respecto de DESDE
# lo dejo en multiplo de negra mas cercano a 0
T0 = T0 - NEGRA * round(T0 / NEGRA)
print(f"T0 (inicio de golpe del bombo relativo al drop) = {T0*1000:.1f} ms")
np.save(Path(__file__).with_name("t0.npy"), np.array([T0]))

# celula del bajo: por semicorchea, energia en bandas, 16 compases x 16 pasos
bandas = {"sub 30-60": (30, 60), "D2 60-95": (60, 95), "cuerpo 95-400": (95, 400)}
for nombre, (lo, hi) in bandas.items():
    e, hop = env(bass, lo, hi, hop=16)
    te = np.arange(len(e)) * hop / SR - MARGEN
    mat = np.zeros((16, 16))
    for c in range(16):
        for p in range(16):
            a = T0 + (c * 16 + p) * SEMI
            m = (te >= a) & (te < a + SEMI)
            mat[c, p] = e[m].mean()
    db = 20 * np.log10(mat / mat.max() + 1e-9)
    print(f"\n{nombre}  (dB rel. max, compases x pasos)")
    print("      " + " ".join(f"{p:>3}" for p in range(16)))
    for c in range(16):
        print(f"  c{c+1:<2} " + " ".join(f"{v:3.0f}" for v in db[c]))
    print("  prom " + " ".join(f"{v:3.0f}" for v in 20 * np.log10(mat.mean(0) / mat.max() + 1e-9)))

# envolvente fina plegada sobre una negra, para bajo (35-260) y bombo
for nombre, y, lo, hi in [("bajo 35-260", bass, 35, 260), ("bajo 95-400", bass, 95, 400),
                          ("bajo 30-60", bass, 30, 60), ("bombo", drums, 30, 120)]:
    e, hop = env(y, lo, hi, hop=32)
    te = np.arange(len(e)) * hop / SR - MARGEN
    m = (te >= 0) & (te < DUR)
    fz = ((te[m] - T0) % NEGRA) / NEGRA
    nb = 24
    ii = (fz * nb).astype(int) % nb
    p = np.bincount(ii, weights=e[m], minlength=nb) / np.bincount(ii, minlength=nb)
    print(f"\n{nombre} plegado en la negra (24 cajas, dB rel max):")
    print("  " + " ".join(f"{v:4.0f}" for v in 20 * np.log10(p / p.max())))
