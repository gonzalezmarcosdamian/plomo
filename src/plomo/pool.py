"""Los temas de la biblioteca por content_id, para buscar uno: los con energia y los `E:?`.

`data/pool.json` tiene solo los temas con numero de energia, porque es la caja de candidatos de
select_set y de los scripts que ordenan por energia. Desde el 2026-12-17 hay temas `E:?` (no se
pudo medir su energia: ver plomo.energy.energia_con_respaldo) que siguen estando en sets y pools,
como Macula en el pool del 168. dump_pool los deja en `data/pool_sin_energia.json`, con
`"energy": null`, y las herramientas que BUSCAN un tema por id (cambiar_tema, opciones_spotify,
juez_pros) leen los dos: si no, cortaban con "no esta en data/pool.json" o con KeyError.
"""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
CON_ENERGIA = "pool.json"
SIN_ENERGIA = "pool_sin_energia.json"


def por_id(data: Path | None = None) -> dict[str, dict]:
    """{content_id: tema} de pool.json mas pool_sin_energia.json (si existe)."""
    carpeta = Path(data) if data else RAIZ / "data"
    temas: dict[str, dict] = {}
    for nombre in (SIN_ENERGIA, CON_ENERGIA):          # el de energia pisa si un id estuviera en los dos
        f = carpeta / nombre
        if f.exists():
            temas.update({str(t["id"]): t for t in json.loads(f.read_text(encoding="utf-8"))})
    return temas
