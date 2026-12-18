# -*- coding: utf-8 -*-
"""Vuelve a poner los cues de los temas de un set con la estructura de la mezcla.

"1 como el que mezcla que lo veo joya cada vez que escucho / armalo" (el DJ, 2026-10-27). Los cues
salen de plomo.cues_mezcla (la misma medicion que mezclar.py, sobre la grilla de Rekordbox) con el
mismo layout de siempre. Un tema con cues puestos a mano no se toca: se informa.

Uso:
    python scripts/recuear.py 159 --dry     # compara, en compases, los cues de hoy con los nuevos
    python scripts/recuear.py 159           # backup y escribe (Rekordbox cerrado)
    python scripts/recuear.py 168 --receta --con-pool --dry   # los temas de la receta y de su pool
    python scripts/recuear.py 168 169 --receta --pool 168 --dry   # varios sets, cada tema una vez

Con varios sets cada tema se mide y se escribe una sola vez: 11 de los 19 del 169 estan en el 168 y
su pool, y pasar_a_rekordbox corria un recueo por set (2026-12-18). Lo medido queda en cache
(plomo.cues_mezcla): la segunda corrida no vuelve a decodificar ningun tema que no cambio.

`--receta` lee los temas de data/set_targets/set_NNN.json y no de la playlist de Rekordbox: sirve
cuando el set cambio en Spotify y Rekordbox todavia no (el 168 v14 el 2026-12-15).

Un tema que ya tiene exactamente estos cues no se reescribe (cada reescritura deja 10 lapidas en
djmdCue: 108 mil el 2026-12-17). Si no hay nada que escribir no hace backup. Escribiendo corta con
menos de 5 GB libres; `--sin-backup` es para cuando el backup lo hizo quien llama (pasar_a_rekordbox).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CAMPOS = [("mix_in", "first_beat"), ("bass_in", "bass_in"), ("breakdown", "breakdown"), ("drop", "drop"),
          ("mix_out", "outro")]


def ids_de_receta(num: str, con_pool: bool = False, carpeta: Path = RAIZ / "data" / "set_targets",
                  sin_importar: bool = False) -> list[str]:
    """Los content_id de la receta del set, y de su pool si se pide, sin repetir y en orden.

    Solo los que estan en Rekordbox (id numerico). Con `sin_importar`, los otros: los `muzpa:ID`
    bajados que todavia no se importaron, que no tienen cues hasta que entren a la biblioteca.
    """
    import json
    d = json.loads((carpeta / f"set_{num}.json").read_text(encoding="utf-8"))
    pistas = d["tracks"] + (d.get("_pool", {}).get("tracks", []) if con_pool else [])
    ids = dict.fromkeys(str(t["content_id"]) for t in pistas)
    return [i for i in ids if i.isdigit() != sin_importar]


def ids_de_sets(sets: list[str], con_pool: set[str] = frozenset(), carpeta: Path = RAIZ / "data" / "set_targets",
                sin_importar: bool = False) -> list[str]:
    """Los de `ids_de_receta` de varios sets juntos, cada tema una vez, en el orden en que aparecen."""
    ids = (cid for n in sets for cid in ids_de_receta(n, n in con_pool, carpeta, sin_importar))
    return list(dict.fromkeys(ids))


def cues_iguales(con, content_id: str, analisis) -> bool:
    """Si el tema ya tiene exactamente los cues que escribiria apply_cues_v8_direct.

    Compara los cues vivos de djmdCue y el ContentCue (la copia que Rekordbox lee) contra
    layout_v9: mismos nombres, posiciones, tipo y color, y ningun loop. Ante cualquier duda
    (falta el ContentCue, no se puede leer, sobra o falta un cue) dice que no, y se reescribe.
    """
    from collections import Counter

    from plomo.cue_engine import layout_v9
    # Counter y no sorted: un NULL al lado de un entero no se puede ordenar y cortaba el recueo
    quiero = Counter((m.nombre, m.msec, m.kind, m.color) for m in layout_v9(analisis))
    filas = con.execute("SELECT Comment, InMsec, Kind, Color, OutMsec FROM djmdCue"
                        " WHERE ContentID=? AND rb_local_deleted=0", (str(content_id),)).fetchall()
    if any(out != -1 for *_, out in filas) or Counter(f[:4] for f in filas) != quiero:
        return False
    cc = con.execute("SELECT Cues FROM ContentCue WHERE ContentID=? AND rb_local_deleted=0",
                     (str(content_id),)).fetchall()
    if len(cc) != 1:
        return False
    try:
        cues = json.loads(cc[0][0])
        hay = Counter((d["Comment"], d["InMsec"], d["Kind"], d["Color"]) for d in cues)
        sin_loops = all(d.get("OutMsec") == -1 for d in cues)
    except (TypeError, ValueError, KeyError):
        return False
    return sin_loops and hay == quiero


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sets", nargs="+", help="los numeros de las playlists, ej. 159, o 168 169")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--receta", action="store_true", help="los temas de data/set_targets, no de Rekordbox")
    ap.add_argument("--con-pool", action="store_true", help="con --receta: suma el _pool de todos los sets")
    ap.add_argument("--pool", nargs="+", default=[], metavar="SET",
                    help="con --receta: suma el _pool solo de esos sets, ej. --pool 168")
    ap.add_argument("--sin-backup", action="store_true",
                    help="no hace backup propio: lo hizo quien llama (pasar_a_rekordbox)")
    a = ap.parse_args()

    from plomo.cue_engine import apply_cues_v8_direct
    from plomo.cues_mezcla import analizar, cues_a_mano
    from plomo.mezcla import _abrir_db, en_compases, leer_set
    from plomo.rekordbox_app import esta_abierto

    if not a.dry and esta_abierto():
        raise SystemExit("Rekordbox esta abierto: cerralo y volve a correr.")
    if (a.con_pool or a.pool) and not a.receta:
        raise SystemExit("--con-pool y --pool van con --receta")
    if set(a.pool) - set(a.sets):
        raise SystemExit(f"--pool {' '.join(a.pool)}: tiene que ser alguno de los sets ({' '.join(a.sets)})")
    if a.receta:
        from plomo.mezcla import _tema
        ro = _abrir_db()
        con_pool = {n for n in a.sets if a.con_pool or n in a.pool}
        temas = [_tema(ro, cid) for cid in ids_de_sets(a.sets, con_pool)]
        faltan = ids_de_sets(a.sets, con_pool, sin_importar=True)
        if faltan:
            print(f"{len(faltan)} temas de la receta no estan en Rekordbox y quedan sin cues: {', '.join(faltan)}")
    else:
        temas = list({t.content_id: t for n in a.sets for t in leer_set(n)}.values())
        ro = _abrir_db()
    nuevos, saltear, iguales = {}, {}, set()
    print(f"{'tema':38s} " + " ".join(f"{c:>13s}" for c, _ in CAMPOS) + "   (compases: hoy -> nuevo)")
    for t in temas:
        a_mano = cues_a_mano(ro, t.content_id)
        try:
            c = analizar(t)
        except (ValueError, IndexError) as err:
            saltear[t.content_id] = f"no se pudo medir: {err}"
            print(f"{t.titulo[:38]:38s} NO SE PUDO MEDIR: {err}")
            continue
        if a_mano:
            saltear[t.content_id] = "cues a mano: " + ", ".join(a_mano)
        elif cues_iguales(ro, t.content_id, c):
            iguales.add(t.content_id)
        nuevos[t.content_id] = c
        celdas = []
        for viejo, nuevo in CAMPOS:
            v, n = t.cues.get(viejo), getattr(c, nuevo)
            fv = f"{en_compases(t, v):.0f}" if v is not None else "-"
            fn = f"{en_compases(t, n):.0f}" if n is not None else "-"
            celdas.append(f"{fv:>5s} -> {fn:<4s}")
        marca = "   A MANO" if a_mano else ("   igual" if t.content_id in iguales else "")
        print(f"{t.titulo[:38]:38s} " + " ".join(celdas) + marca)
    ro.close()
    for cid, motivo in saltear.items():
        print(f"  no se toca {cid}: {motivo}")
    a_escribir = [cid for cid in nuevos if cid not in saltear and cid not in iguales]
    if iguales:
        print(f"{len(iguales)} temas ya tienen estos cues: no se reescriben")
    if a.dry:
        print(f"--dry: {len(a_escribir)} temas se escribirian")
        return
    if not a_escribir:
        print("Nada que escribir: no se toca la base ni se hace backup.")
        return

    from build_set import db_connect, exigir_lugar, respaldar
    exigir_lugar()
    if a.sin_backup:
        print("  [sin backup propio: lo hizo quien llama]")
    else:
        respaldar(f"antes_recuear_{'_'.join(a.sets)}{'_receta' if a.receta else ''}")
    con = db_connect()
    escritos = 0
    try:
        for cid in a_escribir:
            escritos += 1 if apply_cues_v8_direct(con, int(cid), nuevos[cid]) else 0
            con.commit()            # commit por tema: si algo corta, lo anterior queda entero
        print(f"{escritos} temas con cues nuevos | integridad: {con.execute('PRAGMA quick_check').fetchone()[0]}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
