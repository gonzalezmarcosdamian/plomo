"""Mide UNA capa: render con --solo, bus directo contra el stem de Demucs de la referencia.

Por que existe. En la ronda 1 (2026-11-28) cada especialista armo su propio "render
solo y comparo contra el stem" (musico `solo.py`, armonia `arm_rama.py`, bateria
`eval_bat.py`/`sub_dist.py`, bajo `sonda.py`). Es el atajo de minutos antes de gastar
un Demucs completo por rama: sirve para descartar, no para cerrar.

Que hace:
1. arma una copia de la receta con solo las pistas pedidas; las que disparan un
   sidechain entran mudas (-120 dB, sin envios) y el master se omite;
2. renderiza con `plomo.estudio.render` y suma los buses de esas pistas;
3. carga el stem de la referencia (`receta.referencia.stems`, en la ventana del render);
4. compara sobre las dimensiones pedidas, cada una normalizada por su tolerancia y
   topada en 3, como `comparar_calco`: tonal (12 bandas en la banda), cresta,
   centroide, cobertura, ancho (S/M en la banda) y forma (el proxy del musico:
   correlacion del perfil por semicorchea con el real, 3 bandas x 2 mitades).

Lo que NO dice, medido en la ronda 1: lo que va a ver Demucs. El bus directo no
pasa por Demucs, y Demucs asigna stem por ancho, registro y articulacion (una sierra
con chorus SOSTENIDA va a other, no a bass; un golpe con hueco se reparte entre other y
drums; el pump del bajo sale 9-12 dB mas hondo que en el motor). La lectura que cierra
una rama es `comparar_calco.py`; para ver la fuga, `fuga_demucs.py`.
La tolerancia de la forma (0.15) no esta calibrada: es la Fase 0 de la ronda 2.

    python scripts/medir_capa.py data/estudio/calco_interlocutor.json --solo pad
    python scripts/medir_capa.py <receta> --solo stab,rodado --dims forma,tonal,cobertura
    python scripts/medir_capa.py <receta> --solo bajo --set pistas.bajo.ganancia_db=-2 --json x.json
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

import librosa
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from barrido import SR as SR_MEDIDA  # noqa: E402
from barrido import rasgos  # noqa: E402
from inventario import golpes_por_paso  # noqa: E402

TOPE = 3.0
MUDO_DB = -120.0
STEM_DE_BUS = {"bateria": "drums", "bajo": "bass", "melodico": "other"}
BANDA_DE_STEM = {"drums": (30, 10000), "bass": (30, 1200), "other": (150, 8000), "vocals": (200, 8000)}
FORMA_BANDAS = {
    "other": [(150, 600), (600, 1200), (1200, 5000)],            # las del musico, r1
    "drums": [(30, 120), (600, 3000), (6000, 10000)],
    "bass": [(30, 100), (100, 200), (200, 400)],
    "vocals": [(200, 1000), (1000, 3000), (3000, 8000)],
}
TOLERANCIAS = {"tonal": 1.5, "cresta": 2.0, "centroide": 0.15, "cobertura": 0.10,
               "ancho": 0.10, "forma": 0.15}
DIMS = list(TOLERANCIAS)


# ---------------------------------------------------------------- receta

def receta_solo(receta: dict, pistas: list[str]) -> dict:
    """Copia con las pistas pedidas, sus disparadores de sidechain mudos y sin master."""
    faltan = [p for p in pistas if p not in receta["pistas"]]
    if faltan:
        raise KeyError(f"la receta no tiene {faltan}")
    nueva = copy.deepcopy(receta)
    fuentes = {receta["pistas"][p]["sidechain"]["desde"] for p in pistas
               if receta["pistas"][p].get("sidechain")}
    fuentes = {f for f in fuentes if f in receta["pistas"]} - set(pistas)
    nueva["pistas"] = {k: v for k, v in nueva["pistas"].items() if k in set(pistas) | fuentes}
    for f in fuentes:
        nueva["pistas"][f]["ganancia_db"] = MUDO_DB
        nueva["pistas"][f].pop("envios", None)
        nueva["pistas"][f].pop("automatizacion", None)
    nueva["master"] = {"omitir": True}
    return nueva


def buses_de(receta: dict, pistas: list[str]) -> set[str]:
    return {receta["pistas"][p].get("bus", "melodico") for p in pistas}


# ---------------------------------------------------------------- rasgos

def forma(y: np.ndarray, sr: int, bpm: float, compases: int, bandas: list[tuple]) -> dict[str, list[float]]:
    """Perfil por semicorchea en cada banda, primera y segunda mitad por separado."""
    mitad = compases // 2
    largo = int(mitad * 16 * 60.0 / bpm / 4 * sr)
    out = {}
    for lo, hi in bandas:
        for i, (a, b) in enumerate(((0, mitad), (mitad, compases))):
            trozo = y[..., i * largo:(i + 1) * largo + sr // 10]
            out[f"{lo}-{hi} c{a + 1}-{b}"] = golpes_por_paso(trozo, sr, bpm, lo, hi, b - a)
    return out


def similitud_forma(ref: dict, prop: dict) -> tuple[float, float]:
    """Correlacion media de los perfiles y error medio en dB (topado en -40 dB)."""
    cs, es = [], []
    for k in ref:
        a, b = np.clip(ref[k], -40, 0), np.clip(prop[k], -40, 0)
        if np.std(a) < 1e-9 or np.std(b) < 1e-9:
            cs.append(1.0 if np.allclose(a, b) else 0.0)
        else:
            cs.append(float(np.corrcoef(a, b)[0, 1]))
        es.append(float(np.abs(a - b).mean()))
    return float(np.mean(cs)), float(np.mean(es))


def _ancho(y: np.ndarray, sr: int, lo: float, hi: float) -> float:
    if y.ndim == 1:
        return 0.0
    S = np.abs(librosa.stft(np.ascontiguousarray((y[0] - y[1]) / 2), n_fft=4096, hop_length=1024)) ** 2
    M = np.abs(librosa.stft(np.ascontiguousarray((y[0] + y[1]) / 2), n_fft=4096, hop_length=1024)) ** 2
    f = librosa.fft_frequencies(sr=sr, n_fft=4096)
    k = (f >= lo) & (f < hi)
    return float(np.sqrt(S[k].sum() / max(M[k].sum(), 1e-20)))


def rasgos_capa(y: np.ndarray, sr: int, bpm: float, compases: int, stem: str,
                banda: tuple[float, float]) -> dict:
    """Todo lo comparable de un lado. `y` estereo (2, n) a `SR_MEDIDA`."""
    if sr != SR_MEDIDA:
        raise ValueError(f"rasgos_capa mide a {SR_MEDIDA} Hz (los de barrido.py)")
    lo, hi = banda
    r = rasgos(y.mean(axis=0) if y.ndim == 2 else y, lo, hi)
    r["ancho"] = _ancho(y, sr, lo, hi)
    r["forma"] = forma(y, sr, bpm, compases, FORMA_BANDAS.get(stem, FORMA_BANDAS["other"]))
    return r


def subdistancia(ref: dict, prop: dict, dims: list[str]) -> tuple[float, dict[str, float]]:
    """Promedio de los desvios normalizados por su tolerancia, cada uno topado en TOPE."""
    desconocidas = [d for d in dims if d not in TOLERANCIAS]
    if desconocidas:
        raise ValueError(f"dimensiones desconocidas: {desconocidas}; hay {DIMS}")
    por = {}
    for d in dims:
        tol = TOLERANCIAS[d]
        if d == "tonal":
            v = float(np.abs(np.asarray(prop[d]) - np.asarray(ref[d])).mean()) / tol
        elif d == "centroide":
            v = abs(prop[d] - ref[d]) / (tol * max(ref[d], 1.0))
        elif d == "forma":
            v = (1.0 - similitud_forma(ref[d], prop[d])[0]) / tol
        else:
            v = abs(prop[d] - ref[d]) / tol
        por[d] = min(float(v), TOPE)
    return (float(np.mean(list(por.values()))) if por else 0.0), por


# ---------------------------------------------------------------- medir

def stem_ref(receta: dict, stem: str) -> np.ndarray:
    r = receta["referencia"]
    dur = receta["compases"] * 4 * 60.0 / receta["bpm"]
    y, _ = librosa.load(RAIZ / r["stems"] / f"{stem}.wav", sr=SR_MEDIDA, mono=False,
                        offset=r["desde"] - r["stems_desde"], duration=dur)
    return y if y.ndim == 2 else np.vstack([y, y])


def _render_por_defecto(receta: dict) -> dict:
    from plomo import estudio
    return estudio.render(receta)


def medir(receta: dict, pistas: list[str], dims: list[str], stem: str | None = None,
          banda: tuple[float, float] | None = None, render=None, ref: np.ndarray | None = None) -> dict:
    """La capa contra el stem real. `render` y `ref` se inyectan en los tests."""
    from plomo.estudio import SR as SR_MOTOR
    buses = buses_de(receta, pistas)
    stem = stem or STEM_DE_BUS.get(sorted(buses)[0], "other")
    banda = banda or BANDA_DE_STEM.get(stem, (150, 8000))
    resultado = (render or _render_por_defecto)(receta_solo(receta, pistas))
    suma = sum(resultado["stems"][b] for b in buses if b in resultado["stems"])
    propio = librosa.resample(np.asarray(suma, dtype=np.float64), orig_sr=SR_MOTOR, target_sr=SR_MEDIDA)
    real = ref if ref is not None else stem_ref(receta, stem)
    n = min(propio.shape[-1], real.shape[-1], int(receta["compases"] * 4 * 60.0 / receta["bpm"] * SR_MEDIDA))
    bpm, compases = receta["bpm"], receta["compases"]
    rr = rasgos_capa(real[:, :n], SR_MEDIDA, bpm, compases, stem, banda)
    rp = rasgos_capa(propio[:, :n], SR_MEDIDA, bpm, compases, stem, banda)
    d, por = subdistancia(rr, rp, dims)
    corr, err = similitud_forma(rr["forma"], rp["forma"])
    return {"pistas": pistas, "stem": stem, "banda": list(banda), "dims": dims, "subdistancia": d,
            "por_dimension": por, "forma_corr": corr, "forma_err_db": err,
            "ref": {k: v for k, v in rr.items() if k not in ("tonal", "forma")},
            "propio": {k: v for k, v in rp.items() if k not in ("tonal", "forma")}}


def mostrar(m: dict) -> None:
    print(f"\n{'+'.join(m['pistas'])} contra {m['stem']} {m['banda'][0]:.0f}-{m['banda'][1]:.0f} Hz"
          f"  (bus directo, SIN Demucs del lado propio)")
    print(f"  subdistancia {m['subdistancia']:.3f} sobre {', '.join(m['dims'])}")
    for d, v in m["por_dimension"].items():
        r, p = m["ref"].get(d), m["propio"].get(d)
        valores = f"  real {r:.3f}  propio {p:.3f}" if isinstance(r, float) else ""
        print(f"   {d:<10} {v:5.2f}{valores}")
    print(f"  forma por semicorchea: correlacion {m['forma_corr']:.2f}, error medio {m['forma_err_db']:.1f} dB")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("receta", type=Path)
    ap.add_argument("--solo", required=True, help="pistas separadas por coma")
    ap.add_argument("--stem", choices=tuple(BANDA_DE_STEM), help="por defecto, el del bus de la pista")
    ap.add_argument("--banda", type=float, nargs=2)
    ap.add_argument("--dims", default=",".join(DIMS))
    ap.add_argument("--set", dest="cambios", action="append", default=[], help="campo=valor (JSON)")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    from plomo import estudio
    receta = estudio.aplicar_cambios(json.loads(a.receta.read_text(encoding="utf-8")), a.cambios)
    m = medir(receta, a.solo.split(","), a.dims.split(","), a.stem, tuple(a.banda) if a.banda else None)
    mostrar(m)
    if a.json:
        a.json.write_text(json.dumps({**m, "cambios": a.cambios}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
