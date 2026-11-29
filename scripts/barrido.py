"""Barrido: la misma pista con N valores de un campo, rankeada contra el stem real.

Por que existe. Hay 3563 patches de Surge y cientos de one-shots: elegir a ojo es
volver a las constantes escritas a mano. Esto renderiza SOLO la pista (y la que la
dispara por sidechain), toma su stem directo del motor y lo compara contra el stem de
Demucs de la referencia, en la banda que importa. Sin Demucs del lado propio: es
rapido (segundos por candidato) y para elegir un sonido alcanza.

El ganador es una HIPOTESIS: hay que meterlo en una rama y medirla entera con
`comparar_calco.py`, porque un sonido que gana solo puede perder en la mezcla.

    python scripts/barrido.py data/estudio/calco_interlocutor.json --pista bajo \\
        --campo fuente.patch --stem bass --banda 30 400 \\
        --valores "Basses/Deep End" "Basses/Sub 1" "Basses/Rubber Bass"
    python scripts/barrido.py <receta> --pista kick --campo fuente.archivo --stem drums \\
        --banda 30 400 --valores-de "core:One Shots/Drums/Kick" --cuantos 800 --sin-cadena
    python scripts/barrido.py <receta> --pista bajo --campo fuente.patch --stem bass --banda 30 2000 \\
        --patches "(bass|bajo)" --cuantos 600 --sin-cadena
    python scripts/barrido.py <receta> --pista hat --campo fuente.archivo --stem drums --banda 5000 11000 \\
        --con kick clap shaker --valores-de "core:One Shots/Drums/Hihat" --cuantos 900

La banda cubre el instrumento ENTERO: el kick que gano en 30-150 Hz puso +9.6 dB en 125 Hz en la mezcla, porque su
cuerpo vive en 125-250 (2026-11-29). Con --con suena el resto del kit, que es lo que tiene el stem real. Sin cache a
proposito: cientos de candidatos llenaban el disco. Va de a UN proceso con Surge, dos como mucho: cuatro en paralelo
llevaron la RAM al limite y el pagefile se comio el disco. "Black-Sided Sun/Pads/Early Electronic 1" cuelga el
render: no tiene timeout por candidato.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import librosa
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from plomo import estudio  # noqa: E402
from timbre import medir  # noqa: E402

SR = 22050
EXTENSIONES = (".wav", ".aif", ".aiff")
PISO_COBERTURA_DB = -20.0


def _tonal_banda(y: np.ndarray, lo: float, hi: float) -> np.ndarray:
    S = np.abs(librosa.stft(y, n_fft=4096, hop_length=1024)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=4096)
    bordes = np.geomspace(lo, hi, 13)
    e = np.array([S[(f >= a) & (f < b)].mean() if ((f >= a) & (f < b)).any() else 1e-20
                  for a, b in zip(bordes[:-1], bordes[1:])])
    return 10 * np.log10(e / e.sum() + 1e-20)


def _cobertura(y: np.ndarray, lo: float, hi: float) -> float:
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
    f = librosa.fft_frequencies(sr=SR, n_fft=2048)
    env = S[(f >= lo) & (f < hi)].sum(axis=0)
    db = 20 * np.log10(env / (env.max() + 1e-12) + 1e-12)
    return float((db > PISO_COBERTURA_DB).mean())


def rasgos(y: np.ndarray, lo: float, hi: float) -> dict:
    m = medir(y, lo, hi)
    return {"tonal": _tonal_banda(y, lo, hi), "cresta": m.get("cresta", 0.0),
            "centroide": m.get("centroide", 0.0), "cobertura": _cobertura(y, lo, hi)}


def puntaje(ref: dict, cand: dict) -> float:
    """Distancia normalizada, mismas tolerancias que comparar_calco."""
    return float(np.abs(cand["tonal"] - ref["tonal"]).mean() / 1.5
                 + abs(cand["cresta"] - ref["cresta"]) / 2.0
                 + abs(cand["centroide"] - ref["centroide"]) / (0.15 * max(ref["centroide"], 1))
                 + abs(cand["cobertura"] - ref["cobertura"]) / 0.10) / 4


def _stem_ref(receta: dict, stem: str) -> np.ndarray:
    r = receta["referencia"]
    dur = receta["compases"] * 4 * 60.0 / receta["bpm"]
    return librosa.load(RAIZ / r["stems"] / f"{stem}.wav", sr=SR, mono=True,
                        offset=r["desde"] - r["stems_desde"], duration=dur)[0]


def _valores(a: argparse.Namespace) -> list[str]:
    if a.valores:
        return a.valores
    if a.patches:
        import re
        from plomo import vst
        return [k for k in vst.indice_patches() if re.search(a.patches, k, re.I)][:a.cuantos]
    carpeta = estudio.ruta_sample(a.valores_de)
    archivos = sorted(p for p in carpeta.iterdir() if p.suffix.lower() in EXTENSIONES)
    prefijo = a.valores_de.rstrip("/") + "/"
    return [prefijo + p.name for p in archivos][:a.cuantos]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("receta", type=Path)
    ap.add_argument("--pista", required=True)
    ap.add_argument("--campo", required=True, help="camino dentro de la pista, p.ej. fuente.patch")
    ap.add_argument("--stem", required=True, choices=("drums", "bass", "other", "vocals"))
    ap.add_argument("--banda", type=float, nargs=2, required=True)
    ap.add_argument("--valores", nargs="+")
    ap.add_argument("--valores-de", dest="valores_de", help="carpeta core:... con samples")
    ap.add_argument("--patches", help="regex sobre los patches de Surge, p.ej. '(^|/)bass'")
    ap.add_argument("--cuantos", type=int, default=30)
    ap.add_argument("--con", nargs="+", help="pistas que siguen sonando, p.ej. el resto de la bateria: el stem real "
                                              "de drums tiene todo el kit y un clap solo no se compara contra eso")
    ap.add_argument("--sin-cadena", dest="sin_cadena", action="store_true",
                    help="compara la fuente sin la cadena de la pista: la cadena se afino para el sonido viejo")
    ap.add_argument("--json", type=Path, help="guarda el ranking")
    a = ap.parse_args()

    receta = json.loads(a.receta.read_text(encoding="utf-8"))
    lo, hi = a.banda
    ref = rasgos(_stem_ref(receta, a.stem), lo, hi)
    pista = receta["pistas"][a.pista]
    disparo = ([pista["sidechain"]["desde"]] if pista.get("sidechain") and
               pista["sidechain"]["desde"] in receta["pistas"] else [])
    con = [c for c in (a.con or []) if c != a.pista]
    solo = list(dict.fromkeys([a.pista] + disparo + con))
    callada = [d for d in disparo if d not in con]      # dispara el sidechain pero no suena
    bus = pista.get("bus", "melodico")
    filas = []
    for valor in _valores(a):
        rama = estudio.aplicar_cambios(receta, [f"pistas.{a.pista}.{a.campo}={json.dumps(valor)}"])
        for otra in solo[1:]:
            rama["pistas"][otra]["mute"] = False
        rama["pistas"] = {k: v for k, v in rama["pistas"].items() if k in solo}
        rama["master"] = {"omitir": True}
        if a.sin_cadena:
            rama["pistas"][a.pista]["cadena"] = []
        for d in callada:
            rama["pistas"][d]["ganancia_db"] = -120.0
        try:
            stems = estudio.render(rama, usar_cache=False)["stems"]   # sin cache: cientos de candidatos llenaron el disco
        except Exception as e:  # noqa: BLE001 — un candidato roto no corta el barrido
            print(f"  FALLA {valor}: {e}")
            continue
        y = librosa.resample(stems[bus].mean(axis=0), orig_sr=estudio.SR, target_sr=SR)
        c = rasgos(y, lo, hi)
        filas.append((puntaje(ref, c), valor, c))
        print(f"  {filas[-1][0]:6.2f}  {valor}", flush=True)   # a un log: sin flush no se ve el avance
    filas.sort(key=lambda f: f[0])
    print(f"\n  referencia ({a.stem} {lo:.0f}-{hi:.0f} Hz): cresta {ref['cresta']:.1f}  "
          f"centroide {ref['centroide']:.0f}  cobertura {ref['cobertura']:.0%}")
    for p, v, c in filas[:8]:
        print(f"  {p:6.2f}  {v:<48} cresta {c['cresta']:5.1f}  centroide {c['centroide']:6.0f}  "
              f"cobertura {c['cobertura']:.0%}")
    if a.json:
        a.json.write_text(json.dumps([{"puntaje": p, "valor": v} for p, v, _ in filas],
                                     ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
