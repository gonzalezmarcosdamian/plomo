import json, sys
from pathlib import Path
import numpy as np, soundfile as sf
RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
sys.path.insert(0, str(RAIZ / "src"))
from plomo import estudio
receta = json.loads((RAIZ / "data/estudio/calco_interlocutor.json").read_text(encoding="utf-8"))
receta["master"] = {"omitir": True}
V0S = RAIZ / "postproduction/render/estudio/calco_interlocutor/v0_stems"
a = estudio.render(receta)["stems"]
b = estudio.render(receta)["stems"]
for bus in ("bateria", "bajo", "melodico"):
    v0 = sf.read(V0S / f"{bus}.wav", dtype="float32")[0].T
    d1 = 20*np.log10(np.abs(a[bus][:, :v0.shape[1]] - v0).max() + 1e-12)
    d2 = 20*np.log10(np.abs(a[bus] - b[bus]).max() + 1e-12)
    rms = lambda x: 10*np.log10((x**2).mean()+1e-20)
    print(f"{bus:<9} vs v0: max {d1:6.1f} dBFS, rms dif {rms(a[bus][:, :v0.shape[1]] - v0):6.1f} (rms bus {rms(v0):6.1f})   render1 vs render2: max {d2:6.1f}")
# por pista del bus melodico
for p in ("pad", "bajo"):
    x = estudio.render(receta, solo=[p, "kick"] if receta["pistas"][p].get("sidechain") else [p])["stems"]
    y = estudio.render(receta, solo=[p, "kick"] if receta["pistas"][p].get("sidechain") else [p])["stems"]
    for bus in x:
        print(f"  solo {p} bus {bus}: render1 vs render2 max {20*np.log10(np.abs(x[bus]-y[bus]).max()+1e-12):6.1f}")
