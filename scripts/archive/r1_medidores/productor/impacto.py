import sys
import numpy as np, librosa
sys.path.insert(0, r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad")
from inventario import REF, BAR, SR, cargar, db
sys.stdout.reconfigure(encoding="utf-8")
o = cargar(REF/"other.wav", 10.448).mean(axis=0)
S = np.abs(librosa.stft(o, n_fft=4096, hop_length=1024))**2
f = librosa.fft_frequencies(sr=SR, n_fft=4096)
t = librosa.frames_to_time(np.arange(S.shape[1]), sr=SR, hop_length=1024)
base = S[:, (t >= 6*BAR) & (t < 12*BAR)].mean(axis=1)
k = (f >= 4000) & (f < 18000)
print("other 4-18k por medio compas, compases 1-6: exceso sobre compases 7-12 (dB), centroide del exceso, planitud")
for i in range(12):
    sel = (t >= i*BAR/2) & (t < (i+1)*BAR/2)
    e = S[:, sel].mean(axis=1)
    exc = np.maximum(e[k] - base[k], 0)
    cen = (f[k]*exc).sum()/max(exc.sum(),1e-20)
    fl = np.exp(np.mean(np.log(e[k]+1e-20)))/e[k].mean()
    print(f"  {1+i/2:4.1f}  {db(e[k].sum()/base[k].sum()):+5.1f} dB  centroide exceso {cen:6.0f} Hz  planitud {fl:.3f}")
# tercios del exceso en compases 1-2
print("exceso compases 1-2 por tercio:")
e12 = S[:, t < 2*BAR].mean(axis=1)
for fc in 1000*2**(np.arange(0, 13)/3):
    kk = (f >= fc/2**(1/6)) & (f < fc*2**(1/6))
    print(f"   {fc:6.0f} {db(e12[kk].sum()/base[kk].sum()):+5.1f}")
# vocals antes del drop
v = cargar(REF/"vocals.wav", 0, 10.6).mean(axis=0)
hop = int(BAR/8*SR)
env = [db((v[i:i+hop]**2).mean()) for i in range(0, len(v)-hop, hop)]
print("vocals por corchea, s 0..10.6 (drop en 10.448):")
print(" ".join(f"{x:.0f}" for x in env))
seg = v[int(3.0*SR):int(10.4*SR)]
y22 = librosa.resample(seg, orig_sr=SR, target_sr=22050)
f0, vf, _ = librosa.pyin(y22, fmin=70, fmax=1200, sr=22050, frame_length=2048)
print("vocals 3-10.4 s: con altura", f"{np.mean(vf):.0%}", "alturas:", sorted(set(librosa.hz_to_note(f0[vf]))) [:20] if vf.any() else "-")
fl = librosa.feature.spectral_flatness(y=y22)[0]
cen = librosa.feature.spectral_centroid(y=y22, sr=22050)[0]
print("planitud mediana", np.median(fl).round(3), "centroide mediano", np.median(cen).round(0))
# centroide por medio compas
hb = int(BAR/2*22050/512)
print("centroide por medio compas:", [int(np.median(cen[i:i+hb])) for i in range(0, len(cen), hb)])
