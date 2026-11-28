"""Seleccion ADITIVA de la cama: cada candidato se suma a la mezcla pre-master de v0 y se
mide lo que la cama tiene que arreglar (el piso del agudo) y lo que no tiene que romper.

barrido.py compara un candidato SOLO contra un stem entero de la referencia: sirve para
reemplazos. Una cama no tiene stem propio en la referencia (vive debajo de los hats), asi
que se elige por su efecto sobre la mezcla, que es lo unico que la define.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import coherence

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
from plomo import estudio  # noqa: E402
from comparar_calco import TERCIOS, ancho, balance_tonal  # noqa: E402

SR = 44100
AQUI = Path(__file__).parent
MP3 = Path(r"C:/Users/gonza/Documents/Music/Biblioteca/2026-06/Tali Muss - Interlocutor (Kebin Van Reeken Extended Remix) [Univack].mp3")
V0S = RAIZ / "postproduction/render/estudio/calco_interlocutor/v0_stems"
OCT = (8000, 16000)
OBJ_PISO = {8000: -19.2, 16000: -22.0}       # p10 re media, mezcla de la referencia


def piso(y: np.ndarray) -> dict[int, float]:
    m = y.mean(axis=0)
    S = np.abs(librosa.stft(m, n_fft=2048, hop_length=256)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=2048)
    out = {}
    for fc in OCT:
        k = (f >= fc / np.sqrt(2)) & (f < fc * np.sqrt(2))
        e = S[k].sum(axis=0)
        out[fc] = float(10 * np.log10(np.percentile(e, 10) / e.mean()))
    return out


def coh(y: np.ndarray) -> float:
    f, C = coherence(y[0], y[1], fs=SR, nperseg=4096)
    return float(C[(f >= 6000) & (f < 16000)].mean())


def medir(y: np.ndarray, ref_tonal: np.ndarray) -> dict:
    t = balance_tonal(y.mean(axis=0), SR)
    dt = t - ref_tonal
    agudos = TERCIOS >= 6000
    return {"piso": piso(y), "coh": coh(y), "ancho": ancho(y, SR)["agudos"],
            "tonal_media": float(np.abs(dt).mean()), "tonal_agudos": dt[agudos].round(1).tolist()}


def render_cama(receta: dict, pista: dict) -> np.ndarray:
    r = copy.deepcopy(receta)
    r["pistas"] = {"kick": {**r["pistas"]["kick"], "ganancia_db": -120.0}, "textura": pista}
    r["master"] = {"omitir": True}
    return estudio.render(r)["stems"]["fx"]


def main() -> None:
    receta = json.loads((AQUI / "borrador_textura.json").read_text(encoding="utf-8"))
    base = {k: v for k, v in receta.items()}
    base["pistas"] = {k: v for k, v in receta["pistas"].items() if k != "textura"}
    base["master"] = {"omitir": True}
    pre = estudio.render(base)["master"]
    v0 = sum(sf.read(V0S / f"{b}.wav", dtype="float32")[0].T for b in ("bateria", "bajo", "melodico"))
    dif = 20 * np.log10(np.abs(pre[:, :v0.shape[1]] - v0).max() + 1e-12)
    print(f"  base actual vs stems de v0: diferencia maxima {dif:.1f} dBFS (pico v0 "
          f"{20 * np.log10(np.abs(v0).max()):.1f})")
    ref = librosa.load(MP3, sr=SR, mono=False, offset=268.548, duration=v0.shape[1] / SR)[0]
    ref_tonal = balance_tonal(ref.mean(axis=0), SR)
    m0 = medir(v0, ref_tonal)
    print(f"  ref piso {piso(ref)}  coh {coh(ref):.2f}  ancho {ancho(ref, SR)['agudos']:.2f}")
    print(f"  v0  piso {m0['piso']}  coh {m0['coh']:.2f}  ancho {m0['ancho']:.2f}  "
          f"tonal {m0['tonal_media']:.2f}  agudos {m0['tonal_agudos']}")
    candidatos = json.loads(sys.argv[1]) if len(sys.argv) > 1 else []
    filas = []
    for archivo in candidatos:
        pista = copy.deepcopy(receta["pistas"]["textura"])
        pista["fuente"]["archivo"] = archivo
        pista["ganancia_db"] = 0.0
        try:
            cama = render_cama(receta, pista)[:, :v0.shape[1]]
        except Exception as e:  # noqa: BLE001
            print(f"  FALLA {archivo}: {e}")
            continue
        # ganancia que lleva el piso de 16k al objetivo (biseccion en dB)
        lo, hi = -80.0, 10.0
        for _ in range(18):
            g = (lo + hi) / 2
            p = piso(v0 + cama * 10 ** (g / 20))[16000]
            lo, hi = (g, hi) if p < OBJ_PISO[16000] else (lo, g)
        g = (lo + hi) / 2
        m = medir(v0 + cama * 10 ** (g / 20), ref_tonal)
        # cuanta energia agrega la cama en 6-16k respecto de lo que ya hay
        filas.append((archivo, g, m))
        print(f"  {archivo.split('/')[-1]:<30} gan {g:6.1f} dB  piso8k {m['piso'][8000]:6.1f} "
              f"piso16k {m['piso'][16000]:6.1f}  coh {m['coh']:.2f}  ancho {m['ancho']:.3f}  "
              f"tonal {m['tonal_media']:.2f}  agudos {m['tonal_agudos']}")
    (AQUI / "elegir_cama.json").write_text(json.dumps(
        [{"archivo": a, "ganancia_db": g, **m} for a, g, m in filas], ensure_ascii=False, indent=1),
        encoding="utf-8")


if __name__ == "__main__":
    main()
