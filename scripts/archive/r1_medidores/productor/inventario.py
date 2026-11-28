"""Inventario por stem del drop: nivel, bandas, ancho, planitud, por compas."""
from __future__ import annotations

import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
REF = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049"
V0 = RAIZ / "postproduction/stems/htdemucs/v0_0_35_1795876959"
MP3 = Path(r"C:/Users/gonza/Documents/Music/Biblioteca/2026-06/Tali Muss - Interlocutor (Kebin Van Reeken Extended Remix) [Univack].mp3")
SR = 44100
BPM = 122
BAR = 4 * 60 / BPM
DUR = 16 * BAR
BANDAS = {"sub 20-60": (20, 60), "bajo 60-150": (60, 150), "lowmid 150-400": (150, 400),
          "mid 400-1k": (400, 1000), "himid 1-3k": (1000, 3000), "pres 3-6k": (3000, 6000),
          "brillo 6-12k": (6000, 12000), "aire 12-20k": (12000, 20000)}
STEMS = ("drums", "bass", "other", "vocals")


def cargar(p: Path, offset: float, dur: float = DUR) -> np.ndarray:
    y, _ = librosa.load(p, sr=SR, mono=False, offset=offset, duration=dur)
    return y if y.ndim == 2 else np.vstack([y, y])


def espectro(y: np.ndarray, nfft: int = 4096, hop: int = 1024):
    S = np.abs(librosa.stft(y, n_fft=nfft, hop_length=hop)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=nfft)
    return f, S


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-20))


def informe(nombre: str, stems: dict[str, np.ndarray]) -> dict:
    print(f"\n===== {nombre} =====")
    tot = sum(stems.values())
    e_tot = (tot ** 2).mean()
    out = {}
    print(f"{'stem':<8}{'rms dBFS':>9}{'vs drums':>9} | " + " ".join(f"{b.split()[0]:>7}" for b in BANDAS)
          + " | ancho(L-R/M) por banda")
    ref_drums = None
    for s, y in stems.items():
        m = y.mean(axis=0)
        rms = db((m ** 2).mean())
        if s == "drums":
            ref_drums = rms
        f, S = espectro(m)
        e = S.mean(axis=1)
        fila = []
        for b, (lo, hi) in BANDAS.items():
            k = (f >= lo) & (f < hi)
            fila.append(db(e[k].sum()))
        M, L = (y[0] + y[1]) / 2, (y[0] - y[1]) / 2
        _, SM = espectro(M)
        _, SL = espectro(L)
        anchos = []
        for b, (lo, hi) in BANDAS.items():
            k = (f >= lo) & (f < hi)
            anchos.append(np.sqrt(SL[k].sum() / max(SM[k].sum(), 1e-20)))
        out[s] = {"rms": rms, "bandas": fila, "anchos": anchos}
        print(f"{s:<8}{rms:9.1f}{rms - (ref_drums or rms):9.1f} | " + " ".join(f"{v:7.1f}" for v in fila)
              + " | " + " ".join(f"{a:4.2f}" for a in anchos))
    # participacion de cada stem en cada banda (% de la energia de la banda)
    print("\n participacion en cada banda (% energia):")
    sumas = {}
    for b_i, b in enumerate(BANDAS):
        tot_b = sum(10 ** (out[s]["bandas"][b_i] / 10) for s in stems)
        sumas[b] = {s: 100 * 10 ** (out[s]["bandas"][b_i] / 10) / tot_b for s in stems}
    print(f"{'':<8}" + " ".join(f"{b.split()[0]:>7}" for b in BANDAS))
    for s in stems:
        print(f"{s:<8}" + " ".join(f"{sumas[b][s]:7.1f}" for b in BANDAS))
    return out


def por_compas(nombre: str, y: np.ndarray, bandas=("lowmid 150-400", "mid 400-1k", "himid 1-3k",
                                                  "pres 3-6k", "brillo 6-12k", "aire 12-20k")):
    m = y.mean(axis=0)
    f, S = espectro(m, 2048, 512)
    t = librosa.frames_to_time(np.arange(S.shape[1]), sr=SR, hop_length=512)
    print(f"\n  {nombre} por compas (dB por banda; columna = compas 1..16)")
    for b in bandas:
        lo, hi = BANDAS[b]
        k = (f >= lo) & (f < hi)
        env = S[k].sum(axis=0)
        vals = [db(env[(t >= c * BAR) & (t < (c + 1) * BAR)].mean()) for c in range(16)]
        print(f"   {b:<15}" + " ".join(f"{v:5.0f}" for v in vals) + f"   rango {max(vals) - min(vals):4.1f}")


def main():
    ref = {s: cargar(REF / f"{s}.wav", 10.448) for s in STEMS}
    v0 = {s: cargar(V0 / f"{s}.wav", 0.0) for s in STEMS}
    a = informe("REFERENCIA (stems demucs, drop 137-152)", ref)
    b = informe("V0 (demucs sobre el render)", v0)
    print("\n diferencia v0 - ref por stem y banda (dB, absolutos):")
    print(f"{'':<8}" + " ".join(f"{x.split()[0]:>7}" for x in BANDAS))
    for s in STEMS:
        print(f"{s:<8}" + " ".join(f"{b[s]['bandas'][i] - a[s]['bandas'][i]:7.1f}" for i in range(len(BANDAS))))
    for s in STEMS:
        por_compas(f"REF {s}", ref[s])
    for s in STEMS:
        por_compas(f"V0 {s}", v0[s])


if __name__ == "__main__":
    main()
