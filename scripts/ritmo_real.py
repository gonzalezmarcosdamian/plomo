"""El ritmo de un stem del real en semicorcheas, compas por compas, medido con la grilla buena.

Por que existe. El calco de Keep My Letters toco el bajo una semicorchea adelantado contra el bombo durante 23
versiones (2026-11-30): la transcripcion se hizo con la grilla en 0.32 s y el bombo real arranca en 0.21 s. Aun
corrida, la transcripcion acertaba el 45% de los golpes: el transcriptor pone notas en el tiempo fuerte (lo que se
filtra del bombo en el stem) y pierde las semicorcheas cortas. El ritmo se mide mejor directo: la fuerza de ataque
del stem en cada semicorchea de la grilla, y son golpe las que pasan el umbral.

Primero verifica la grilla: el bombo del stem de bateria tiene que caer en los tiempos (si no, avisa y corta).

    python scripts/ritmo_real.py <stems>/bass.wav --bateria <stems>/drums.wav --grilla 0.21 --bpm 122 \\
        --desde 164 --compases 32 --banda 0 400 --salida postproduction/calcos/keep_my_letters/ritmo_bajo.json

El resultado es una transcripcion de un tema comercial: va a postproduction/, no se versiona.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import scipy.signal as ss
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HOP = 128
VENTANA = 3                 # cuadros de cada lado de la semicorchea donde se busca el ataque (~9 ms a 44.1 kHz)
GOLPES_ESPERADOS = 6        # un bajo de progressive golpea ~6 de 16; fija el umbral si no se da --percentil
TOLERANCIA_BOMBO = 0.70     # la fuerza media del bombo en los tiempos tiene que superar a la de las otras semicorcheas
VENTANA_TIEMPO_MS = 25.0    # hasta donde se busca el ataque para medir cuanto empuja o arrastra (la semicorchea son 123 ms)


def filtrar(y: np.ndarray, sr: int, lo: float, hi: float) -> np.ndarray:
    """En secciones de segundo orden: un pasabanda grave de orden 4 en (b, a) a 44.1 kHz es inestable y da NaN."""
    if lo <= 0:
        sos = ss.butter(4, hi / (sr / 2), output="sos")
    elif hi <= 0 or hi >= sr / 2:
        sos = ss.butter(4, lo / (sr / 2), "high", output="sos")
    else:
        sos = ss.butter(4, [lo / (sr / 2), hi / (sr / 2)], "band", output="sos")
    return ss.sosfiltfilt(sos, y)


def envolvente_ataque(y: np.ndarray, sr: int) -> tuple[np.ndarray, float]:
    import librosa
    env = librosa.onset.onset_strength(y=y.astype(np.float32), sr=sr, hop_length=HOP)
    return env, sr / HOP


def matriz(env: np.ndarray, fr: float, grilla: float, bpm: float, desde: int, compases: int) -> np.ndarray:
    """Fuerza de ataque en cada semicorchea: compases x 16."""
    s16 = 60 / bpm / 4
    m = np.zeros((compases, 16))
    for c in range(compases):
        for k in range(16):
            i = int(round((grilla + (16 * (desde + c) + k) * s16) * fr))
            w = env[max(i - VENTANA, 0): i + VENTANA + 1]
            m[c, k] = w.max() if len(w) else 0.0
    return m


def desvios_ms(env: np.ndarray, fr: float, grilla: float, bpm: float, desde: int, compases: int,
               ventana_ms: float = VENTANA_TIEMPO_MS) -> np.ndarray:
    """Donde cae el ataque respecto de cada semicorchea, en ms (+ = tarde): el micro-tiempo del real."""
    s16 = 60 / bpm / 4
    w = int(round(ventana_ms / 1000 * fr))
    d = np.zeros((compases, 16))
    for c in range(compases):
        for k in range(16):
            i = int(round((grilla + (16 * (desde + c) + k) * s16) * fr))
            seg = env[max(i - w, 0): i + w + 1]
            d[c, k] = (int(np.argmax(seg)) - min(w, i)) / fr * 1000 if len(seg) else 0.0
    return d


def golpes(m: np.ndarray, percentil: float | None = None) -> np.ndarray:
    p = percentil if percentil is not None else 100 * (1 - GOLPES_ESPERADOS / 16)
    return m > np.percentile(m, p)


def grilla_valida(m_bombo: np.ndarray) -> bool:
    """El bombo cae en los tiempos (semicorcheas 0, 4, 8, 12) y no en las otras."""
    tiempos = m_bombo[:, [0, 4, 8, 12]].mean()
    resto = np.delete(m_bombo, [0, 4, 8, 12], axis=1).mean()
    return resto < TOLERANCIA_BOMBO * tiempos


NIVEL_MS = 30.0             # ventana despues de cada semicorchea donde se mide el nivel del golpe


def niveles_db(y: np.ndarray, sr: int, grilla: float, bpm: float, desde: int, compases: int,
               ventana_ms: float = NIVEL_MS) -> np.ndarray:
    """El NIVEL (dB RMS) de los primeros ms de cada semicorchea: compases x 16. La fuerza de ataque (onset_strength)
    NO es el volumen: en los hats de KML daba la semicorchea "e" al 53% y medida en nivel esta 18 dB abajo; con esa
    fuerza kml25-kml28 tocaron el patron de hats al reves (2026-11-30). El acento se mide aca."""
    s16 = 60 / bpm / 4
    w = int(ventana_ms / 1000 * sr)
    m = np.full((compases, 16), -120.0)
    for c in range(compases):
        for k in range(16):
            i = int((grilla + (16 * (desde + c) + k) * s16) * sr)
            seg = y[max(i, 0): i + w]
            if len(seg):
                m[c, k] = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)
    return m


def cargar(ruta: Path, lo: float, hi: float) -> tuple[np.ndarray, float]:
    y, sr = sf.read(ruta, always_2d=True)
    return envolvente_ataque(filtrar(y.mean(1), sr, lo, hi), sr)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stem", type=Path)
    ap.add_argument("--bateria", type=Path, required=True, help="stem de bateria para verificar la grilla")
    ap.add_argument("--grilla", type=float, required=True, help="segundo del primer tiempo (compas 0)")
    ap.add_argument("--bpm", type=float, required=True)
    ap.add_argument("--desde", type=int, required=True)
    ap.add_argument("--compases", type=int, required=True)
    ap.add_argument("--banda", type=float, nargs=2, default=(0, 400))
    ap.add_argument("--percentil", type=float)
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args()
    env_b, fr_b = cargar(a.bateria, 0, 150)
    m_b = matriz(env_b, fr_b, a.grilla, a.bpm, a.desde, a.compases)
    if not grilla_valida(m_b):
        sys.exit(f"  el bombo no cae en los tiempos con la grilla {a.grilla} s: medir la grilla primero")
    env, fr = cargar(a.stem, *a.banda)
    m = matriz(env, fr, a.grilla, a.bpm, a.desde, a.compases)
    y, sr = sf.read(a.stem, always_2d=True)
    nivel = np.round(niveles_db(filtrar(y.mean(1), sr, *a.banda), sr, a.grilla, a.bpm, a.desde, a.compases), 1)
    g = golpes(m, a.percentil)
    fuerza = np.round(m / m.max(), 3)
    desvio = np.round(desvios_ms(env, fr, a.grilla, a.bpm, a.desde, a.compases), 1)
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps({
        "stem": str(a.stem), "grilla_s": a.grilla, "bpm": a.bpm, "desde": a.desde, "banda": list(a.banda),
        "golpes": [[int(k) for k in np.flatnonzero(f)] for f in g],
        "fuerza": fuerza.tolist(),
        "desvio_ms": desvio.tolist(),
        "nivel_db": nivel.tolist(),
    }, ensure_ascii=False), encoding="utf-8")
    print(f"  {g.sum(1).mean():.1f} golpes por compas; tasa por semicorchea {(100 * g.mean(0)).round().astype(int)}")
    print(f"  micro-tiempo de los golpes: mediana {np.median(desvio[g]):+.1f} ms, desvio tipico {np.std(desvio[g]):.1f} ms;"
          f" por semicorchea {np.round([np.median(desvio[:, k][g[:, k]]) if g[:, k].any() else 0 for k in range(16)]).astype(int)}")
    print(f"  nivel por semicorchea (dB, mediana, relativo): {np.round(np.median(nivel, 0) - np.median(nivel, 0).max()).astype(int)}")
    for f in g[:8]:
        print("   ", "".join("x" if v else "." for v in f))
    print(f"  {a.salida}")


if __name__ == "__main__":
    main()
