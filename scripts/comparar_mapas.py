"""Mapa propio contra el del real (mapa_stems.py), columna por columna: correlacion, desvio medio en dB y los
bloques de 8 compases que mas se alejan.
    python scripts/comparar_mapas.py <real.json> <propio.json> [compases]"""
import sys, json, numpy as np
R, P = (json.load(open(f)) for f in sys.argv[1:3]); n = int(sys.argv[3]) if len(sys.argv) > 3 else 224
r, p = np.clip(np.array(R['db'])[:n], -40, 3), np.clip(np.array(P['db'])[:n], -40, 3)
print(f"{'columna':<7} {'corr':>5} {'desvio':>6}  peores bloques de 8 (compas: propio-real)")
tot = []
for j, c in enumerate(R['columnas']):
    a, b = r[:, j], p[:, j]; act = (a > -38) | (b > -38)
    cc = np.corrcoef(a, b)[0, 1]; dv = np.abs(a - b)[act].mean(); tot.append(dv)
    blo = [(k, float((b[k:k + 8] - a[k:k + 8]).mean())) for k in range(0, n, 8)]
    peor = sorted(blo, key=lambda x: -abs(x[1]))[:5]
    print(f"{c:<7} {cc:5.2f} {dv:6.1f}  " + '  '.join(f'{k}:{d:+.0f}' for k, d in sorted(peor)))
print('desvio medio', round(float(np.mean(tot)), 2))
