"""Calco de Keep My Letters (Tantum, Hyunji-A - Simon Vuarambon Remix): el loop kml_vN y la forma arreglo_kmlN.

Por que existe. El DJ sobre vu4, que metia la maqueta en el rango de 24 temas de Vuarambon (2026-11-29):
"escucha uno real escucha este compara e itera, hasta que tengan misma estructura y efectos y todo, no tan
robotico, EMPEORO". Los promedios de un estilo no suenan a un tema; esto calca UNO entero:
- la ESTRUCTURA: una sola seccion de 224 compases donde cada pista sigue compas a compas, con su volumen, la
  curva del stem y la banda del real que le corresponde (`mapa.json`, Demucs del tema entero). Donde el real
  salta mas de 6 dB de un compas al otro la curva es un escalon: una rampa lineal llenaba el agujero (kml1);
- el MATERIAL: bajo y acordes transcriptos de 32 compases del drop (copiar_tema.py), en la tonalidad del real;
- los EFECTOS medidos con traducir.py sobre el drop de los dos: el clap y la percusion empujan 4.5 ms, el
  sidechain del bajo es de 14 dB y el bajo mono, el melodico casi no bombea, el filtro del pad sigue el brillo
  del other del real (`centroide_other.json`), los hats bombean con el bombo;
- el BALANCE por seccion, contra los stems del real corrigiendo lo que Demucs le corre a nuestra mezcla.

Los MIDI son transcripciones de un tema comercial: no se versionan (postproduction/calcos/keep_my_letters/).
Se regeneran con, por ejemplo,
    python scripts/copiar_tema.py "<Keep My Letters.mp3>" --desde 322.9 --compases 8 --bpm 122 --salida postproduction/calcos/keep_my_letters/kml_midi
(y 338.6, 354.4, 370.1 para kml_midi2..4: compases 164, 172, 180 y 188 con la grilla en 0.32 s).
OJO: la grilla real de KML esta en 0.21 s, no en 0.32: el bombo arranca 110 ms antes (medido en el stem de bateria,
compases 20, 100, 170 y 200, 2026-11-30). 110 ms son 0.9 semicorcheas a 122 BPM, asi que la transcripcion cuantizo
cada nota del bajo UNA SEMICORCHEA ANTES de donde esta (kml1-kml23 tocaron el bajo adelantado contra el bombo).
`grilla_real` la corre +0.25 pulsos; una transcripcion nueva se hace con --desde 322.79 (= 0.21 + 164 compases).

    python scripts/calco_kml.py 11 data/estudio/calcos/keep_my_letters/ajustes_kml11.json
    python scripts/arreglo.py data/estudio/versiones/kml_v11.json data/estudio/formas/arreglo_kml11.json
    python scripts/estudio.py data/estudio/arreglos/arreglo_kml11.json --etiqueta kml11
"""
import copy, json, sys
from pathlib import Path
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / 'data' / 'estudio' / 'calcos' / 'keep_my_letters'
MIDI = RAIZ / 'postproduction' / 'calcos' / 'keep_my_letters'
N = sys.argv[1]; AJ = json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv) > 2 else {}
OFF = AJ.get('offset', {})
CICLO = 32 if AJ.get('loop32') else 16    # compases del loop: 32 rompe la repeticion a 16 que no tiene el real
TR = AJ.get('transponer', 2)            # semitonos sobre KML (Do menor): 2 = Re menor, 0 = la tonalidad del real
leer = lambda p: json.loads(Path(p).read_text(encoding='utf-8'))  # noqa: E731
escribir = lambda p, d: Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')  # noqa: E731
MAPA = leer(DATOS / 'mapa.json'); COL = MAPA['columnas']; DB = np.array(MAPA['db'])
NB = 224
col = lambda c: np.clip(DB[:NB, COL.index(c)], -60, 0)  # noqa: E731

# ------------------------------------------------------------------ loop
loop = leer(RAIZ / 'data/estudio/versiones/vu_v4.json'); P = loop['pistas']
BAJO8 = [  # (pulso en el compas, dur, altura) transcripto de KML +2 st; Do#1 -> Do1 (pyin) -> Re1
    [(0.5, .46, 36), (1.25, .46, 26), (1.75, .46, 36), (2.5, .46, 36), (3.25, .46, 26), (3.75, .46, 36)],
    [(0.5, .46, 36), (1.75, .23, 36), (2.5, .46, 36), (3.25, .46, 26), (3.75, .46, 34)],
    [(0.5, .46, 34), (1.0, .23, 33), (1.75, .23, 34), (2.5, .46, 34), (3.25, .46, 26), (3.75, .46, 34)],
    [(0.5, .46, 34), (1.0, .23, 32), (1.25, .46, 26), (1.75, .23, 34), (2.5, .46, 36), (3.25, .46, 26), (3.75, 1.15, 38)],
    [(1.25, .46, 26), (1.75, .23, 38), (2.5, .46, 38), (3.75, .23, 38)],
    [(0.5, .46, 38), (1.25, .46, 26), (1.75, .23, 38), (2.25, .69, 38), (3.75, .23, 29)],
    [(0.5, .46, 29), (1.25, .23, 26), (1.75, .23, 29), (2.5, .46, 29), (3.25, .23, 26), (3.75, .23, 29)],
    [(0.5, .46, 29), (1.25, .46, 26), (1.75, .23, 29), (2.75, .23, 48), (3.75, .23, 36)]]
ACORDES8 = [[60, 64, 67], [57, 60, 64], [50, 53, 57], [57, 62, 64], [57, 62, 64], [57, 60, 64, 67], [60, 64, 67], [55, 60, 62]]
sys.path.insert(0, str(RAIZ / 'src'))
from plomo.midi import leer as leer_midi
CORRIMIENTO = 0.25 if AJ.get('grilla_real') else 0.0   # ver el docstring: la transcripcion se hizo con la grilla 110 ms tarde
def _midi(nombre):                       # compases 164-171 y 172-179 de KML, +2 st; Do#1 (25) es Do1 con la afinacion alta
    fuera = []
    for k, d in enumerate(('kml_midi', 'kml_midi2', 'kml_midi3', 'kml_midi4')[:CICLO // 8]):
        fuera += [[round((i + CORRIMIENTO + 32 * k) % (4 * CICLO), 4), du, (24 if a == 25 else a) + TR, v]
                  for i, du, a, v in leer_midi(MIDI / d / nombre)[2]]
    return sorted(fuera, key=lambda n: n[0])
P['bajo']['notas'] = [[round(i, 4), d, h, 100 if abs((i % 4) - 0.5) < 1e-6 or abs((i % 4) - 2.5) < 1e-6 else 88] for i, d, h, _ in _midi('02_bajo.mid')]
if AJ.get('bajo_ritmo_real'):   # el RITMO medido en el stem del real con la grilla buena (ritmo_real.py); las ALTURAS de la
    RITMO = leer(MIDI / 'ritmo_bajo.json')   # transcripcion corrida. Aun corrida, la transcripcion acertaba 45% de los
    viejas = P['bajo']['notas']               # golpes: notas en el tiempo fuerte que el real no tiene (el bombo filtrado)
    golpes = [(4 * j + k / 4, RITMO['fuerza'][j][k]) for j, gs in enumerate(RITMO['golpes'][:CICLO]) for k in gs]
    tope = max(f for _, f in golpes)
    def _altura(t):
        sonando = [n for n in viejas if n[0] - 0.13 <= t < n[0] + n[1] + 0.13] or viejas
        return min(sonando, key=lambda n: abs(n[0] - t))[2]
    P['bajo']['notas'] = [[round(t, 4), round(min(0.46, (golpes[(i + 1) % len(golpes)][0] - t) % (4 * CICLO) - 0.02), 4),
                           _altura(t), int(84 + 26 * f / tope)] for i, (t, f) in enumerate(golpes)]
ACORDES16 = [sorted(h for i, _, h, _ in _midi('01_acordes.mid') if c * 4 <= i < c * 4 + 4) for c in range(CICLO)]
loop['compases'] = CICLO
for n in ('kick', 'clap', 'hat', 'shaker'):
    if 'patron' in P[n]:
        P[n]['patron']['compases'] = CICLO
P['bajo']['humano'] = {'ms': 2.0, 'vel': 10, 'feel_ms': 0.0, 'semilla': 7}
P['bajo']['nota_kml'] = 'bajo transcripto de Keep My Letters (copiar_tema.py, compases 164-171), Do menor +2 st'
P['pad'].pop('patron', None); P['pad'].pop('midi', None); P['pad'].pop('notas_midi', None)
P['pad']['notas'] = [[c * 4, 3.9, h, 84] for c in range(CICLO) for h in ACORDES16[c]]
P['pad']['automatizacion'] = []
P['hat']['patron'] = {'pasos': [0, 2, 5, 6, 8, 10, 13, 14], 'compases': CICLO, 'altura': 42, 'vel': 100,
                      'acentos': {'0': 50, '2': 112, '5': 58, '6': 104, '8': 54, '10': 116, '13': 62, '14': 100}}
P['clap']['cadena'] = list(P['clap'].get('cadena', [])) + [{'tipo': 'HighShelfFilter', 'cutoff_frequency_hz': 1500, 'gain_db': -8}, {'tipo': 'LadderFilter', 'mode': 'LPF24', 'cutoff_hz': 1800}]
P['pad']['cadena'] = [{'tipo': 'LadderFilter', 'mode': 'HPF24', 'cutoff_hz': 400}, {'tipo': 'LadderFilter', 'mode': 'LPF24', 'cutoff_hz': 2200}]
P['hat_abierto'] = {'bus': 'bateria', 'fuente': {'tipo': 'sample', 'archivo': 'core:One Shots/Drums/Hihat/Hihat Half Open 1.aif'},
                    'notas': [[c * 4 + p, 0.4, 46, 96 if p == 2.5 else 70] for c in list(range(8, 16)) + list(range(24, 32))[:max(0, CICLO - 16)] for p in ((0.5, 1.5, 2.5, 3.5) if c < 16 else (0.5, 1.5, 2.5, 3.0, 3.5))],
                    'cadena': [{'tipo': 'HighpassFilter', 'cutoff_frequency_hz': 500}, {'tipo': 'HighShelfFilter', 'cutoff_frequency_hz': 6000, 'gain_db': -4}],
                    'humano': {'ms': 2.0, 'vel': 16, 'feel_ms': -4.0, 'semilla': 9}, 'ganancia_db': -17 + AJ.get('hat_abierto', 0), 'ancho': 0.8,
                    'sidechain': {'desde': 'kick', 'profundidad_db': 4, 'release_ms': 120}}
P['fill'] = {'bus': 'bateria', 'fuente': {'tipo': 'sample', 'archivo': 'core:One Shots/Drums/Tom/Tom 505 ASR 2.wav', 'raiz': 43},
             'notas': [[62.5, 0.3, 46, 76], [63.0, 0.3, 43, 88], [63.5, 0.3, 41, 100]] + ([[125.5, 0.3, 48, 70], [126.0, 0.3, 46, 80], [126.5, 0.3, 46, 84], [127.0, 0.3, 43, 92], [127.5, 0.3, 41, 104]] if CICLO == 32 else []), 'ganancia_db': -14 + AJ.get('fill', 0),
             'humano': {'ms': 3.0, 'vel': 10, 'feel_ms': 0.0, 'semilla': 11}, 'envios': {'reverb': 0.12}}
if AJ.get('efectos'):                                 # traducir.py sobre el drop de KML contra kml5 (2026-11-29)
    for n, f in (('clap', -13.0), ('shaker', -19.0), ('hat', -9.0)):          # el real empuja 4.5 ms; el nuestro arrastraba 5-6
        P[n]['humano']['feel_ms'] = f
    P['shaker']['patron'] = {**P['shaker']['patron'], 'pasos': [0, 2, 4, 5, 6, 8, 10, 12, 13, 14],
                             'acentos': {'0': 110, '2': 90, '4': 110, '5': 40, '6': 90, '8': 110, '10': 90, '12': 110, '13': 40, '14': 90}}
    P['bajo']['sidechain'] = {'desde': 'kick', 'profundidad_db': AJ.get('sc_bajo', 14), 'release_ms': 250}
    P['bajo']['ancho'] = 0.0
    P['bajo']['cadena'] = P['bajo']['cadena'] + [{'tipo': 'LadderFilter', 'mode': 'LPF24', 'cutoff_hz': 450}]
    P['pad']['sidechain'] = {**P['pad']['sidechain'], 'profundidad_db': 2}
    for n in ('hat', 'shaker'):
        P[n]['sidechain'] = {'desde': 'kick', 'profundidad_db': AJ.get('sc_hats', 8), 'release_ms': 250}
    P['hat']['cadena'] = list(P['hat'].get('cadena', [])) + [{'tipo': 'HighShelfFilter', 'cutoff_frequency_hz': 6000, 'gain_db': -3}]
    for n, a in (('hat', 0.6), ('shaker', 0.6), ('clap', 0.5), ('textura', 0.2)):
        P[n]['ancho'] = a
    loop['retornos']['reverb']['cadena'][0]['room_size'] = 0.6
if 'melodico_hpf' in AJ:                              # el other del real no tiene grave: el grave es del bajo
    loop['buses'].setdefault('melodico', {})['cadena'] = [{'tipo': 'LadderFilter', 'mode': 'HPF24', 'cutoff_hz': AJ['melodico_hpf']}]
if 'pad_hpf' in AJ:
    P['pad']['cadena'][0]['cutoff_hz'] = AJ['pad_hpf']
if 'sub_vel' in AJ:                                   # las notas de sub (Re1) del bajo: en el real casi no hay 20-40 Hz
    P['bajo']['notas'] = [[i, d, h, AJ['sub_vel'] if h <= 24 + TR else v] for i, d, h, v in P['bajo']['notas']]
if 'voces_presencia' in AJ:
    loop['buses'].setdefault('voces', {})['cadena'] = [{'tipo': 'PeakFilter', 'cutoff_frequency_hz': 2000, 'gain_db': AJ['voces_presencia'], 'q': 0.7}]
if 'voces_hpf' in AJ:                                 # la voz de KML casi no tiene 125-250; las nuestras +7.9 dB (E053)
    loop['buses'].setdefault('voces', {})['cadena'] = ([{'tipo': 'LadderFilter', 'mode': 'HPF24', 'cutoff_hz': AJ['voces_hpf']}]
                                                       + loop['buses']['voces'].get('cadena', []))
if 'bus_bajo' in AJ:                                  # el clip del bajo distorsiona si el bajo sube
    loop['buses']['bajo']['cadena'] = AJ['bus_bajo']
if 'clap_lpf' in AJ:
    P['clap']['cadena'][-1]['cutoff_hz'] = AJ['clap_lpf']
for n, v in (('hat', AJ.get('vel_hat', 14)), ('shaker', AJ.get('vel_shaker', 16)), ('clap', 10)):
    P[n]['humano'] = {**P[n]['humano'], 'vel': v}
for n, f in AJ.get('fuentes', {}).items():   # el sonido de cada uno elegido por barrido contra los stems de KML (E049)
    P[n]['fuente'] = {**P[n]['fuente'], **f}  # se mezcla igual que en barrido.py: raiz y ataque se quedan
for n, c in AJ.get('cadenas', {}).items():   # el barrido elige la fuente SIN cadena: la EQ del sonido viejo se va, quedan
    P[n]['cadena'] = c                        # los filtros que la forma automatiza (efecto 0 del kick y del bajo)
for n, db in AJ.get('ganancia_fuente', {}).items():   # mismo RMS que el sonido viejo: el balance por seccion no se mueve
    P[n]['ganancia_db'] = round(P[n].get('ganancia_db', 0) + db, 1)
for n, pat in AJ.get('patrones', {}).items():   # los fantasmas de semicorchea de los originales de Simon (E059)
    P[n]['patron'] = {**P[n]['patron'], **pat, 'compases': CICLO}
for n, db in AJ.get('sidechain', {}).items():   # cuanto bombea cada pista con el bombo
    P[n]['sidechain'] = {**P[n].get('sidechain', {'desde': 'kick', 'release_ms': 250}), 'profundidad_db': db}
# El GROOVE del real (el DJ sobre kml23L: "todo suena muy robotico"): cada nota toma el ACENTO que tiene esa
# semicorchea en ESE compas del stem del real (ritmo_real.py), y el micro-tiempo TIPICO de esa semicorchea (fijo, no
# compas a compas): la investigacion de pares (data/aprendizaje/rondas/r4_research_pares.md) no encuentra que correr
# notas suba el groove, y en dos estudios lo baja; lo que suena tocado es el acento. Reemplaza al 'humano' al azar.
GROOVE_VEL = (36, 120)
def _patron_a_notas(p):
    pat = p['patron']; acc = pat.get('acentos', {})
    return [[c * 4 + k / 4, pat.get('dur', 0.25), pat.get('altura', 42), acc.get(str(k), pat.get('vel', 100))]
            for c in range(CICLO) for k in pat['pasos']]
for n, archivo in AJ.get('groove_real', {}).items():
    G = leer(MIDI / archivo); F = np.array(G['fuerza'])[:CICLO]; D = np.array(G['desvio_ms'])[:CICLO]
    fuertes = F >= np.median(F)
    tipico = [float(np.median(D[:, k][fuertes[:, k]])) if fuertes[:, k].any() else 0.0 for k in range(16)]
    techo = float(np.percentile(F, 95))
    L = np.array(G['nivel_db'])[:CICLO] if 'nivel_db' in G else None
    ref_nivel = float(np.percentile(L, 95)) if L is not None else 0.0
    if 'patron' in P[n]:
        P[n]['notas'] = _patron_a_notas(P[n]); P[n].pop('patron')
    nuevas = []
    for t, d, h, v in P[n]['notas']:
        j, k = divmod(int(round(t * 4)) % (16 * CICLO), 16)
        # el micro-tiempo medido tiene el sesgo de la ventana de onset_strength (-8.7 ms en el bombo del real, que cae
        # en la grilla por definicion) y en otras bandas puede ser otro: se aplica solo si se pide
        ms = tipico[k] if AJ.get('groove_tiempo') else 0.0
        if n in AJ.get('groove_nivel', {}):           # el acento por NIVEL del real (ritmo_real nivel_db) y la respuesta del
            lo, hi, pend = AJ['groove_nivel'][n]       # instrumento en dB por punto de velocidad (hat de AG Techno Kit: 0.19).
            vel = min(hi, max(lo, hi + (L[j, k] - ref_nivel) / pend))   # La fuerza de ataque no es el volumen (ritmo_real).
        else:
            lo, hi, curva = AJ.get('groove_vel', {}).get(n, (*GROOVE_VEL, 1.0))
            vel = lo + (hi - lo) * min(1.0, F[j, k] / techo) ** curva
        nuevas.append([round((t + ms / 1000 * loop['bpm'] / 60) % (4 * CICLO), 4), d, h, int(round(vel))])
    P[n]['notas'] = sorted(nuevas, key=lambda x: x[0])
    P[n].pop('humano', None)
# La transcripcion arranca en el compas 164 de KML, pero el loop se tesela desde el compas 0 del tema: sin rotar, en el
# 164 suena el compas 4 del loop (= el 168 del real) y toda la armonia queda medio ciclo corrida contra la forma (bajo
# -0.17 de croma en fase, +0.80 corrido 4; E058). FASE es el compas del loop donde tiene que caer el 164.
FASE = 164 % CICLO if AJ.get('fase_real') else 0
if FASE:
    for p in P.values():
        if 'notas' in p:
            p['notas'] = sorted([[round((n[0] + 4 * FASE) % (4 * CICLO), 4), *n[1:]] for n in p['notas']], key=lambda n: n[0])
loop.update(nombre=f'kml_v{N}', version=f'kml-v{N}', linaje=loop['linaje'] + ['vu-v4'],
            que_es='Loop del calco de Keep My Letters: sonido de vu-v4, bajo y acordes transcriptos de KML, hats con su patron.')
escribir(RAIZ / f'data/estudio/versiones/kml_v{N}.json', loop)

# ------------------------------------------------------------------ forma
viejo = leer(RAIZ / 'data/estudio/formas/arreglo_vu4.json')['pistas']


def curva(c, extra=0.0, piso=-38, salto=6.0):
    """Un punto por compas; donde el real salta mas de `salto` dB de un compas al otro el valor se sostiene hasta
    el borde (escalon), si no la rampa lineal llena el agujero y se come la entrada (kml1)."""
    v = [float(round(-60 if x < piso else min(x, 6), 1)) for x in col(c) + extra]
    pts = []
    for i, x in enumerate(v):
        if i and abs(x - v[i - 1]) > salto:
            pts.append([4 * i - 0.02, v[i - 1]])
        pts.append([4 * i, x])
    return pts + [[4 * NB - 0.02, v[-1]], [4 * NB, -60.0]]


def rango(c, piso=-30):
    act = col(c) > piso; out, ini = [], None
    for i, a in enumerate(list(act) + [False]):
        if a and ini is None: ini = i
        if not a and ini is not None: out.append([4 * ini, 4 * i]); ini = None
    return out


T = {}
for n, c in (('kick', 'kick'), ('clap', 'clap'), ('hat', 'hat'), ('hat_abierto', 'hat'), ('shaker', 'perc'), ('fill', 'clap'), ('textura', 'hat'),
             ('bajo', 'bajo'), ('pad', 'm_mid')):
    t = {'de': n, 'auto_seccion': True, 'cambios': {'automatizacion': [{'objetivo': 'volumen', 'puntos': curva(c, OFF.get(n, 0))}]}}
    if n in ('kick', 'bajo', 'clap'):
        t['rango_pulsos'] = rango(c)
    T[n] = t
if AJ.get('efectos'):
    cen = json.loads((DATOS / 'centroide_other.json').read_text())
    T['pad']['cambios']['automatizacion'].append({'objetivo': 'cadena', 'efecto': 1, 'param': 'cutoff_hz',
        'puntos': [[4 * i, float(round(min(7000, max(700, AJ.get('pad_factor', 1.6) * x)), 0))] for i, x in enumerate(cen[:NB])]})
    for n, efecto, normal, filtrado in (('kick', 0, 32, AJ.get('kick_hpf_filtrado', 140)), ('bajo', 0, *AJ.get('bajo_hpf', (50, 90)))):
        v = col(n if n == 'kick' else 'bajo')
        T[n]['cambios']['automatizacion'].append({'objetivo': 'cadena', 'efecto': efecto, 'param': 'cutoff_hz',
            'puntos': [[4 * i, float(filtrado if x < -8 else normal)] for i, x in enumerate(v)]})
rod = copy.deepcopy(viejo['rodado_intro'])                       # el rodado en Re, teselado a todo el tema
base = rod['notas']; rod['notas'] = [[s + k * 128, d, h + TR - 2, v] for k in range(NB // 32 + 1) for s, d, h, v in base if s + k * 128 < 4 * NB]
rod['cadena'] = [{'tipo': 'LadderFilter', 'mode': 'HPF24', 'cutoff_hz': 60}, {'tipo': 'LowpassFilter', 'cutoff_frequency_hz': AJ.get('rodado_lpf', 700)}]
rod['automatizacion'] = [{'objetivo': 'volumen', 'puntos': curva('m_lo', OFF.get('rodado', 0))}]
rod['ganancia_db'] = 2.0 + OFF.get('rodado_base', 0)
if AJ.get('efectos'):
    rod['sidechain'] = {'desde': 'kick', 'profundidad_db': 2, 'release_ms': 120}
T['rodado'] = rod
dr = copy.deepcopy(viejo['drone'])                               # el colchon sigue la progresion de KML
zonas = [c for c in range(NB) if col('m_mid')[c] > -9]
acorde = lambda c: ACORDES16[(c - FASE) % CICLO]   # noqa: E731  el acorde que suena en el compas c del tema
dr['notas'] = [[4 * c, 3.9, h - 12 if h > 62 else h, 80] for c in zonas for h in acorde(c) + [acorde(c)[0] - 12]]
dr['automatizacion'] = [{'objetivo': 'volumen', 'puntos': curva('m_hi', OFF.get('drone', 0))},
                        {'objetivo': 'cadena', 'efecto': 0, 'param': 'cutoff_frequency_hz',
                         'puntos': [[4 * i, float(round(900 + 8000 * (10 ** (min(x, 0) / 20)), 0))] for i, x in enumerate(col('m_hi'))]}]
T['drone'] = dr
voz = col('voz'); activos = [c for c in range(0, NB, 2) if voz[c] > -12 and c not in (156, 158)]
orden = np.random.default_rng(5).integers(1, 7, len(activos))   # seis frases sin ciclo
for k, muestra in enumerate(range(1, 7)):
    t = copy.deepcopy(viejo['voz2']); t['fuente'] = {**t['fuente'], 'archivo': f'postproduction/voces/lead_d_{muestra}.wav'}
    t['notas'] = [[4 * c, 8, 60, 106 + 8 * (j % 2)] for j, c in enumerate(activos) if orden[j] == muestra]
    t['fuente']['raiz'] = 60 + 2 - TR           # las voces estan en Re: a Do menor bajan 2 semitonos
    t['automatizacion'] = [{'objetivo': 'volumen', 'puntos': curva('voz', OFF.get('voces', 0))}]
    t['ganancia_db'] = -18
    T[f'voz{k + 1}'] = t
voces = activos
for nombre, ini in (('riser_a', 76), ('riser_b', 156)):        # donde el agudo del real sube al tope
    t = copy.deepcopy(viejo['riser']); L = 16 if ini == 76 else 8; t['bus'] = 'melodico'   # Demucs pone los risers en other
    t['notas'] = [[4 * ini, L, 60, 127]]
    t['automatizacion'] = [{'objetivo': 'cadena', 'efecto': 0, 'param': 'cutoff_hz', 'puntos': [[0, 1200], [4 * ini, 1200], [4 * ini + L, 4500]]},
                           {'objetivo': 'volumen', 'puntos': [[0, -60], [4 * ini, -10], [4 * ini + L - 1, 0], [4 * ini + L, -60]]}]
    t['ganancia_db'] = -22 + AJ.get('riser', 0)
    T[nombre] = t
red = copy.deepcopy(viejo['redoble']); corre = 4 * 158 - 88          # termina en el agujero (158)
red['notas'] = [[s + corre, d, h, v] for s, d, h, v in red['notas']]
red['automatizacion'] = [{**a, 'puntos': [[0, a['puntos'][0][1]]] + [[x + corre, y] for x, y in a['puntos'][1:]]} for a in red['automatizacion']]
T['redoble'] = red
T['voz_agujero'] = {**copy.deepcopy(viejo['voz2_agujero']), 'notas': [[4 * 158, 8, 60, 118]]}
T['voz_agujero']['fuente'] = {**T['voz_agujero']['fuente'], 'raiz': 60 + 2 - TR}
forma = {'nombre': f'arreglo_kml{N}', 'loop': f'data/estudio/versiones/kml_v{N}.json',
         'que_es': ('Calco de la forma de Keep My Letters (Simon Vuarambon Remix): 224 compases en una sola seccion, cada '
                    'pista con la curva compas a compas del stem y la banda del real (Demucs del tema entero). '
                    f'Ajustes: {json.dumps(AJ)}'),
         'master': leer(RAIZ / 'data/estudio/formas/arreglo_vu4.json')['master'], 'pistas': T,
         'secciones': [{'nombre': 'tema', 'compases': NB, 'pistas': list(T)}]}
escribir(RAIZ / f'data/estudio/formas/arreglo_kml{N}.json', forma)
print('pistas', len(T), 'voces en', voces)
