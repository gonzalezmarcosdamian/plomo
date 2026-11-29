"""Donde cae un tema respecto de un ESTILO: mediana e IQR de cada rasgo sobre las recetas del artista.

Por que existe. `vara_estilo.py` mide el drop; esto mide el tema entero con la receta de
`reverse_engineer.py` (la misma del indice de forma): balance sub/bajo/medio/aire, ancho por
banda (correlacion L/R, 1 = mono), forma (largo del breakdown mayor, donde arranca, drop final,
compases flojos) y loudness. Contra 24 temas de Simon Vuarambon, a8b caia afuera en 13 de 18
rasgos y Interlocutor —la referencia que se venia usando— en 9: medir contra un tema solo
confundia sus rarezas con el estilo (2026-11-29).

    python scripts/reverse_engineer.py render.wav --json propio.json
    python scripts/perfil_estilo.py --artista "vuarambon|vaurambon" propio.json [otro.json ...]
Marca con flechas lo que cae fuera del IQR.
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
from vara_estilo import recetas_del_estilo  # noqa: E402


def rasgos(r: dict) -> dict[str, float]:
    r = r.get("referencia", r)
    s, n = r["secciones"], r["compases"]
    bd = [x for x in s if x["tipo"] == "breakdown"]
    dr = [x for x in s if x["tipo"] == "drop"]
    mayor = max(bd, key=lambda x: x["compases"]) if bd else None
    curva = np.array(r["curva_energia"])
    return {"compases": n, "lufs": r["lufs"], "rango_din": r["rango_dinamico_db"],
            **{f"bal_{k}": v for k, v in r["balance"].items()},
            **{f"ancho_{k}": v for k, v in r["ancho"].items() if k != "sub"},
            "bd_mayor_comp": mayor["compases"] if mayor else 0,
            "bd_mayor_pos": round(mayor["compas_inicio"] / n, 2) if mayor else 0,
            "drop_final_comp": dr[-1]["compases"] if dr else 0,
            "bd_energia_re_drop": round(mayor["energia"] / max(x["energia"] for x in s), 2) if mayor else 0,
            "compases_bajo_0.5": int((curva < 0.5).sum()), "curva_media": round(float(curva.mean()), 2)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--artista", required=True)
    ap.add_argument("recetas", nargs="+", type=Path)
    a = ap.parse_args()
    estilo = [rasgos(r) for r in recetas_del_estilo(a.artista)]
    otros = [(p.stem[:14], rasgos(json.loads(p.read_text(encoding="utf-8")))) for p in a.recetas]
    print(f"  {len(estilo)} temas del estilo")
    print(f"{'rasgo':<20} {'p25':>7} {'med':>7} {'p75':>7}  " + "  ".join(f"{n:>15}" for n, _ in otros))
    for k in estilo[0]:
        p25, med, p75 = np.percentile([x[k] for x in estilo], [25, 50, 75])
        celdas = []
        for _, o in otros:
            x = o[k]
            marca = " " if p25 <= x <= p75 else ("↓" if x < p25 else "↑")
            celdas.append(f"{x:>14.2f}{marca}")
        print(f"{k:<20} {p25:7.2f} {med:7.2f} {p75:7.2f}  " + "  ".join(celdas))


if __name__ == "__main__":
    main()
