"""
Arma un set ARBOL en Rekordbox: una carpeta con una lista por rama y una de puentes.

Un arbol (data/arboles/<nombre>.json) es un tronco, ramas por tramo y puentes entre
ramas. En la cabina se elige rama segun lo que pase en la pista; cada salida ya
esta probada. Pedido del DJ el 2026-12-11: "armarlo como un arbol y tener un poco
de flexibilidad para tocar depende que vaya pasando".

Antes de escribir, despliega cada camino declarado y verifica que todos sus pases
sean conocidos: consecutivos en una rama, consecutivos en un set de origen
(`fuentes`, ya renderizados) o un puente declarado. Un camino con un pase que no
es ninguna de las tres cosas corta la escritura.

Las ramas se llaman como su `lista` en la receta ("2B · 168 · Fogbows"), sin los minutos: hasta el
2026-12-18 llevaban " · 31'" al final y cada tema que cambiaba renombraba la rama, que en el pen
entra como lista nueva y deja la vieja al lado. En seco dice que listas cambiarian de nombre.

Uso:
  python scripts/build_arbol.py navidad             # muestra caminos, chequeos y renombres, no escribe
  python scripts/build_arbol.py navidad --escribir  # crea o rearma la carpeta y sus listas
  python scripts/build_arbol.py navidad --escribir --sin-backup  # el backup lo hizo quien llama

Escribiendo: Rekordbox cerrado, 5 GB libres y un backup verificado (salvo --sin-backup). Una
lista igual a la receta no se reescribe; un nombre u orden nuevo sube su numero de cambio.
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(Path(__file__).parent))

from build_set import (actualizar_lista, crear_lista, db_connect, ids_de, next_usn, now_str,  # noqa: E402
                       preparar_escritura, rebuild_playlist, rename_playlist, safe_id)
from plomo import config  # noqa: E402
# Sin RekordboxDB: abria pyrekordbox (y hacia un backup mas) solo para el nodo del XML, con
# sqlcipher3 escribiendo la misma base al lado ("database locked", feedback_db_lock.md).
from plomo.rekordbox_db import agregar_nodo_xml, marcar_cambio  # noqa: E402
from plomo.rules import R  # noqa: E402
import uuid as uuid_lib  # noqa: E402

ARBOLES = RAIZ / "data" / "arboles"
FACTOR_DURACION = 0.78  # lo que dura un tema mezclado contra su largo entero (medido en los sets)
# El tope por productor de cada camino es el de la regla (era un 4 copiado a mano: si la regla
# cambiaba, el arbol seguia chequeando con el numero viejo sin que nadie se enterara).
TOPE_ARTISTA = R.get("repeticion.max_por_artista_en_set")


def cargar(nombre: str) -> dict:
    f = ARBOLES / f"{nombre}.json"
    if not f.exists():
        raise SystemExit(f"No existe {f}")
    return json.loads(f.read_text(encoding="utf-8"))


def desplegar(arbol: dict, tramos: list) -> list[str]:
    """Un camino es una lista de [rama] o [rama, desde] o [rama, desde, hasta]."""
    ramas = {r["clave"]: [t["content_id"] for t in r["tracks"]] for r in arbol["ramas"]}
    out = []
    for tr in tramos:
        ids = ramas[tr[0]]
        out += ids[tr[1] if len(tr) > 1 else 0: tr[2] if len(tr) > 2 else None]
    return out


def pases_conocidos(arbol: dict) -> dict:
    """(a, b) -> de donde sale la garantia de ese pase."""
    ok = {}
    for r in arbol["ramas"]:
        ids = [t["content_id"] for t in r["tracks"]]
        ok.update({p: f"rama {r['clave']}" for p in zip(ids, ids[1:])})
    for n in arbol.get("fuentes", []):
        ids = [t["content_id"] for t in json.loads(
            (RAIZ / "data" / "set_targets" / f"set_{n}.json").read_text(encoding="utf-8"))["tracks"]]
        ok.update({p: f"set {n}" for p in zip(ids, ids[1:]) if p not in ok})
    ok.update({(p["sale"], p["entra"]): "puente" for p in arbol["puentes"]})
    return ok


def artistas(t: dict) -> set[str]:
    """Artistas y remixer, como cuenta la regla del tope."""
    nombres = re.split(r",|&| feat\.? | x ", t["artist"])
    rmx = re.search(r"\(([^()]+?)\s+(?:Extended\s+)?(?:Remix|Rework|Edit)\)", t["title"])
    if rmx:
        nombres += re.split(r",|&", rmx.group(1))
    def norma(n: str) -> str:
        return unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().strip().lower()
    return {norma(n) for n in nombres if n.strip()}


def chequear(arbol: dict, con) -> bool:
    ok = pases_conocidos(arbol)
    info = {t["content_id"]: t for r in arbol["ramas"] for t in r["tracks"]}
    largo = dict(con.execute(
        f"SELECT ID, Length FROM djmdContent WHERE ID IN ({','.join('?' * len(info))}) AND rb_local_deleted=0",
        list(info)).fetchall())
    faltan = [info[c]["title"] for c in info if c not in largo]
    if faltan:
        print("  NO ESTAN EN LA BIBLIOTECA:", faltan)
        return False
    todo_bien = True
    for nombre, tramos in arbol["caminos"].items():
        ids = desplegar(arbol, tramos)
        malos = [f"{info[a]['title'][:20]} -> {info[b]['title'][:20]}" for a, b in zip(ids, ids[1:]) if (a, b) not in ok]
        repes = [c for c, n in Counter(ids).items() if n > 1]
        cuenta = Counter(n for c in ids for n in artistas(info[c]))
        tope = [f"{n} x{k}" for n, k in cuenta.items() if k > TOPE_ARTISTA]
        mins = sum(largo[c] for c in ids) * FACTOR_DURACION / 60
        estado = "ok" if not (malos or repes or tope) else "FALLA"
        todo_bien &= estado == "ok"
        mas = cuenta.most_common(1)[0]
        print(f"  {nombre:16} {len(ids):2} temas  {int(mins // 60)}h{int(mins % 60):02d}  "
              f"max artista {mas[0]} x{mas[1]}  {estado}")
        for m in malos:
            print(f"      pase sin garantia: {m}")
        for c in repes:
            print(f"      tema repetido: {info[c]['title']}")
        for t in tope:
            print(f"      pasa el tope: {t}")
    return todo_bien


def lista_actual(hijas: list[tuple], base: str) -> tuple | None:
    """La fila (ID, Name, ...) de la carpeta que corresponde a `base`: la clave de una rama ("2B")
    o el nombre de un puente. Una rama vieja con los minutos al final ("2B · 168 · Fogbows · 31'")
    se encuentra igual: asi pierde los minutos en vez de quedar al lado de una nueva."""
    return next((h for h in hijas if h[1] == base or h[1].startswith(base + " · ")), None)


def _carpeta_existente(con, nombre: str, padre_id: str) -> str | None:
    fila = con.execute("SELECT ID FROM djmdPlaylist WHERE Name=? AND Attribute=1 AND ParentID=? AND rb_local_deleted=0",
                       (nombre, padre_id)).fetchone()
    return fila[0] if fila else None


def nombres_que_cambian(arbol: dict, con) -> list[tuple[str, str]]:
    """(nombre en Rekordbox, nombre que le pondria --escribir) de las listas del arbol que se renombran.

    Solo lee. Una rama se reconoce por su clave, como en `lista`; un puente, como en `preparar_puentes`.
    Sin la carpeta en Rekordbox no hay nada que renombrar: se crearia entera.
    """
    padre = con.execute("SELECT ID FROM djmdPlaylist WHERE Name=? AND Attribute=1 AND rb_local_deleted=0",
                        (arbol["carpeta_padre"],)).fetchone()
    fid = _carpeta_existente(con, arbol["nombre"], padre[0]) if padre else None
    if fid is None:
        return []
    hijas = con.execute("SELECT ID, Name FROM djmdPlaylist WHERE ParentID=? AND Attribute=0 AND rb_local_deleted=0",
                        (fid,)).fetchall()
    out = [(actual[1], r["lista"]) for r in arbol["ramas"]
           if (actual := lista_actual(hijas, r["clave"])) and actual[1] != r["lista"]]
    pid = _carpeta_existente(con, arbol["carpeta_puentes"], fid)
    if pid is not None:
        existentes = dict(con.execute("SELECT ID, Name FROM djmdPlaylist WHERE ParentID=? AND Attribute=0"
                                      " AND rb_local_deleted=0 ORDER BY Seq", (pid,)).fetchall())
        destino, _ = asignar_puentes(existentes, [f"{p['sale_titulo']} > {p['entra_titulo']}" for p in arbol["puentes"]])
        out += [(existentes[pl], nombre) for nombre, pl in destino.items() if pl is not None and existentes[pl] != nombre]
    return out


def carpeta(con, nombre: str, padre_id: str, xml: Path, seq: int = 0) -> str:
    """La carpeta `nombre` adentro de `padre_id`; la crea (fila y nodo del XML) si no esta."""
    ya = con.execute("SELECT ID FROM djmdPlaylist WHERE Name=? AND Attribute=1 AND ParentID=? AND rb_local_deleted=0",
                     (nombre, padre_id)).fetchone()
    if ya:
        con.execute("UPDATE djmdPlaylist SET Seq=? WHERE ID=?", (seq, ya[0]))
        return ya[0]
    fid, ts = safe_id(), now_str()
    con.execute("""INSERT INTO djmdPlaylist
        (ID, Seq, Name, ImagePath, Attribute, ParentID, SmartList, UUID,
         rb_data_status, rb_local_data_status, rb_local_deleted, rb_local_synced,
         usn, rb_local_usn, created_at, updated_at)
        VALUES (?,?,?,NULL,1,?,NULL,?,0,0,0,0,NULL,?,?,?)""",
                (fid, seq, nombre, padre_id, str(uuid_lib.uuid4()), next_usn(con), ts, ts))
    con.commit()
    agregar_nodo_xml(int(fid), int(padre_id), attribute=1, xml_path=xml)
    print(f"  carpeta creada: {nombre}")
    return fid


def asignar_puentes(existentes: dict[str, str], nombres: list[str]) -> tuple[dict, list[str]]:
    """Que lista de la carpeta usa cada puente de la receta: (nombre -> ID o None, nombres que sobran).

    Un puente que cambia reusa la lista del que salio, primero la que arranca con el mismo tema.
    Sin esto quedaban al lado los pases viejos, con temas que el DJ ya habia sacado (2026-12-13).
    """
    destino = {n: next((i for i, v in existentes.items() if v == n), None) for n in nombres}
    libres = {i: v for i, v in existentes.items() if i not in destino.values()}
    for mismo_tema in (True, False):
        for n in nombres:
            if destino[n] is None:
                i = next((i for i, v in libres.items()
                          if not mismo_tema or v.split(" > ")[0] == n.split(" > ")[0]), None)
                if i is not None:
                    destino = {**destino, n: i}
                    libres = {k: v for k, v in libres.items() if k != i}
    return destino, list(libres.values())


def preparar_puentes(con, carpeta_id: str, nombres: list[str], xml: Path) -> None:
    """Les pone a las listas viejas el nombre del puente nuevo, para que `lista` las encuentre.

    Con numero de cambio nuevo (rename_playlist): antes era un UPDATE del nombre solo, y el sync
    por USN del pen se enteraba recien si despues cambiaban los temas.
    """
    existentes = dict(con.execute(
        "SELECT ID, Name FROM djmdPlaylist WHERE ParentID=? AND Attribute=0 AND rb_local_deleted=0 ORDER BY Seq",
        (carpeta_id,)).fetchall())
    destino, sobran = asignar_puentes(existentes, nombres)
    for nombre, pl in destino.items():
        if pl is not None and existentes[pl] != nombre:
            rename_playlist(con, pl, nombre, now_str())
            con.commit()
            marcar_cambio([pl], xml_path=xml)
            print(f"  puente: {existentes[pl]!r} pasa a ser {nombre!r}")
    for v in sobran:
        print(f"  OJO, sobra un puente que no esta en la receta: {v!r}")


def lista(con, xml: Path, carpeta_id: str, base: str, nombre: str, ids: list[str], seq: int) -> None:
    """Crea o rearma una lista. Se busca por `base` (`lista_actual`) para que un nombre nuevo no cree otra.

    Una rama se busca por su clave ("2B · "): si cambia el tema de entrada cambia el nombre,
    y buscarla por el nombre entero dejaba la vieja en la carpeta y creaba otra al lado.

    Solo escribe lo que cambia. Antes rearmaba todas las listas en cada corrida: una lapida por
    fila y numeros de cambio nuevos sin cambio real (77 mil lapidas en djmdSongPlaylist el
    2026-12-17). El nombre y el orden cambiados llevan su numero de cambio, que antes les daba
    el rearmado de paso.
    """
    hijas = con.execute("SELECT ID, Name, Seq FROM djmdPlaylist WHERE ParentID=? AND Attribute=0"
                        " AND rb_local_deleted=0", (carpeta_id,)).fetchall()
    actual = lista_actual(hijas, base)
    pistas = [{"id": c} for c in ids]
    ts = now_str()
    if actual is None:
        pl = crear_lista(con, nombre, carpeta_id, xml_path=xml)
        con.execute("UPDATE djmdPlaylist SET Seq=? WHERE ID=?", (seq, pl))
        rebuild_playlist(con, pl, pistas, ts)
        con.commit()
        print(f"  {nombre:34} {len(ids)} temas (nueva)")
        return
    pl, viejo_nombre, viejo_seq = actual
    cambia_nombre = viejo_nombre != nombre
    if cambia_nombre:
        rename_playlist(con, pl, nombre, ts)
    if viejo_seq != seq:
        con.execute("UPDATE djmdPlaylist SET Seq=?, rb_local_synced=0, rb_local_usn=?, updated_at=? WHERE ID=?",
                    (seq, next_usn(con), ts, pl))
    cambian_temas = actualizar_lista(con, pl, pistas, ts)
    con.commit()
    if cambia_nombre or cambian_temas:
        marcar_cambio([pl], xml_path=xml)  # sin fecha nueva en el XML, el sync del pen no se entera
    print(f"  {nombre:34} {len(ids)} temas" + ("" if cambia_nombre or cambian_temas else "  (igual, no se reescribe)"))


def escribir(arbol: dict, con, xml: Path | None = None) -> None:
    """Una lista por rama (con el nombre de la receta, sin minutos) y una subcarpeta con una lista por puente.

    Los puentes van cada uno en su lista ("Control > Get Down") y no todos en una: en el
    CDJ una lista de pares seguidos se lee como pases, y Reborn -> Control no es un pase.
    """
    xml = Path(xml or config.REKORDBOX_XML_PATH)
    padre = con.execute("SELECT ID FROM djmdPlaylist WHERE Name=? AND Attribute=1 AND rb_local_deleted=0",
                        (arbol["carpeta_padre"],)).fetchone()
    if not padre:
        raise SystemExit(f"No existe la carpeta '{arbol['carpeta_padre']}'")
    fid = carpeta(con, arbol["nombre"], padre[0], xml)
    ramas = arbol["ramas"]
    for seq, r in enumerate(ramas, 1):
        ids = [t["content_id"] for t in r["tracks"]]
        lista(con, xml, fid, r["clave"], r["lista"], ids, seq)
    pid = carpeta(con, arbol["carpeta_puentes"], fid, xml, seq=len(ramas) + 1)
    preparar_puentes(con, pid, [f"{p['sale_titulo']} > {p['entra_titulo']}" for p in arbol["puentes"]], xml)
    for seq, p in enumerate(arbol["puentes"], 1):
        nombre = f"{p['sale_titulo']} > {p['entra_titulo']}"
        lista(con, xml, pid, nombre, nombre, [p["sale"], p["entra"]], seq)
    con.commit()
    print("  integridad:", con.execute("PRAGMA integrity_check").fetchone()[0])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("nombre", help="archivo en data/arboles sin .json")
    ap.add_argument("--escribir", action="store_true")
    ap.add_argument("--sin-backup", action="store_true",
                    help="no hace backup propio: lo hizo quien llama (pasar_a_rekordbox)")
    a = ap.parse_args()
    arbol = cargar(a.nombre)
    if not a.escribir:
        from pasar_a_rekordbox import _abrir_ro      # en seco, solo lectura: no molesta a otra sesion
        con = _abrir_ro()
        try:
            print(f"{arbol['nombre']} — caminos:")
            chequear(arbol, con)
            cambian = nombres_que_cambian(arbol, con)
        finally:
            con.close()
        for viejo, nuevo in cambian:
            print(f"  se renombra: {viejo!r} -> {nuevo!r}")
        print(f"\n(dry: no se escribio nada{f'; con --escribir se renombran {len(cambian)} listas' if cambian else ''})")
        return
    con = db_connect()
    print(f"{arbol['nombre']} — caminos:")
    bien = chequear(arbol, con)
    if not bien:
        raise SystemExit("Hay caminos que fallan: no se escribe.")
    # Antes el chequeo de Rekordbox abierto y el backup venian de RekordboxDB; ahora son explicitos
    preparar_escritura(f"antes_arbol_{a.nombre}", a.sin_backup)
    try:
        escribir(arbol, con)
    finally:
        con.close()


if __name__ == "__main__":
    main()
