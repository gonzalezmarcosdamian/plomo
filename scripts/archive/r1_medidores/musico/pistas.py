"""Las pistas del musico para el calco de Interlocutor (scratch). Genera JSON.

stab   : acorde de D mayor fino y brillante, golpes en 1, 2&, 3, 4&; hueco en 2 y en 4
         (sidechain desde el clap, como el -20 dB medido en los pasos 4-5 y 12-13).
rodado : capa media que entra en el compas 8 y crece: D3 / A2 en los huecos / D4 una vez.
gancho : (solo para la falsacion) pregunta-respuesta de 8 notas en 4 compases.
"""
from __future__ import annotations
import json, sys

A2, D3, Fs3, A3, D4, Fs4, A4 = 45, 50, 54, 57, 62, 66, 69
E4, G4, B4 = 64, 67, 71
CORTE = 0.06          # pulsos: nada termina justo donde empieza la misma altura (bug de note-off)

# (paso, dur_pulsos, voces, vel)
GOLPES = [(0, 1.0, [D3, Fs3, A3, D4], 100),
          (6, 0.5 - CORTE, [D4, Fs4, A4], 78),
          (8, 1.0, [A3, D4, Fs4], 96),
          (14, 0.5 - CORTE, [D3, Fs3, A3], 92)]

RODADO = [(1, 0.7, D3), (4, 0.45, A2), (6, 0.45, D3), (9, 0.2, D3),
          (10, 0.45, D4), (12, 0.45, A2), (14, 0.45, D3)]


def notas_stab(compases: int = 16) -> list:
    return [[c * 4 + p / 4.0, d, v, vel] for c in range(compases)
            for p, d, voces, vel in GOLPES for v in voces]


def notas_rodado(desde: int = 7, hasta: int = 16) -> list:
    return [[c * 4 + p / 4.0, d, h, 96] for c in range(desde, hasta) for p, d, h in RODADO]


def stab(gan: float = -8.0, patch: str = "Plucks/Lighter") -> dict:
    return {"bus": "melodico",
            "fuente": {"tipo": "surge", "patch": patch},
            "notas": notas_stab(),
            "sidechain": {"desde": "clap", "profundidad_db": 22, "release_ms": 250,
                          "curva": 2.5, "ataque_ms": 3},
            "ganancia_db": gan}


def rodado(gan: float = -6.0, sube_db: float = 12.0, patch: str = "Polysynths/Oberheim Dreams") -> dict:
    """Entra en el compas 8 (pulso 28) 'sube_db' abajo de su nivel final y llega en el 16."""
    return {"bus": "melodico",
            "fuente": {"tipo": "surge", "patch": patch, "crudos": {"a_amp_eg_release": 0.40}},
            "notas": notas_rodado(),
            "cadena": [{"tipo": "LowpassFilter", "cutoff_frequency_hz": 350}],
            "sidechain": {"desde": "kick", "profundidad_db": 6, "release_ms": 180},
            "automatizacion": [{"objetivo": "volumen",
                                "puntos": [[0, -60], [27.9, -60], [28, -sube_db], [64, 0]]},
                               {"objetivo": "cadena", "efecto": 0, "param": "cutoff_frequency_hz",
                                "puntos": [[0, 350], [28, 350], [40, 700], [48, 1200], [56, 2000], [64, 3200]]}],
            "ganancia_db": gan}


def gancho_notas(compases: int = 16) -> list:
    """Pregunta (nota larga que no resuelve) y respuesta (dos cortas que bajan);
    se repite un grado arriba y resuelve a D. 8 notas en 4 compases."""
    frase = [(0.0, 2.4, E4, 100), (2.5, 0.45, Fs4, 90), (3.0, 0.9, D4, 94),
             (7.5, 0.45, A3, 84),
             (8.0, 2.4, Fs4, 100), (10.5, 0.45, G4, 90), (11.0, 0.9, E4, 94),
             (12.0, 3.0, D4, 96)]
    return [[k * 16 + t, d, h, v] for k in range(compases // 4) for t, d, h, v in frase]


def gancho(gan: float = -8.0, patch: str = "Plucks/Lighter") -> dict:
    return {"bus": "melodico", "fuente": {"tipo": "surge", "patch": patch},
            "notas": gancho_notas(), "ganancia_db": gan}


if __name__ == "__main__":
    que = sys.argv[1]
    salida = sys.argv[2]
    args = dict(a.split("=") for a in sys.argv[3:])
    if que == "stab+rodado":
        d = {"stab": stab(float(args.get("sg", -8))), "rodado": rodado(float(args.get("rg", -6)), float(args.get("sube", 12)))}
    elif que == "gancho+rodado":
        d = {"gancho": gancho(float(args.get("sg", -8))), "rodado": rodado(float(args.get("rg", -6)), float(args.get("sube", 12)))}
    elif que == "stab":
        d = {"stab": stab(float(args.get("sg", -8)))}
    else:
        raise SystemExit(que)
    open(salida, "w", encoding="utf-8").write(json.dumps(d, indent=1))
    print(salida, {k: len(v["notas"]) for k, v in d.items()})
