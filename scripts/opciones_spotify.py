"""
Publica la lista de Opciones de un set en Spotify desde su receta (`_opciones` en
data/set_targets/set_N.json), con la descripcion armada sola, y registra lo ofrecido.

  "_opciones": {"playlist": "<id de Spotify>",
                "lugares": [{"lugar": 12, "ids": ["20894273", ...]}, ...]}

Uso:
  python scripts/opciones_spotify.py 168 --dry   # arma, chequea y lee Spotify: muestra que cambiaria
  python scripts/opciones_spotify.py 168
  python scripts/opciones_spotify.py 168 --pisar # reemplaza aunque la lista haya cambiado en Spotify

Publica con spotify_sync.publicar, igual que los sets: lee la lista, frena si cambio desde lo ultimo
publicado (data/spotify_publicado.json; el DJ la puede editar desde el telefono), escribe solo lo que
cambia y la lee de vuelta. Recien si quedo igual pone la descripcion (y la relee) y anota lo ofrecido
en data/opciones_ofrecidas.json. Antes hacia un PUT directo y anotaba las ofertas aunque Spotify
hubiera quedado distinto. El nombre de la lista no lo maneja la receta: se deja el que tiene.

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
import html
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


def con_ofertas(registro: dict, set_: str, receta: dict, pool: dict, hoy: str) -> dict:
    """El registro con lo ofrecido en esta lista sumado (lo que ya estaba ofrecido igual no se repite).
    No toca el que recibe."""
    tracks = [str(t["content_id"]) for t in receta["tracks"]]
    version = version_de(receta.get("_nota")) or ""
    ofrecidos = [dict(o) for o in registro.get("ofrecidos", [])]
    for lug in receta["_opciones"]["lugares"]:
        actual = tracks[lug["lugar"] - 1]
        for cid in map(str, lug["ids"]):
            ya = any(o["set"] == set_ and o["lugar"] == lug["lugar"] and o["content_id"] == cid
                     and o.get("en_lugar_de") == actual for o in ofrecidos)
            if not ya:
                ofrecidos.append({"set": set_, "lugar": lug["lugar"], "content_id": cid,
                                  "titulo": f"{pool[cid]['artist']} - {pool[cid]['title']}", "fecha": hoy,
                                  "version": version, "elegido": False, "en_lugar_de": actual})
    return {**registro, "ofrecidos": ofrecidos}


def poner_descripcion(sp, pid: str, texto: str, dry: bool) -> tuple[bool, str]:
    """La descripcion de la lista, escrita solo si cambia y releida. Spotify la devuelve con las
    comillas como entidades HTML (&#x27;): se compara sin ellas."""
    def leida() -> str:
        return html.unescape(sp.get(f"/playlists/{pid}").get("description") or "")
    if leida() == texto:
        return True, "descripcion: ya estaba igual"
    if dry:
        return True, f"descripcion: cambiaria ({len(texto)} caracteres)"
    try:
        sp.put(f"/playlists/{pid}", {"description": texto})
        quedo = leida()
    except Exception as err:  # noqa: BLE001 - la lista ya quedo bien: se informa y se sigue anotando
        return False, f"descripcion sin poner: {err}"
    return (quedo == texto), ("descripcion: actualizada y releida" if quedo == texto else
                              f"descripcion DISTINTA al leerla de vuelta: {quedo!r}")


def uris_de(sp, orden: list[str], pool: dict, matches: dict) -> tuple[list[str], dict]:
    """Los URIs en orden y los matches con los nuevos sumados (sin escribir el archivo)."""
    m = dict(matches)
    for cid in orden:
        if cid not in m:
            uri, nom = sp.buscar(pool[cid]["artist"], pool[cid]["title"], pool[cid].get("dur_seg"))
            if not uri:
                raise LookupError(f"sin match en Spotify: {pool[cid]['title']} (no se toco la lista)")
            m[cid] = {"uri": uri, "nombre": nom}
    return [m[c]["uri"] for c in orden], m


def publicar_opciones(sp, pid: str, uris: list[str], texto: str, previo: dict | None, *,
                      pisar: bool = False, dry: bool = False, nombres: dict | None = None):
    """(resultado de la lista, ok de la descripcion, mensajes). La descripcion se pone solo si la
    lista quedo igual a lo que se mando (o ya estaba igual)."""
    from spotify_sync import publicar
    nombre = sp.get(f"/playlists/{pid}").get("name") or ""
    res = publicar(sp, pid, nombre, uris, previo, pisar=pisar, dry=dry, nombres=nombres)
    mensajes = list(res.mensajes)
    if not res.ok or (not dry and list(res.leidos or []) != list(uris)):
        return res, False, mensajes
    ok, msj = poner_descripcion(sp, pid, texto, dry)
    return res, ok, mensajes + [msj]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("set")
    ap.add_argument("--dry", action="store_true", help="arma, chequea y lee Spotify, sin escribir nada")
    ap.add_argument("--pisar", action="store_true",
                    help="reemplaza aunque la lista haya cambiado en Spotify desde lo ultimo publicado")
    a = ap.parse_args()
    receta = leer(DATA / "set_targets" / f"set_{a.set}.json")
    op = receta.get("_opciones") or sys.exit(f"set_{a.set}.json no tiene _opciones")
    pool = por_id(DATA)   # con los E:? (data/pool_sin_energia.json)
    registro = leer(REGISTRO)

    orden, texto, cortes = armar(a.set, receta, pool, registro)
    for i, cid in enumerate(orden, 1):
        print(f"  {i} {pool[cid]['artist']} - {pool[cid]['title']}")
    if texto:
        print(f"\n{texto}\n({len(texto)} caracteres)")
    if cortes:
        sys.exit("\nCORTA:\n  " + "\n  ".join(cortes))
    if len(texto) > TOPE_DESCRIPCION:
        sys.exit(f"la descripcion pasa de {TOPE_DESCRIPCION}: acortar")

    from spotify_sync import (PUBLICADO_ARCHIVO, Spotify, acceso, cargar_publicado, guardar_publicado,
                              registrar_publicado)
    try:
        sp = Spotify(acceso())
        mf = DATA / "spotify_matches.json"
        uris, m = uris_de(sp, orden, pool, leer(mf))
        if not a.dry and m != leer(mf):
            mf.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        pub_f = DATA / PUBLICADO_ARCHIVO
        publicado = cargar_publicado(pub_f)
        nombres = {v["uri"]: v["nombre"] for v in m.values() if v}
        res, desc_ok, mensajes = publicar_opciones(sp, op["playlist"], uris, texto, publicado.get(op["playlist"]),
                                                   pisar=a.pisar, dry=a.dry, nombres=nombres)
    except Exception as err:  # noqa: BLE001 - sin poder leer Spotify no se escribe ni se anota nada
        if a.dry:
            print(f"\n(dry: no se pudo leer Spotify: {err}; no se publico)")
            return
        sys.exit(f"\nNO SE PUBLICO: {err} (no se anoto ninguna oferta)")
    print(f"\nSpotify ({res.estado}):")
    for x in mensajes:
        print(f"  {x}")
    if a.dry:
        print("\n(dry: no se publico ni se anoto nada)")
        return
    if res.registrable:
        guardar_publicado(pub_f, registrar_publicado(publicado, op["playlist"], f"{a.set} opciones",
                                                     res.nombre_leido, res.leidos, dt.date.today().isoformat()))
    if not res.ok or list(res.leidos or []) != uris:
        sys.exit("\nla lista NO quedo igual a la receta: no se anoto ninguna oferta"
                 + (" (frenada: Spotify manda; bajar el cambio a la receta o --pisar)" if res.estado == "frenada" else ""))
    nuevo = con_ofertas(registro, a.set, receta, pool, dt.date.today().isoformat())
    if nuevo != registro:
        REGISTRO.write_bytes((json.dumps(nuevo, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
        if leer(REGISTRO) != nuevo:
            sys.exit(f"{REGISTRO.name} RELEIDO DISTINTO de lo que se quiso escribir")
    print(f"\nlista igual a la receta ({len(uris)} temas); ofertas anotadas: "
          f"{len(nuevo['ofrecidos']) - len(registro['ofrecidos'])} nuevas")
    if not desc_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
