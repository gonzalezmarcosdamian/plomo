"""Sonda rapida, SIN Demucs: renderiza solo el bus de bajo (el kick dispara el sidechain
y no suena) y lo mide igual que perfil_bajo. Para explorar antes de registrar una rama.

Uso: sonda.py <receta.json> [--set camino=valor ...] [--pistas bajo,bajo_medio]
"""
import argparse
import json
import sys
from pathlib import Path

import librosa
import numpy as np

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(Path(__file__).parent))
from plomo import estudio  # noqa: E402
import perfil_bajo as pb  # noqa: E402


def pliegue(y, t0=0.0, nb=24):
    e = pb.banda(y, 35, 260) ** 2
    te = np.arange(len(e)) / pb.SR
    ii = ((((te - t0) % pb.NEGRA) / pb.NEGRA) * nb).astype(int) % nb
    p = np.sqrt(np.bincount(ii, weights=e, minlength=nb) / np.bincount(ii, minlength=nb))
    return 20 * np.log10(p / p.max())


def sondear(receta: dict, pistas: list[str], nombre: str) -> None:
    rama = json.loads(json.dumps(receta))
    solo = list(pistas)
    for p in pistas:
        sc = rama["pistas"][p].get("sidechain")
        if sc and sc["desde"] in rama["pistas"] and sc["desde"] not in solo:
            solo.append(sc["desde"])
    rama["pistas"] = {k: v for k, v in rama["pistas"].items() if k in solo}
    for k in solo:
        if k not in pistas:
            rama["pistas"][k]["ganancia_db"] = -120.0
            rama["pistas"][k]["envios"] = {}
    rama["master"] = {"omitir": True}
    r = estudio.render(rama)
    y = r["stems"]["bajo"]
    y = np.vstack([librosa.resample(c, orig_sr=estudio.SR, target_sr=pb.SR) for c in y])
    y = y[:, : int(pb.DUR * pb.SR)]
    pb.perfil(y, 0.0, nombre)
    import soundfile as sf
    sf.write(str(Path(__file__).with_name("sonda_ultimo.wav")), y.T, pb.SR)
    print("  pliegue 35-260 en la negra: " + " ".join(f"{v:4.0f}" for v in pliegue(y.mean(0))))
    print(f"  rms bus {20 * np.log10(np.sqrt((y ** 2).mean())):.2f} dBFS")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("receta", type=Path)
    ap.add_argument("--set", dest="cambios", action="append", default=[])
    ap.add_argument("--pistas", default="bajo")
    ap.add_argument("--ref", action="store_true")
    a = ap.parse_args()
    if a.ref:
        ref = librosa.load(pb.ST / "bass.wav", sr=pb.SR, mono=False, offset=pb.DESDE, duration=pb.DUR)[0]
        pb.perfil(ref, pb.T0_REF, "referencia")
        print("  pliegue 35-260 en la negra: " + " ".join(f"{v:4.0f}" for v in pliegue(ref.mean(0), pb.T0_REF)))
    receta = estudio.aplicar_cambios(json.loads(a.receta.read_text(encoding="utf-8")), a.cambios)
    sondear(receta, a.pistas.split(","), " ".join(a.cambios) or "receta tal cual")
