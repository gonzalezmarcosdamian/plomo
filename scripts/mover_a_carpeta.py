# -*- coding: utf-8 -*-
"""Mueve sets de Sets Armados a una carpeta hija (la crea si no esta).

"Hace un nuevo nivel en la biblioteca en set armados que sean los trabajados y
escuchados" (el DJ, 2026-11-28). Una lista no puede estar en dos carpetas: copiarla
con el mismo numero rompe build_set, que encuentra cada set por `LIKE 'NN.%'`. Asi
que se MUEVE: cambia la fila (ParentID) y el <NODE> de masterPlaylists6.xml, como
hace ordenar_playlists.py con las carpetas. Cada fila movida lleva rb_local_usn nuevo.

Ojo con el pen: el Sync Manager decide que llevar por el Timestamp de cada <NODE>, asi
que las listas movidas salen con fecha nueva (marcar_cambio, desde el 2026-12-15). Si
igual quedan en la carpeta vieja del pen, `sync_pen.py` las muestra como viejas y las borra.

Uso:
    python scripts/mover_a_carpeta.py "Trabajados y escuchados" 148 150 153 --dry
    python scripts/mover_a_carpeta.py "Trabajados y escuchados" 148 150 153
    python scripts/mover_a_carpeta.py "0 Fechas" 165 --desde "Trabajados y escuchados"
    python scripts/mover_a_carpeta.py "NAVIDAD 2026" 165 166 167 168 --desde "0 Fechas" --dentro "0 Fechas" \
        --con-pool --tambien "NAVIDAD 2026 · Árbol"

`--dentro` crea (o busca) la carpeta destino adentro de otra hija de Sets Armados, y `--tambien`
mueve listas o carpetas por su nombre exacto (una carpeta se lleva todo lo que cuelga de ella).
Por la consola (2026-12-16): en el CDJ, 0 Fechas mostraba diez sets de septiembre y octubre antes
del primero de Navidad; lo de una fecha va junto, en su carpeta, arriba.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))


def nodo_movido(xml: str, pid: str, padre_viejo: str, padre_nuevo: str) -> str:
    """El XML con el <NODE> de `pid` colgando de `padre_nuevo`. Falla si no lo encuentra."""
    viejo = f'Id="{int(pid):X}" ParentId="{int(padre_viejo):X}"'
    if viejo not in xml:
        raise ValueError(f"no encuentro el nodo {pid} colgando de {padre_viejo}")
    return xml.replace(viejo, f'Id="{int(pid):X}" ParentId="{int(padre_nuevo):X}"', 1)


def numero(nombre: str) -> int | None:
    m = re.match(r"^\s*(\d+)\.", nombre or "")
    return int(m.group(1)) if m else None


def numero_pool(nombre: str) -> int | None:
    """La reserva de un set se llama "165 · Pool · ...": sin punto, para que build_set no la confunda con el set."""
    m = re.match(r"^\s*(\d+)\s*·\s*Pool\b", nombre or "")
    return int(m.group(1)) if m else None


def elegir(filas: list[tuple], sets: set[int], con_pool: bool, tambien: list[str]) -> list[tuple]:
    """Las filas (ID, Name, ParentID, Attribute) a mover: los sets por numero, su reserva si se
    pide, y las listas o carpetas nombradas en `tambien` (nombre exacto; si falta uno, no se mueve nada)."""
    mover = [f for f in filas if f[3] == 0 and numero(f[1]) in sets]
    if con_pool:
        mover += [f for f in filas if f[3] == 0 and numero_pool(f[1]) in sets]
    for nombre in tambien:
        f = [x for x in filas if x[1] == nombre]
        if len(f) != 1:
            raise SystemExit(f"esperaba una sola '{nombre}' en la carpeta de origen, hay {len(f)}")
        mover += f
    return mover


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("carpeta")
    ap.add_argument("sets", type=int, nargs="*")
    ap.add_argument("--desde", help="carpeta hija de Sets Armados donde estan hoy (por defecto, sueltos en Sets Armados)")
    ap.add_argument("--con-pool", action="store_true", help="mueve tambien la reserva 'NNN · Pool' de cada set")
    ap.add_argument("--dentro", help="carpeta hija de Sets Armados donde va (o se crea) la carpeta destino")
    ap.add_argument("--tambien", action="append", default=[], help="lista o carpeta por nombre exacto (repetible)")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    from build_set import db_connect, next_usn, now_str
    from plomo import config
    from plomo.rekordbox_app import esta_abierto
    from plomo.rekordbox_db import con_fecha_nueva, con_hijas

    if not a.dry and esta_abierto():
        raise SystemExit("Rekordbox esta abierto: cerralo y volve a correr.")
    con = db_connect()
    vivas = "COALESCE(rb_local_deleted,0)=0"
    sa = con.execute(f"SELECT ID FROM djmdPlaylist WHERE Name='Sets Armados' AND Attribute=1 AND {vivas}").fetchall()
    if len(sa) != 1:
        raise SystemExit(f"esperaba una sola carpeta 'Sets Armados', hay {len(sa)}")
    sa = sa[0][0]
    raiz = sa
    if a.dentro:
        d = con.execute(f"SELECT ID FROM djmdPlaylist WHERE Name=? AND Attribute=1 AND ParentID=? AND {vivas}",
                        (a.dentro, sa)).fetchall()
        if len(d) != 1:
            raise SystemExit(f"esperaba una sola carpeta '{a.dentro}' en Sets Armados, hay {len(d)}")
        raiz = d[0][0]
    destino = con.execute(f"SELECT ID FROM djmdPlaylist WHERE Name=? AND Attribute=1 AND ParentID=? AND {vivas}",
                          (a.carpeta, raiz)).fetchall()
    if a.carpeta == "Sets Armados":          # devolverlos sueltos a Sets Armados
        destino_id = sa
    elif not destino:
        if a.dry:
            print(f"  [dry] se crearia la carpeta '{a.carpeta}' en {a.dentro or 'Sets Armados'}")
            destino_id = None
        else:
            con.close()
            subprocess.run([sys.executable, str(RAIZ / "scripts" / "create_folder.py"), a.carpeta,
                            "--parent-id", raiz], check=True)
            con = db_connect()
            destino_id = con.execute(f"SELECT ID FROM djmdPlaylist WHERE Name=? AND Attribute=1 AND ParentID=? AND {vivas}",
                                     (a.carpeta, raiz)).fetchone()[0]
    else:
        destino_id = destino[0][0]

    origen = sa
    if a.desde:
        o = con.execute(f"SELECT ID FROM djmdPlaylist WHERE Name=? AND Attribute=1 AND ParentID=? AND {vivas}",
                        (a.desde, sa)).fetchall()
        if len(o) != 1:
            raise SystemExit(f"esperaba una sola carpeta '{a.desde}' en Sets Armados, hay {len(o)}")
        origen = o[0][0]
    filas = con.execute(f"SELECT ID, Name, ParentID, Attribute FROM djmdPlaylist WHERE ParentID=? AND {vivas}",
                        (origen,)).fetchall()
    mover = [(i, n, p) for i, n, p, _ in elegir(filas, set(a.sets), a.con_pool, a.tambien)]
    faltan = set(a.sets) - {numero(n) for _, n, _ in mover}
    if faltan:
        print(f"  no estan en {a.desde or 'Sets Armados (sueltos)'} (no se mueven): {sorted(faltan)}")
    xml_path = Path(config.REKORDBOX_XML_PATH)
    xml = xml_path.read_text(encoding="utf-8")
    ts = now_str()
    for i, n, p in sorted(mover, key=lambda f: -(numero(f[1]) or numero_pool(f[1]) or 0)):
        print(f"  {n} -> {a.carpeta}")
        if a.dry:
            continue
        xml = nodo_movido(xml, i, p, destino_id)
        con.execute("UPDATE djmdPlaylist SET ParentID=?, rb_local_synced=0, rb_local_usn=?, updated_at=? WHERE ID=?",
                    (destino_id, next_usn(con), ts, i))
    if a.dry:
        print("--dry: no se escribio nada")
        con.close()
        return
    con.commit()
    xml, _ = con_fecha_nueva(xml, con_hijas(xml, {i for i, _, _ in mover}), int(time.time() * 1000))
    xml_path.write_text(xml, encoding="utf-8")
    print(f"  {len(mover)} listas movidas | integridad: {con.execute('PRAGMA quick_check').fetchone()[0]}")
    con.close()


if __name__ == "__main__":
    main()
