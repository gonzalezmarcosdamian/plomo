"""
El juez de los pros sobre sets de la receta, tal como estan o con un cambio.

Uso:
  python scripts/juez_pros.py 168 169                              # como estan
  python scripts/juez_pros.py 168 169 --cambio 206444696=258437382 # como quedarian con ese cambio
  python scripts/juez_pros.py --lista orden.json                   # {"orden": [{"key":..,"bpm":..}, ...]}
  python scripts/juez_pros.py 168 --detalle                        # las tres tablas enteras

Por defecto muestra el veredicto de los pros y las medidas que quedan FUERA. Antes era
un juezNN.py nuevo por vuelta que llamaba a un script de la carpeta temporal (2026-12-16).
"""
import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo.juez_pros import Fila, camelot, juzgar  # noqa: E402
from plomo.pool import por_id  # noqa: E402

TARGETS = RAIZ / "data" / "set_targets"
POOL = RAIZ / "data" / "pool.json"


def aplicar_cambios(ids: list[str], cambios: dict[str, str]) -> list[str]:
    return [cambios.get(i, i) for i in ids]


def keys_y_bpms(ids: list[str], pool: dict[str, dict]) -> tuple[list[str], list[float]]:
    faltan = [i for i in ids if i not in pool]
    if faltan:
        sys.exit(f"faltan en data/pool.json: {faltan} (correr scripts/dump_pool.py)")
    keys = [camelot(pool[i]["key"]) for i in ids]
    if None in keys:
        sys.exit(f"sin key: {[i for i, k in zip(ids, keys) if k is None]}")
    return keys, [float(pool[i]["bpm"]) for i in ids]


def mostrar(nombre: str, keys: list[str], ok: bool, tablas: dict[str, list[Fila]], detalle: bool) -> None:
    print(f"\n{nombre}: {'OK de la referencia pro' if ok else 'FUERA de la referencia pro'}")
    for ref, filas in tablas.items():
        if not detalle and ref != "pros":
            continue
        for f in filas:
            if detalle or not f.ok or f.medida in ("tres_o_mas", "dos"):
                marca = "ok" if f.ok else "FUERA"
                print(f"  [{ref}] {f.medida:13} {f.valor:6.2f} | p10 {f.p10:6.2f}  med {f.mediana:6.2f}  p90 {f.p90:6.2f}  {marca}")
    print("  keys:", " ".join(keys))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="*")
    ap.add_argument("--cambio", action="append", default=[], help="SALE=ENTRA (content_id), se puede repetir")
    ap.add_argument("--lista")
    ap.add_argument("--detalle", action="store_true")
    a = ap.parse_args()
    cambios = dict(c.split("=", 1) for c in a.cambio)
    todo_ok = True
    if a.lista:
        orden = json.loads(Path(a.lista).read_text(encoding="utf-8"))["orden"]
        keys, bpms = [camelot(x["key"]) for x in orden], [float(x["bpm"]) for x in orden]
        ok, tablas = juzgar(keys, bpms)
        mostrar(a.lista, keys, ok, tablas, a.detalle)
        todo_ok &= ok
    pool = por_id(POOL.parent) if a.sets else {}   # con los E:? (data/pool_sin_energia.json)
    for n in a.sets:
        receta = json.loads((TARGETS / f"set_{n}.json").read_text(encoding="utf-8"))
        ids = aplicar_cambios([str(t["content_id"]) for t in receta["tracks"]], cambios)
        keys, bpms = keys_y_bpms(ids, pool)
        ok, tablas = juzgar(keys, bpms, con_dj=a.detalle)
        mostrar(f"{n} ({len(ids)} temas{', con cambio' if cambios else ''})", keys, ok, tablas, a.detalle)
        todo_ok &= ok
    sys.exit(0 if todo_ok else 1)


if __name__ == "__main__":
    main()
