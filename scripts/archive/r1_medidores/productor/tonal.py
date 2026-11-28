import sys
import numpy as np, librosa
sys.path.insert(0, r"c:/Users/gonza/Documents/plomo/scripts")
sys.path.insert(0, r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad")
from comparar_calco import balance_tonal, TERCIOS, ancho
from inventario import MP3, cargar
ref = cargar(MP3, 268.548)
v0 = cargar(r"c:/Users/gonza/Documents/plomo/postproduction/render/estudio/calco_interlocutor/v0.wav", 0)
a, b = balance_tonal(ref.mean(axis=0), 44100), balance_tonal(v0.mean(axis=0), 44100)
for fc, x, y in zip(TERCIOS, a, b):
    print(f"{fc:7.0f} Hz  ref {x:6.1f}  v0 {y:6.1f}  dif {y-x:+5.1f}")
print("media |dif|", np.abs(b-a).mean())
print("ancho ref", ancho(ref, 44100), "v0", ancho(v0, 44100))
