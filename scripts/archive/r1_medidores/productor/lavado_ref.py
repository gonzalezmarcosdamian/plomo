"""El lavado de la entrada del drop en la referencia: forma en el tiempo, en frecuencia y nivel."""
import json, sys
import numpy as np, librosa
sys.path.insert(0, r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad")
from inventario import REF, BAR, SR, cargar
NF, HOP = 4096, 1024
TERC = 1000 * 2 ** (np.arange(7, 13) / 3)   # 5k .. 16k
def espectro(y):
    S = np.abs(librosa.stft(y.mean(axis=0), n_fft=NF, hop_length=HOP)) ** 2
    return librosa.fft_frequencies(sr=SR, n_fft=NF), librosa.frames_to_time(np.arange(S.shape[1]), sr=SR, hop_length=HOP), S
def exceso(S, f, t, base_sel):
    base = S[:, base_sel].mean(axis=1, keepdims=True)
    return np.maximum(S - base, 0)
if __name__ == "__main__":
    o, d = cargar(REF / "other.wav", 10.448), cargar(REF / "drums.wav", 10.448)
    f, t, So = espectro(o); _, _, Sd = espectro(d)
    X = exceso(So, f, t, (t >= 6 * BAR) & (t < 12 * BAR))
    k = (f >= 6000) & (f < 16000)
    env = [X[k][:, (t >= i * BAR / 4) & (t < (i + 1) * BAR / 4)].sum(axis=0).mean() for i in range(24)]
    env = 10 * np.log10(np.array(env) / max(env) + 1e-9)
    sel = t < 2.5 * BAR
    nivel = 10 * np.log10(X[k][:, sel].sum(axis=0).mean() / Sd[k][:, sel].sum(axis=0).mean())
    forma = []
    for fc in TERC:
        kk = (f >= fc / 2 ** (1 / 6)) & (f < fc * 2 ** (1 / 6))
        forma.append(X[kk][:, sel].sum())
    forma = 10 * np.log10(np.array(forma) / sum(forma))
    print("envolvente del exceso 6-16k por negra (dB re max), compases 1-6:", env.round(1).tolist())
    print(f"nivel del lavado en 6-16k, compases 1-2.5, respecto de la bateria: {nivel:.1f} dB")
    print("forma por tercio 5k-16k (dB re total):", dict(zip(TERC.round(0).tolist(), forma.round(1).tolist())))
    json.dump({"env": env.tolist(), "nivel_vs_bateria_db": float(nivel), "forma": forma.tolist()},
              open(r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad/lavado_ref.json", "w"))
