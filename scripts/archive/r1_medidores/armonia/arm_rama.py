"""Arma la pista `pad` de la capa sostenida a partir de lo medido en el stem other del drop.

Lo medido (other.wav, 10.448 s + 31.48 s):
- la altura es D sola con sus armonicos: los parciales impares de 73.3 Hz (h13, h15, h17,
  h23, h25, h27) solo los da un D2, y la "F#" esta en 183.3/366.7 Hz (5to armonico, -14c),
  no en 185/370 (temperada). No hay tercera tocada: es un D5 (D2-A2-D3), no D mayor.
- respira: hueco de -20 dB en las semicorcheas 4-5 y 12-13 de TODOS los compases, ataques
  en la 6 y la 14 -> golpes en el pulso 1.5 y 3.5 que duran ~1.5 pulsos.
- el timbre se mueve: centroide 3225 Hz en el c1 -> 1753 en el c16; el grave (130-1200) sube
  17-20 dB desde el c8 y el agudo (1200-5000) solo 5 -> un pasaaltos que baja.

    python arm_rama.py <salida.json> [--patch X] [--gan -18] [--hpf 1200,100] [--sin-hpf]
"""
import argparse
import copy
import json
from pathlib import Path

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
BASE = RAIZ / "data/estudio/calco_interlocutor.json"
COMPASES = 16


def inicios(adelanto: float) -> list[float]:
    """Golpes en el 1.5 y el 3.5 de cada compas, adelantados `adelanto` pulsos."""
    return [c * 4 + p - adelanto for c in range(COMPASES) for p in (1.5, 3.5)]


def notas(voces: list[int], dur: float, vel: int, adelanto: float = 0.0) -> list[list[float]]:
    """(y el del 3.5 del compas 16 se pliega al 1)."""
    return [[round(t, 4), dur, v, vel] for t in inicios(adelanto) for v in voces]


def bordes(dur: float, adelanto: float, ataque: float, relajo: float, piso: float) -> list[list[float]]:
    """Volumen por golpe: sube de `piso` a 0 dB en `ataque` pulsos y baja en los ultimos `relajo`.

    El real no corta en seco: la semicorchea antes del golpe ya esta subiendo (-15..-19 dB
    contra -20..-23 de la anterior), y el golpe se oye en la 6.0-6.1."""
    pts = []
    for t0 in inicios(adelanto):
        t1 = t0 + dur
        pts += [[round(t0, 4), piso], [round(t0 + ataque, 4), 0.0],
                [round(t1 - relajo, 4), 0.0], [round(t1, 4), piso]]
    return pts


def hpf_puntos(alto: float, bajo: float) -> list[list[float]]:
    """Pasaaltos quieto en `alto` hasta el c8 y bajando (casi exponencial) hasta `bajo` en el c15."""
    # el pulso 64 vuelve arriba: lo que suena despues del 64 se pliega al compas 1, y el
    # compas 1 del drop real arranca con el filtro cerrado (centroide 3225 Hz)
    pasos = [(0, 0.0), (28, 0.0), (36, 0.35), (44, 0.62), (52, 0.85), (60, 1.0), (63.98, 1.0), (64, 0.0)]
    return [[p, round(alto * (bajo / alto) ** k, 1)] for p, k in pasos]


def pista(a: argparse.Namespace) -> dict:
    p = {
        "bus": "melodico",
        "fuente": {"tipo": "surge", "patch": a.patch},
        "notas": notas(a.voces, a.dur, a.vel, a.adelanto),
        "ganancia_db": a.gan,
        "envios": {"reverb": a.reverb, "delay": a.delay},
    }
    if a.sc_db > 0:
        p["sidechain"] = {"desde": "kick", "profundidad_db": a.sc_db, "release_ms": 200}
    if not a.sin_hpf:
        alto, bajo = a.hpf
        p["cadena"] = [{"tipo": "HighpassFilter", "cutoff_frequency_hz": alto} for _ in range(3)]
        p["automatizacion"] = [{"objetivo": "cadena", "efecto": i, "param": "cutoff_frequency_hz",
                                "puntos": hpf_puntos(alto, bajo)} for i in range(3)]
    if a.ataque > 0 or a.relajo > 0:
        p.setdefault("automatizacion", []).append(
            {"objetivo": "volumen", "puntos": bordes(a.dur, a.adelanto, a.ataque, a.relajo, a.piso)})
    p["ancho"] = a.ancho
    return p


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("salida", type=Path)
    ap.add_argument("--patch", default="Pads/Ghost Pad")
    ap.add_argument("--voces", type=int, nargs="+", default=[38, 45, 50])
    ap.add_argument("--dur", type=float, default=1.45)
    ap.add_argument("--vel", type=int, default=100)
    ap.add_argument("--gan", type=float, default=-18.0)
    ap.add_argument("--reverb", type=float, default=0.1)
    ap.add_argument("--delay", type=float, default=0.0)
    ap.add_argument("--sc-db", dest="sc_db", type=float, default=0.0)
    ap.add_argument("--hpf", type=lambda s: [float(x) for x in s.split(",")], default=[1200.0, 100.0])
    ap.add_argument("--adelanto", type=float, default=0.0)
    ap.add_argument("--ataque", type=float, default=0.0)
    ap.add_argument("--relajo", type=float, default=0.0)
    ap.add_argument("--piso", type=float, default=-24.0)
    ap.add_argument("--ancho", type=float, default=1.0)
    ap.add_argument("--sin-hpf", dest="sin_hpf", action="store_true")
    a = ap.parse_args()
    receta = json.loads(BASE.read_text(encoding="utf-8"))
    nueva = copy.deepcopy(receta)
    nueva["pistas"]["pad"] = pista(a)
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(nueva, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  {a.salida}")


if __name__ == "__main__":
    main()
