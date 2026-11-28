import sys
import numpy as np, librosa
from scipy.signal import coherence
sys.path.insert(0, r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad")
from inventario import REF, V0, MP3, SR, cargar, db
sys.stdout.reconfigure(encoding="utf-8")
OCT = [250, 500, 1000, 2000, 4000, 8000, 16000]
def piso(y):
    m = y.mean(axis=0)
    S = np.abs(librosa.stft(m, n_fft=2048, hop_length=256)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=2048)
    out = []
    for fc in OCT:
        k = (f >= fc/np.sqrt(2)) & (f < fc*np.sqrt(2))
        e = S[k].sum(axis=0)
        out.append((db(np.percentile(e, 10)) - db(e.mean()), db(np.percentile(e, 50)) - db(e.mean())))
    return out
def coh(y):
    f, C = coherence(y[0], y[1], fs=SR, nperseg=4096)
    return [C[(f >= fc/np.sqrt(2)) & (f < fc*np.sqrt(2))].mean() for fc in OCT]
casos = {
 "REF drums": cargar(REF/"drums.wav", 10.448), "V0 drums": cargar(V0/"drums.wav", 0),
 "REF other": cargar(REF/"other.wav", 10.448), "V0 other": cargar(V0/"other.wav", 0),
 "REF mezcla": cargar(MP3, 268.548), "V0 mezcla": cargar(r"c:/Users/gonza/Documents/plomo/postproduction/render/estudio/calco_interlocutor/v0.wav", 0),
}
print("piso = percentil 10 de la energia por octava, en dB respecto de la media (mas cerca de 0 = nunca se calla)")
print(f"{'':<12}" + "".join(f"{fc:>14}" for fc in OCT))
for k, y in casos.items():
    p = piso(y)
    print(f"{k:<12}" + "".join(f"{a:7.1f}/{b:5.1f} " for a, b in p))
print("\ncoherencia L-R por octava (1 = mono/paneado, 0 = decorrelado: reverb, ruido, loops estereo)")
for k, y in casos.items():
    print(f"{k:<12}" + "".join(f"{c:14.2f}" for c in coh(y)))
