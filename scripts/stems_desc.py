"""
Mide los rasgos por stems de temas de la biblioteca y los guarda en data/medidas.

  cuerpo: los 45 s mas fuertes entre el 45% y el 85% del tema (como suena "el tema")
  final:  los 45 s antes del mix-out y los 45 desde el mix-out (como TERMINA, lo que
          escucha el que entra)

Uso:
  python scripts/stems_desc.py cuerpo 258437382 231253158
  python scripts/stems_desc.py final 142248341
  python scripts/stems_desc.py cuerpo @ids.txt          # un content_id por linea

Lo ya medido no se vuelve a medir (--forzar para rehacer). Cada tema tarda ~1 min la
primera vez (Demucs); los stems quedan en postproduction/stems.

Vivia en una carpeta temporal como disco.py, stems_v19.py y fin.py (2026-12-16).
"""
import argparse
import contextlib
import io
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(Path(__file__).parent)]

import librosa  # noqa: E402
import numpy as np  # noqa: E402

from plomo import mezcla  # noqa: E402
from plomo.parecido import MEDIDAS  # noqa: E402
from separar import separar  # noqa: E402

VENTANA_S = 45
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def _env(y, sr, lo, hi, hop=256):
    z = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    f = librosa.fft_frequencies(sr=sr, n_fft=1024)
    b = z[(f >= lo) & (f < hi)].sum(0)
    return b, np.maximum(0, np.diff(np.log1p(b * 50), prepend=np.log1p(b[0] * 50))), hop / sr


def _perfil(o, dt, fase, bpm):
    sx = 60 / bpm / 4
    t = np.arange(len(o)) * dt
    k = np.round((t - fase) / sx).astype(int)
    m = np.abs((t - fase) - k * sx) < sx * .3
    return np.array([o[m & (k % 16 == j)].mean() for j in range(16)])


def medir(arch: str, desde: float, dur: float, bpm: float) -> dict:
    """Rasgos de un tramo: hats, clap, bajo, melodia, modo y acordes (stems de Demucs)."""
    s = separar(Path(arch), desde, dur)
    sr = 22050

    def cargar(n):
        return librosa.load(s[n], sr=sr, mono=True, offset=10.0 if desde >= 10 else desde, duration=dur)[0]

    dr, ba, ot = cargar("drums"), cargar("bass"), cargar("other")
    sx = 60 / bpm / 4
    _, ok, dt = _env(dr, sr, 30, 120)
    t = np.arange(len(ok)) * dt
    fase = max(np.arange(0, 4 * sx, .004), key=lambda f: np.interp(np.arange(f, t[-1], 4 * sx), t, ok).mean())
    bh, oh, _ = _env(dr, sr, 6000, 11000)
    ph = _perfil(oh, dt, fase, bpm).reshape(4, 4).mean(0)
    sh = _perfil(bh, dt, fase, bpm).reshape(4, 4).mean(0)
    r = {"hat_contra": float(ph[2] / (ph.mean() + 1e-9)), "hat_abierto": float(sh[2:4].mean() / (sh.mean() + 1e-9))}
    _, oc, _ = _env(dr, sr, 1000, 4000)
    b = _perfil(oc, dt, fase, bpm).reshape(4, 4)[:, 0]
    r["clap_24"] = float(max(b[[1, 3]].mean() / (b[[0, 2]].mean() + 1e-9), b[[0, 2]].mean() / (b[[1, 3]].mean() + 1e-9)))
    f0, v, _ = librosa.pyin(ba, fmin=32, fmax=200, sr=sr, frame_length=2048, hop_length=512)
    tf = np.arange(len(f0)) * 512 / sr
    k = ((tf - fase) / sx).astype(int)
    notas = []
    for q in range(k.min(), k.max() + 1):
        m = (k == q) & v
        notas.append(round(12 * np.log2(np.median(f0[m]) / 440) + 69) if m.sum() >= 2 else None)
    cam = [(a, c) for a, c in zip(notas, notas[1:]) if a is not None and c is not None and a != c]
    r["bajo_octavas"] = float(np.mean([abs(a - c) == 12 for a, c in cam])) if cam else 0.
    r["bajo_mov"] = len(cam) / max(1, len(notas) / 16)
    r["bajo_notas"] = len({n % 12 for n in notas if n is not None})
    zo = np.abs(librosa.stft(ot, n_fft=2048)) ** 2
    f = librosa.fft_frequencies(sr=sr, n_fft=2048)
    e = zo.sum(1)
    r["mel_centroide"] = float((f * e).sum() / e.sum())
    r["mel_1_4k"] = float(e[(f >= 1000) & (f < 4000)].sum() / e.sum())
    _, oo, _ = _env(ot, sr, 300, 5000)
    po = _perfil(oo, dt, fase, bpm).reshape(4, 4).mean(0)
    r["mel_ataque"] = float(np.percentile(oo, 95))
    r["mel_sincopa"] = float((po[1] + po[2] + po[3]) / (3 * po[0] + 1e-9))
    rms = lambda y: float(np.sqrt((y ** 2).mean()))  # noqa: E731
    r["mel_nivel"] = 20 * np.log10(rms(ot) / rms(dr + ba + ot))
    c = librosa.feature.chroma_cqt(y=ot + ba, sr=sr).mean(1)
    mj = max(np.corrcoef(np.roll(MAJ, i), c)[0, 1] for i in range(12))
    mn = max(np.corrcoef(np.roll(MIN, i), c)[0, 1] for i in range(12))
    r["mayor_menos_menor"] = float(mj - mn)
    cb = librosa.util.sync(librosa.feature.chroma_cqt(y=ot, sr=sr),
                           np.arange(0, int(dur / (512 / sr)), int(8 * 4 * sx / (512 / sr) / 2)).astype(int))
    cb = cb / (np.linalg.norm(cb, axis=0) + 1e-9)
    r["acordes_cambio"] = float(1 - np.mean((cb[:, 1:] * cb[:, :-1]).sum(0)))
    return r


def _callado(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def cuerpo(con, cid: str) -> dict:
    t = mezcla._tema(con, cid)
    y, sr = librosa.load(str(t.archivo), sr=11025, mono=True)
    w, h = int(sr * VENTANA_S), sr * 3
    e = [np.sqrt((y[q:q + w] ** 2).mean()) for q in range(int(len(y) * .45), int(len(y) * .85) - w, h)]
    desde = (int(len(y) * .45) + int(np.argmax(e)) * h) / sr
    r = _callado(medir, str(t.archivo), desde, VENTANA_S, t.bpm)
    return {**r, "desde": desde, "nombre": f"{t.artista[:24]} - {t.titulo[:34]}", "bpm": t.bpm, "key": t.key}


def final(con, cid: str) -> dict:
    t = mezcla._tema(con, cid)
    c, mo = t.compases, mezcla.medir(t).mix_out()
    out = {}
    for k, desde in (("antes", c[max(0, mo - 24)]), ("salida", c[mo])):
        out[k] = {**_callado(medir, str(t.archivo), float(desde), VENTANA_S, t.bpm), "desde": float(desde)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("que", choices=["cuerpo", "final"])
    ap.add_argument("ids", nargs="+", help="content_ids, o @archivo con uno por linea")
    ap.add_argument("--forzar", action="store_true")
    a = ap.parse_args()
    ids = (Path(a.ids[0][1:]).read_text(encoding="utf-8").split() if a.ids[0].startswith("@") else a.ids)
    ruta = MEDIDAS / f"stems_{a.que}.json"
    tabla = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    con = mezcla._abrir_db()
    hacer = cuerpo if a.que == "cuerpo" else final
    for cid in (i.strip() for i in ids):
        if cid in tabla and not a.forzar:
            continue
        try:
            tabla[cid] = hacer(con, cid)
        except Exception as x:  # un tema roto no frena al resto; queda dicho
            print(f"ERROR {cid}: {repr(x)[:160]}", flush=True)
            continue
        ruta.write_bytes((json.dumps(dict(sorted(tabla.items())), ensure_ascii=False, indent=0) + "\n").encode("utf-8"))
        print(f"ok {cid}", flush=True)


if __name__ == "__main__":
    main()
