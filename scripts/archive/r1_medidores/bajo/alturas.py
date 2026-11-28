"""Alturas del bajo real, plegadas sobre el ciclo de medio compas (32 repeticiones)."""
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
HOP = 128
BPO = 36
fmin = librosa.note_to_hz("C1")
C = np.abs(librosa.cqt(y, sr=SR, hop_length=HOP, fmin=fmin, n_bins=BPO * 4 + 12, bins_per_octave=BPO,
                       filter_scale=1.0))
freqs = librosa.cqt_frequencies(C.shape[0], fmin=fmin, bins_per_octave=BPO)
t = np.arange(C.shape[1]) * HOP / SR
CICLO = 8  # pasos
paso = ((t / SEMI) % CICLO)
cajas = 16  # medias semicorcheas
ii = (paso * cajas / CICLO).astype(int)
P = np.zeros((C.shape[0], cajas))
for k in range(cajas):
    P[:, k] = C[:, ii == k].mean(axis=1)
Pdb = 20 * np.log10(P / P.max() + 1e-9)
print("por media-semicorchea del ciclo de 8 pasos: las 4 alturas mas fuertes (nota, dB)")
for k in range(cajas):
    orden = np.argsort(-Pdb[:, k])
    tops = []
    for j in orden:
        if all(abs(j - o) > 2 for o, _ in tops):
            tops.append((j, Pdb[j, k]))
        if len(tops) == 4:
            break
    print(f"  paso {k/2:4.1f}: " + "  ".join(f"{librosa.hz_to_note(freqs[j]):>5} {v:5.1f}" for j, v in tops))

# perfil de alturas sumado en todo el tramo, en notas (pico por semitono)
tot = C.mean(axis=1)
tdb = 20 * np.log10(tot / tot.max())
print("\nperfil total (bins con > -18 dB):")
for j in range(len(freqs)):
    if tdb[j] > -18 and (j == 0 or tdb[j] >= tdb[j - 1]) and (j == len(freqs) - 1 or tdb[j] >= tdb[j + 1]):
        print(f"  {freqs[j]:7.1f} Hz {librosa.hz_to_note(freqs[j]):>5} {tdb[j]:6.1f}")

# variacion entre compases: correlacion del cromagrama por compas
chroma = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=512, fmin=fmin, n_octaves=4)
nb = chroma.shape[1] // 16
por = np.array([chroma[:, c * nb:(c + 1) * nb].mean(axis=1) for c in range(16)])
nombres = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
print("\ncroma por compas (las 3 clases mas fuertes):")
for c in range(16):
    o = np.argsort(-por[c])[:3]
    print(f"  c{c+1:<2} " + " ".join(f"{nombres[i]}:{por[c, i]:.2f}" for i in o))
