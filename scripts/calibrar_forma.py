"""Corrige la automatizacion de volumen de cada bus para que, compas por compas, pese en la mezcla lo que pesa en el real.

Por que existe. Despues de arreglar tiempo, ritmo y armonia del calco de Keep My Letters, el DJ (2026-11-30): "mejoro,
pero le falta, itera". Lo que quedaba lejos era balance POR SECCION: en kml29 los hats del breakdown +4.2 dB, la voz
del breakdown +3.1, el melodico del groove -3.2, todo relativo al resto de la mezcla y contra el stem del real. Una
ganancia fija no lo arregla (una seccion sobra y otra falta); un ingeniero lo resuelve montando la automatizacion
contra la referencia. Esto hace eso:

- por compas, el nivel de cada bus nuestro relativo a la suma de nuestros buses, y el del stem del real relativo a la
  suma de los suyos (bateria-drums, bajo-bass, melodico-other, voces-vocals);
- la diferencia, suavizada con la mediana de VENTANA compases, se resta de la automatizacion de volumen de todas las
  pistas del bus (con tope y solo si pasa UMBRAL_DB), donde los dos suenan.

    python scripts/calibrar_forma.py data/estudio/arreglos/arreglo_kml30.json \\
        --stems postproduction/render/estudio/arreglo_kml29_seco/seco_stems
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

PARES = {"bateria": "drums", "bajo": "bass", "melodico": "other", "voces": "vocals"}
VENTANA = 8                 # compases de la mediana: sigue secciones, no compases sueltos
UMBRAL_DB = 1.0             # abajo de esto no se toca
TOPE_DB = 6.0               # una vuelta no mueve mas que esto
SILENCIO_DB = -40.0         # relativo a la mezcla: abajo de esto el bus no suena en ese compas
SR = 22050


def niveles_por_compas(y: np.ndarray, grilla: float, bpm: float, compases: int) -> np.ndarray:
    bar, g = int(240 / bpm * SR), int(grilla * SR)
    return np.array([20 * np.log10(np.sqrt(np.mean(y[g + b * bar: g + (b + 1) * bar] ** 2)) + 1e-12) if
                     g + (b + 1) * bar <= len(y) else -120.0 for b in range(compases)])


def correccion(rel_nuestro: np.ndarray, rel_real: np.ndarray, ventana: int = VENTANA, umbral: float = UMBRAL_DB,
               tope: float = TOPE_DB) -> np.ndarray:
    """dB a sumar por compas: menos la diferencia suavizada, solo donde los dos suenan."""
    suenan = (rel_nuestro > SILENCIO_DB) & (rel_real > SILENCIO_DB)
    dif = np.where(suenan, rel_nuestro - rel_real, np.nan)
    fuera = np.zeros(len(dif))
    for b in range(len(dif)):
        v = dif[max(0, b - ventana // 2): b + ventana // 2]
        v = v[~np.isnan(v)]
        if suenan[b] and len(v) >= ventana // 2:
            m = float(np.median(v))
            fuera[b] = 0.0 if abs(m) < umbral else -float(np.clip(m, -tope, tope))
    return fuera


def sumar_volumen(pista: dict, db_por_compas: np.ndarray) -> None:
    """Suma dB a la automatizacion de volumen de la pista, un punto por compas (la crea si no tiene)."""
    autos = pista.setdefault("automatizacion", [])
    vol = next((a for a in autos if a.get("objetivo") == "volumen"), None)
    if vol is None:
        vol = {"objetivo": "volumen", "puntos": [[4.0 * b, 0.0] for b in range(len(db_por_compas))]}
        autos.append(vol)
    for p in vol["puntos"]:
        b = int(p[0] // 4)
        if 0 <= b < len(db_por_compas):
            p[1] = round(p[1] + float(db_por_compas[b]), 2)


def main() -> None:
    import librosa
    from comparar_ref import REF_KML
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arreglo", type=Path)
    ap.add_argument("--stems", type=Path, required=True, help="stems secos del render de este arreglo")
    ap.add_argument("--buses", default=",".join(PARES))
    a = ap.parse_args()
    arreglo = json.loads(a.arreglo.read_text(encoding="utf-8"))
    n, bpm = int(arreglo["compases"]), float(arreglo["bpm"])
    r = REF_KML["referencia"]
    carga = lambda p: librosa.load(p, sr=SR, mono=True)[0]  # noqa: E731
    ys = {b: carga(a.stems / f"{b}.wav") for b in PARES}
    rs = {s: carga(RAIZ / r["stems"] / f"{s}.wav") for s in PARES.values()}
    largo = min(len(v) for v in ys.values())
    mezcla_y = niveles_por_compas(sum(v[:largo] for v in ys.values()), 0.0, bpm, n)
    largo_r = min(len(v) for v in rs.values())
    mezcla_r = niveles_por_compas(sum(v[:largo_r] for v in rs.values()), float(r["corrimiento"]), bpm, n)
    for bus in a.buses.split(","):
        rel_y = niveles_por_compas(ys[bus], 0.0, bpm, n) - mezcla_y
        rel_r = niveles_por_compas(rs[PARES[bus]], float(r["corrimiento"]), bpm, n) - mezcla_r
        c = correccion(rel_y, rel_r)
        pistas = [p for p in arreglo["pistas"].values() if p.get("bus") == bus]
        for p in pistas:
            sumar_volumen(p, c)
        tramos = [(s, round(float(np.mean(c[s:s + 16])), 1)) for s in range(0, n, 16) if abs(np.mean(c[s:s + 16])) >= 0.5]
        print(f"  {bus:9} {len(pistas)} pistas; correccion media por tramo de 16: {tramos}")
    a.arreglo.write_text(json.dumps(arreglo, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  {a.arreglo}")


if __name__ == "__main__":
    main()
