"""Medida rapida de la capa melodica sobre los stems DIRECTOS del motor (sin Demucs).

Sirve para afinar antes de gastar un Demucs: la misma cuenta que comparar_calco para
las dimensiones de la capa melodica, pero sobre el bus del motor. Se calibra contra
v0 (que si tiene medida por Demucs) para saber el corrimiento de cada dimension.

    python rapido.py <stems_dir>            # mide un render ya hecho
    python rapido.py --receta <json>        # renderiza (sin master) y mide
"""
import json
import sys
from pathlib import Path

import librosa
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
from copiar_tema import _envolvente, _golpes  # noqa: E402
from timbre import medir  # noqa: E402
from traducir import _cobertura, _cola, _sidechain  # noqa: E402

SR = 22050
BPM = 122.0
DUR = 31.48
STEMS_REF = RAIZ / "postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049"


def dbfs(y: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-9))


def centroides_por_compas(y: np.ndarray) -> list[float]:
    S = np.abs(librosa.stft(y, n_fft=4096, hop_length=1024))
    f = librosa.fft_frequencies(sr=SR, n_fft=4096)
    m = (f >= 150) & (f < 8000)
    Sm, fm = S[m], f[m]
    fr = SR / 1024
    compas = 4 * 60 / BPM
    out = []
    for b in range(16):
        a, z = int(b * compas * fr), int((b + 1) * compas * fr)
        e = Sm[:, a:z].sum(axis=1)
        out.append(float((fm * e).sum() / (e.sum() + 1e-12)))
    return out


def bandas_por_compas(y: np.ndarray) -> dict:
    from scipy.signal import butter, sosfiltfilt
    compas = int(SR * 4 * 60 / BPM)
    out = {}
    for lo, hi in ((130, 300), (300, 1200), (1200, 5000)):
        x = sosfiltfilt(butter(4, [lo, hi], "bandpass", fs=SR, output="sos"), y)
        v = [20 * np.log10(np.sqrt(np.mean(x[c * compas:(c + 1) * compas] ** 2)) + 1e-9) for c in range(16)]
        out[f"{lo}-{hi}"] = [round(a - max(v), 0) for a in v]
    return out


def perfil(mel: np.ndarray, bat: np.ndarray) -> dict:
    t = medir(mel, 150, 8000)
    g = _golpes(_envolvente(mel, SR, 1200, 5000), SR)
    return {"nivel": dbfs(mel) - dbfs(bat), "centroide": t.get("centroide", 0), "cresta": t.get("cresta", 0),
            "suena": _cobertura(mel, SR, 1200, 5000), "aire": _cobertura(mel, SR, 5000, 11000), "ataques": len(g) / 16,
            "cola": _cola(mel, SR, 300, 6000), "sc": _sidechain(mel, SR, 300, 6000, 0.0, BPM)[0],
            "c_compas": centroides_por_compas(mel), "bandas": bandas_por_compas(mel)}


def mostrar(nombre: str, p: dict) -> None:
    print(f"  {nombre:<14} nivel {p['nivel']:6.1f}  centroide {p['centroide']:6.0f}  cresta {p['cresta']:5.1f}"
          f"  suena {p['suena']:.2f} aire {p['aire']:.2f}  ataques {p['ataques']:.2f}  cola {p['cola']:.2f}  sc {p['sc']:5.1f}")
    print("                 centroide x compas " + " ".join(f"{c:4.0f}" for c in p["c_compas"]))
    if "anchos" in p:
        print("                 anchos " + "  ".join(f"{k} {v:.2f}" for k, v in p["anchos"].items()))
    for k, v in p["bandas"].items():
        print(f"                 {k:>9} x compas " + " ".join(f"{c:4.0f}" for c in v))


def ref() -> dict:
    cargar = lambda s: librosa.load(STEMS_REF / f"{s}.wav", sr=SR, mono=True, offset=10.448, duration=DUR)[0]
    return perfil(cargar("other"), cargar("drums"))


def de_stems(carpeta: Path) -> dict:
    cargar = lambda s: librosa.load(carpeta / f"{s}.wav", sr=SR, mono=True, duration=DUR)[0]
    return perfil(cargar("melodico"), cargar("bateria"))


def anchos(mel_est: np.ndarray, mezcla_est: np.ndarray) -> dict:
    from scipy.signal import butter, sosfiltfilt
    def razon(x, lo, hi, sr=44100):
        sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
        m, s_ = sosfiltfilt(sos, (x[0] + x[1]) / 2), sosfiltfilt(sos, (x[0] - x[1]) / 2)
        return float(np.sqrt((s_ ** 2).mean() / max((m ** 2).mean(), 1e-12)))
    return {"melod_medios": razon(mel_est, 200, 3000), "mezcla_medios": razon(mezcla_est, 200, 2000),
            "mezcla_agudos": razon(mezcla_est, 2000, 16000)}


def de_receta(ruta: Path) -> dict:
    from plomo import estudio
    receta = json.loads(ruta.read_text(encoding="utf-8"))
    receta["master"] = {"omitir": True}
    st = estudio.render(receta)["stems"]
    n = int(DUR * estudio.SR)
    a_mono = lambda x: librosa.resample(x.mean(axis=0), orig_sr=estudio.SR, target_sr=SR)[:int(DUR * SR)]
    p = perfil(a_mono(st["melodico"]), a_mono(st["bateria"]))
    p["anchos"] = anchos(st["melodico"][:, :n], sum(st.values())[:, :n])
    return p


if __name__ == "__main__":
    mostrar("referencia", ref())
    args = sys.argv[1:]
    while args:
        if args[0] == "--receta":
            mostrar(Path(args[1]).stem[:14], de_receta(Path(args[1])))
            args = args[2:]
        else:
            mostrar(Path(args[0]).name[:14], de_stems(Path(args[0])))
            args = args[1:]
