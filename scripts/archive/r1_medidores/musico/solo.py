"""solo.py <pistas.json> [--sin-base] [--con pad]  -> renderiza SOLO esas pistas (sin master) y
compara su bus melodico contra el stem other de la referencia, con las funciones de traducir/timbre.

pistas.json: {"nombre_pista": {...}} que se agregan a la receta base. Las pistas de sidechain
(kick, clap) se renderizan mudas (-120 dB) para disparar.
Proxy de nivel: melodico_bus - bateria_bus(v0) + 4.4 dB (offset Demucs medido en v0).
"""
from __future__ import annotations
import json, sys, copy
from pathlib import Path
import numpy as np, librosa

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
sys.path.insert(0, str(RAIZ / "src")); sys.path.insert(0, str(RAIZ / "scripts"))
from plomo import estudio  # noqa
from timbre import medir  # noqa
from traducir import _cobertura  # noqa
from copiar_tema import _envolvente, _golpes  # noqa
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

SR = 22050
BAR = 4 * 60 / 122
S16 = BAR / 16
OFFSET_DEMUCS = 4.4
REF = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049/other.wav"
T0 = 10.448


def band(x, lo, hi):
    sos = butter(4, [lo, hi], "bandpass", fs=SR, output="sos")
    return sosfiltfilt(sos, x)


def db(x):
    return 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12)


def fold(x, b0, b1, lo, hi):
    e = band(x, lo, hi) ** 2
    se = np.array([e[int(k * S16 * SR):int((k + 1) * S16 * SR)].mean() for k in range(b0 * 16, b1 * 16)])
    M = se.reshape(-1, 16).mean(axis=0)
    return 10 * np.log10(M / M.max() + 1e-12)


def ataques(x):
    env = _envolvente(x, SR, 1200, 5000)
    t = _golpes(env, SR)
    return len(t) / 16.0


def perfil(x):
    p = {"cobertura": _cobertura(x, SR, 1200, 5000), "ataques": ataques(x)}
    m = medir(x, 150, 8000)
    p["cresta"], p["centroide"] = m.get("cresta"), m.get("centroide")
    p["fold"] = {f"{lo}-{hi} c{a+1}-{b}": fold(x, a, b, lo, hi)
                 for lo, hi in [(150, 600), (600, 1200), (1200, 5000)] for a, b in [(0, 8), (8, 16)]}
    p["por_compas"] = [db(x[int(i * BAR * SR):int((i + 1) * BAR * SR)]) for i in range(16)]
    return p


def ref_perfil():
    y, _ = librosa.load(REF, sr=SR, mono=True, offset=T0, duration=16 * BAR)
    return y, perfil(y)


def bateria_v0():
    b, sr = sf.read(RAIZ / "postproduction/render/estudio/calco_interlocutor/v0_stems/bateria.wav")
    return db(librosa.resample(b.mean(axis=1), orig_sr=sr, target_sr=SR)[:int(16 * BAR * SR)])


def render_solo(pistas: dict, con: list[str]) -> np.ndarray:
    receta = json.loads((RAIZ / "data/estudio/calco_interlocutor.json").read_text(encoding="utf-8"))
    receta = copy.deepcopy(receta)
    receta["pistas"].update(pistas)
    fuentes = set()
    for p in pistas.values():
        if p.get("sidechain") and p["sidechain"]["desde"] in receta["pistas"]:
            fuentes.add(p["sidechain"]["desde"])
    for k in con:
        if receta["pistas"][k].get("sidechain"):
            fuentes.add(receta["pistas"][k]["sidechain"]["desde"])
    solo = list(pistas) + con + sorted(fuentes - set(pistas) - set(con))
    receta["pistas"] = {k: v for k, v in receta["pistas"].items() if k in solo}
    for f in fuentes - set(pistas) - set(con):
        receta["pistas"][f]["ganancia_db"] = -120.0
        receta["pistas"][f].pop("envios", None)
    receta["master"] = {"omitir": True}
    st = estudio.render(receta)["stems"]
    y = librosa.resample(st["melodico"].mean(axis=0), orig_sr=estudio.SR, target_sr=SR)
    return y[:int(16 * BAR * SR)]


def mostrar(nombre, p, nivel=None):
    print(f"\n== {nombre}: cobertura {p['cobertura']:.2f}  ataques/compas {p['ataques']:.2f}  "
          f"cresta {p['cresta']:.1f}  centroide {p['centroide']:.0f}" + (f"  nivel_vs_bat~ {nivel:.1f}" if nivel is not None else ""))
    for k, v in p["fold"].items():
        print(f"   {k:<18} " + " ".join("%3.0f" % a for a in v))
    print("   por compas dB    " + " ".join("%.0f" % a for a in p["por_compas"]))


def similitud(pr, pc):
    """correlacion media de los perfiles por semicorchea, y error en dB."""
    cs, es = [], []
    for k in pr["fold"]:
        a, b = pr["fold"][k], pc["fold"][k]
        cs.append(np.corrcoef(a, b)[0, 1]); es.append(np.abs(a - b).mean())
    return float(np.mean(cs)), float(np.mean(es))


if __name__ == "__main__":
    archivo = Path(sys.argv[1])
    con = sys.argv[sys.argv.index("--con") + 1].split(",") if "--con" in sys.argv else []
    pistas = json.loads(archivo.read_text(encoding="utf-8")) if archivo.name != "none" else {}
    y_ref, pr = ref_perfil()
    bat = bateria_v0()
    mostrar("REFERENCIA other", pr, -17.9)
    y = render_solo(pistas, con)
    sf.write(str(archivo.with_suffix(".wav")), y, SR)
    pc = perfil(y)
    mostrar(f"PROPIO {archivo.stem} (+{con})", pc, db(y) - bat + OFFSET_DEMUCS)
    c, e = similitud(pr, pc)
    print(f"\n   forma por semicorchea: correlacion {c:.2f}, error medio {e:.1f} dB")
