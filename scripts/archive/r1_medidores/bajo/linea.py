"""Arma una receta candidata: la base con la pista de bajo reemplazada por la linea medida.

linea.py <salida.json> --altura 38 --pasos 1 9 --dur 1.72 --vel 100 [--sc 8 300 1.6] [--patch ...]
"""
import argparse
import json
from pathlib import Path

BASE = Path(r"c:\Users\gonza\Documents\plomo\data\estudio\calco_interlocutor.json")


def notas(altura: int, pasos: list[int], dur: float, vel: int, compases: int = 16) -> list[list]:
    return [[c * 4 + p / 4.0, dur, altura, vel] for c in range(compases) for p in pasos]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("salida", type=Path)
    ap.add_argument("--altura", type=int, default=38)
    ap.add_argument("--pasos", type=int, nargs="+", default=[1, 9])
    ap.add_argument("--dur", type=float, default=1.72)
    ap.add_argument("--vel", type=int, default=100)
    ap.add_argument("--sc", type=float, nargs=3, default=None, help="profundidad release curva")
    ap.add_argument("--patch", default=None)
    ap.add_argument("--gracia", type=int, nargs=2, default=None, help="altura_gracia porta_raw")
    ap.add_argument("--gan", type=float, default=None)
    a = ap.parse_args()
    r = json.loads(BASE.read_text(encoding="utf-8"))
    b = r["pistas"]["bajo"]
    b.pop("midi", None)
    b.pop("transponer", None)
    b["notas"] = notas(a.altura, a.pasos, a.dur, a.vel)
    if a.sc:
        b["sidechain"] = {"desde": "kick", "profundidad_db": a.sc[0], "release_ms": a.sc[1], "curva": a.sc[2]}
    if a.gracia:
        g = 0.02
        b["notas"] = [n for c in range(16) for p in a.pasos for n in ([c*4+p/4.0, g, a.gracia[0], a.vel], [c*4+p/4.0+g, a.dur-g, a.altura, a.vel])]
        b["fuente"]["crudos"] = {"a_portamento": a.gracia[1] / 1000.0}
    if a.gan is not None:
        b["ganancia_db"] = a.gan
    if a.patch:
        b["fuente"]["patch"] = a.patch
    a.salida.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
