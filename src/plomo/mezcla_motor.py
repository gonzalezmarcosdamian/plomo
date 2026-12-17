"""Renderiza un DJ mix: cada tema estirado al tempo del set, y cada transicion con la tecnica del DJ.

LA TECNICA, MEDIDA Y NO SUPUESTA
--------------------------------
Los numeros de `Plantilla` salen de separar los dos decks en las tres transiciones
de la grabacion de consola del 2026-09-23 (agente `bajo`, regresion por banda):
- el entrante suena 40-75 s antes del cambio de bajos, con medios y agudos de 3 a
  12 dB abajo y el grave cortado (o a medias, -12 a -30 dB, al final);
- el cambio de bajos dura 3-5 s y es un cruce: los dos graves se mueven a la vez y se
  encuentran cerca de -9 dB, lo que deja un pozo corto de -3 a -10 dB;
- despues, el saliente sigue 20-30 s sin sub, sus medios bajan a -6/-8 dB y se
  apaga.
A 122 BPM eso es entrar 32 compases antes y sacar el saliente en 12.

EL PUNTO DE CAMBIO
------------------
El grave del entrante entra donde entra el suyo (`bass_in`, medido y en frase) y
eso cae sobre el compas del saliente donde empiezan sus ultimos 16 de bombo
(`mix_out`, medido y en frase). No sobre los cues: "los cues no son 100%
precisos" y la medicion los corrige (ver `plomo.mezcla`).

TEMPO
-----
Constante para todo el set: dos bombos superpuestos necesitan coincidir en
menos de 5 ms, y el estirado variable de Rubber Band aplica sus cambios cada
23 ms. Cada tema se estira por un factor fijo, con la tonalidad intacta.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass

import numpy as np
import pyloudnorm as pyln
from pedalboard import time_stretch
from scipy.signal import butter, sosfilt

from plomo.mezcla import Estructura, Tema

SR = 44100
CORTE_GRAVE_HZ = 180.0          # como el aislador de un mixer de tres bandas
CORTE_AGUDO_HZ = 2200.0
SILENCIO_DB = -60.0
LUFS_TRIM = -10.0               # todos los temas al mismo cuerpo antes de sumar


@dataclass(frozen=True)
class Plantilla:
    compases_antes: int = 32        # el entrante arranca 32 compases antes del cambio
    medios_inicio_db: float = -12.0
    medios_casi_db: float = -3.0    # ... a 8 compases del cambio
    grave_cortado_db: float = -40.0
    grave_parcial_db: float = -18.0  # los ultimos 8 compases antes del cambio
    # el cambio de bajos es un CRUCE, no un corte y una entrada: en la grabacion (blend 1) el
    # saliente baja de 0 a -16 dB mientras el entrante sube de -17 a -4, a la vez, en ~5 s, y
    # se cruzan cerca de -9. Primero sacar uno y despues meter el otro dejaba un pozo de -27 dB.
    cruce_tiempos: float = 8.0            # el cruce dura 8 tiempos, centrado en el cambio
    cruce_saliente_db: float = -16.0      # donde termina el saliente al final del cruce
    cruce_entrante_db: float = -4.0       # donde termina el entrante al final del cruce
    salida_compases: int = 12       # el saliente se apaga en 12 compases despues del cambio
    salida_medios_db: float = -6.0  # ... bajando primero a -6 dB en 8


@dataclass(frozen=True)
class Colocado:
    """Un tema ya ubicado en el mix: todo en segundos del MIX."""
    tema: Tema
    factor: float               # estiramiento: >1 acelera
    offset: float               # donde cae el segundo 0 del tema (estirado) en el mix
    desde: float                # desde donde suena (mix)
    hasta: float                # hasta donde suena (mix)
    cambio_in: float | None     # el cambio de bajos con el anterior
    cambio_out: float | None    # el cambio de bajos con el siguiente


def _compas_mix(t: Tema, factor: float, offset: float, compas: int) -> float:
    c = t.compases
    compas = min(max(compas, 0), len(c) - 1)
    return offset + c[compas] / factor


COMPASES_LLENOS_DESPUES = 16   # el entrante tiene que tener piso despues del cambio
LLENO_MINIMO = 0.8


def compas_de_cambio(e: Estructura, preferido: int) -> int:
    """El compas (en frase) donde el entrante toma el grave.

    Tiene que tener bombo y bajo llenos en los 16 compases siguientes: con la regla fija de
    "32 compases", Adrift cambiaba en el 32 y entraba en su breakdown en el 34 — el saliente se
    iba justo cuando el entrante se quedaba sin piso (pozo medido: +16 dB, o sea, sin grave).
    Se prefiere el mas cercano a `preferido` desde abajo; si no hay, el primero despues.
    """
    from plomo.mezcla import COMPASES_FRASE, UMBRAL_BAJO
    lleno = (e.bombo >= 0.75) & (e.bajo >= UMBRAL_BAJO)
    sirve = lambda c: c + COMPASES_LLENOS_DESPUES <= len(lleno) and \
        lleno[c:c + COMPASES_LLENOS_DESPUES].mean() >= LLENO_MINIMO
    frases = range(0, len(lleno) - COMPASES_LLENOS_DESPUES, COMPASES_FRASE)
    abajo = [c for c in frases if c <= preferido and c >= e.bass_in and sirve(c)]
    if abajo:
        return max(abajo)
    arriba = [c for c in frases if c > preferido and sirve(c)]
    return arriba[0] if arriba else max(e.bass_in, preferido)


def planificar(temas: list[Tema], estructuras: list[Estructura], tempo: float,
               p: Plantilla = Plantilla()) -> list[Colocado]:
    """Donde arranca, donde termina y donde cambia de bajos cada tema."""
    seg_compas = 240.0 / tempo
    colocados: list[Colocado] = []
    offset, desde, cambio_in = 0.0, 0.0, None
    for i, (t, e) in enumerate(zip(temas, estructuras)):
        f = tempo / t.bpm
        if i > 0:
            ant, e_ant = colocados[-1], estructuras[i - 1]
            t_cambio = _compas_mix(ant.tema, ant.factor, ant.offset, e_ant.mix_out())
            # hasta 32 compases antes del cambio, aunque el bajo propio arranque antes (suena con
            # el grave cortado), y el cambio donde el entrante tiene piso despues
            compas_in = compas_de_cambio(e, p.compases_antes)
            offset = t_cambio - t.compases[compas_in] / f
            desde = offset + t.compases[max(0, compas_in - p.compases_antes)] / f
            cambio_in = t_cambio
            colocados[-1] = Colocado(ant.tema, ant.factor, ant.offset, ant.desde,
                                     t_cambio + p.salida_compases * seg_compas, ant.cambio_in, t_cambio)
        hasta = offset + t.duracion / f       # el ultimo suena hasta el final
        colocados.append(Colocado(t, f, offset, desde, hasta, cambio_in, None))
    return colocados


def _envolventes(c: Colocado, tempo: float, p: Plantilla) -> dict[str, list[tuple[float, float]]]:
    """Puntos (segundo del mix, dB) por banda. Entre puntos, lineal en dB."""
    compas, tiempo = 240.0 / tempo, 60.0 / tempo
    grave, medio = [], []
    if c.cambio_in is None:
        grave += [(c.desde, 0.0)]
        medio += [(c.desde, 0.0)]
    else:
        x = c.cambio_in
        # el fader sube desde silencio en 2 compases, no aparece de golpe en -12
        medio += [(c.desde, SILENCIO_DB), (c.desde + 2 * compas, p.medios_inicio_db),
                  (x - 8 * compas, p.medios_casi_db), (x, 0.0)]
        medio_cruce = p.cruce_tiempos / 2 * tiempo
        grave += [(c.desde, p.grave_cortado_db), (x - 8 * compas, p.grave_cortado_db),
                  (x - 8 * compas + 0.01, p.grave_parcial_db), (x - medio_cruce, p.grave_parcial_db),
                  (x + medio_cruce, p.cruce_entrante_db), (x + 3 * medio_cruce, 0.0)]
    if c.cambio_out is not None:
        y = c.cambio_out
        medio_cruce = p.cruce_tiempos / 2 * tiempo
        grave += [(y - medio_cruce, 0.0), (y + medio_cruce, p.cruce_saliente_db),
                  (y + 3 * medio_cruce, p.grave_cortado_db)]
        medio += [(y, 0.0), (y + 8 * compas, p.salida_medios_db),
                  (y + p.salida_compases * compas, SILENCIO_DB)]
    else:
        grave += [(c.hasta, 0.0)]
        medio += [(c.hasta, 0.0)]
    return {"grave": grave, "medio": medio, "agudo": medio}


def _decodificar(ruta, desde_s: float, hasta_s: float) -> np.ndarray:
    """ffmpeg directo a float32 estereo: mucho mas rapido que audioread con mp3."""
    crudo = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0, desde_s):.3f}",
                            "-to", f"{hasta_s:.3f}", "-i", str(ruta), "-f", "f32le", "-ac", "2",
                            "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(crudo, dtype=np.float32).reshape(-1, 2).copy()


BANDA_CLICK = (1000.0, 8000.0)   # el golpe que marca la grilla; el cuerpo del bombo llega 7-20 ms despues


def ataques_cerca(audio: np.ndarray, t0: float, tiempos: np.ndarray,
                  banda: tuple[float, float] = BANDA_CLICK, ventana_s: float = 0.040) -> tuple[np.ndarray, np.ndarray]:
    """Para cada tiempo de grilla, el ataque mas fuerte a +-40 ms y su fuerza.

    Se mide el CLICK (1-8 kHz) y no el cuerpo grave: entre uno y otro hay de 7 a 20 ms segun
    el diseno de cada bombo (medido por el agente `bajo`), asi que alinear cuerpos de dos
    bombos distintos los desfasa. La grilla de Rekordbox marca el golpe.
    """
    x = sosfilt(butter(4, banda, "bandpass", fs=SR, output="sos"), audio.mean(1))
    env = np.convolve(np.abs(x), np.ones(44) / 44, "same")              # 1 ms
    subida = np.diff(env, prepend=env[0])
    v = int(ventana_s * SR)
    cuando, fuerza = [], []
    for t in tiempos:
        i = int((t - t0) * SR)
        tramo = subida[max(0, i - v): i + v]
        if len(tramo) == 2 * v and tramo.max() > 0:
            k = int(np.argmax(tramo))
            cuando.append(t0 + (i - v + k) / SR)
            fuerza.append(tramo[k])
        else:
            cuando.append(np.nan)
            fuerza.append(0.0)
    return np.array(cuando), np.array(fuerza)


def _desfase_grilla(crudo: np.ndarray, ini: float, tema: Tema) -> float:
    """Cuanto despues de la grilla de Rekordbox cae el golpe en ESTE audio decodificado.

    La grilla se calculo con el decodificador de Rekordbox; aca decodifica ffmpeg. En mp3 el
    retardo del codificador puede correr todo unos milisegundos, y dos bombos superpuestos
    se escuchan dobles a partir de ~5. Se mide sobre los golpes francos.
    """
    beats = tema.beats[(tema.beats > ini + 0.1) & (tema.beats < ini + len(crudo) / SR - 0.1)]
    cuando, fuerza = ataques_cerca(crudo, ini, beats)
    ok = np.isfinite(cuando)
    if ok.sum() < 16:
        return 0.0
    lags, fuerza = (cuando - beats)[ok], fuerza[ok]
    return float(np.median(lags[fuerza >= np.percentile(fuerza, 60)]))


def _pasatodo(fc: float) -> np.ndarray:
    """Pasa-bajos^2 + pasa-altos^2 de un Linkwitz-Riley de 4to orden, en UNA seccion de filtro.

    Con H(s) = s^2 + sqrt(2) s + 1: (1 + s^4) / H^2 = (s^2 - sqrt(2) s + 1) / H, un pasatodo de 2do
    orden (la bilineal conserva la identidad), y en digital su numerador es el denominador al reves.
    Antes eran cuatro secciones sobre el grave y dos mas para el agudo."""
    _, a = butter(2, fc, "lowpass", fs=SR)
    return np.concatenate([a[::-1], a])[None, :]


def _bandas(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Linkwitz-Riley de 4to orden: las tres bandas suman plano (con la fase de un pasatodo).

    Ocho secciones de filtro en vez de doce (6.7 s por tema medidos con Zanzibar el 2026-12-17), con
    el mismo resultado a -200 dB (tests/test_mezcla_motor_render.py lo compara con la version anterior)."""
    lr = lambda tipo, fc: butter(2, fc, tipo, fs=SR, output="sos")
    dos = lambda sos: np.vstack([sos, sos])            # Linkwitz-Riley = Butterworth dos veces
    # el grave pasa por el mismo pasatodo de 2200 Hz que el resto, para que sumen en fase
    grave = sosfilt(np.vstack([dos(lr("lowpass", CORTE_GRAVE_HZ)), _pasatodo(CORTE_AGUDO_HZ)]), x, axis=0)
    resto = sosfilt(dos(lr("highpass", CORTE_GRAVE_HZ)), x, axis=0)
    medio = sosfilt(dos(lr("lowpass", CORTE_AGUDO_HZ)), resto, axis=0)
    # pasatodo = pasa-bajos^2 + pasa-altos^2, asi que el agudo es el resto en fase menos el medio
    agudo = sosfilt(_pasatodo(CORTE_AGUDO_HZ), resto, axis=0) - medio
    return grave, medio, agudo


def _curva(puntos: list[tuple[float, float]], t: np.ndarray) -> np.ndarray:
    xs, ys = zip(*sorted(puntos))
    return (10 ** (np.interp(t, xs, ys) / 20)).astype(np.float32)[:, None]


def tempo_mediano(temas: list[Tema]) -> float:
    """El tempo del mix si no se pide otro: la mediana del set (mezclar.py y duracion_set.py)."""
    return float(np.median([t.bpm for t in temas]))


# Cuanto se puede apartar el factor de 1 sin pasar por Rubber Band. A 1e-6 la grilla se corre 0.6 ms
# en 10 minutos: menos que el +-1 ms con que se comparan dos renders y lejos de los 5 ms en que dos
# bombos se oyen dobles. Y no deja sin estirar ningun tema que lo necesite: Rekordbox guarda el BPM
# en centesimos, asi que el factor real mas chico distinto de 1 es 0.01/140 = 7e-5. Lo que atrapa es
# el 1 exacto (en el 168, 12 de 24 temas estan a 123, el tempo del mix) y su ruido de coma flotante.
FACTOR_SIN_ESTIRAR = 1e-6


def _estirar(crudo: np.ndarray, factor: float) -> np.ndarray:
    """El audio al tempo del mix, con la tonalidad intacta. A factor 1, tal cual.

    Rubber Band era 28 de los 47 s de cada tema (Zanzibar, 2026-12-17, con la maquina cargada; 15 s
    con la maquina libre) y a factor 1 no tiene nada que hacer: devuelve el mismo audio pasado por
    su vocoder, a -87 dB del original (Empathy > Shimo Kitazawa renderizado con y sin)."""
    if abs(factor - 1.0) < FACTOR_SIN_ESTIRAR:
        return crudo
    # pedalboard espera (canales, muestras)
    # high_quality=False A PROPOSITO: con True, Rubber Band deja el largo total exacto pero corre
    # la grilla adentro — medido por `research`: de 0 a +109 ms en 4 minutos de un tema real
    # subido 1.2%. Con False el error queda en 1.5 ms. Un factor fijo por tema, nunca variable.
    return time_stretch(np.ascontiguousarray(crudo.T), SR, stretch_factor=factor, high_quality=False,
                        transient_mode="crisp").T.astype(np.float32)


def renderizar_tema(c: Colocado, tempo: float, p: Plantilla,
                    margen: float = 2.0) -> tuple[int, np.ndarray, float, np.ndarray]:
    """El tramo que suena de un tema, estirado, ecualizado y con su trim.

    Devuelve (muestra de inicio en el mix, audio, desfase grilla-bombo en s, audio SIN ecualizar)
    — el ultimo es para verificar los bombos: en el ecualizado el grave del entrante esta cortado."""
    a_tema = lambda t_mix: (t_mix - c.offset) * c.factor        # segundo del mix -> segundo del tema original
    ini, fin = max(0.0, a_tema(c.desde) - margen), min(c.tema.duracion, a_tema(c.hasta) + margen)
    crudo = _decodificar(c.tema.archivo, ini, fin)
    lag = _desfase_grilla(crudo, ini, c.tema)
    estirado = _estirar(crudo, c.factor)
    # el audio del segundo `ini` del tema cae en el mix donde cae la grilla, corrida por lo medido
    t0_mix = c.offset + (ini - lag) / c.factor
    t = t0_mix + np.arange(len(estirado)) / SR
    cuerpo = estirado[(t > c.desde) & (t < c.hasta)]
    lufs = pyln.Meter(SR).integrated_loudness(cuerpo) if len(cuerpo) > SR * 10 else LUFS_TRIM
    trim = 10 ** ((LUFS_TRIM - lufs) / 20)
    env = _envolventes(c, tempo, p)
    grave, medio, agudo = _bandas(estirado * trim)
    # medios y agudos se mueven juntos en la plantilla: una curva sola, no dos iguales
    curva_medio = _curva(env["medio"], t)
    curva_agudo = curva_medio if env["agudo"] == env["medio"] else _curva(env["agudo"], t)
    sale = grave * _curva(env["grave"], t) + medio * curva_medio + agudo * curva_agudo
    fuera = (t < c.desde) | (t > c.hasta)
    sale[fuera] = 0.0
    return int(round(t0_mix * SR)), sale.astype(np.float32), lag, (estirado * trim).astype(np.float32)


def lufs_integrado(x: np.ndarray, sr: int = SR) -> float:
    """BS.1770 integrado, igual que pyln.Meter.integrated_loudness pero por partes.

    pyloudnorm copia la senal entera a float64 y la filtra canal por canal: con un set de 100
    minutos son 2 GB por canal, y el 2026-10-19 la mezcla de la Session 03 se quedo sin
    memoria ahi, con los 17 temas ya renderizados. Mismos filtros (los de pyln.Meter), mismo
    gating (bloques de 400 ms solapados al 75%, umbral absoluto -70 y relativo -10); el estado
    de los filtros pasa de una parte a la siguiente."""
    from scipy.signal import lfilter
    filtros = list(pyln.Meter(sr)._filters.values())
    paso = int(round(0.1 * sr))      # 100 ms: un bloque de 400 ms son cuatro pasos
    parte = paso * 600               # 60 s
    energias = []
    for canal in range(x.shape[1]):
        estados = [np.zeros(max(len(f.a), len(f.b)) - 1) for f in filtros]
        e, resto = [], np.zeros(0)
        for i in range(0, len(x), parte):
            s = x[i:i + parte, canal].astype(np.float64)
            for k, f in enumerate(filtros):
                s, estados[k] = lfilter(f.b, f.a, s, zi=estados[k])
                s = s * f.passband_gain
            cuadrado = np.concatenate([resto, s * s])
            n = len(cuadrado) // paso
            e.extend(cuadrado[:n * paso].reshape(n, paso).sum(1))
            resto = cuadrado[n * paso:]
        energias.append(np.array(e))
    e = np.array(energias)
    z = (e[:, :-3] + e[:, 1:-2] + e[:, 2:-1] + e[:, 3:]) / (4 * paso)
    peso = np.array([1.0, 1.0, 1.0, 1.41, 1.41])[:x.shape[1], None]
    nivel = -0.691 + 10 * np.log10((peso * z).sum(0) + 1e-30)
    absoluto = nivel >= -70.0
    relativo = -0.691 + 10 * np.log10((peso[:, 0] * z[:, absoluto].mean(1)).sum()) - 10.0
    dentro = (nivel > relativo) & absoluto
    return float(-0.691 + 10 * np.log10((peso[:, 0] * np.nan_to_num(z[:, dentro].mean(1))).sum()))


def masterizar(mix: np.ndarray, lufs_objetivo: float = -14.0, techo_dbtp: float = -1.0) -> tuple[np.ndarray, dict]:
    """-14 LUFS con los picos sueltos limitados, verificado con true peak a 4x.

    Dos temas sumados en un blend pican arriba de 0 dBFS. Bajar todo el mix para que entren
    lo dejaba en -17.8 LUFS, y YouTube no sube lo que viene bajo. A -14 los picos sobre -1
    dBFS son transitorios sueltos (954 muestras en 89 minutos en el 148): eso es trabajo de
    un limitador, no de bajar el volumen entero.

    OJO: el Limiter de pedalboard (JUCE) no recorta en el umbral: sube la senal en
    (-umbral + 3.75) dB —medido con senoidales— y recorta en 0 dBFS. Bajarle el umbral para
    "limitar mas" subio el mix a -2 LUFS con picos de +4.9 (2026-10-01). Por eso, despues de
    limitar, se vuelve a llevar a -14 MIDIENDO, sin depender de esa ley.
    """
    from pedalboard import Limiter
    from scipy.signal import resample_poly
    # Con 100 minutos cada copia del mix es 1 GB: la ganancia va sobre el mismo arreglo (el que
    # llama reasigna el mix con lo que devuelve esto), y el pico y la diferencia se miden por partes
    mix *= 10 ** ((lufs_objetivo - lufs_integrado(mix)) / 20)
    xt = np.ascontiguousarray(mix.T)
    tramo = 30 * SR
    umbral, tp, yt = 0.0, 99.0, None
    for _ in range(8):
        yt = None
        yt = Limiter(threshold_db=umbral, release_ms=60)(xt, SR)
        yt *= np.float32(10 ** ((lufs_objetivo - lufs_integrado(yt.T)) / 20))
        pico = max(float(np.abs(resample_poly(yt[:, i:i + tramo], 4, 1, axis=1)).max())
                   for i in range(0, yt.shape[1], tramo))
        tp = 20 * np.log10(pico)
        if tp <= techo_dbtp:
            break
        umbral -= tp - techo_dbtp + 0.1
    cambio = senal = 0.0
    for i in range(0, yt.shape[1], tramo):
        a, b = xt[:, i:i + tramo].astype(np.float64), yt[:, i:i + tramo].astype(np.float64)
        cambio += float(((b - a) ** 2).sum())
        senal += float((a ** 2).sum())
    del xt
    info = {"lufs": round(lufs_integrado(yt.T), 2), "true_peak_dbtp": round(tp, 2),
            "umbral_limitador_db": round(umbral, 2),
            "cambio_db_bajo_la_senal": round(10 * np.log10(cambio / senal), 1)}
    if abs(info["lufs"] - lufs_objetivo) > 0.3 or tp > techo_dbtp:
        raise ValueError(f"el master no cumple: {info}")
    return yt.T, info
