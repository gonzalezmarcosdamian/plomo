"""Evaluacion rapida (sin Demucs) del bus de bateria de una receta contra el stem real.

Renderiza solo las pistas del bus bateria, y mide lo mismo que comparar_calco mira de la
bateria: cresta espectral y centroide 150-11000, ancho 3k-11k, golpes por pieza con el
detector de traducir, cresta temporal, y un tonal por tercios relativo.

uso: python eval_bat.py <receta.json> [--set pistas.x.y=valor ...] [--guardar wav]
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

RAIZ = Path(r"C:\Users\gonza\Documents\plomo")
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
from plomo import estudio  # noqa: E402
from timbre import medir  # noqa: E402
from traducir import PIEZAS, _ancho, _cresta  # noqa: E402
from copiar_tema import SR as SR_T, _envolvente, _golpes  # noqa: E402

STEM = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049/drums.wav"
DESDE_REF = 10.426
DUR = 31.48
SEMI = 60 / 122 / 4
TC = 1000 * 2 ** (np.arange(-9, 11) / 3)


def tonal(y, sr):
    S = np.abs(librosa.stft(y, n_fft=4096, hop_length=1024))
    f = librosa.fft_frequencies(sr=sr, n_fft=4096)
    m = (f >= 150) & (f < 11000)
    e = S[m].mean(axis=1)
    fm = f[m]
    return np.array([20 * np.log10(e[(fm >= c / 2 ** (1 / 6)) & (fm < c * 2 ** (1 / 6))].mean() / e.mean())
                     for c in TC])


def metricas(est: np.ndarray, sr: int) -> dict:
    """est: (2, n) a sr."""
    est22 = librosa.resample(est, orig_sr=sr, target_sr=22050)
    mono = est22.mean(axis=0)
    t = medir(mono, 150, 11000)
    piezas = {}
    for p in ("bombo", "clap", "percusion", "hat"):
        _, lo, hi = PIEZAS[p]
        g = _golpes(_envolvente(mono, 22050, lo, hi), 22050)
        c = Counter(int(round(x / SEMI)) % 16 for x in g)
        piezas[p] = (len(g) / 16, "".join(str(min(9, c.get(k, 0) // 2)) for k in range(16)))
    return {"cresta_esp": t["cresta"], "centroide": t["centroide"],
            "ancho": _ancho(est22, 22050), "cresta_t": _cresta(mono), "piezas": piezas,
            "tonal": tonal(mono, 22050)}


def mostrar(nombre, m, ref=None):
    a = m["ancho"]
    print(f"\n {nombre}: cresta esp {m['cresta_esp']:.1f}  centroide {m['centroide']:.0f}  "
          f"ancho agudos {a['agudos']:.2f} medios {a['medios']:.2f}  cresta t {m['cresta_t']:.1f}")
    for p, (x, d) in m["piezas"].items():
        print(f"   {p:<10} {x:5.2f}/c  {d}")
    if ref is not None:
        print("   tonal-ref " + " ".join(f"{v:+4.0f}" for v in m["tonal"] - ref["tonal"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("receta", type=Path)
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--guardar", type=Path)
    ap.add_argument("--sin-ref", action="store_true")
    a = ap.parse_args()
    receta = estudio.aplicar_cambios(json.loads(a.receta.read_text(encoding="utf-8")), a.set)
    solo = [k for k, v in receta["pistas"].items() if v.get("bus") == "bateria"]
    receta["master"] = {"omitir": True}
    r = estudio.render(receta, solo=solo)
    bat = r["stems"]["bateria"]
    if a.guardar:
        sf.write(a.guardar, bat.T, estudio.SR, subtype="FLOAT")
    ref = None
    if not a.sin_ref:
        y, _ = librosa.load(STEM, sr=44100, mono=False, offset=DESDE_REF, duration=DUR)
        ref = metricas(y, 44100)
        print("\n tercios   " + " ".join(f"{c:4.0f}"[:4] for c in TC))
        mostrar("REF", ref)
    mostrar("PROPIO", metricas(bat[:, :int(DUR * estudio.SR)], estudio.SR), ref)


if __name__ == "__main__":
    main()
