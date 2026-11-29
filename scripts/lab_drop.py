"""Laboratorio del drop: 16 compases de una seccion del arreglo, con variantes, contra la vara de un estilo.

Por que existe. Renderizar los 7 minutos para probar un EQ cuesta dos minutos y 0.8 GB; 16 compases
del drop cuestan 3-20 s. El 2026-11-29 se hicieron ~30 variantes asi (kick un semitono abajo, el
pasaaltos del pad, la frase del bajo, clips por bus, ancho) contra 24 drops de Simon Vuarambon y
se llevo el drop de 6 bandas fuera del IQR a 0, antes de un solo render largo.

Ojo con la ventana: mide los PRIMEROS compases de la seccion. En el tema entero el drop se midio
del 8 al 24 y dio otra cosa (400-630 Hz +2.5 contra +0.6 aca), porque ahi suenan el rodado que
se abre y el barrido del pad. Lo que se decide aca se confirma en el render largo.

    python scripts/lab_drop.py data/estudio/formas/arreglo_vu4.json "" '{"loop.pistas.bajo.ganancia_db": -3}'
      ""         -> control
      loop.*     -> sobre el loop antes de armar (las automatizaciones se teselan bien)
      master.* / buses.* -> sobre la receta armada; lo demas -> pistas de la receta armada
    LOOP=<loop.json>  SECCION=drop  COMPASES=16  VARA=data/estudio/varas/vuarambon_drop.json
Marca con flechas lo que cae fuera del IQR de la vara.
"""
import sys, os, json, copy, time, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy.signal import butter, sosfilt
from plomo import estudio
from plomo.mezcla_motor import lufs_integrado
import arreglo
sys.stdout.reconfigure(encoding='utf-8')
SR = 44100
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V = json.load(open(os.environ.get('VARA', os.path.join(RAIZ, 'data', 'estudio', 'varas', 'vuarambon_drop.json')), encoding='utf-8'))
ED = V['bandas_hz']


def bandas(y):
    S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2; fr = np.fft.rfftfreq(len(y), 1 / SR)
    e = 10 * np.log10(np.array([S[(fr >= a) & (fr < b)].sum() for a, b in zip(ED[:-1], ED[1:])]) + 1e-20)
    g = (fr >= 30) & (fr < 150)
    return e - e[7], float(fr[g][np.argmax(S[g])])


def corr(y, a, b):
    sos = butter(4, [a, b], 'bandpass', fs=SR, output='sos')
    return float(np.corrcoef(sosfilt(sos, y[0]), sosfilt(sos, y[1]))[0, 1])


def poner(d, c, v):
    ks = c.split('.')
    for k in ks[:-1]:
        d = d.setdefault(k, {})
    if v is None:
        d.pop(ks[-1], None)
    else:
        d[ks[-1]] = v


def marca(x, rango):
    return ' ' if rango[0] <= x <= rango[-1] else ('↓' if x < rango[0] else '↑')


def medir(out):
    m = out['master']; e, pico = bandas(m.mean(0)); L = lufs_integrado(m.T, SR)
    cm, ca = corr(m, 250, 2000), corr(m, 2000, 16000)
    lin = ' '.join(f'{a}:{x - md:+.1f}{marca(x, (p25, p75))}' for a, x, md, p25, p75 in zip(ED, e, V['mediana'], V['p25'], V['p75']))
    fuera = sum(1 for x, p25, p75 in zip(e, V['p25'], V['p75']) if not p25 <= x <= p75)
    return (f'  vs Simon {lin}\n  LUFS {L:.2f}{marca(L, V["lufs_drop"])}  pico grave {pico:.0f} Hz{marca(pico, V["pico_grave_hz"])}  '
            f'corr medio {cm:.2f}{marca(cm, V["corr_medio"])} aire {ca:.2f}{marca(ca, V["corr_aire"])}  '
            f'limitador {out["info"].get("umbral_limitador_db")} dB  sat {out["info"].get("lufs_saturacion")}  bandas fuera {fuera}')


def main():
    forma0 = json.load(open(sys.argv[1], encoding='utf-8'))
    loop0 = json.load(open(os.environ.get('LOOP') or forma0.get('loop') or 'data/estudio/versiones/calco_v1d.json', encoding='utf-8'))
    sec, nc = os.environ.get('SECCION', 'drop'), int(os.environ.get('COMPASES', 16))
    print(f"Simon: LUFS {V['lufs_drop']}  pico {V['pico_grave_hz']}  corr medio {V['corr_medio']} aire {V['corr_aire']}")
    for arg in sys.argv[2:]:
        var = json.loads(arg) if arg else {}
        f, lp = copy.deepcopy(forma0), copy.deepcopy(loop0)
        for c, v in var.items():
            if c.startswith('loop.'):
                poner(lp, c[5:], v)
        f['secciones'] = [{**s, 'compases': nc} for s in f['secciones'] if s['nombre'] == sec][:1]
        rec = arreglo.armar(lp, f)
        for c, v in var.items():
            if c.startswith(('master.', 'buses.')):
                poner(rec, c, v)
            elif not c.startswith('loop.'):
                poner(rec['pistas'], c, v)
        t = time.time(); out = estudio.render(rec)
        picos = ' '.join(f'{b}:{20 * np.log10(np.abs(x).max() + 1e-12):+.1f}' for b, x in out['stems'].items())
        print(json.dumps(var, ensure_ascii=False)[:220] or '{}')
        print(medir(out), f'| picos bus {picos} | {time.time() - t:.0f}s', flush=True)


if __name__ == '__main__':
    main()
