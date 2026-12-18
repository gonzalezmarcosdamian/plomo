"""Relee la energia de los setlists de referencia (data/setlists) desde la biblioteca de hoy.

La energia de un setlist se copio de data/pool.json el dia que se cargo, y despues
la biblioteca cambio: el 2026-12-17 se arreglo el bug de E:1.4 (112 temas pasaron a
un numero medido y 38 a `E:?`), y cada tema que entra a la biblioteca le da energia
a los setlists que lo tienen. Los scripts que leen la energia del archivo
(medir_contra_referencia.py, entrenar_criterio.py) seguian midiendo la de septiembre.

Solo toca la energia:
- tema en la biblioteca (pool.json + pool_sin_energia.json): la energia de hoy. Un
  `E:?` queda `null` con `energia_sin_medir: true`: faltante, no cero.
- tema que no esta: conserva lo que tenia, y si tenia un numero lleva
  `energia_vieja: true`.
- un ID sin identificar: nada.

El cruce es el del backtest (plomo.juez_pros.en_biblioteca: nombre con remixer, o el
nombre completo de la tienda) y, si no alcanza, el de enrich_setlist.py, que es el
que puso la energia al cargarlos: mismo titulo con remixer y un artista en comun
("Tom Pavicich" contra "Tom Pavicich, Analog Sense").

Volver a correrlo cada vez que cambie la formula de energia o entren temas.

Uso:
    python scripts/refrescar_energia_setlists.py --dry
    python scripts/refrescar_energia_setlists.py
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

CARPETA = RAIZ / "data" / "setlists"
CAMPOS_DE_ENERGIA = ("energy", "energia_sin_medir", "energia_vieja")
ENERGIA_DEL_BUG = 1.4   # el valor que daba el bug de energia (resuelto el 2026-12-17)

Buscar = Callable[[dict], "dict | None"]


def _que_paso(vieja: float | None, nueva: float | None) -> str:
    if vieja == ENERGIA_DEL_BUG:
        return "del_bug_a_numero" if nueva is not None else "del_bug_a_sin_medir"
    if vieja is None:
        return "gana" if nueva is not None else "sigue_sin_medir"
    if nueva is None:
        return "a_sin_medir"
    return "igual" if abs(nueva - vieja) < 1e-9 else "cambia"


def _tema(t: dict, buscar: Buscar) -> tuple[dict, str | None]:
    if t.get("es_id"):
        return t, None
    nuevo = {k: v for k, v in t.items() if k not in ("energia_sin_medir", "energia_vieja")}
    p = buscar(t)
    if p is None:
        if t.get("energy") is None:
            return nuevo, "sin_biblioteca"
        return {**nuevo, "energia_vieja": True}, "sin_biblioteca_con_energia"
    energia = p.get("energy")
    nuevo["energy"] = energia
    if energia is None:
        nuevo["energia_sin_medir"] = True
    return nuevo, _que_paso(t.get("energy"), energia)


def refrescar(doc: dict, buscar: Buscar, fecha: str) -> tuple[dict, Counter]:
    """Copia del setlist con la energia de hoy, y cuantos temas cayeron en cada caso."""
    cuenta: Counter = Counter()
    tracks = []
    for t in doc.get("tracks", []):
        nuevo, caso = _tema(copy.deepcopy(t), buscar)
        tracks.append(nuevo)
        if caso:
            cuenta[caso] += 1
    return {**doc, "energia_refrescada": fecha, "tracks": tracks}, cuenta


def buscador_biblioteca() -> Buscar:
    """El cruce del backtest y, de respaldo, el de enrich_setlist (el que cargo la energia)."""
    from enrich_setlist import clave_titulo, tokens
    from plomo.juez_pros import en_biblioteca, indice_biblioteca
    from plomo.pool import por_id

    indice = indice_biblioteca()
    por_titulo: dict[str, list[dict]] = defaultdict(list)
    for p in por_id().values():
        por_titulo[clave_titulo(p.get("title") or "")].append(p)

    def buscar(t: dict) -> dict | None:
        p = en_biblioteca(t, indice)
        if p is not None:
            return p
        k = clave_titulo(t.get("title") or "")
        if not k or k == "id":
            return None
        suyos = tokens(t.get("artist") or "") | tokens(t.get("title") or "")
        return next((c for c in por_titulo.get(k, []) if tokens(c.get("artist") or "") & suyos), None)

    return buscar


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="no escribe, solo cuenta")
    args = ap.parse_args()

    buscar, hoy = buscador_biblioteca(), dt.date.today().isoformat()
    total, archivos = Counter(), 0
    for f in sorted(CARPETA.glob("*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        nuevo, cuenta = refrescar(doc, buscar, hoy)
        total += cuenta
        cambio = {k: v for k, v in cuenta.items() if k not in ("igual", "sin_biblioteca", "sigue_sin_medir")}
        if cambio:
            archivos += 1
            print(f"  {f.name[:60]:<60} {dict(sorted(cambio.items()))}")
        # sin cambios de energia no se reescribe solo para mover la fecha
        if not args.dry and (nuevo["tracks"] != doc.get("tracks") or "energia_refrescada" not in doc):
            f.write_text(json.dumps(nuevo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{sum(total.values())} temas identificados en {len(list(CARPETA.glob('*.json')))} setlists; "
          f"{archivos} setlists con energia distinta")
    for caso, n in sorted(total.items(), key=lambda x: -x[1]):
        print(f"  {caso:<28} {n}")
    print("  Dry-run: no se escribio nada." if args.dry else f"  -> {CARPETA}")


if __name__ == "__main__":
    main()
