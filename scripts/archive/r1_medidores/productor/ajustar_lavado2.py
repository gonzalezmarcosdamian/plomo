import copy, json, sys
from pathlib import Path
import numpy as np, soundfile as sf
AQUI = Path(r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad")
sys.path.insert(0, str(AQUI))
from elegir_lavado import rasgos, ENV_REF, FORMA_REF, OBJ, V0S, estudio
receta = json.loads(Path(r"c:/Users/gonza/Documents/plomo/data/estudio/calco_interlocutor.json").read_text(encoding="utf-8"))
_, _, e_bat = rasgos(sf.read(V0S / "bateria.wav", dtype="float32")[0].T)
auto = [[0, -4], [2, -3], [4, -1], [6, 0], [8, -3], [10, -5.5], [12, -12], [14, -14.75], [16, -16.5], [18, -19.5], [20, -19.5], [22, -22.75], [28, -27], [40, -40], [56, -60], [64, -90]]
for vuelta in range(3):
    p = {"bus": "fx", "fuente": {"tipo": "sample", "archivo": "core:Loops/Texture/Rain and Train.wav", "cortar": True},
         "notas": [[0, 64, 60, 127]], "cadena": [{"tipo": "HighpassFilter", "cutoff_frequency_hz": 4000}] * 3,
         "automatizacion": [{"objetivo": "volumen", "puntos": auto}], "ganancia_db": 0.0}
    r = copy.deepcopy(receta); r["pistas"] = {"lavado": p}; r["master"] = {"omitir": True}
    env, forma, e = rasgos(estudio.render(r)["stems"]["fx"])
    g = OBJ["nivel_vs_bateria_db"] - 10*np.log10(e/e_bat)
    print(f"vuelta {vuelta}: tiempo {np.abs(env-ENV_REF).mean():.2f} color {np.abs(forma-FORMA_REF).mean():.2f} env {env.round(1).tolist()} gan {g:.1f}")
    # corregir los 12 puntos medidos por el error (amortiguado)
    err = env - ENV_REF
    auto = [[pt, round(v - (0.8*err[pt//2] if pt <= 22 else 0), 2)] for pt, v in auto]
    mx = max(v for _, v in auto); auto = [[pt, round(v - mx, 2)] for pt, v in auto]
print(json.dumps(auto)); print("gan", round(g, 1))
