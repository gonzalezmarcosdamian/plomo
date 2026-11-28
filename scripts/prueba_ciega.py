"""Prueba ciega para el DJ: pares de fragmentos, uno real y uno propio, en orden al azar.

Por que existe. La medicion dice que tan lejos esta un render y por donde; no dice si
suena a tema real. Eso solo lo dice un oido, y un oido que SABE cual es el propio no
lo juzga igual. Es el metodo de las pruebas ABX: mismo volumen percibido (-14 LUFS los
dos), mismo lugar musical, orden sorteado, y la clave guardada aparte.

Lo que se cuenta: cuantas veces el DJ reconoce el real. 4 de 4 es "todavia se nota";
cerca de la mitad es "no se distingue". Con pocos pares la suerte pesa, y el resultado
trae la probabilidad de acertar tantos o mas adivinando, para no leer de mas.

    python scripts/prueba_ciega.py crear data/estudio/calco_interlocutor.json v1 --pares 4
    python scripts/prueba_ciega.py responder 001 --primero-es-real si,no,si,no --comentario "..."

Los pares quedan en postproduction/render/ciegas/<NNN>/par_1.wav (A, un segundo de
silencio, B). El DJ dice en cada par si el REAL es el primero. No se abren solos.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date
from math import comb
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo.mezcla_motor import lufs_integrado  # noqa: E402

SR = 44100
LUFS_PRUEBA = -14.0
SILENCIO_S = 1.0
FUNDIDO_S = 0.03
CLAVES = RAIZ / "data" / "aprendizaje" / "ciegas"
PARES = RAIZ / "postproduction" / "render" / "ciegas"
RENDERS = RAIZ / "postproduction" / "render" / "estudio"


def _fragmento(archivo: Path, desde: float, dur: float) -> np.ndarray:
    y, _ = librosa.load(archivo, sr=SR, mono=False, offset=desde, duration=dur)
    y = np.vstack([y, y]) if y.ndim == 1 else y
    y = y * 10 ** ((LUFS_PRUEBA - lufs_integrado(y.T)) / 20)
    f = int(FUNDIDO_S * SR)
    rampa = np.linspace(0, 1, f)
    y[:, :f] *= rampa
    y[:, -f:] *= rampa[::-1]
    return y.astype(np.float32)


def crear(a: argparse.Namespace) -> None:
    receta = json.loads(Path(a.receta).read_text(encoding="utf-8"))
    bpm, compases = receta["bpm"], receta["compases"]
    largo = compases // a.pares * 4 * 60.0 / bpm
    ref = Path(receta["referencia"]["archivo"])
    propio = RENDERS / receta["nombre"] / f"{a.etiqueta}.wav"
    if not propio.exists():
        raise SystemExit(f"no existe {propio}")
    CLAVES.mkdir(parents=True, exist_ok=True)
    numero = f"{len(list(CLAVES.glob('*.json'))) + 1:03d}"
    carpeta = PARES / numero
    carpeta.mkdir(parents=True, exist_ok=True)
    rng = random.Random()
    clave = []
    for i in range(a.pares):
        real = _fragmento(ref, receta["referencia"]["desde"] + i * largo, largo)
        mio = _fragmento(propio, i * largo, largo)
        primero_real = rng.random() < 0.5
        a_, b_ = (real, mio) if primero_real else (mio, real)
        silencio = np.zeros((2, int(SILENCIO_S * SR)), dtype=np.float32)
        sf.write(carpeta / f"par_{i + 1}.wav", np.concatenate([a_, silencio, b_], axis=1).T, SR)
        clave.append(primero_real)
    (CLAVES / f"{numero}.json").write_text(json.dumps(
        {"numero": numero, "fecha": date.today().isoformat(), "receta": receta["nombre"],
         "etiqueta": a.etiqueta, "primero_es_real": clave, "respuestas": None},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  prueba {numero}: {a.pares} pares en {carpeta}")
    print("  en cada par: ¿el tema REAL es el primero o el segundo? (no abrir la clave)")


def _p_adivinando(aciertos: int, n: int) -> float:
    return sum(comb(n, k) for k in range(aciertos, n + 1)) / 2 ** n


def responder(a: argparse.Namespace) -> None:
    ruta = CLAVES / f"{a.numero}.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    dichas = [r.strip().lower() in ("si", "sí", "1", "a", "primero") for r in a.primero_es_real.split(",")]
    if len(dichas) != len(datos["primero_es_real"]):
        raise SystemExit(f"son {len(datos['primero_es_real'])} pares y hay {len(dichas)} respuestas")
    aciertos = sum(d == c for d, c in zip(dichas, datos["primero_es_real"]))
    n = len(dichas)
    datos["respuestas"] = {"primero_es_real": dichas, "aciertos": aciertos, "pares": n,
                           "p_adivinando": round(_p_adivinando(aciertos, n), 3),
                           "comentario": a.comentario or ""}
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  reconocio el real en {aciertos} de {n}  "
          f"(adivinando, {datos['respuestas']['p_adivinando']:.0%} de sacar eso o mas)")
    if aciertos == n:
        print("  todavia se nota cual es el propio")
    elif aciertos <= n / 2:
        print("  no lo distingue mejor que tirando una moneda")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crear")
    c.add_argument("receta")
    c.add_argument("etiqueta")
    c.add_argument("--pares", type=int, default=4)
    c.set_defaults(f=crear)
    r = sub.add_parser("responder")
    r.add_argument("numero")
    r.add_argument("--primero-es-real", dest="primero_es_real", required=True)
    r.add_argument("--comentario")
    r.set_defaults(f=responder)
    args = ap.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
