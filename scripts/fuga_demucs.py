"""A que stem manda Demucs cada bus del motor, por banda.

Por que existe. En la ronda 1 (2026-11-28) la mitad de las predicciones que fallaron
no fallaron en el sonido sino en el camino de medicion: Demucs mando el `lavado` 97%
a drums (productor), una sierra con chorus sostenida a other y no a bass (bajo), el
golpe con hueco del pad a drums (armonia), la capa angosta del musico al stem de bajo.
El bajo lo midio a mano (`fuga.py`, energia por banda). Este es el comun, con test.

Como mide. El render guarda cada bus antes del master (`<etiqueta>_stems/`); Demucs
separa el master (`postproduction/stems/htdemucs/<etiqueta>_<desde>_...`). Por banda,
cada stem de Demucs se aproxima como una suma NO NEGATIVA de los buses en magnitud de
STFT (|stem| ~ sum_b a_b |bus_b|, que es como trabaja una mascara). La parte del bus b
que fue al stem s es a_sb / sum_s a_sb. La ganancia del master se cancela en ese
cociente; el limitador (ganancia que varia en el tiempo) la vuelve aproximada. Donde
el bus esta mas de ~15 dB abajo del mas fuerte de la banda la fila es debil (en
r1_bajo_c, el bajo en 1-3 kHz sale "94% a bass" con 17 dB menos que los otros dos):
leerla con la columna de dB al lado.

    python scripts/fuga_demucs.py v0
    python scripts/fuga_demucs.py bajo_c --motor postproduction/render/estudio/calco_interlocutor/bajo_c_stems
    python scripts/fuga_demucs.py v0 --demucs postproduction/stems/htdemucs/v0_0_35_1795876959 --json f.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import librosa
import numpy as np
from scipy.optimize import nnls

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

from inventario import bandas_validas  # noqa: E402

SR = 22050
NFFT, HOP = 2048, 512
# un bus 40 dB abajo del mas fuerte de la banda no se reparte: ahi su coeficiente lo
# deciden los errores de ajuste de los otros, no lo que Demucs hizo con el
UMBRAL_DB = -40.0
DEMUCS = RAIZ / "postproduction" / "stems" / "htdemucs"
ESTUDIO = RAIZ / "postproduction" / "render" / "estudio"
STEMS_DEMUCS = ("drums", "bass", "other", "vocals")


def _mag(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    S = np.abs(librosa.stft(np.ascontiguousarray(x, dtype=np.float32), n_fft=NFFT, hop_length=HOP))
    return librosa.fft_frequencies(sr=SR, n_fft=NFFT), S


def _db(x: float) -> float:
    return float(10 * np.log10(max(x, 1e-20)))


def matriz_fuga(buses: dict[str, np.ndarray], stems: dict[str, np.ndarray], sr: int,
                bandas: dict[str, tuple[float, float]]) -> dict[str, dict[str, dict[str, float]]]:
    """{bus: {banda: {stem: %}}}. Todo mono, alineado en el sample 0, al mismo sr."""
    if sr != SR:
        raise ValueError(f"fuga_demucs mide a {SR} Hz")
    n = min(min(x.size for x in buses.values()), min(x.size for x in stems.values()))
    f, _ = _mag(np.zeros(NFFT))
    mb = {b: _mag(x[:n])[1] for b, x in buses.items()}
    ms = {s: _mag(x[:n])[1] for s, x in stems.items()}
    out: dict[str, dict[str, dict[str, float]]] = {b: {} for b in buses}
    for nombre, (lo, hi) in bandas.items():
        k = (f >= lo) & (f < hi)
        A = np.stack([mb[b][k].ravel() for b in buses], axis=1)
        energia = (A ** 2).sum(axis=0)
        coef = {s: nnls(A, ms[s][k].ravel())[0] for s in stems}
        for j, b in enumerate(buses):
            if _db(energia[j]) < _db(energia.max()) + UMBRAL_DB or energia[j] <= 0:
                out[b][nombre] = {}
                continue
            total = sum(coef[s][j] for s in stems)
            out[b][nombre] = {s: float(100 * coef[s][j] / total) if total > 0 else 0.0 for s in stems}
    return out


def energias(senales: dict[str, np.ndarray], bandas: dict[str, tuple[float, float]]) -> dict[str, dict[str, float]]:
    """dB por banda de cada senal, en la misma escala (para leer la tabla del bajo, r1)."""
    out = {}
    for nombre, x in senales.items():
        f, S = _mag(x)
        out[nombre] = {b: _db((S[(f >= lo) & (f < hi)] ** 2).sum()) for b, (lo, hi) in bandas.items()}
    return out


def carpeta_demucs(etiqueta: str, base: Path = DEMUCS) -> Path:
    """La separacion mas nueva de esa etiqueta: `<etiqueta>_<digito>...` (no `<etiqueta>_otra_...`)."""
    patron = re.compile(rf"^{re.escape(etiqueta)}_\d")
    candidatas = [p for p in base.iterdir() if p.is_dir() and patron.match(p.name)] if base.exists() else []
    if not candidatas:
        raise FileNotFoundError(f"no hay separacion de Demucs para {etiqueta!r} en {base}")
    return max(candidatas, key=lambda p: p.stat().st_mtime)


def carpeta_motor(etiqueta: str, base: Path = ESTUDIO) -> Path:
    candidatas = sorted(base.glob(f"*/{etiqueta}_stems"))
    if len(candidatas) != 1:
        raise FileNotFoundError(f"{len(candidatas)} carpetas {etiqueta}_stems en {base}: pasa --motor")
    return candidatas[0]


def _cargar(carpeta: Path, nombres: tuple[str, ...] | None, dur: float | None) -> dict[str, np.ndarray]:
    rutas = [carpeta / f"{n}.wav" for n in nombres] if nombres else sorted(carpeta.glob("*.wav"))
    return {p.stem: librosa.load(p, sr=SR, mono=True, duration=dur)[0] for p in rutas if p.exists()}


def mostrar(m: dict, e_bus: dict, e_stem: dict) -> None:
    for bus, filas in m.items():
        print(f"\n bus {bus}: % de su energia que Demucs mando a cada stem   (dB bus | dB stems)")
        stems = list(e_stem)
        print(f"   {'banda':<15}" + " ".join(f"{s:>7}" for s in stems))
        for banda, fila in filas.items():
            pct = " ".join(f"{fila[s]:7.1f}" if s in fila else f"{'-':>7}" for s in stems)
            print(f"   {banda:<15}{pct}   {e_bus[bus][banda]:6.1f} | "
                  + " ".join(f"{e_stem[s][banda]:6.1f}" for s in stems))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etiqueta")
    ap.add_argument("--motor", type=Path, help="carpeta <etiqueta>_stems del render")
    ap.add_argument("--demucs", type=Path, help="carpeta de Demucs de ese render")
    ap.add_argument("--dur", type=float, help="segundos a medir (por defecto, todo)")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    motor = a.motor or carpeta_motor(a.etiqueta)
    demucs = a.demucs or carpeta_demucs(a.etiqueta)
    buses = _cargar(motor, None, a.dur)
    stems = _cargar(demucs, STEMS_DEMUCS, a.dur)
    bandas = bandas_validas(SR)
    m = matriz_fuga(buses, stems, SR, bandas)
    print(f"motor {motor}\ndemucs {demucs}")
    mostrar(m, energias(buses, bandas), energias(stems, bandas))
    if a.json:
        a.json.write_text(json.dumps({"motor": str(motor), "demucs": str(demucs), "fuga": m},
                                     ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
