"""Fidelidad de forma: que tanto sigue una seccion propia la curva compas a compas del real.

Por que existe. La vara del drop no mide breakdowns (creencia C014: el real contra si
mismo da 1.95 y el breakdown que el DJ llamo "SUPER mal" 2.01). Esto NO juzga si suena
bien: mide si el calco hace lo que el inventario del real dice (la bateria que se apaga
en 9 compases, el bajo en bloques, el redoble que crece), como correlacion de las
curvas de nivel por compas de cada stem, y el desvio medio en dB. Que suene bien lo
dice el DJ.

    python scripts/fidelidad_forma.py --real <stems demucs> --real-desde 10.04 \
        --propio <etiqueta>_stems --propio-desde <s> --compases 40 --bpm 122
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PARES = {"bateria": "drums", "bajo": "bass", "melodico": "other"}
PISO_DB = -70.0


def curva(ruta: Path, desde: float, compases: int, bpm: float) -> np.ndarray:
    y, sr = sf.read(ruta, always_2d=True)
    m = y.mean(axis=1)
    bar = 240.0 / bpm
    fuera = []
    for k in range(compases):
        a, b = int((desde + k * bar) * sr), int((desde + (k + 1) * bar) * sr)
        x = m[a:b]
        fuera.append(max(PISO_DB, 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12)) if x.size else PISO_DB)
    return np.array(fuera)


def sumar(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Dos curvas de nivel por compas (dB) sumadas en potencia."""
    return 10 * np.log10(10 ** (a / 10) + 10 ** (b / 10))


def _par(r: np.ndarray, p: np.ndarray) -> dict:
    r_rel, p_rel = r - r.max(), p - p.max()          # la forma, no el nivel absoluto
    corr = float(np.corrcoef(r_rel, p_rel)[0, 1]) if r_rel.std() and p_rel.std() else 0.0
    return {"correlacion": round(corr, 2), "desvio_db": round(float(np.abs(r_rel - p_rel).mean()), 1)}


def comparar(real: dict[str, np.ndarray], propio: dict[str, np.ndarray]) -> dict[str, dict]:
    """Con un stem `voces` propio y `vocals` del real, las voces se comparan aparte y tambien
    sumadas a lo melodico: el real las tiene en otro stem de Demucs, y comparar un melodico
    con voces contra uno sin voces daba correlacion 0 (a5, 2026-11-29)."""
    fuera = {bus: _par(real[stem], propio[bus]) for bus, stem in PARES.items()}
    if "voces" in propio and "vocals" in real:
        fuera["voces"] = _par(real["vocals"], propio["voces"])
        fuera["melodico+voces"] = _par(sumar(real["other"], real["vocals"]),
                                       sumar(propio["melodico"], propio["voces"]))
    return fuera


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--real", type=Path, required=True)
    ap.add_argument("--real-desde", dest="real_desde", type=float, required=True)
    ap.add_argument("--propio", type=Path, required=True, help="carpeta <etiqueta>_stems del motor")
    ap.add_argument("--propio-desde", dest="propio_desde", type=float, required=True)
    ap.add_argument("--compases", type=int, required=True)
    ap.add_argument("--bpm", type=float, required=True)
    a = ap.parse_args()
    real = {s: curva(a.real / f"{s}.wav", a.real_desde, a.compases, a.bpm) for s in PARES.values()}
    propio = {b: curva(a.propio / f"{b}.wav", a.propio_desde, a.compases, a.bpm) for b in PARES}
    if (a.propio / "voces.wav").exists() and (a.real / "vocals.wav").exists():
        real["vocals"] = curva(a.real / "vocals.wav", a.real_desde, a.compases, a.bpm)
        propio["voces"] = curva(a.propio / "voces.wav", a.propio_desde, a.compases, a.bpm)
    for bus, v in comparar(real, propio).items():
        print(f"  {bus:<9} correlacion {v['correlacion']:+.2f}   desvio medio {v['desvio_db']:5.1f} dB")


if __name__ == "__main__":
    main()
