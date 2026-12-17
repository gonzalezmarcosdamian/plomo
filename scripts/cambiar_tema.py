"""
Cambia un tema de un set y de todo lo que lo comparte (otro set, el arbol), y antes de
escribir corre los chequeos que el revisor venia haciendo a mano.

Uso:
  python scripts/cambiar_tema.py 168 --sale 206444696 --entra 258437382 --tambien 169 --arbol navidad
  python scripts/cambiar_tema.py 168 --sale 206444696 --entra 258437382 --tambien 169 --arbol navidad --escribir

Chequeos (los que frenaron la v18 y la v21 el 16/12, cada uno una vuelta entera):
  - genero: nada afro ni organic en peak time ("no quiero nada afro"; Sun Will Rise era Afro House)
  - ya ofrecido para ese lugar y no elegido (data/opciones_ofrecidas.json)
  - lo que el DJ dijo de ese tema (data/energia_percibida.json)
  - como dato, si estuvo en un set que toco (150 o 159) y cuanto lo toco (plomo.tocados); repetir no es problema
  - corte por bombo contra 16 compases ("no haya breackdown tan largos")
  - parecido por stems: entra desde como TERMINA el anterior, y sale hacia el siguiente
  - el juez de los pros en cada set que cambia
Sin --escribir no toca nada. Las notas en texto (_nota, como_se_lee, pendiente) quedan a
mano: el comando dice donde se nombra al que sale.
"""
import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo import corte_bombo  # noqa: E402
from plomo.juez_pros import camelot, juzgar  # noqa: E402
from plomo.parecido import ZONA_SIRIO, Vara  # noqa: E402

DATA = RAIZ / "data"
GENEROS_PEAK = {"Progressive House", "Melodic House & Techno", "Melodic House", "Prog-House"}


def leer(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def escribir(p: Path, d: dict) -> None:
    """Respeta la sangria que ya tenia el archivo (el 168 usa 1, el 169 usa 2)."""
    segunda = p.read_text(encoding="utf-8").split("\n", 2)[1]
    sangria = len(segunda) - len(segunda.lstrip(" ")) or 1
    p.write_bytes((json.dumps(d, ensure_ascii=False, indent=sangria) + "\n").encode("utf-8"))


def reemplazar(tracks: list[dict], sale: str, nuevo: dict) -> tuple[list[dict], int]:
    """Lista nueva con el tema cambiado, y cuantas veces estaba."""
    n = sum(str(t["content_id"]) == sale for t in tracks)
    return [dict(nuevo) if str(t["content_id"]) == sale else t for t in tracks], n


def ofrecido(registro: dict, set_: str, lugar: int, cid: str) -> dict | None:
    for o in registro.get("ofrecidos", []):
        if o["set"] == set_ and o["lugar"] == lugar and o["content_id"] == cid:
            return o
    return None


def menciones(d, titulo: str, ruta: str = "") -> list[str]:
    """Campos de texto (fuera de tracks) que nombran al que sale."""
    out = []
    if isinstance(d, dict):
        for k, v in d.items():
            if k != "tracks":
                out += menciones(v, titulo, f"{ruta}.{k}" if ruta else k)
    elif isinstance(d, list):
        for i, v in enumerate(d):
            out += menciones(v, titulo, f"{ruta}[{i}]")
    elif isinstance(d, str) and titulo.lower() in d.lower():
        out.append(ruta)
    return out


def chequear(set_: str, lugar: int, ids: list[str], entra: str, pool: dict, generos: set[str]) -> list[str]:
    """Los avisos sobre el que entra. Lista vacia = nada que objetar."""
    from plomo import tocados, usados
    p, avisos = pool[entra], []
    if p.get("genre") not in generos:
        avisos.append(f"genero '{p.get('genre')}' fuera de {sorted(generos)}")
    o = ofrecido(leer(DATA / "opciones_ofrecidas.json"), set_, lugar, entra)
    if o and not o["elegido"]:
        avisos.append(f"ya se le ofrecio para el #{lugar} ({o['version']}, {o['fecha']}) y no lo eligio")
    dijo = leer(DATA / "energia_percibida.json").get(entra)
    if dijo:
        print("  lo que dijo el DJ: " + " | ".join(f"{k}: {v}" for k, v in dijo.items() if k.startswith(("nota", "veto", "_no"))))
    u = usados.buscar(p["artist"], p["title"])
    # Repetir no es problema: "son diferentes publicos asique puedo tocar cualquier cosa" (el DJ, 2026-12-17).
    # Queda como dato si estuvo en un set que toco (150 o 159), no como aviso.
    tocado = usados.en_sets_tocados(u["misma"]) + [f"{n} (otra version)" for n in usados.en_sets_tocados(u["otra_version"])]
    print(f"  sets tocados: {', '.join(tocado) or 'ninguno'} | CDJ: {tocados.etiqueta(p['title'])}")
    bd = corte_bombo.leer().get(entra)
    if bd is None:
        avisos.append("corte por bombo sin medir: python -c \"import sys;sys.path.insert(0,'src');from plomo import "
                      f"corte_bombo as c;c.medir_y_guardar(['{entra}'])\"")
    elif bd["max"] > corte_bombo.TOPE_USADO:
        avisos.append(f"corte por bombo de {bd['max']} compases (lo usado: {corte_bombo.TOPE_USADO})")
    i = ids.index(entra)
    vara = Vara.cargar()
    for de, a, que in ((ids[i - 1] if i else None, entra, "entra desde el anterior"),
                       (entra, ids[i + 1] if i + 1 < len(ids) else None, "sale hacia el siguiente")):
        if de is None or a is None:
            continue
        d = vara.entra(de, a)
        if d is None:
            falta = "final" if de not in vara.final else "cuerpo"
            avisos.append(f"parecido sin medir ({que}): python scripts/stems_desc.py {falta} {de if falta == 'final' else a}")
        else:
            print(f"  {que}: {d:.2f} (In The Ocean 0.48 'muy bien', Sirio 1.18 'nada que ver')")
            if d > ZONA_SIRIO:
                avisos.append(f"{que} a {d:.2f}: zona de Sirio")
    return avisos


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("set")
    ap.add_argument("--sale", required=True)
    ap.add_argument("--entra", required=True)
    ap.add_argument("--tambien", nargs="*", default=[], help="otros sets que comparten el tema (ej. 169)")
    ap.add_argument("--arbol", help="arbol que lo lleva en sus ramas (ej. navidad)")
    ap.add_argument("--generos", nargs="*", help="generos aceptados (por defecto, los de peak time)")
    ap.add_argument("--escribir", action="store_true")
    a = ap.parse_args()
    pool = {str(t["id"]): t for t in leer(DATA / "pool.json")}
    if a.entra not in pool:
        sys.exit(f"{a.entra} no esta en data/pool.json (correr scripts/dump_pool.py)")
    nuevo = {"artist": pool[a.entra]["artist"].strip(), "title": pool[a.entra]["title"].strip(), "content_id": a.entra}
    titulo_sale = pool[a.sale]["title"].split(" (")[0].strip() if a.sale in pool else a.sale
    print(f"sale {titulo_sale} | entra {nuevo['artist']} - {nuevo['title']} "
          f"({pool[a.entra]['key']}, E{pool[a.entra].get('energy')}, {pool[a.entra].get('genre')})")

    archivos = [(n, DATA / "set_targets" / f"set_{n}.json") for n in [a.set] + a.tambien]
    cambios, avisos = [], []
    for n, p in archivos:
        d = leer(p)
        tracks, veces = reemplazar(d["tracks"], a.sale, nuevo)
        if veces != 1:
            sys.exit(f"set {n}: el que sale aparece {veces} veces (tiene que ser 1)")
        ids = [str(t["content_id"]) for t in tracks]
        lugar = ids.index(a.entra) + 1
        print(f"\nset {n}, #{lugar}:")
        avisos += [f"set {n}: {x}" for x in chequear(a.set, lugar, ids, a.entra, pool, set(a.generos or GENEROS_PEAK))]
        ok, tablas = juzgar([camelot(pool[i]["key"]) for i in ids], [float(pool[i]["bpm"]) for i in ids], con_dj=False)
        fuera = [f"{f.medida} {f.valor:.2f}" for f in tablas["pros"] if not f.ok]
        print(f"  juez de los pros: {'OK' if ok else 'FUERA (' + ', '.join(fuera) + ')'}")
        if not ok:
            avisos.append(f"set {n}: juez FUERA ({', '.join(fuera)})")
        cambios.append((p, {**d, "tracks": tracks}))
    if a.arbol:
        p = DATA / "arboles" / f"{a.arbol}.json"
        d = leer(p)
        ramas = []
        for r in d["ramas"]:
            tracks, veces = reemplazar(r["tracks"], a.sale, nuevo)
            if veces:
                print(f"\narbol {a.arbol}: rama {r['lista']}")
            ramas.append({**r, "tracks": tracks})
        puentes = [x for x in d.get("puentes", []) if a.sale in (x.get("sale"), x.get("entra"))]
        if puentes:
            avisos.append(f"arbol {a.arbol}: {len(puentes)} puente(s) pasan por el que sale; rehacerlos a mano")
        cambios.append((p, {**d, "ramas": ramas}))

    print("\nnombran al que sale (a mano):", "; ".join(f"{p.name}: {', '.join(m)}" for p, d in cambios
                                                   if (m := menciones(d, titulo_sale))) or "nadie")
    print("\nAVISOS:" if avisos else "\nsin avisos")
    for x in avisos:
        print("  -", x)
    if a.escribir:
        for p, d in cambios:
            escribir(p, d)
        print(f"\nescrito: {', '.join(p.name for p, _ in cambios)}")
    else:
        print("\n(sin --escribir no se toco nada)")


if __name__ == "__main__":
    main()
