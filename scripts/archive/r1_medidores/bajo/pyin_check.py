"""Que lee pyin en cada paso del ciclo (para saber de donde sale el Eb de copiar_tema)."""
from pathlib import Path

import librosa
import numpy as np

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
ST = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049"
SR = 22050
DESDE, DUR, BPM = 10.448, 31.48, 122.0
SEMI = 60 / BPM / 4
T0 = float(np.load(Path(__file__).with_name("t0.npy"))[0])
y = librosa.load(ST / "bass.wav", sr=SR, mono=True, offset=DESDE + T0, duration=DUR)[0]
for fmin, fmax, fl in [(30, 100, 4096), (55, 160, 2048)]:
    f0, vf, vp = librosa.pyin(y, fmin=fmin, fmax=fmax, sr=SR, frame_length=fl, hop_length=256)
    t = librosa.times_like(f0, sr=SR, hop_length=256)
    paso = ((t / SEMI) % 8).astype(int)
    print(f"\npyin {fmin}-{fmax} Hz, ventana {fl}: nota mas votada por paso (con voz)")
    for k in range(8):
        m = (paso == k) & vf & np.isfinite(f0)
        if not m.any():
            print(f"  paso {k}: sin voz")
            continue
        notas = np.round(librosa.hz_to_midi(f0[m])).astype(int)
        vals, cnt = np.unique(notas, return_counts=True)
        o = np.argsort(-cnt)[:3]
        print(f"  paso {k}: voz {m.sum() / (paso == k).sum():.0%}  " +
              "  ".join(f"{librosa.midi_to_note(vals[i], unicode=False)}:{cnt[i] / m.sum():.0%}" for i in o))
