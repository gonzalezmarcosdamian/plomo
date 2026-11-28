"""Ataques del bajo (flujo espectral) y altura fina por media semicorchea, plegados en el ciclo."""
from pathlib import Path

import librosa
import numpy as np

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
ST = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049"
SR = 22050
DESDE, DUR, BPM = 10.448, 31.48, 122.0
NEGRA = 60 / BPM
SEMI = NEGRA / 4
T0 = float(np.load(Path(__file__).with_name("t0.npy"))[0])
y = librosa.load(ST / "bass.wav", sr=SR, mono=True, offset=DESDE + T0, duration=DUR)[0]
yd = librosa.load(ST / "drums.wav", sr=SR, mono=True, offset=DESDE + T0, duration=DUR)[0]

# flujo espectral 40-400 Hz, hop chico
HOP = 64
S = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP))
f = librosa.fft_frequencies(sr=SR, n_fft=2048)
m = (f >= 40) & (f <= 400)
L = np.log1p(100 * S[m])
flux = np.maximum(0, np.diff(L, axis=1)).sum(axis=0)
t = (np.arange(flux.size) + 1) * HOP / SR
for ciclo, nombre in [(16, "compas"), (8, "medio compas")]:
    cajas = ciclo * 4
    ii = ((t / SEMI) % ciclo * 4).astype(int) % cajas
    p = np.bincount(ii, weights=flux, minlength=cajas) / np.bincount(ii, minlength=cajas)
    p = p / p.max()
    print(f"flujo de ataque del bajo plegado en el {nombre} (cuartos de semicorchea), x10:")
    for paso in range(ciclo):
        print(f"  paso {paso:>2}: " + " ".join(f"{10*v:4.1f}" for v in p[paso*4:(paso+1)*4]))

# energia de drums en 95-400 por paso (posible fuga del bombo en el stem de bajo)
Sd = np.abs(librosa.stft(yd, n_fft=2048, hop_length=HOP)) ** 2
Sb = S ** 2
mb = (f >= 95) & (f <= 400)
tt = np.arange(Sd.shape[1]) * HOP / SR
ii = ((tt / SEMI) % 8).astype(int)
ed = np.bincount(ii, weights=Sd[mb].sum(0), minlength=8) / np.bincount(ii, minlength=8)
eb = np.bincount(ii, weights=Sb[mb].sum(0), minlength=8) / np.bincount(ii, minlength=8)
print("\n95-400 Hz por paso (dB rel max propio): drums | bass")
for k in range(8):
    print(f"  paso {k}: {10*np.log10(ed[k]/ed.max()):6.1f} | {10*np.log10(eb[k]/eb.max()):6.1f}")

# altura fina por paso: ventana de 2048 (93 ms), cero-relleno, promedio de los 32 ciclos
NF = 65536
win = np.hanning(2048)
fz = np.fft.rfftfreq(NF, 1 / SR)
print("\npico fino por paso (centro de cada semicorchea): region 2a arm (60-90), 3a (100-120), 4a (135-165), 6a (205-240)")
for k in range(8):
    acum = np.zeros(fz.size)
    for c in range(32):
        centro = int(((c * 8 + k) * SEMI + SEMI / 2) * SR)
        a = centro - 1024
        if a < 0 or a + 2048 > len(y):
            continue
        acum += np.abs(np.fft.rfft(y[a:a + 2048] * win, NF)) ** 2
    fila = []
    for lo, hi in [(60, 90), (100, 120), (135, 165), (205, 240)]:
        mm = (fz >= lo) & (fz <= hi)
        j = np.argmax(acum[mm])
        fila.append(f"{fz[mm][j]:6.1f}")
    tot = 10 * np.log10(acum[(fz > 30) & (fz < 400)].sum())
    print(f"  paso {k}: " + "  ".join(fila) + f"   nivel {tot:6.1f} dB")
print("  referencia: D2 73.4 Eb2 77.8 | A2 110.0 | D3 146.8 Eb3 155.6 | A3 220 Bb3 233")
