"""Inventario de capas: que hay en cada stem, por banda, por paso y por compas.

Por que existe. En la ronda 1 del estudio (2026-11-28) cinco agentes escribieron su
propio medidor de lo mismo en el scratchpad (productor `inventario.py`/`piso.py`/
`detalle.py`, bateria `perfil.py`/`feel.py`, bajo `parciales.py`/`perfil_bajo.py`,
armonia `analisis_other.py`, musico `solo.py`). Este es el comun, con test
(`tests/test_inventario.py`), para que la ronda siguiente arranque con el mapa.

Que mide, por stem y por banda (las 8 de `BANDAS`):

- nivel (dB) y participacion de cada stem en la energia de la banda (%);
- ancho M/S (raiz de E_lados / E_medio) y coherencia L-R (correlacion de L y R
  filtrados: el real dio 0.10 en los hats contra 0.89-0.95 de v0);
- planitud espectral (1 = ruido, ~0 = tono);
- piso p10 (dB): el percentil 10 de la envolvente, lo que queda entre golpes;
- perfil por paso: la energia media de cada semicorchea plegada sobre los compases,
  en dB contra el paso mas fuerte (el mismo proxy que uso el musico para la forma);
- nivel por compas;
- f0 y parciales (armonico, nota y cents): separa un D1 con el 2do armonico
  dominante de un D2, y el 5to armonico de Re (-14 cents) de la F# temperada;
- feel (solo en drums/bateria/mezcla): ms de cada capa contra el bombo.

Mide igual a la referencia y a un render: la fuente es un archivo (mp3 o wav, con
`--desde`) o una carpeta de stems (Demucs o los buses del motor, `<etiqueta>_stems/`).
No corre Demucs: lee los stems que ya separaron `separar.py`/`comparar_calco.py`.

    python scripts/inventario.py ref --receta data/estudio/calco_interlocutor.json
    python scripts/inventario.py postproduction/stems/htdemucs/<render> --receta <r> --contra ref
    python scripts/inventario.py <tema.mp3> --desde 268.548 --bpm 122 --json salida.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import librosa
import numpy as np
from scipy.signal import butter, find_peaks, sosfiltfilt, welch

RAIZ = Path(__file__).resolve().parent.parent
SR = 44100
PISO_DB = -200.0
BANDAS: dict[str, tuple[float, float]] = {
    "sub 20-60": (20, 60), "bajo 60-150": (60, 150), "lowmid 150-400": (150, 400),
    "mid 400-1k": (400, 1000), "himid 1-3k": (1000, 3000), "pres 3-6k": (3000, 6000),
    "brillo 6-12k": (6000, 12000), "aire 12-20k": (12000, 20000)}
# capa: (banda, pasos donde vive). La primera es la referencia del feel. De bateria, r1.
CAPAS_FEEL: dict[str, tuple[tuple[float, float], list[int]]] = {
    "bombo (30-120)": ((30, 120), [0, 4, 8, 12]),
    "bombo click (1-4k)": ((1000, 4000), [0, 8]),
    "clap (600-3k)": ((600, 3000), [4, 12]),
    "perc 6 y 14 (400-1.4k)": ((400, 1400), [6, 14]),
    "hat offbeat (6-16k)": ((6000, 16000), [2, 6, 10, 14]),
    "hat 'a' (6-16k)": ((6000, 16000), [3, 7, 11, 15]),
}
STEMS_CON_FEEL = ("drums", "bateria", "mezcla")
STEMS_BATERIA = ("drums", "bateria")
TOL_ARMONICO_CENTS = 30.0
VENTANA_FEEL_S = 0.035


# ---------------------------------------------------------------- utilidades

def _db(x: float | np.ndarray) -> float | np.ndarray:
    return 10 * np.log10(np.maximum(x, 1e-20))


def _mono(y: np.ndarray) -> np.ndarray:
    return y.mean(axis=0) if y.ndim == 2 else y


def _estereo(y: np.ndarray) -> np.ndarray:
    return y if y.ndim == 2 else np.vstack([y, y])


def bandas_validas(sr: int, bandas: dict | None = None) -> dict[str, tuple[float, float]]:
    """Las bandas que entran debajo de Nyquist, con el borde de arriba recortado."""
    tope = sr / 2 - 200
    return {k: (lo, min(hi, tope)) for k, (lo, hi) in (bandas or BANDAS).items() if lo < tope}


def _filtro(x: np.ndarray, sr: int, lo: float, hi: float) -> np.ndarray:
    sos = butter(4, [lo, min(hi, sr / 2 - 200)], "bandpass", fs=sr, output="sos")
    return sosfiltfilt(sos, x, axis=-1)


def _potencia(x: np.ndarray, sr: int, nfft: int = 4096, hop: int = 1024):
    S = np.abs(librosa.stft(np.ascontiguousarray(x), n_fft=nfft, hop_length=hop)) ** 2
    return librosa.fft_frequencies(sr=sr, n_fft=nfft), S


def cargar(ruta: Path, desde: float = 0.0, dur: float | None = None, sr: int = SR) -> np.ndarray:
    y, _ = librosa.load(ruta, sr=sr, mono=False, offset=desde, duration=dur)
    return _estereo(np.atleast_1d(y))


def cargar_fuente(ruta: Path, desde: float, dur: float, sr: int = SR) -> dict[str, np.ndarray]:
    """Una carpeta es un juego de stems; un archivo es la mezcla."""
    if ruta.is_dir():
        return {p.stem: cargar(p, desde, dur, sr) for p in sorted(ruta.glob("*.wav"))}
    return {"mezcla": cargar(ruta, desde, dur, sr)}


# ---------------------------------------------------------------- por banda

def nivel_bandas(y: np.ndarray, sr: int, bandas: dict | None = None) -> dict[str, float]:
    f, S = _potencia(_mono(y), sr)
    e = S.mean(axis=1)
    return {k: float(_db(e[(f >= lo) & (f < hi)].sum())) for k, (lo, hi) in bandas_validas(sr, bandas).items()}


def ms_bandas(y: np.ndarray, sr: int, bandas: dict | None = None) -> dict[str, float]:
    y = _estereo(y)
    f, SM = _potencia((y[0] + y[1]) / 2, sr)
    _, SS = _potencia((y[0] - y[1]) / 2, sr)
    out = {}
    for k, (lo, hi) in bandas_validas(sr, bandas).items():
        m = (f >= lo) & (f < hi)
        out[k] = float(np.sqrt(SS[m].sum() / max(SM[m].sum(), 1e-20)))
    return out


def coherencia_lr(y: np.ndarray, sr: int, lo: float, hi: float) -> float:
    if y.ndim == 1:
        return 1.0
    b = _filtro(y, sr, lo, hi)
    den = np.sqrt((b[0] ** 2).sum() * (b[1] ** 2).sum())
    return float((b[0] * b[1]).sum() / den) if den > 0 else 0.0


def planitud(y: np.ndarray, sr: int, lo: float, hi: float) -> float:
    f, S = _potencia(_mono(y), sr)
    P = S[(f >= lo) & (f < hi)] + 1e-20
    return float((np.exp(np.log(P).mean(axis=0)) / P.mean(axis=0)).mean())


def piso_p10(y: np.ndarray, sr: int, lo: float, hi: float) -> float:
    f, S = _potencia(_mono(y), sr, nfft=1024, hop=256)
    env = S[(f >= lo) & (f < hi)].sum(axis=0)
    return float(np.percentile(_db(env), 10))


# ---------------------------------------------------------------- en el tiempo

def _semi(bpm: float) -> float:
    return 60.0 / bpm / 4


def golpes_por_paso(y: np.ndarray, sr: int, bpm: float, lo: float, hi: float, compases: int) -> list[float]:
    """Energia media de cada semicorchea, plegada sobre los compases; dB contra el maximo."""
    e = _filtro(_mono(y), sr, lo, hi) ** 2
    s = _semi(bpm)
    pasos = np.zeros(16)
    for k in range(compases * 16):
        i0, i1 = int(k * s * sr), int((k + 1) * s * sr)
        if i1 <= e.size:
            pasos[k % 16] += e[i0:i1].mean()
    return [float(v) for v in _db(pasos / max(pasos.max(), 1e-20))]


def por_compas(y: np.ndarray, sr: int, bpm: float, lo: float, hi: float, compases: int) -> list[float]:
    e = _filtro(_mono(y), sr, lo, hi) ** 2
    largo = int(16 * _semi(bpm) * sr)
    return [float(_db(e[c * largo:(c + 1) * largo].mean())) if (c + 1) * largo <= e.size else PISO_DB
            for c in range(compases)]


def _env_db(x: np.ndarray, sr: int, lo: float, hi: float) -> np.ndarray:
    b = _filtro(x, sr, lo, hi) ** 2
    k = max(1, int(0.002 * sr))
    return _db(np.convolve(b, np.ones(k) / k, mode="same"))


def feel(y: np.ndarray, sr: int, bpm: float, compases: int, capas: dict | None = None) -> dict[str, dict]:
    """ms de la subida mas rapida de cada capa alrededor de sus pasos, contra la primera capa.

    Mediana sobre los compases. De `feel.py` de bateria (r1): hats -5 ms y clap -1.5 ms
    ADELANTE del bombo en el real."""
    capas = capas or CAPAS_FEEL
    x, s = _mono(y), _semi(bpm)
    crudo = {}
    for nombre, ((lo, hi), pasos) in capas.items():
        d = np.diff(_env_db(x, sr, lo, hi))
        k = max(1, int(0.003 * sr))
        d = np.convolve(d, np.ones(k) / k, mode="same")
        ts = []
        for c in range(compases):
            for p in pasos:
                t = (c * 16 + p) * s
                i0, i1 = int(max(0.0, t - VENTANA_FEEL_S) * sr), int((t + VENTANA_FEEL_S) * sr)
                if i1 < d.size:
                    ts.append((i0 + int(np.argmax(d[i0:i1]))) / sr * 1000 - t * 1000)
        crudo[nombre] = (float(np.median(ts)), float(np.std(ts))) if ts else (float("nan"), float("nan"))
    base = next(iter(crudo.values()))[0]
    return {n: {"ms": round(m - base, 2), "abs_ms": round(m, 2), "disp_ms": round(d, 2)}
            for n, (m, d) in crudo.items()}


# ---------------------------------------------------------------- altura

def _nota(hz: float) -> tuple[str, float]:
    midi = 69 + 12 * np.log2(hz / 440.0)
    cerca = int(round(midi))
    return librosa.midi_to_note(cerca, unicode=False), float(100 * (midi - cerca))


def _picos(x: np.ndarray, sr: int, fmin: float, fmax: float, n: int, rango_db: float):
    nper = min(x.size, 2 ** int(np.log2(sr * 1.5)))
    f, P = welch(x, sr, nperseg=nper)
    L = _db(P)
    zona = np.where((f >= fmin) & (f <= fmax))[0]
    idx, _ = find_peaks(L[zona], prominence=6.0)
    idx = zona[idx]
    idx = idx[L[idx] >= L[idx].max() - rango_db] if idx.size else idx
    idx = idx[np.argsort(L[idx])[::-1][:n]]
    df = f[1] - f[0]
    picos = []
    for i in sorted(idx):
        a, b, c = L[i - 1], L[i], L[i + 1]
        den = a - 2 * b + c
        delta = 0.5 * (a - c) / den if den != 0 else 0.0
        picos.append((float(f[i] + delta * df), float(b - 0.25 * (a - c) * delta)))
    return picos


def _armonico(hz: float, f0: float) -> int | None:
    h = int(round(hz / f0))
    return h if h >= 1 and abs(1200 * np.log2(hz / (h * f0))) < TOL_ARMONICO_CENTS else None


def f0_parciales(y: np.ndarray, sr: int, fmin: float = 25.0, fmax: float = 1200.0,
                 n: int = 8, rango_db: float = 40.0) -> dict:
    """La fundamental que explica los parciales sin dejar armonicos vacios.

    Entre los candidatos (cada pico dividido 1..6) que explican casi toda la energia, gana
    el que deja menos armonicos sin pico; asi un D1 con el 73 Hz dominante no se lee D2
    (bajo, r1) y un D2 sin impares no se lee D1."""
    picos = _picos(_mono(y), sr, fmin, fmax, n, rango_db)
    if not picos:
        return {"f0": None, "nota": "", "cents": None, "parciales": []}
    pot = np.array([10 ** (d / 10) for _, d in picos])
    candidatos = sorted({hz / k for hz, _ in picos for k in range(1, 7) if hz / k >= fmin})
    evaluados = []
    for c in candidatos:
        hs = [_armonico(hz, c) for hz, _ in picos]
        explicada = float(pot[[h is not None for h in hs]].sum() / pot.sum())
        presentes = {h for h in hs if h}
        vacantes = 1 - len(presentes) / max(presentes) if presentes else 1.0
        evaluados.append((c, explicada, vacantes))
    mejor = max(e for _, e, _ in evaluados)
    f0 = min((e for e in evaluados if e[1] >= 0.95 * mejor), key=lambda e: (e[2], -e[0]))[0]
    tope = max(d for _, d in picos)
    nota, cents = _nota(f0)
    parciales = []
    for hz, d in picos:
        nombre, c = _nota(hz)
        parciales.append({"hz": round(hz, 2), "db": round(d - tope, 1), "armonico": _armonico(hz, f0),
                          "nota": nombre, "cents": round(c, 1)})
    return {"f0": round(float(f0), 2), "nota": nota, "cents": round(cents, 1), "parciales": parciales}


# ---------------------------------------------------------------- inventario

def _fila(y: np.ndarray, nombre: str, sr: int, bpm: float, compases: int, bandas: dict) -> dict:
    fila = {"rms_db": float(_db((_mono(y) ** 2).mean())),
            "bandas": nivel_bandas(y, sr, bandas), "ms": ms_bandas(y, sr, bandas),
            "coherencia": {}, "planitud": {}, "piso_p10": {}, "por_paso": {}, "por_compas": {},
            "altura": f0_parciales(y, sr)}
    for k, (lo, hi) in bandas.items():
        fila["coherencia"][k] = coherencia_lr(y, sr, lo, hi)
        fila["planitud"][k] = planitud(y, sr, lo, hi)
        fila["piso_p10"][k] = piso_p10(y, sr, lo, hi)
        fila["por_paso"][k] = golpes_por_paso(y, sr, bpm, lo, hi, compases)
        fila["por_compas"][k] = por_compas(y, sr, bpm, lo, hi, compases)
    if nombre in STEMS_CON_FEEL:
        fila["feel"] = feel(y, sr, bpm, compases)
    return fila


def inventario(stems: dict[str, np.ndarray], sr: int, bpm: float, compases: int,
               bandas: dict | None = None) -> dict:
    """{'stems': {nombre: fila}} con todo lo de arriba. No toca los arreglos de entrada."""
    bandas = bandas_validas(sr, bandas)
    largo = int(compases * 16 * _semi(bpm) * sr)
    recortes = {k: _estereo(v)[:, :largo] for k, v in stems.items()}
    filas = {k: _fila(y, k, sr, bpm, compases, bandas) for k, y in recortes.items()}
    ref_bat = next((filas[k]["rms_db"] for k in STEMS_BATERIA if k in filas), None)
    for k, fila in filas.items():
        fila["vs_drums_db"] = None if ref_bat is None else fila["rms_db"] - ref_bat
        fila["participacion"] = {}
    for b in bandas:
        total = sum(10 ** (f["bandas"][b] / 10) for f in filas.values())
        for f in filas.values():
            f["participacion"][b] = float(100 * 10 ** (f["bandas"][b] / 10) / max(total, 1e-20))
    return {"bpm": bpm, "compases": compases, "sr": sr, "stems": filas}


def diferencia(ref: dict, prop: dict) -> dict[str, dict[str, float]]:
    """Nivel por banda, lo propio menos la referencia, en los stems que estan en los dos."""
    out = {}
    for s in ref["stems"]:
        if s in prop["stems"]:
            a, b = ref["stems"][s]["bandas"], prop["stems"][s]["bandas"]
            out[s] = {k: round(b[k] - a[k], 2) for k in a if k in b}
    return out


# ---------------------------------------------------------------- salida

def _corto(b: str) -> str:
    return b.split()[0]


def mostrar(nombre: str, res: dict) -> None:
    filas = res["stems"]
    bandas = list(next(iter(filas.values()))["bandas"])
    cab = " ".join(f"{_corto(b):>7}" for b in bandas)
    print(f"\n===== {nombre} ({res['compases']} compases a {res['bpm']} BPM) =====")
    print(f"{'stem':<10}{'rms':>7}{'vs bat':>8} | {cab}")
    for s, f in filas.items():
        vs = "" if f["vs_drums_db"] is None else f"{f['vs_drums_db']:8.1f}"
        print(f"{s:<10}{f['rms_db']:7.1f}{vs:>8} | " + " ".join(f"{f['bandas'][b]:7.1f}" for b in bandas))
    for titulo, clave, fmt in (("participacion %", "participacion", "7.1f"), ("ancho S/M", "ms", "7.2f"),
                               ("coherencia L-R", "coherencia", "7.2f"), ("planitud", "planitud", "7.2f"),
                               ("piso p10 dB", "piso_p10", "7.1f")):
        print(f"\n {titulo:<17} {cab}")
        for s, f in filas.items():
            print(f" {s:<17} " + " ".join(format(f[clave][b], fmt) for b in bandas))
    for s, f in filas.items():
        print(f"\n {s}: perfil por paso (dB contra el paso mas fuerte; columnas = semicorcheas 1..16)")
        for b in bandas:
            print(f"   {b:<15}" + " ".join(f"{v:4.0f}" for v in f["por_paso"][b]))
        print(f" {s}: por compas (dB)")
        for b in bandas:
            v = f["por_compas"][b]
            print(f"   {b:<15}" + " ".join(f"{x:4.0f}" for x in v) + f"   rango {max(v) - min(v):4.1f}")
        a = f["altura"]
        if a["f0"]:
            print(f" {s}: f0 {a['f0']} Hz = {a['nota']} ({a['cents']:+.0f} c); parciales: " + ", ".join(
                f"{p['hz']:.1f} {p['db']:+.0f} dB h{p['armonico'] or '?'} {p['nota']}{p['cents']:+.0f}c"
                for p in a["parciales"]))
        if "feel" in f:
            print(f" {s}: feel contra el bombo: " + ", ".join(
                f"{n} {v['ms']:+.1f} ms (disp {v['disp_ms']:.1f})" for n, v in f["feel"].items()))


def _resolver(fuente: str, desde: float | None, receta: dict | None) -> tuple[Path, float]:
    """'ref' = los stems de Demucs de la referencia de la receta, en la ventana del render."""
    if fuente == "ref":
        if receta is None:
            raise SystemExit("'ref' necesita --receta")
        r = receta["referencia"]
        return RAIZ / r["stems"], r["desde"] - r["stems_desde"]
    return Path(fuente), desde or 0.0


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fuente", help="archivo, carpeta de stems, o 'ref' (con --receta)")
    ap.add_argument("--desde", type=float)
    ap.add_argument("--contra", help="otra fuente, medida igual; imprime la diferencia")
    ap.add_argument("--contra-desde", dest="contra_desde", type=float)
    ap.add_argument("--receta", type=Path, help="toma bpm y compases, y resuelve 'ref'")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--compases", type=int)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    receta = json.loads(a.receta.read_text(encoding="utf-8")) if a.receta else None
    bpm = a.bpm or (receta or {}).get("bpm") or 122.0
    compases = a.compases or (receta or {}).get("compases") or 16
    dur = compases * 16 * _semi(bpm) + 0.5
    salida = {}
    for clave, fuente, desde in (("fuente", a.fuente, a.desde), ("contra", a.contra, a.contra_desde)):
        if fuente:
            ruta, d = _resolver(fuente, desde, receta)
            salida[clave] = inventario(cargar_fuente(ruta, d, dur), SR, bpm, compases)
            mostrar(f"{fuente} desde {d:.3f}", salida[clave])
    if "contra" in salida:
        dif = diferencia(salida["contra"], salida["fuente"])
        salida["diferencia"] = dif
        print(f"\n diferencia {a.fuente} - {a.contra} (dB por banda)")
        for s, fila in dif.items():
            print(f"   {s:<10}" + " ".join(f"{_corto(b)} {v:+5.1f}" for b, v in fila.items()))
    if a.json:
        a.json.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
