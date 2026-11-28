"""DIAGNOSTICO, no medida oficial: la distancia de comparar_calco si el detector de tempo
supiera que el tema va a 122 (librosa beat_track con start_bpm=122).

En r1_armonia_a y b el stem de bateria de Demucs dio 80.75 BPM con el detector global, y
traducir pliega a 100-145 por octavas, asi que 80.75 queda 80.75: compases=10 en vez de 16
y todos los conteos por compas x1.6. El tempo local mediano del mismo stem es 123.

No escribe ningun _medida.json (usa perfil/_desvios directo) y no corre Demucs nuevo:
los stems de estas etiquetas ya estan en cache.

    python arm_tempo_fijo.py v0 r1_armonia_a r1_armonia_b
"""
import json
import sys
from pathlib import Path

import librosa

RAIZ = Path(r"c:\Users\gonza\Documents\plomo")
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_orig = librosa.beat.beat_track


def _con_prior(*args, **kw):
    kw.setdefault("start_bpm", 130.0)   # con 122 el tempograma de a sigue eligiendo 80.75; con 125+ da 123
    return _orig(*args, **kw)


librosa.beat.beat_track = _con_prior

import comparar_calco as cc  # noqa: E402


def main() -> None:
    receta = json.loads((RAIZ / "data/estudio/calco_interlocutor.json").read_text(encoding="utf-8"))
    r = receta["referencia"]
    ref = cc.perfil(Path(r["archivo"]), r["desde"], receta["bpm"], receta["compases"], es_ref=True)
    carpeta = cc.CARPETA / receta["nombre"]
    for etiqueta in sys.argv[1:]:
        prop = cc.perfil(carpeta / f"{etiqueta}.wav", 0.0, receta["bpm"], receta["compases"], es_ref=False)
        filas = cc._desvios(ref, prop)
        print(f"\n  {etiqueta}: bpm medido {prop['traducir']['bpm']:.2f}  distancia {cc.distancia(filas):.3f}  "
              f"fuera {sum(abs(f[3]) > 1 for f in filas)}/{len(filas)}")
        for f in filas:
            if any(k in f[0] for k in ("melod", "aire", "bombo", "clap", "hat", "percusion", "sidechain", "balance",
                                       "variacion", "ancho mezcla")):
                print(f"    {f[0]:<28} ref {f[1]:9.3f}  propio {f[2]:9.3f}  desvio {f[3]:+5.2f}")


if __name__ == "__main__":
    main()
