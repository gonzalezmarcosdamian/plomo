"""Mapa de un tema compas a compas por stem y banda (dB relativos al p95 de cada columna).

Es la estructura de un tema escrita como dato: que suena en cada compas y en que registro (kick, clap,
percusion, hat, bajo, melodico grave/medio/agudo, voz). `calco_kml.py` arma las curvas de cada pista desde el
mapa del real y `comparar_mapas.py` mide el propio contra el. Ojo: cada columna se normaliza a su propio p95,
asi que el mapa compara FORMAS, no el balance entre stems (para eso, el nivel de cada stem por seccion).
    python scripts/mapa_stems.py <dir_stems> <bpm> <offset_s> [nombres drums,bass,other,vocals] [--json salida]"""
import sys, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
d, bpm, off = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
nom = (sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith('--') else 'drums,bass,other,vocals').split(',')
COL = [('kick', 0, 30, 120), ('clap', 0, 200, 1400), ('perc', 0, 1400, 5000), ('hat', 0, 6000, 12000),
       ('bajo', 1, 40, 250), ('m_lo', 2, 100, 400), ('m_mid', 2, 400, 2500), ('m_hi', 2, 2500, 12000), ('voz', 3, 150, 8000)]
Y = []
for n in nom:
    y, sr = sf.read(f'{d}/{n}.wav'); Y.append(y.mean(1) if y.ndim > 1 else y)
bar = 240 / bpm; nb = int((len(Y[0]) / sr - off) // bar)
M = np.zeros((nb, len(COL)))
for j, (c, s, a, b) in enumerate(COL):
    x = sosfilt(butter(4, [a, min(b, sr / 2 - 100)], 'bandpass', fs=sr, output='sos'), Y[s])
    for i in range(nb):
        seg = x[int((off + i * bar) * sr):int((off + (i + 1) * bar) * sr)]
        M[i, j] = 10 * np.log10(np.mean(seg ** 2) + 1e-14)
M = M - np.percentile(M, 95, axis=0)
if '--json' in sys.argv:
    json.dump({'columnas': [c[0] for c in COL], 'bpm': bpm, 'offset_s': off, 'db': M.round(1).tolist()},
              open(sys.argv[sys.argv.index('--json') + 1], 'w'))
print('comp  ' + ' '.join(f'{c[0]:>6}' for c in COL))
for i in range(0, nb, 2):
    print(f'{i:4d}  ' + ' '.join(f'{max(v, -40):6.0f}' for v in M[i:i + 2].mean(0)))
