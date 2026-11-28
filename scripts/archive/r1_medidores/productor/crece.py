import sys
import numpy as np, librosa
sys.path.insert(0, r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad")
from inventario import REF, BAR, SR, db
sys.stdout.reconfigure(encoding="utf-8")
y, _ = librosa.load(REF/"other.wav", sr=SR, mono=True, offset=10.448, duration=22*BAR)
S = np.abs(librosa.stft(y, n_fft=8192, hop_length=2048))**2
f = librosa.fft_frequencies(sr=SR, n_fft=8192)
t = librosa.frames_to_time(np.arange(S.shape[1]), sr=SR, hop_length=2048)
C = librosa.feature.chroma_stft(S=S, sr=SR, n_fft=8192)
NOM = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
print("compas  150-400  400-1k  1-3k   pico espectral 150-1k     chroma top3        onsets/compas")
on = librosa.onset.onset_detect(y=y, sr=SR, units="time", hop_length=512)
for c in range(22):
    k = (t >= c*BAR) & (t < (c+1)*BAR)
    e = S[:, k].mean(axis=1)
    def b(lo, hi): return db(e[(f>=lo)&(f<hi)].sum())
    m = (f>=150)&(f<1000)
    pk = f[m][np.argsort(e[m])[-3:]][::-1]
    ch = C[:, k].mean(axis=1); top = np.argsort(ch)[-3:][::-1]
    n_on = ((on >= c*BAR) & (on < (c+1)*BAR)).sum()
    print(f"  {137+c:4d}  {b(150,400):6.1f}  {b(400,1000):6.1f} {b(1000,3000):6.1f}   "
          f"{' '.join(f'{p:5.0f}' for p in pk)}   {' '.join(NOM[i] for i in top):<12}  {n_on}")
