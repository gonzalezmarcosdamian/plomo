"""Analisis del stem de bajo real de Interlocutor: octava, alturas, celula, duraciones, bombo."""
import sys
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

bass = librosa.load(ST / "bass.wav", sr=SR, mono=True, offset=DESDE, duration=DUR)[0]
drums = librosa.load(ST / "drums.wav", sr=SR, mono=True, offset=DESDE, duration=DUR)[0]
bass_st = librosa.load(ST / "bass.wav", sr=SR, mono=False, offset=DESDE, duration=DUR)[0]


def banda(y, lo, hi):
    sos = butter(4, [lo, hi], "bandpass", fs=SR, output="sos")
    return sosfiltfilt(sos, y)


# 1) espectro promedio: picos
S = np.abs(librosa.stft(bass, n_fft=16384, hop_length=2048)) ** 2
f = librosa.fft_frequencies(sr=SR, n_fft=16384)
e = S.mean(axis=1)
m = (f > 20) & (f < 800)
edb = 10 * np.log10(e[m] / e[m].max() + 1e-12)
fm = f[m]
from scipy.signal import find_peaks
pk, _ = find_peaks(edb, height=-30, distance=3)
print("picos espectrales (Hz, dB):")
for i in pk[np.argsort(-edb[pk])][:20]:
    nota = librosa.hz_to_note(fm[i])
    print(f"  {fm[i]:7.1f} Hz  {edb[i]:6.1f} dB  {nota}")

# energia por banda
for lo, hi in [(20, 50), (50, 100), (100, 200), (200, 400), (400, 800), (800, 2000)]:
    mm = (f >= lo) & (f < hi)
    print(f"  banda {lo}-{hi}: {10*np.log10(e[mm].sum()/e[(f>20)&(f<2000)].sum()):6.1f} dB")

# 2) bombo: onsets en drums 30-120
kd = np.abs(banda(drums, 30, 120))
hop = 64
env_k = np.array([kd[i:i + hop].mean() for i in range(0, len(kd) - hop, hop)])
pk_k, _ = find_peaks(env_k, height=env_k.max() * 0.3, distance=int(0.3 * SR / hop))
tk = pk_k * hop / SR
print("\nbombo: primeros golpes (s):", np.round(tk[:8], 3), "n=", len(tk))
# fase de la grilla: el bombo deberia caer en negras
fase = np.median((tk - 0) % NEGRA)
print("fase bombo vs negra desde DESDE:", round(fase * 1000, 1), "ms  negra=", round(NEGRA * 1000, 1))
