import copy, json, sys
from pathlib import Path
import numpy as np, librosa, soundfile as sf
sys.path.insert(0, r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad")
from elegir_cama import AQUI, MP3, V0S, OBJ_PISO, SR, piso, medir, render_cama, balance_tonal, estudio
from detalle import banda, perfil_compas
sys.path.insert(0, r"c:/Users/gonza/Documents/plomo/scripts")
from juzgar import variacion
receta = json.loads((AQUI / "borrador_textura.json").read_text(encoding="utf-8"))
v0 = sum(sf.read(V0S / f"{b}.wav", dtype="float32")[0].T for b in ("bateria", "bajo", "melodico"))
ref = librosa.load(MP3, sr=SR, mono=False, offset=268.548, duration=v0.shape[1] / SR)[0]
rt = balance_tonal(ref.mean(axis=0), SR)
def prof(y):
    p = perfil_compas(banda(y.mean(axis=0), 6000, 12000)).reshape(16, 12).mean(axis=1)
    return 10*np.log10(p/p.max())
pr = prof(ref)
def var(y): return variacion(librosa.resample(y.mean(axis=0), orig_sr=SR, target_sr=22050), bpm=122)
print("ref perfil 6-12k:", pr.round(0), " variacion", round(var(ref), 3))
print("v0  perfil 6-12k:", prof(v0).round(0), " corr", np.corrcoef(prof(v0), pr)[0,1].round(2), " variacion", round(var(v0), 3))
CAND = {
 "Rain and Train x1 (16 compases)": {"archivo": "core:Loops/Texture/Rain and Train.wav", "notas": [[0, 64, 60, 127]]},
 "Rain and Train x2 (8)": {"archivo": "core:Loops/Texture/Rain and Train.wav", "notas": [[0, 32, 60, 127], [32, 32, 60, 127]]},
 "Grainy Sand x2 (8)": {"archivo": "core:Loops/Texture/Grainy Sand.aif", "notas": [[0, 32, 60, 127], [32, 32, 60, 127]]},
 "Wind Air God x4 (4)": {"archivo": "core:Loops/Texture/Wind Air God.wav", "notas": [[16*i, 16, 60, 127] for i in range(4)]},
}
for nombre, c in CAND.items():
    pista = copy.deepcopy(receta["pistas"]["textura"])
    pista.pop("patron"); pista["notas"] = c["notas"]; pista["fuente"]["archivo"] = c["archivo"]; pista["ganancia_db"] = 0.0
    cama = render_cama(receta, pista)[:, :v0.shape[1]]
    lo, hi = -80.0, 10.0
    for _ in range(18):
        g = (lo+hi)/2
        lo, hi = (g, hi) if piso(v0 + cama*10**(g/20))[16000] < OBJ_PISO[16000] else (lo, g)
    g = (lo+hi)/2
    y = v0 + cama*10**(g/20)
    m = medir(y, rt)
    e_cama = 10*np.log10((banda(cama.mean(axis=0)*10**(g/20), 6000, 16000)**2).mean() / (banda(v0.mean(axis=0), 6000, 16000)**2).mean())
    print(f"{nombre:<32} gan {g:6.1f}  piso {m['piso'][8000]:6.1f}/{m['piso'][16000]:6.1f}  coh {m['coh']:.2f} ancho {m['ancho']:.3f} tonal {m['tonal_media']:.2f}  "
          f"cama vs mezcla 6-16k {e_cama:5.1f} dB  perfil corr {np.corrcoef(prof(y), pr)[0,1]:.2f} {prof(y).round(0)}  variacion {var(y):.3f}")
