"""La vara de un ESTILO: el drop final de todos los temas de un artista, con mediana e IQR por banda.

Por que existe. Hasta el 2026-11-29 la maqueta se media contra UN tema, Interlocutor, y todo lo que
no se parecia a ese tema era un defecto. El DJ pidio "hacelo parecido a los temas de simon
vaurambon", y al medir 24 temas suyos aparecio lo que una sola referencia no puede separar: el
"barro" de 250-400 Hz que se venia sacando contra Interlocutor esta ADENTRO del rango de Simon
(tiene mas medios graves que Kebin Van Reeken), y lo que de verdad lo separaba (sub, aire, ancho)
no aparecia porque Interlocutor tambien lo tenia. Un estilo es un rango, no un tema.

Que mide, en 16 compases desde el compas 8 del drop final de cada tema (la seccion sale del
indice de forma, `data/recetas/lib`, que arma `indexar_forma.py`):
    bandas de octava 20 Hz-16 kHz normalizadas a 1-2 kHz (lo que mide `lab_drop.py`)
    LUFS del drop, el pico grave entre 30 y 150 Hz, la correlacion L/R en 250-2000 y 2-16 kHz

    python scripts/vara_estilo.py --artista "vuarambon|vaurambon" --salida data/estudio/varas/vuarambon_drop.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import librosa
import numpy as np
from scipy.signal import butter, sosfilt

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
from plomo.mezcla_motor import lufs_integrado  # noqa: E402

SR = 44100
BANDAS = [20, 40, 63, 125, 250, 400, 630, 1000, 2000, 4000, 8000, 16000]
MUSICA = Path.home() / "Documents" / "Music"


def bandas(y: np.ndarray) -> tuple[np.ndarray, float]:
    """(dB por octava normalizado a 1-2 kHz, frecuencia del pico grave)."""
    s = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    fr = np.fft.rfftfreq(len(y), 1 / SR)
    e = 10 * np.log10(np.array([s[(fr >= a) & (fr < b)].sum() for a, b in zip(BANDAS[:-1], BANDAS[1:])]) + 1e-20)
    g = (fr >= 30) & (fr < 150)
    return e - e[7], float(fr[g][np.argmax(s[g])])


def correlacion(st: np.ndarray, a: float, b: float) -> float:
    sos = butter(4, [a, b], "bandpass", fs=SR, output="sos")
    return float(np.corrcoef(sosfilt(sos, st[0]), sosfilt(sos, st[1]))[0, 1])


def recetas_del_estilo(patron: str) -> list[dict]:
    r = re.compile(patron, re.I)
    fuera = []
    for f in sorted((RAIZ / "data" / "recetas" / "lib").glob("*.json")):
        ref = json.loads(f.read_text(encoding="utf-8")).get("referencia", {})
        if r.search(ref.get("archivo", "")):
            fuera.append(ref)
    return fuera


def medir_drop(ref: dict, ruta: Path) -> dict:
    compas = 240 / ref["bpm"]
    drop = [s for s in ref["secciones"] if s["tipo"] == "drop"][-1]
    st, _ = librosa.load(str(ruta), sr=SR, mono=False, offset=drop["seg_inicio"] + 8 * compas, duration=16 * compas)
    e, pico = bandas(st.mean(0))
    return {"archivo": ref["archivo"], "bpm": ref["bpm"], "bandas": [round(float(x), 2) for x in e],
            "lufs_drop": round(lufs_integrado(st.T, SR), 2), "pico_grave_hz": round(pico, 1),
            "corr_medio": round(correlacion(st, 250, 2000), 2), "corr_aire": round(correlacion(st, 2000, 16000), 2)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--artista", required=True, help="regex sobre el nombre del archivo")
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args()
    rutas = {p.name: p for p in MUSICA.rglob("*.mp3") if "Vistas" not in p.parts}
    filas = []
    for ref in recetas_del_estilo(a.artista):
        ruta = rutas.get(ref["archivo"])
        if ruta is None:
            print(f"  sin archivo: {ref['archivo']}")
            continue
        filas.append(medir_drop(ref, ruta))
        f = filas[-1]
        print(f"  {f['archivo'][:60]:<60} LUFS {f['lufs_drop']:6.2f}  pico {f['pico_grave_hz']:5.1f} Hz  "
              f"corr {f['corr_medio']:.2f}/{f['corr_aire']:.2f}")
    if len(filas) < 5:
        sys.exit(f"solo {len(filas)} temas: un IQR con menos de 5 no es un rango")
    b = np.array([f["bandas"] for f in filas])
    cuartiles = lambda k: np.percentile([f[k] for f in filas], [25, 50, 75]).round(2).tolist()  # noqa: E731
    vara = {"que_es": f"drop final (16 compases desde drop+8) de {len(filas)} temas que matchean /{a.artista}/; "
                      "bandas normalizadas a 1-2 kHz", "bandas_hz": BANDAS,
            "p25": np.percentile(b, 25, 0).round(2).tolist(), "mediana": np.median(b, 0).round(2).tolist(),
            "p75": np.percentile(b, 75, 0).round(2).tolist(),
            **{k: cuartiles(k) for k in ("lufs_drop", "pico_grave_hz", "corr_medio", "corr_aire")}, "temas": filas}
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(vara, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  {len(filas)} temas -> {a.salida}")
    print("  mediana", " ".join(f"{x}:{v:+.1f}" for x, v in zip(BANDAS, vara["mediana"])))


if __name__ == "__main__":
    main()
