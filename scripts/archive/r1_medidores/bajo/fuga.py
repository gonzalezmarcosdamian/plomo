"""A donde manda Demucs el bajo propio: energia por banda en bass / other / drums de cada rama."""
import glob
import sys
from pathlib import Path

import librosa
import numpy as np

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
SR = 22050
BANDAS = [(30, 100), (100, 200), (200, 400), (400, 1200)]


def energia(y, lo, hi):
    S = np.abs(librosa.stft(y, n_fft=4096, hop_length=1024)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=4096)
    return 10 * np.log10(S[(f >= lo) & (f < hi)].sum() + 1e-12)


for et in sys.argv[1:]:
    carpetas = sorted(glob.glob(str(RAIZ / f"postproduction/stems/htdemucs/{et}_0_35_*")))
    if not carpetas:
        print(et, "sin stems")
        continue
    c = Path(carpetas[-1])
    motor = librosa.load(RAIZ / f"postproduction/render/estudio/calco_interlocutor/{et}_stems/bajo.wav",
                         sr=SR, mono=True, duration=31.4)[0]
    st = {n: librosa.load(c / f"{n}.wav", sr=SR, mono=True, offset=0.0, duration=31.4)[0]
          for n in ("bass", "other", "drums")}
    print(f"\n{et}  (dB, misma escala)   banda: motor-bajo | demucs bass | other | drums")
    for lo, hi in BANDAS:
        print(f"  {lo:>4}-{hi:<5} {energia(motor, lo, hi):7.1f} | {energia(st['bass'], lo, hi):7.1f} | "
              f"{energia(st['other'], lo, hi):7.1f} | {energia(st['drums'], lo, hi):7.1f}")
