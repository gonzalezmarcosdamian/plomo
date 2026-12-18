"""
Publica la lista de Opciones de un set en Spotify desde su receta (`_opciones` en
data/set_targets/set_N.json), con la descripcion armada sola, y registra lo ofrecido.

  "_opciones": {"playlist": "<id de Spotify>",
                "lugares": [{"lugar": 12, "ids": ["20894273", ...]}, ...]}

Uso:
  python scripts/opciones_spotify.py 168 --dry   # arma y chequea, no publica
  python scripts/opciones_spotify.py 168

Corta si una opcion ya quedo pasada: se le ofrecio para ese lugar, el lugar cambio despues
y no la eligio (data/opciones_ofrecidas.json). Corta tambien si los lugares no cierran con el set
de hoy (fuera de rango, sin numero, una opcion que ya esta en el set): pasaba cuando los lugares
se corrian a mano; ahora los corre scripts/cambiar_tema.py. La descripcion ya no lista en que sets estuvo
cada opcion: "cualquier otro set puede ser reutilizado" y "son diferentes publicos asique puedo
tocar cualquier cosa" (el DJ, 2026-12-17).
Antes era un opcionesNN.py nuevo por vuelta en una carpeta temporal (2026-12-16).
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

from plomo.lugares import problemas_de_opciones, version_de  # noqa: E402
from plomo.pool import por_id  # noqa: E402

DATA = RAIZ / "data"
REGISTRO = DATA / "opciones_ofrecidas.json"
TOPE_DESCRIPCION = 300  # Spotify corta ahi


def leer(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def pasada(registro: dict, set_: str, lugar: int, cid: str, actual: str) -> dict | None:
    """La oferta anterior de ese tema en ese lugar, si el lugar cambio desde entonces y no la eligio."""
    for o in registro.get("ofrecidos", []):
        if o["set"] == set_ and o["lugar"] == lugar and o["content_id"] == cid and not o["elegido"]:
            if o.get("en_lugar_de") != actual:
                return o
    return None


def descripcion(set_: str, version: str, bloques: list[tuple[int, int, int, str]]) -> str:
    partes = [f"{a}-{b}: en lugar de {titulo} (#{lugar})" if a != b else f"{a}: en lugar de {titulo} (#{lugar})"
              for a, b, lugar, titulo in bloques]
    return f"Opciones del {set_} {version}. " + ". ".join(partes) + "."


def armar(set_: str, receta: dict, pool: dict, registro: dict) -> tuple[list[str], str, list[str]]:
    """El orden de la lista, su descripcion y lo que impide publicarla (vacio = se puede)."""
    op = receta["_opciones"]
    tracks = [str(t["content_id"]) for t in receta["tracks"]]
    problemas = problemas_de_opciones(op, tracks)
    if not op.get("lugares"):
        problemas.append("_opciones no tiene lugares: nada que ofrecer")
    if problemas:
        # Sin esto, un lugar fuera de rango o vacio cortaba con un IndexError sin decir cual.
        return [], "", problemas
    orden, bloques, cortes = [], [], []
    for lug in op["lugares"]:
        actual = tracks[lug["lugar"] - 1]
        desde = len(orden) + 1
        for cid in map(str, lug["ids"]):
            if o := pasada(registro, set_, lug["lugar"], cid, actual):
                cortes.append(f"{pool[cid]['title']} (#{lug['lugar']}): ofrecido en la {o.get('version')} "
                              "y el lugar cambio sin elegirlo")
            orden.append(cid)
        bloques.append((desde, len(orden), lug["lugar"], pool[actual]["title"].split(" (")[0].strip()))
    return orden, descripcion(set_, version_de(receta.get("_nota")) or "", bloques), cortes


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("set")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    receta = leer(DATA / "set_targets" / f"set_{a.set}.json")
    op = receta.get("_opciones") or sys.exit(f"set_{a.set}.json no tiene _opciones")
    pool = por_id(DATA)   # con los E:? (data/pool_sin_energia.json)
    registro = leer(REGISTRO)
    tracks = [str(t["content_id"]) for t in receta["tracks"]]
    version = version_de(receta.get("_nota")) or ""

    orden, texto, cortes = armar(a.set, receta, pool, registro)
    for i, cid in enumerate(orden, 1):
        print(f"  {i} {pool[cid]['artist']} - {pool[cid]['title']}")
    if texto:
        print(f"\n{texto}\n({len(texto)} caracteres)")
    if cortes:
        sys.exit("\nCORTA:\n  " + "\n  ".join(cortes))
    if len(texto) > TOPE_DESCRIPCION:
        sys.exit(f"la descripcion pasa de {TOPE_DESCRIPCION}: acortar")
    if a.dry:
        print("\n(dry: no se publico)")
        return

    from spotify_sync import Spotify, acceso
    mf = DATA / "spotify_matches.json"
    m = leer(mf)
    sp = Spotify(acceso())
    for cid in orden:
        if cid not in m:
            uri, nom = sp.buscar(pool[cid]["artist"], pool[cid]["title"], pool[cid].get("dur_seg"))
            if not uri:
                sys.exit(f"sin match en Spotify: {pool[cid]['title']} (no se toco la lista)")
            m[cid] = {"uri": uri, "nombre": nom}
            mf.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    uris = [m[c]["uri"] for c in orden]
    sp.put(f"/playlists/{op['playlist']}/items", {"uris": uris})
    sp.put(f"/playlists/{op['playlist']}", {"description": texto})
    leida = sp.items_de(op["playlist"])
    print("\nSpotify:", len(leida), "temas,", "igual" if leida == uris else "DISTINTO")

    hoy = dt.date.today().isoformat()
    for lug in op["lugares"]:
        actual = tracks[lug["lugar"] - 1]
        for cid in lug["ids"]:
            ya = any(o["set"] == a.set and o["lugar"] == lug["lugar"] and o["content_id"] == cid
                     and o.get("en_lugar_de") == actual for o in registro["ofrecidos"])
            if not ya:
                registro["ofrecidos"].append({"set": a.set, "lugar": lug["lugar"], "content_id": cid,
                                              "titulo": f"{pool[cid]['artist']} - {pool[cid]['title']}", "fecha": hoy,
                                              "version": version, "elegido": False, "en_lugar_de": actual})
    REGISTRO.write_bytes((json.dumps(registro, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    if leida != uris:
        sys.exit(1)


if __name__ == "__main__":
    main()
