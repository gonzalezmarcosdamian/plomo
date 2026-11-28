"""Corta frases de un loop de voz de la Core Library y las lleva a la tonalidad del tema.

Por que existe. El DJ sobre la maqueta a1 (2026-11-28): "todos los breakdown... estan
SUPER mal", y antes "voces mete tambien". El breakdown real de Interlocutor tiene frases
de voz de ~3 compases cada 8 (inventario: `data/aprendizaje/rondas/bd_inventario.txt`).
La voz que cae en Re es "Vocal Demo Lead Takes" (144 s de tomas cantadas): bajada 4
semitonos, su croma correlaciona 0.91 con D-E-F#-A.

La transposicion va con `pedalboard.PitchShift` (cambia la altura y conserva el largo),
no con el resampleo del motor, que tambien la haria mas lenta y le correria los formantes
como una cinta. Las frases se separan por los silencios entre tomas.

    python scripts/preparar_voces.py "core:Loops/Tonal/Vocal/Vocal Demo Lead Takes.aif" \\
        --semitonos -4 --nombre lead_d --cuantas 6
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo import estudio  # noqa: E402

SALIDA = RAIZ / "postproduction" / "voces"
SILENCIO_DB = 32
FUNDIDO_S = 0.02


def frases(y: np.ndarray, sr: int, minimo_s: float, maximo_s: float) -> list[tuple[int, int]]:
    """Tramos con voz entre silencios, del largo pedido, ordenados por energia."""
    tramos = librosa.effects.split(y.mean(axis=0), top_db=SILENCIO_DB, frame_length=4096, hop_length=1024)
    buenos = [(a, b) for a, b in tramos if minimo_s * sr <= b - a <= maximo_s * sr]
    return sorted(buenos, key=lambda t: -float(np.sqrt((y[:, t[0]:t[1]] ** 2).mean())))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sample")
    ap.add_argument("--semitonos", type=float, required=True)
    ap.add_argument("--nombre", required=True)
    ap.add_argument("--cuantas", type=int, default=6)
    ap.add_argument("--minimo", type=float, default=2.5, help="segundos")
    ap.add_argument("--maximo", type=float, default=8.0, help="segundos")
    a = ap.parse_args()
    from pedalboard import PitchShift

    y = estudio.cargar_sample(a.sample)
    elegidas = frases(y, estudio.SR, a.minimo, a.maximo)[:a.cuantas]
    if not elegidas:
        sys.exit("  no hay frases de ese largo: probar otro --minimo/--maximo")
    SALIDA.mkdir(parents=True, exist_ok=True)
    f = int(FUNDIDO_S * estudio.SR)
    for k, (i, j) in enumerate(sorted(elegidas), start=1):
        x = PitchShift(semitones=a.semitonos)(y[:, i:j], estudio.SR)
        x[:, :f] *= np.linspace(0, 1, f)
        x[:, -f:] *= np.linspace(1, 0, f)
        destino = SALIDA / f"{a.nombre}_{k}.wav"
        sf.write(destino, x.T, estudio.SR)
        print(f"  {destino.relative_to(RAIZ)}  {(j - i) / estudio.SR:4.1f} s  (desde {i / estudio.SR:5.1f} s)")


if __name__ == "__main__":
    main()
