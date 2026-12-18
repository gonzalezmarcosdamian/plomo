"""
El juez de los pros sobre sets de la receta, tal como estan o con un cambio.

Uso:
  python scripts/juez_pros.py 168 169                              # como estan
  python scripts/juez_pros.py 168 169 --cambio 206444696=258437382 # como quedarian con ese cambio
  python scripts/juez_pros.py --lista orden.json                   # {"orden": [{"key":..,"bpm":..}, ...]}
  python scripts/juez_pros.py 168 --detalle                        # las tablas enteras
  python scripts/juez_pros.py --controles                          # 150, 159 y 168 v24, los que le gustan
  python scripts/juez_pros.py --congelar 150 159 168=168v24        # reescribe data/juez_controles.json

v2 (2026-12-18): FUERA es fuera de los pros Y fuera de lo que toca el DJ, y "fuera" de cada
referencia esta calibrado contra sus ventanas reales (ver plomo.juez_pros). Informa, no bloquea:
sale con 1 solo si algun set da FUERA.
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo.juez_pros import (  # noqa: E402
    CONTROLES,
    PROS,
    Veredicto,
    camelot,
    juzgar,
    juzgar_controles,
    referencias,
    resumen,
)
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


def fuentes() -> str:
    """De donde salen las ventanas de cada referencia (key de Rekordbox o de la tienda)."""
    refs = referencias(True)
    partes = [f"{n}: {len(r.ventanas)} ventanas {r.fuentes()}" for n, r in refs.por_nombre.items()]
    return "; ".join(partes) + (f"; sin tandas del DJ: {refs.sin_dj}" if refs.sin_dj else "")


def mostrar(nombre: str, keys: list[str], v: Veredicto, detalle: bool) -> None:
    print(f"\n{nombre}: {resumen(v)}")
    for ref, j in v.juicios.items():
        if not detalle and ref != PROS:
            continue
        print(f"  [{ref}] {j.p:.0%} de sus ventanas reales tienen tantas o mas medidas fuera")
        for f in j.filas:
            if detalle or not f.ok or f.medida in ("tres_o_mas", "dos"):
                marca = "ok" if f.ok else "fuera"
                print(f"  [{ref}] {f.medida:13} {f.valor:6.2f} | p10 {f.p10:6.2f}  med {f.mediana:6.2f}  p90 {f.p90:6.2f}  {marca}")
    print("  keys:", " ".join(keys))


def congelar(pedidos: list[str], pool: dict[str, dict]) -> None:
    """data/juez_controles.json con el orden, la key y el BPM de hoy de cada set pedido.
    'N=nombre' guarda el set N con otro nombre (ej. 168=168v24)."""
    out = {}
    for p in pedidos:
        n, _, nombre = p.partition("=")
        receta = json.loads((TARGETS / f"set_{n}.json").read_text(encoding="utf-8"))
        ids = [str(t["content_id"]) for t in receta["tracks"]]
        keys, bpms = keys_y_bpms(ids, pool)
        out[nombre or n] = {"set": n, "nota": str(receta.get("_nota") or receta.get("name") or "")[:160],
                            "content_ids": ids, "keys": keys, "bpms": bpms}
    doc = {"_nota": ("Controles positivos del juez de los pros: ordenes que el DJ toco y le gustan. "
                     "Congelados para que la vara no se mueva cuando el set cambia. Se regeneran con "
                     "python scripts/juez_pros.py --congelar."),
           "congelado": date.today().isoformat(), "controles": out}
    CONTROLES.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if json.loads(CONTROLES.read_text(encoding="utf-8")) != doc:
        sys.exit(f"RELEIDO DISTINTO: {CONTROLES}")
    print(f"escrito y releido: {CONTROLES} ({', '.join(out)})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="*")
    ap.add_argument("--cambio", action="append", default=[], help="SALE=ENTRA (content_id), se puede repetir")
    ap.add_argument("--lista")
    ap.add_argument("--detalle", action="store_true")
    ap.add_argument("--controles", action="store_true", help="como dan los que el DJ toco y le gustan")
    ap.add_argument("--congelar", nargs="+", metavar="N[=nombre]", help="reescribe data/juez_controles.json")
    a = ap.parse_args()
    pool = por_id(POOL.parent)   # con los E:? (data/pool_sin_energia.json)
    if a.congelar:
        congelar(a.congelar, pool)
        return
    cambios = dict(c.split("=", 1) for c in a.cambio)
    print("referencias:", fuentes())
    algun_fuera = False
    if a.controles:
        for nombre, v in juzgar_controles().items():
            print(f"\ncontrol {nombre}: {resumen(v)}")
    if a.lista:
        orden = json.loads(Path(a.lista).read_text(encoding="utf-8"))["orden"]
        keys, bpms = [camelot(x["key"]) for x in orden], [float(x["bpm"]) for x in orden]
        v = juzgar(keys, bpms)
        mostrar(a.lista, keys, v, a.detalle)
        algun_fuera |= v.fuera
    for n in a.sets:
        receta = json.loads((TARGETS / f"set_{n}.json").read_text(encoding="utf-8"))
        ids = aplicar_cambios([str(t["content_id"]) for t in receta["tracks"]], cambios)
        keys, bpms = keys_y_bpms(ids, pool)
        v = juzgar(keys, bpms)
        mostrar(f"{n} ({len(ids)} temas{', con cambio' if cambios else ''})", keys, v, a.detalle)
        algun_fuera |= v.fuera
    sys.exit(1 if algun_fuera else 0)


if __name__ == "__main__":
    main()
