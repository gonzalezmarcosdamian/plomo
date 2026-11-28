"""Analisis del stem other.wav del drop de Interlocutor: notas, registro, huecos, timbre."""
import sys
from pathlib import Path

import librosa
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
STEMS = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049"
DESDE, DUR, BPM = 10.448, 31.48, 122.0
SR = 22050
NOMBRES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B"]


def cargar(stem: str) -> np.ndarray:
    return librosa.load(STEMS / f"{stem}.wav", sr=SR, mono=True, offset=DESDE, duration=DUR)[0]


def nota(m: int) -> str:
    return f"{NOMBRES[m % 12]}{m // 12 - 1}"


def main() -> None:
    y = cargar("other")
    compas = 4 * 60 / BPM
    print(f"dur {len(y)/SR:.2f}s, compas {compas:.3f}s")
    # CQT de alta resolucion, C1..C8
    fmin = librosa.note_to_hz("C1")
    C = np.abs(librosa.cqt(y, sr=SR, hop_length=256, fmin=fmin, n_bins=84 * 3, bins_per_octave=36))
    # agrupar a semitonos (bin central)
    Cs = C.reshape(84, 3, -1).max(axis=1)
    midi0 = 24
    media = Cs.mean(axis=1)
    mediana = np.median(Cs, axis=1)
    db = 20 * np.log10(media / media.max() + 1e-9)
    print("\n== alturas mas fuertes (media, dB rel) — y mediana (sostenido) ==")
    orden = np.argsort(-media)[:24]
    for i in sorted(orden):
        print(f"  {nota(midi0+i):<5} media {db[i]:6.1f} dB  mediana/media {mediana[i]/media[i]:.2f}")
    # chroma total y por compas
    chroma = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=512, n_chroma=12)
    tot = chroma.mean(axis=1)
    print("\n== chroma total ==")
    for k in np.argsort(-tot):
        print(f"  {NOMBRES[k]:<3} {tot[k]:.2f}")
    fr = SR / 512
    print("\n== chroma por compas (top 4) ==")
    for b in range(16):
        a, z = int(b * compas * fr), int((b + 1) * compas * fr)
        c = chroma[:, a:z].mean(axis=1)
        top = np.argsort(-c)[:5]
        print(f"  c{b+1:>2}: " + "  ".join(f"{NOMBRES[k]}:{c[k]:.2f}" for k in top))
    # por compas: alturas absolutas top
    print("\n== alturas por compas (top 6, CQT) ==")
    fr2 = SR / 256
    for b in range(16):
        a, z = int(b * compas * fr2), int((b + 1) * compas * fr2)
        c = Cs[:, a:z].mean(axis=1)
        top = np.argsort(-c)[:6]
        print(f"  c{b+1:>2}: " + " ".join(nota(midi0 + k) for k in sorted(top)))


if __name__ == "__main__":
    main()
