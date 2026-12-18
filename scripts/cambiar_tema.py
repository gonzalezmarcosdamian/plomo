"""
Cambia o saca un tema de un set y de todo lo que lo comparte (otro set, el arbol), y antes de
escribir corre los chequeos que el revisor venia haciendo a mano.

Uso:
  python scripts/cambiar_tema.py 168 --sale 206444696 --entra 258437382 --tambien 169 --arbol navidad
  python scripts/cambiar_tema.py 168 --sale 206444696 --entra 258437382 --eligio --escribir
  python scripts/cambiar_tema.py 168 --sale 258437382 --tambien 169 --arbol navidad      # sacar, sin --entra

--eligio: el DJ eligio el que entra de la lista de Opciones de ese lugar (no avisa que ya se le
ofrecio, y la oferta queda elegida diciendo eso).

Chequeos del que entra (los que frenaron la v18 y la v21 el 16/12, cada uno una vuelta entera):
  - genero: nada afro ni organic en peak time ("no quiero nada afro"; Sun Will Rise era Afro House)
  - ya ofrecido para ese lugar y no elegido (data/opciones_ofrecidas.json)
  - lo que el DJ dijo de ese tema (data/energia_percibida.json)
  - como dato, si estuvo en un set que toco (150 o 159) y cuanto lo toco (plomo.tocados); repetir no es problema
  - corte por bombo contra 16 compases ("no haya breackdown tan largos")
  - parecido por stems: entra desde como TERMINA el anterior, y sale hacia el siguiente
  - el juez de los pros en cada set que cambia
Al sacar: el pase nuevo (el anterior contra el siguiente) como dato, y el juez de los pros.

Los lugares guardados como numero se corren con plomo.lugares, para cambiar y para sacar:
_opciones de cada receta, el `lugar` de data/opciones_ofrecidas.json y los indices de los caminos
del arbol. Antes se corrian a mano y en la v24 del 168 Plasma quedo en el lugar equivocado. La
oferta del que entra queda elegida; la del que sale, con _salio_<version>.

Sin --escribir no toca nada. Las notas en texto (_nota, como_se_lee, pendiente) quedan a mano: el
comando dice donde se nombra al que sale y, al sacar, que textos nombran un #N que se corrio.
"""
import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo import corte_bombo  # noqa: E402
from plomo.juez_pros import camelot, juzgar, juzgar_controles, resumen  # noqa: E402
from plomo.lugares import (  # noqa: E402
    correr_caminos,
    correr_ofertas,
    correr_opciones,
    lugares_cambiados,
    mapa_lugares,
    marcar_elegido,
    marcar_salida,
    menciones_de_lugar,
    version_siguiente,
)
from plomo.parecido import ZONA_SIRIO, Vara  # noqa: E402
from plomo.pool import por_id  # noqa: E402

DATA = RAIZ / "data"
REGISTRO = DATA / "opciones_ofrecidas.json"
GENEROS_PEAK = {"Progressive House", "Melodic House & Techno", "Melodic House", "Prog-House"}


def leer(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def escribir(p: Path, d: dict) -> None:
    """Respeta la sangria que ya tenia el archivo (el 168 usa 1, el 169 usa 2)."""
    segunda = p.read_text(encoding="utf-8").split("\n", 2)[1]
    sangria = len(segunda) - len(segunda.lstrip(" ")) or 1
    p.write_bytes((json.dumps(d, ensure_ascii=False, indent=sangria) + "\n").encode("utf-8"))


def ids_de(tracks: list[dict]) -> list[str]:
    return [str(t["content_id"]) for t in tracks]


def reemplazar(tracks: list[dict], sale: str, nuevo: dict) -> tuple[list[dict], int]:
    """Lista nueva con el tema cambiado, y cuantas veces estaba."""
    n = sum(str(t["content_id"]) == sale for t in tracks)
    return [dict(nuevo) if str(t["content_id"]) == sale else t for t in tracks], n


def sacar(tracks: list[dict], sale: str) -> tuple[list[dict], int]:
    """Lista nueva sin el tema, y cuantas veces estaba."""
    n = sum(str(t["content_id"]) == sale for t in tracks)
    return [t for t in tracks if str(t["content_id"]) != sale], n


def cambiar_lista(tracks: list[dict], sale: str, nuevo: dict | None) -> tuple[list[dict], int]:
    return reemplazar(tracks, sale, nuevo) if nuevo else sacar(tracks, sale)


def ofrecido(registro: dict, set_: str, lugar: int, cid: str) -> dict | None:
    for o in registro.get("ofrecidos", []):
        if o["set"] == set_ and o["lugar"] == lugar and o["content_id"] == cid:
            return o
    return None


def aviso_de_oferta(registro: dict, set_: str, lugar: int, entra: str, eligio: bool) -> str | None:
    """Ofrecido y no elegido es aviso, salvo que el DJ lo este eligiendo ahora de esas Opciones:
    sin esto, el camino normal (eligio uno de la lista) daba una falsa alarma en cada corrida."""
    o = None if eligio else ofrecido(registro, set_, lugar, entra)
    if o and not o["elegido"]:
        return (f"ya se le ofrecio para el #{lugar} ({o.get('version')}, {o.get('fecha')}) y no lo eligio"
                " (si lo eligio ahora de Opciones: --eligio)")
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


def chequear(set_: str, lugar: int, ids: list[str], entra: str, pool: dict, generos: set[str],
             eligio: bool = False) -> list[str]:
    """Los avisos sobre el que entra. Lista vacia = nada que objetar."""
    from plomo import tocados, usados
    p, avisos = pool[entra], []
    if p.get("genre") not in generos:
        avisos.append(f"genero '{p.get('genre')}' fuera de {sorted(generos)}")
    if aviso := aviso_de_oferta(leer(REGISTRO), set_, lugar, entra, eligio):
        avisos.append(aviso)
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


def pase_nuevo(ids: list[str], lugar: int, pool: dict) -> None:
    """Al sacar, el anterior pasa directo al siguiente. Va como dato y no como aviso: la distancia
    por stems no predice su oido (Empathy > Shimo mide 1.09 y 'sonaba bien esa transicion')."""
    if lugar < 2 or lugar > len(ids):
        print("  quedaba en una punta del set: no hay pase nuevo")
        return
    de, a = ids[lugar - 2], ids[lugar - 1]
    nombre = f"{pool.get(de, {}).get('title', de)} > {pool.get(a, {}).get('title', a)}"
    vara = Vara.cargar()
    d = vara.entra(de, a)
    if d is None:
        falta = "final" if de not in vara.final else "cuerpo"
        print(f"  pase nuevo {nombre}: sin medir (python scripts/stems_desc.py {falta} {de if falta == 'final' else a})")
    else:
        print(f"  pase nuevo {nombre}: {d:.2f} (dato; In The Ocean 0.48 'muy bien', Sirio 1.18 'nada que ver')")


def juez(n: str, ids: list[str], pool: dict) -> list[str]:
    """El juez v2 informa, no bloquea: da el dato del set y, si no es OK, al lado como dan los que
    el DJ toco y le gustan (150, 159, 168 v24). FUERA es fuera de los pros Y de lo que toca. Las
    referencias se cargan una vez por corrida y los tres controles cuestan milisegundos."""
    keys = [camelot(pool[i].get("key")) for i in ids]
    if None in keys:
        sin = [i for i, k in zip(ids, keys) if k is None]
        print(f"  juez: sin key en {sin}, no se juzga")
        return [f"set {n}: juez sin correr (sin key: {', '.join(sin)})"]
    v = juzgar(keys, [float(pool[i]["bpm"]) for i in ids])
    print(f"  juez: {resumen(v)}")
    if v.ok:
        return []
    controles = "; ".join(f"{c} {x.texto}" for c, x in juzgar_controles().items())
    print(f"         para comparar: {controles}")
    return [f"set {n}: juez {v.texto} (dato, no bloquea; para comparar: {controles})"]


def renumerar_set(receta: dict, registro: dict, set_: str, tracks_nuevos: list[dict], sale: str,
                  entra: str | None, motivo: str, eligio: bool) -> tuple[dict, dict, list[str]]:
    """La receta con los tracks nuevos y sus lugares corridos, el registro de ofertas corrido, y que
    cambio. Cambiar y sacar pasan por el mismo camino (plomo.lugares) para que la cuenta sea una."""
    viejo, nuevo = ids_de(receta["tracks"]), ids_de(tracks_nuevos)
    mapa = mapa_lugares(viejo, nuevo, {sale: entra} if entra else {})
    version = version_siguiente(receta.get("_nota"))
    receta_nueva, notas = {**receta, "tracks": tracks_nuevos}, []
    if receta.get("_opciones"):
        opciones, hechas = correr_opciones(receta["_opciones"], mapa, lugares_cambiados(viejo, nuevo, mapa))
        receta_nueva["_opciones"] = opciones
        notas += [f"_opciones {x}" for x in hechas]
    registro, hechas = correr_ofertas(registro, set_, mapa, version, motivo)
    notas += [f"ofrecido {x}" for x in hechas]
    registro, k = marcar_salida(registro, set_, sale, version, motivo)
    if k:
        notas.append(f"ofrecido: el que sale habia sido elegido; queda con _salio_{version}")
    if entra:
        lugar = nuevo.index(entra) + 1
        nota = (f"lo eligio de Opciones; entro en la {version} con cambiar_tema" if eligio else
                f"entro en la {version} con cambiar_tema sin --eligio: no lo eligio de Opciones (ver los avisos)")
        registro, k = marcar_elegido(registro, set_, lugar, entra, version, nota)
        if k:
            notas.append(f"ofrecido: el que entra estaba ofrecido para el #{lugar}; queda elegido")
    return receta_nueva, registro, notas


def cambiar_en_arbol(arbol: dict, sale: str, nuevo: dict | None) -> tuple[dict, list[str], list[str]]:
    """El arbol con el tema cambiado o sacado en cada rama que lo tiene y los caminos corridos."""
    ramas, notas, avisos = [], [], []
    caminos = arbol.get("caminos", {})
    reemplazos = {sale: nuevo["content_id"]} if nuevo else {}
    for r in arbol["ramas"]:
        tracks, veces = cambiar_lista(r["tracks"], sale, nuevo)
        if veces:
            viejo, ids = ids_de(r["tracks"]), ids_de(tracks)
            corridos, av = correr_caminos(caminos, r["clave"], mapa_lugares(viejo, ids, reemplazos), len(ids))
            movidos = [k for k in caminos if corridos[k] != caminos[k]]
            caminos, avisos = corridos, avisos + av
            notas.append(f"rama {r['clave']} ({r.get('lista', '')}): {'cambia' if nuevo else 'sale'} el "
                         f"{viejo.index(sale) + 1} de {len(viejo)}"
                         + (f"; caminos corridos: {', '.join(movidos)}" if movidos else ""))
        ramas.append({**r, "tracks": tracks})
    if not notas:
        notas.append("no esta en ninguna rama")
    puentes = [x for x in arbol.get("puentes", []) if sale in (x.get("sale"), x.get("entra"))]
    if puentes:
        avisos.append(f"{len(puentes)} puente(s) pasan por el que sale; rehacerlos a mano")
    nuevo_arbol = {**arbol, "ramas": ramas}
    if "caminos" in arbol:
        nuevo_arbol["caminos"] = caminos
    return nuevo_arbol, notas, avisos


def procesar_set(n: str, a: argparse.Namespace, nuevo: dict | None, pool: dict, registro: dict,
                 motivo: str) -> tuple[Path, dict, dict, list[str], int]:
    p = DATA / "set_targets" / f"set_{n}.json"
    d = leer(p)
    tracks, veces = cambiar_lista(d["tracks"], a.sale, nuevo)
    if veces != 1:
        sys.exit(f"set {n}: el que sale aparece {veces} veces (tiene que ser 1)")
    viejo = ids_de(d["tracks"])
    if a.entra and a.entra in viejo:
        # Quedaria dos veces y los lugares ya no se podrian seguir (plomo.lugares corta con repetidos).
        sys.exit(f"set {n}: el que entra ya esta en el set (#{viejo.index(a.entra) + 1})")
    lugar, ids = viejo.index(a.sale) + 1, ids_de(tracks)
    print(f"\nset {n}, #{lugar}{'' if a.entra else ' sale sin reemplazo'} ({len(viejo)} -> {len(ids)} temas):")
    if a.entra:
        generos = set(a.generos or GENEROS_PEAK)
        avisos = [f"set {n}: {x}" for x in chequear(n, lugar, ids, a.entra, pool, generos, a.eligio)]
    else:
        avisos = []
        pase_nuevo(ids, lugar, pool)
    avisos += juez(n, ids, pool)
    receta, registro, notas = renumerar_set(d, registro, n, tracks, a.sale, a.entra, motivo, a.eligio)
    for x in notas:
        print(f"  {x}")
    return p, receta, registro, avisos, lugar


def procesar_arbol(nombre: str, sale: str, nuevo: dict | None) -> tuple[Path, dict, list[str]]:
    p = DATA / "arboles" / f"{nombre}.json"
    arbol, notas, avisos = cambiar_en_arbol(leer(p), sale, nuevo)
    print(f"\narbol {nombre}:")
    for x in notas:
        print(f"  {x}")
    print(f"  despues de escribir: python scripts/build_arbol.py {nombre}  (sin --escribir: chequea los caminos)")
    return p, arbol, [f"arbol {nombre}: {x}" for x in avisos]


def nombran_al_que_sale(cambios: list[tuple[Path, dict]], titulo: str) -> list[str]:
    """Textos a corregir a mano. El registro de ofertas no cuenta: sus notas son historia, y las
    que acaba de dejar este comando ('sale X') nombran al que sale a proposito."""
    return [f"{p.name}: {', '.join(m)}" for p, d in cambios if p != REGISTRO and (m := menciones(d, titulo))]


def textos_con_lugar(d: dict, lugar: int, y_nombra: str | None = None) -> list[str]:
    """Donde un texto nombra un #N que se corrio, agrupado por campo (el pool tiene muchos)."""
    return sorted({".".join(r.split(".")[:2]) for r in menciones_de_lugar(d, lugar, y_nombra=y_nombra)})


def verificar(cambios: list[tuple[Path, dict]]) -> None:
    """Toda escritura se relee: un "escrito" sin mirar el archivo no prueba nada."""
    malos = [p.name for p, d in cambios if leer(p) != d]
    if malos:
        sys.exit(f"RELEIDO DISTINTO de lo que se quiso escribir: {', '.join(malos)}")
    print(f"verificado: {len(cambios)} archivo(s) releidos, iguales a lo escrito")


def argumentos() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("set")
    ap.add_argument("--sale", required=True)
    ap.add_argument("--entra", help="el que entra en su lugar; sin --entra, el que sale se saca sin reemplazo")
    ap.add_argument("--eligio", action="store_true", help="el DJ eligio el que entra de las Opciones de ese lugar")
    ap.add_argument("--tambien", nargs="*", default=[], help="otros sets que comparten el tema (ej. 169)")
    ap.add_argument("--arbol", help="arbol que lo lleva en sus ramas (ej. navidad)")
    ap.add_argument("--generos", nargs="*", help="generos aceptados (por defecto, los de peak time)")
    ap.add_argument("--escribir", action="store_true")
    a = ap.parse_args()
    if a.eligio and not a.entra:
        ap.error("--eligio va con --entra")
    return a


def main() -> None:
    a = argumentos()
    pool = por_id(DATA)   # con los E:? (data/pool_sin_energia.json)
    if a.entra and a.entra not in pool:
        sys.exit(f"{a.entra} no esta en data/pool.json ni en pool_sin_energia.json (correr scripts/dump_pool.py)")
    titulo_sale = pool[a.sale]["title"].split(" (")[0].strip() if a.sale in pool else a.sale
    nuevo = None
    if a.entra:
        e = pool[a.entra]
        nuevo = {"artist": e["artist"].strip(), "title": e["title"].strip(), "content_id": a.entra}
        motivo = f"{titulo_sale} -> {nuevo['title'].split(' (')[0]}"
        print(f"sale {titulo_sale} | entra {nuevo['artist']} - {nuevo['title']} "
              f"({e['key']}, E{e.get('energy') if e.get('energy') is not None else '?'}, {e.get('genre')})")
    else:
        motivo = f"sale {titulo_sale}"
        print(f"sale {titulo_sale}, sin reemplazo")

    registro_original = leer(REGISTRO)
    registro, cambios, avisos, con_numero = registro_original, [], [], []
    lugar_principal = None
    for n in [a.set] + a.tambien:
        p, receta, registro, av, lugar = procesar_set(n, a, nuevo, pool, registro, motivo)
        cambios.append((p, receta))
        avisos += av
        con_numero += [f"{p.name}: {', '.join(t)}"] if (t := textos_con_lugar(receta, lugar)) else []
        if lugar_principal is None:
            lugar_principal = lugar  # el primero es el set principal
    if a.arbol:
        p, arbol, av = procesar_arbol(a.arbol, a.sale, nuevo)
        cambios.append((p, arbol))
        avisos += av
        # El arbol mezcla dos sets: solo cuentan los textos que nombran al set que cambia.
        con_numero += [f"{p.name}: {', '.join(t)}"] if (t := textos_con_lugar(arbol, lugar_principal, a.set)) else []
    if registro != registro_original:
        cambios.append((REGISTRO, registro))

    print("\nnombran al que sale (a mano):", "; ".join(nombran_al_que_sale(cambios, titulo_sale)) or "nadie")
    if not a.entra:
        # Al sacar se corren los numeros; un texto con #N puede hablar del orden viejo o de otra version.
        print("textos con un #N que se corrio (revisar a mano):", "; ".join(con_numero) or "ninguno")
    print("\nAVISOS:" if avisos else "\nsin avisos")
    for x in avisos:
        print("  -", x)
    if a.escribir:
        for p, d in cambios:
            escribir(p, d)
        print(f"\nescrito: {', '.join(p.name for p, _ in cambios)}")
        verificar(cambios)
    else:
        print("\n(sin --escribir no se toco nada)")


if __name__ == "__main__":
    main()
