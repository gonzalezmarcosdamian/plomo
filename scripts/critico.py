"""El critico: un clasificador "tema real contra lo nuestro" sobre embeddings de CLAP.

Por que existe. El DJ: "como podemos hacer para que puedas escuchar?", "agota la
instancia". El oido por frases (CLAP zero-shot, E028) no ordena sus juicios: le parece mas
humano el ringtone de septiembre que la v1 (3 de 7). La pregunta del proyecto es otra y mas
concreta: "¿suena a tema real?". Eso se aprende: cientos de ventanas de temas reales de la
biblioteca contra todas las ventanas de nuestros renders, y un clasificador lineal sobre el
embedding de CLAP. P(real) de un render nuevo es cuanto se confunde con un tema de verdad.

Controles contra las trampas obvias:
- mismo canal para las dos clases: mono, pasabajos a 15 kHz (el mp3 corta en 16k y los
  wav no) y nivel normalizado por ventana;
- validacion por ARCHIVO (GroupKFold): ninguna ventana de un archivo de test se vio al
  entrenar; se reporta el AUC de test, no el de entrenamiento;
- la prueba que importa: que ordene los juicios del DJ (v1 mas real que v0 y que los
  renders de septiembre). Si no, no es un oido.

    .venv-demucs/Scripts/python.exe scripts/critico.py entrenar --reales 150
    .venv-demucs/Scripts/python.exe scripts/critico.py puntuar a.wav b.wav
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from plomo.candado import candado  # noqa: E402

SR = 48000
VENTANA_S = 10.0
CORTE_HZ = 15000
BIBLIOTECA = Path(r"C:\Users\gonza\Documents\Music\Biblioteca")
RENDERS = [RAIZ / "postproduction" / "render"]
MODELO_DIR = RAIZ / "data" / "aprendizaje" / "critico"
CANDADO = RAIZ / "postproduction" / "stems" / ".demucs.lock"
SEMILLA = 7


def canal(y: np.ndarray) -> np.ndarray:
    """El mismo camino para real y propio: pasabajos y nivel."""
    import torch
    import torchaudio.functional as F
    x = F.lowpass_biquad(torch.from_numpy(y), SR, CORTE_HZ)
    x = F.lowpass_biquad(x, SR, CORTE_HZ).numpy()
    rms = np.sqrt((x ** 2).mean()) + 1e-9
    return (x * (0.1 / rms)).astype(np.float32)


def leer(ruta: Path, desde: float, dur: float) -> np.ndarray | None:
    import torch
    import torchaudio.functional as F
    try:
        info = sf.info(str(ruta))
        y, sr = sf.read(str(ruta), start=int(desde * info.samplerate), frames=int(dur * info.samplerate),
                        always_2d=True, dtype="float32")
    except Exception:  # noqa: BLE001 — un archivo que no abre no corta el entrenamiento
        return None
    if len(y) < dur * sr * 0.9:
        return None
    m = torch.from_numpy(y.mean(axis=1))
    return (F.resample(m, sr, SR) if sr != SR else m).numpy()


def muestras(n_reales: int) -> list[tuple[str, float, int]]:
    """(archivo, desde, clase): 2 ventanas por tema real, hasta 6 por render propio."""
    rng = random.Random(SEMILLA)
    reales = sorted(BIBLIOTECA.rglob("*.mp3"))
    rng.shuffle(reales)
    fuera = []
    for p in reales[:n_reales]:
        try:
            dur = sf.info(str(p)).duration
        except Exception:  # noqa: BLE001
            continue
        fuera += [(str(p), dur * f, 1) for f in (0.42, 0.66)]
    propios = sorted({q for base in RENDERS for q in base.rglob("*.wav")
                      if "_stems" not in str(q) and "ciegas" not in str(q) and "_pp_" not in q.name})
    for q in propios:
        try:
            dur = sf.info(str(q)).duration
        except Exception:  # noqa: BLE001
            continue
        k = max(1, min(6, int(dur // VENTANA_S)))
        fuera += [(str(q), i * VENTANA_S, 0) for i in range(k)]
    return fuera


def embeddings(oido, lista: list[tuple[str, float, int]]) -> tuple[np.ndarray, list]:
    vecs, meta = [], []
    for ruta, desde, clase in lista:
        y = leer(Path(ruta), desde, VENTANA_S)
        if y is None:
            continue
        vecs.append(oido.audio(canal(y))[0])
        meta.append((ruta, desde, clase))
    return np.array(vecs), meta


def entrenar_logistica(X: np.ndarray, y: np.ndarray, l2: float = 1.0, pasos: int = 600) -> np.ndarray:
    """Regresion logistica con L2, por descenso de gradiente (sin sklearn en este entorno)."""
    Xb = np.hstack([X, np.ones((len(X), 1))])
    w = np.zeros(Xb.shape[1])
    peso = np.where(y == 1, 0.5 / max(y.mean(), 1e-9), 0.5 / max(1 - y.mean(), 1e-9))
    for _ in range(pasos):
        p = 1 / (1 + np.exp(-Xb @ w))
        g = Xb.T @ ((p - y) * peso) / len(y) + l2 * np.r_[w[:-1], 0] / len(y)
        w -= 2.0 * g
    return w


def prob(w: np.ndarray, X: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-(np.hstack([X, np.ones((len(X), 1))]) @ w)))


def auc(y: np.ndarray, s: np.ndarray) -> float:
    pos, neg = s[y == 1], s[y == 0]
    return float(((pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean()))


def validar(X: np.ndarray, y: np.ndarray, grupos: list[str], k: int = 5) -> float:
    unicos = sorted(set(grupos))
    random.Random(SEMILLA).shuffle(unicos)
    pliegue = {g: i % k for i, g in enumerate(unicos)}
    s = np.zeros(len(y))
    for f in range(k):
        test = np.array([pliegue[g] == f for g in grupos])
        w = entrenar_logistica(X[~test], y[~test])
        s[test] = prob(w, X[test])
    return auc(y, s)


def cmd_entrenar(a: argparse.Namespace) -> None:
    from oido import Oido
    lista = muestras(a.reales)
    with candado(CANDADO):
        oido = Oido()
        X, meta = embeddings(oido, lista)
    y = np.array([m[2] for m in meta], dtype=float)
    grupos = [m[0] for m in meta]
    print(f"  {int(y.sum())} ventanas reales ({len({g for g, c in zip(grupos, y) if c})} temas), "
          f"{int((1 - y).sum())} propias ({len({g for g, c in zip(grupos, y) if not c})} renders)")
    a_test = validar(X, y, grupos)
    print(f"  AUC de test por archivo (5 pliegues): {a_test:.3f}")
    w = entrenar_logistica(X, y)
    MODELO_DIR.mkdir(parents=True, exist_ok=True)
    np.save(MODELO_DIR / "pesos.npy", w)
    (MODELO_DIR / "entrenamiento.json").write_text(json.dumps(
        {"auc_test": a_test, "ventanas": len(y), "reales": int(y.sum()), "semilla": SEMILLA,
         "canal": f"mono, pasabajos {CORTE_HZ} Hz x2, rms normalizado", "modelo_clap": "laion/clap-htsat-fused"},
        ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_puntuar(a: argparse.Namespace) -> None:
    from oido import Oido
    w = np.load(MODELO_DIR / "pesos.npy")
    casos = (json.loads(a.casos.read_text(encoding="utf-8")) if a.casos else
             [{"nombre": p.stem, "archivo": str(p)} for p in a.archivos])
    with candado(CANDADO):
        oido = Oido()
        for c in casos:
            ruta = Path(c["archivo"]) if Path(c["archivo"]).is_absolute() else RAIZ / c["archivo"]
            dur = c.get("dur") or min(31.5, sf.info(str(ruta)).duration - c.get("desde", 0))
            vent = [leer(ruta, c.get("desde", 0) + i * VENTANA_S, VENTANA_S)
                    for i in range(max(1, int(dur // VENTANA_S)))]
            vecs = np.array([oido.audio(canal(v))[0] for v in vent if v is not None])
            c["p_real"] = round(float(prob(w, vecs).mean()), 3)
    for c in casos:
        print(f"  {c['nombre']:<40} P(real) {c['p_real']:.3f}")
    if a.json:
        a.json.write_text(json.dumps(casos, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("--reales", type=int, default=150)
    e.set_defaults(f=cmd_entrenar)
    p = sub.add_parser("puntuar")
    p.add_argument("archivos", nargs="*", type=Path)
    p.add_argument("--casos", type=Path)
    p.add_argument("--json", type=Path)
    p.set_defaults(f=cmd_puntuar)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
