"""
Corte por bombo: la corrida mas larga sin bombo en el medio del tema (despues de que
entra el bajo y antes del ultimo bombo). Es la medida del pedido "no haya breackdown
tan largos" (2026-12-15): con el detector de plomo.mezcla, el de los cues, y no con
estructura.py, que toma el bajo por bombo.

Referencias: In The Ocean 40 (lo que el DJ mando sacar), 16 lo usado en la v15.
Cache en data/medidas/corte_bombo.json (content_id -> {max, total, corridas, compases}).
"""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CACHE = RAIZ / "data" / "medidas" / "corte_bombo.json"
TOPE_USADO = 16      # el maximo de la v15, lo ultimo que el DJ aprobo sin discutir
CORRIDA_MINIMA = 4   # menos de 4 compases sin bombo es un golpe suelto, no un corte


def corridas(sin_bombo: list[bool], desde: int, hasta: int) -> list[tuple[int, int]]:
    """Tramos [a, b) de compases seguidos sin bombo entre desde y hasta."""
    out, c = [], desde
    while c < hasta:
        if sin_bombo[c]:
            i = c
            while c < hasta and sin_bombo[c]:
                c += 1
            out.append((i, c))
        c += 1
    return out


def resumen(sin_bombo: list[bool], desde: int, hasta: int) -> dict:
    todas = corridas(sin_bombo, desde, hasta)
    largas = [(a, b) for a, b in todas if b - a >= CORRIDA_MINIMA]
    return {"max": max((b - a for a, b in todas), default=0), "total": sum(b - a for a, b in largas),
            "corridas": [list(x) for x in largas], "compases": len(sin_bombo)}


def fin_del_bombo(bombo, ultimo_fuerte: int) -> int:
    """El ultimo compas con bombo, con el mismo umbral que dice "sin bombo" (< 0.5).

    `ultimo_fuerte` es el de plomo.mezcla (bombo en 3 de 4 tiempos), que sirve para la mezcla pero no
    para esto: en un tema cuyo bombo alterna compases fuertes y suaves queda al principio. Fractured
    Lens (2026-12-23) daba el 36 de 275 y el corte medido hasta ahi fue 1, con un breakdown de 24."""
    con_bombo = [i for i, x in enumerate(bombo) if x >= 0.5]
    return max(ultimo_fuerte, con_bombo[-1]) if con_bombo else ultimo_fuerte


def medir(con, cid: str) -> dict:
    from plomo import mezcla
    e = mezcla.medir(mezcla._tema(con, cid))
    return resumen([bool(x < 0.5) for x in e.bombo], e.crudo["bass_in"],
                   fin_del_bombo(e.bombo, e.crudo["ultimo_bombo"]))


def leer(cache: Path = CACHE) -> dict:
    return json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}


def medir_y_guardar(ids: list[str], cache: Path = CACHE, forzar: bool = False) -> dict:
    """Mide lo que falta y lo guarda tema por tema (un corte de luz no pierde lo hecho)."""
    from plomo import mezcla
    tabla, con = leer(cache), mezcla._abrir_db()
    for cid in ids:
        if cid in tabla and not forzar:
            continue
        tabla[cid] = medir(con, cid)
        cache.write_bytes((json.dumps(dict(sorted(tabla.items())), ensure_ascii=False, indent=0) + "\n").encode("utf-8"))
    return tabla
