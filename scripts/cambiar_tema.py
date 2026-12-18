"""
Cambia, saca o agrega un tema en un set y en todo lo que lo comparte (otro set, el arbol), y antes de
escribir corre los chequeos que el revisor venia haciendo a mano.

Uso:
  python scripts/cambiar_tema.py 168 --sale 206444696 --entra 258437382 --tambien 169 --arbol navidad
  python scripts/cambiar_tema.py 168 --sale 206444696 --entra 258437382 --eligio --escribir
  python scripts/cambiar_tema.py 168 --sale 258437382 --tambien 169 --arbol navidad      # sacar, sin --entra
  python scripts/cambiar_tema.py 168 --agrega 200451700 --en 12 --arbol navidad          # agregar, sin sacar

--eligio: el DJ eligio el que entra de la lista de Opciones de ese lugar (no avisa que ya se le
ofrecio, y la oferta queda elegida diciendo eso).

--agrega B --en P: B pasa a ser el #P del set y no sale nadie; los de despues bajan un numero. En los
sets de --tambien y en las ramas del arbol entra entre los mismos dos temas (el #P-1 y el #P de
antes), no en el mismo numero. Si un set de --tambien no los tiene seguidos, corta. En el arbol
avisa si el agregado cae justo en un salto entre ramas (va a mano) o si un camino queda pasando
dos veces por B (en la v22 Magma entro en 3B y 2A ya abria con Magma: el camino se rehizo con un
puente). El 17/12 Magma, Crisopea y Lost in My Head se agregaron a mano.

Chequeos del que entra (los que frenaron la v18 y la v21 el 16/12, cada uno una vuelta entera):
  - genero: nada afro ni organic en peak time ("no quiero nada afro"; Sun Will Rise era Afro House)
  - ya ofrecido para ese lugar y no elegido (data/opciones_ofrecidas.json); al agregar, como dato
  - lo que el DJ dijo de ese tema (data/energia_percibida.json)
  - como dato, si estuvo en un set que toco (150 o 159) y cuanto lo toco (plomo.tocados); repetir no es problema
  - corte por bombo: aviso solo si entra en un tramo que el DJ marco (`_tramo_sin_breakdown` de la
    receta, por content_id). En el resto es un dato: los pros pasan 16 compases sin bombo en el 89%
    de sus temas y el DJ en el 93%; el tope es lo que el DJ pidio para un tramo ("no haya breackdown
    tan largos", 168, 2026-12-15, de In The Ocean a Mesopotamia)
  - parecido por stems: entra desde como TERMINA el anterior, y sale hacia el siguiente
  - el juez de los pros en cada set que cambia
Al sacar: el pase nuevo (el anterior contra el siguiente) como dato, y el juez de los pros.

Los lugares guardados como numero se corren con plomo.lugares, para cambiar, sacar y agregar:
_opciones de cada receta, el `lugar` de data/opciones_ofrecidas.json y los indices de los caminos
del arbol. Antes se corrian a mano y en la v24 del 168 Plasma quedo en el lugar equivocado. La
oferta del que entra queda elegida; la del que sale, con _salio_<version>; la del agregado, con
_agregado_<version> (y sale de _opciones: ya esta en el set).

Sin --escribir no toca nada. Las notas en texto (_nota, como_se_lee, pendiente) quedan a mano: el
comando dice donde se nombra al que sale y, al sacar o agregar, que textos nombran un #N que se corrio.

Despues de --escribir lista los pases que no tienen render (sets, arbol y puentes; los cruces del
pool no) y los renderiza en segundo plano con scripts/renderizar_pases.py, de a uno, sin esperar.
--sin-render: solo los lista y dice el comando.
"""
import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

from plomo import corte_bombo  # noqa: E402
from plomo.juez_pros import camelot, juzgar, juzgar_controles, resumen  # noqa: E402
from plomo.lugares import (  # noqa: E402
    correr_caminos,
    correr_ofertas,
    correr_opciones,
    donde_agregar,
    en_tramo,
    lugares_cambiados,
    mapa_lugares,
    marcar_agregado,
    marcar_elegido,
    marcar_salida,
    menciones_de_lugar,
    repetidos_en_caminos,
    sacar_de_opciones,
    tramos_marcados,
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


def agregar(tracks: list[dict], nuevo: dict, i: int) -> list[dict]:
    """Lista nueva con `nuevo` en el indice `i` (desde 0)."""
    return [*tracks[:i], dict(nuevo), *tracks[i:]]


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


def ofertas_del_tema(registro: dict, set_: str, cid: str) -> list[str]:
    """Donde se le ofrecio un tema en ese set (dato al agregar: se ofrecio para reemplazar a otro)."""
    return [f"#{o.get('lugar')} ({o.get('version')}, {'elegido' if o.get('elegido') else 'no elegido'})"
            for o in registro.get("ofrecidos", []) if o.get("set") == set_ and str(o.get("content_id")) == cid]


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


def breakdown(receta: dict | None, ids: list[str], entra: str, bd: dict | None) -> tuple[list[str], str]:
    """(avisos, dato) del corte por bombo del que entra.

    Aviso solo si entra en un tramo que el DJ marco en la receta (`_tramo_sin_breakdown`) y su corte
    pasa el tope de ese tramo, o si un tramo marcado ya no se puede ubicar. Afuera es un dato: los
    pros pasan 16 compases sin bombo en el 89% de sus temas (y el DJ en el 93%)."""
    medir = ("python -c \"import sys;sys.path.insert(0,'src');from plomo import corte_bombo as c;"
             f"c.medir_y_guardar(['{entra}'])\"")
    avisos = []
    for t in tramos_marcados(receta or {}):
        nombre = f"de {t.get('despues_de_titulo', t.get('despues_de'))} a {t.get('antes_de_titulo', t.get('antes_de'))}"
        dentro = en_tramo(t, ids, entra)
        if dentro is None:
            avisos.append(f"el tramo sin breakdowns largos ({nombre}) no se puede ubicar: un borde ya no esta "
                          "en el set; corregir _tramo_sin_breakdown a mano")
            continue
        if not dentro:
            continue
        tope = int(t.get("tope", corte_bombo.TOPE_USADO))
        if bd is None:
            avisos.append(f"corte por bombo sin medir, y entra en el tramo {nombre} (tope {tope}): {medir}")
        elif bd["max"] > tope:
            avisos.append(f"corte por bombo de {bd['max']} compases, y entra en el tramo {nombre} que el DJ pidio "
                          f"sin breakdowns largos ({t.get('fecha', '?')}; tope {tope})")
        return avisos, f"corte por bombo: {'sin medir' if bd is None else bd['max']} (en el tramo {nombre}, tope {tope})"
    if bd is None:
        return avisos, f"corte por bombo: sin medir (dato; para medirlo: {medir})"
    return avisos, f"corte por bombo: {bd['max']} compases (dato: fuera de un tramo marcado por el DJ)"


def chequear(set_: str, lugar: int, ids: list[str], entra: str, pool: dict, generos: set[str],
             eligio: bool = False, *, receta: dict | None = None, agrega: bool = False) -> list[str]:
    """Los avisos sobre el que entra. Lista vacia = nada que objetar."""
    from plomo import tocados, usados
    p, avisos = pool[entra], []
    if p.get("genre") not in generos:
        avisos.append(f"genero '{p.get('genre')}' fuera de {sorted(generos)}")
    if agrega:
        # El lugar es nuevo: lo que se le ofrecio fue para reemplazar a otro, y agregarlo lo pidio el DJ.
        donde = ofertas_del_tema(leer(REGISTRO), set_, entra)
        print(f"  ofrecido en el {set_}: {', '.join(donde) or 'nunca'}")
    elif aviso := aviso_de_oferta(leer(REGISTRO), set_, lugar, entra, eligio):
        avisos.append(aviso)
    dijo = leer(DATA / "energia_percibida.json").get(entra)
    if dijo:
        print("  lo que dijo el DJ: " + " | ".join(f"{k}: {v}" for k, v in dijo.items() if k.startswith(("nota", "veto", "_no"))))
    u = usados.buscar(p["artist"], p["title"])
    # Repetir no es problema: "son diferentes publicos asique puedo tocar cualquier cosa" (el DJ, 2026-12-17).
    # Queda como dato si estuvo en un set que toco (150 o 159), no como aviso.
    tocado = usados.en_sets_tocados(u["misma"]) + [f"{n} (otra version)" for n in usados.en_sets_tocados(u["otra_version"])]
    print(f"  sets tocados: {', '.join(tocado) or 'ninguno'} | CDJ: {tocados.etiqueta(p['title'])}")
    av, dato = breakdown(receta, ids, entra, corte_bombo.leer().get(entra))
    print(f"  {dato}")
    avisos += av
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


def renumerar_set(receta: dict, registro: dict, set_: str, tracks_nuevos: list[dict], sale: str | None,
                  entra: str | None, motivo: str, eligio: bool,
                  agrega: str | None = None) -> tuple[dict, dict, list[str]]:
    """La receta con los tracks nuevos y sus lugares corridos, el registro de ofertas corrido, y que
    cambio. Cambiar, sacar y agregar pasan por el mismo camino (plomo.lugares) para que la cuenta
    sea una."""
    viejo, nuevo = ids_de(receta["tracks"]), ids_de(tracks_nuevos)
    mapa = mapa_lugares(viejo, nuevo, {sale: entra} if sale and entra else {})
    version = version_siguiente(receta.get("_nota"))
    receta_nueva, notas = {**receta, "tracks": tracks_nuevos}, []
    if receta.get("_opciones"):
        opciones, hechas = correr_opciones(receta["_opciones"], mapa, lugares_cambiados(viejo, nuevo, mapa))
        if agrega:
            opciones, mas = sacar_de_opciones(opciones, agrega)
            hechas += mas
        receta_nueva["_opciones"] = opciones
        notas += [f"_opciones {x}" for x in hechas]
    registro, hechas = correr_ofertas(registro, set_, mapa, version, motivo)
    notas += [f"ofrecido {x}" for x in hechas]
    if sale:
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
    if agrega:
        lugar = nuevo.index(agrega) + 1
        texto = f"entro de #{lugar} en la {version} como agregado, sin sacar a nadie (cambiar_tema)"
        registro, k = marcar_agregado(registro, set_, agrega, version, texto)
        if k:
            notas.append(f"ofrecido: el agregado tenia {k} oferta(s) en este set; quedan con _agregado_{version}")
    return receta_nueva, registro, notas


def _correr_rama(caminos: dict, rama: dict, tracks: list[dict], reemplazos: dict) -> tuple[dict, list[str], list[str]]:
    """Los caminos con los indices de esa rama corridos, cuales se movieron y los avisos."""
    viejo, ids = ids_de(rama["tracks"]), ids_de(tracks)
    corridos, avisos = correr_caminos(caminos, rama["clave"], mapa_lugares(viejo, ids, reemplazos), len(ids))
    return corridos, [k for k in caminos if corridos[k] != caminos[k]], avisos


def _arbol_con(arbol: dict, ramas: list[dict], caminos: dict) -> dict:
    nuevo = {**arbol, "ramas": ramas}
    if "caminos" in arbol:
        nuevo["caminos"] = caminos
    return nuevo


def cambiar_en_arbol(arbol: dict, sale: str, nuevo: dict | None) -> tuple[dict, list[str], list[str]]:
    """El arbol con el tema cambiado o sacado en cada rama que lo tiene y los caminos corridos."""
    ramas, notas, avisos = [], [], []
    caminos = arbol.get("caminos", {})
    reemplazos = {sale: nuevo["content_id"]} if nuevo else {}
    for r in arbol["ramas"]:
        tracks, veces = cambiar_lista(r["tracks"], sale, nuevo)
        if veces:
            viejo = ids_de(r["tracks"])
            caminos, movidos, av = _correr_rama(caminos, r, tracks, reemplazos)
            avisos += av
            notas.append(f"rama {r['clave']} ({r.get('lista', '')}): {'cambia' if nuevo else 'sale'} el "
                         f"{viejo.index(sale) + 1} de {len(viejo)}"
                         + (f"; caminos corridos: {', '.join(movidos)}" if movidos else ""))
        ramas.append({**r, "tracks": tracks})
    if not notas:
        notas.append("no esta en ninguna rama")
    puentes = [x for x in arbol.get("puentes", []) if sale in (x.get("sale"), x.get("entra"))]
    if puentes:
        avisos.append(f"{len(puentes)} puente(s) pasan por el que sale; rehacerlos a mano")
    return _arbol_con(arbol, ramas, caminos), notas, avisos


def _salto_entre_ramas(arbol: dict, antes: str, despues: str) -> str | None:
    """'2B > 3B' si `antes` cierra una rama y `despues` abre otra."""
    cierran = [r["clave"] for r in arbol["ramas"] if r["tracks"] and str(r["tracks"][-1]["content_id"]) == antes]
    abren = [r["clave"] for r in arbol["ramas"] if r["tracks"] and str(r["tracks"][0]["content_id"]) == despues]
    return f"{'/'.join(cierran)} > {'/'.join(abren)}" if cierran and abren else None


def agregar_en_arbol(arbol: dict, nuevo: dict, antes: str | None, despues: str | None,
                     titulo: str = "") -> tuple[dict, list[str], list[str]]:
    """El arbol con `nuevo` agregado entre `antes` y `despues` en cada rama que los tiene seguidos,
    y los caminos corridos. Un tema agregado en el borde de un tramo queda afuera del tramo
    (plomo.lugares.correr_caminos)."""
    cid, titulo = str(nuevo["content_id"]), titulo or str(nuevo["content_id"])
    ramas, notas, avisos = [], [], []
    caminos = arbol.get("caminos", {})
    for r in arbol["ramas"]:
        i = donde_agregar(ids_de(r["tracks"]), antes, despues) if antes and despues else None
        if i is None or cid in ids_de(r["tracks"]):
            if i is not None:
                avisos.append(f"rama {r['clave']}: ya tiene a {titulo}; no se agrega otra vez")
            ramas.append(r)
            continue
        tracks = agregar(r["tracks"], nuevo, i)
        caminos, movidos, av = _correr_rama(caminos, r, tracks, {})
        avisos += av
        notas.append(f"rama {r['clave']} ({r.get('lista', '')}): entra de {i + 1} de {len(tracks)}"
                     + (f"; caminos corridos: {', '.join(movidos)}" if movidos else ""))
        ramas.append({**r, "tracks": tracks})
    if not notas:
        salto = _salto_entre_ramas(arbol, antes, despues) if antes and despues else None
        if salto:
            avisos.append(f"{titulo} cae en el salto de rama {salto}: agregarlo a mano en la rama que corresponda")
        elif not (antes and despues):
            avisos.append(f"{titulo} entra en una punta del set: en el arbol va a mano")
        else:
            notas.append("ninguna rama tiene esos dos temas seguidos: el arbol no cambia")
    nuevo_arbol = _arbol_con(arbol, ramas, caminos)
    for camino, dobles in repetidos_en_caminos(nuevo_arbol).items():
        if cid in dobles:
            avisos.append(f"camino {camino} pasa dos veces por {titulo}: rehacerlo a mano (en la v22, con un "
                          "puente que lo saltea)")
    return nuevo_arbol, notas, avisos


def aplicar_al_set(n: str, d: dict, a: argparse.Namespace, nuevo: dict | None,
                   anclas: tuple[str | None, str | None] | None) -> tuple[list[dict], int]:
    """Los tracks nuevos del set y el lugar (desde 1) del cambio. Corta si no se puede."""
    viejo = ids_de(d["tracks"])
    if a.agrega:
        if a.agrega in viejo:
            sys.exit(f"set {n}: el que se agrega ya esta en el set (#{viejo.index(a.agrega) + 1})")
        i = donde_agregar(viejo, *anclas)
        if i is None:
            sys.exit(f"set {n}: no tiene seguidos a los dos temas entre los que entra ({anclas[0]} > {anclas[1]}); "
                     f"agregarlo a mano o sacar --tambien {n}")
        return agregar(d["tracks"], nuevo, i), i + 1
    tracks, veces = cambiar_lista(d["tracks"], a.sale, nuevo)
    if veces != 1:
        sys.exit(f"set {n}: el que sale aparece {veces} veces (tiene que ser 1)")
    if a.entra and a.entra in viejo:
        # Quedaria dos veces y los lugares ya no se podrian seguir (plomo.lugares corta con repetidos).
        sys.exit(f"set {n}: el que entra ya esta en el set (#{viejo.index(a.entra) + 1})")
    return tracks, viejo.index(a.sale) + 1


def procesar_set(n: str, a: argparse.Namespace, nuevo: dict | None, pool: dict, registro: dict,
                 motivo: str, anclas: tuple[str | None, str | None] | None = None
                 ) -> tuple[Path, dict, dict, list[str], int]:
    p = DATA / "set_targets" / f"set_{n}.json"
    d = leer(p)
    tracks, lugar = aplicar_al_set(n, d, a, nuevo, anclas)
    viejo, ids = ids_de(d["tracks"]), ids_de(tracks)
    que = " entra sin sacar a nadie" if a.agrega else ("" if a.entra else " sale sin reemplazo")
    print(f"\nset {n}, #{lugar}{que} ({len(viejo)} -> {len(ids)} temas):")
    entra = a.agrega or a.entra
    if entra:
        generos = set(a.generos or GENEROS_PEAK)
        avisos = [f"set {n}: {x}" for x in chequear(n, lugar, ids, entra, pool, generos, a.eligio,
                                                    receta=d, agrega=bool(a.agrega))]
    else:
        avisos = []
        pase_nuevo(ids, lugar, pool)
    avisos += juez(n, ids, pool)
    receta, registro, notas = renumerar_set(d, registro, n, tracks, a.sale, a.entra, motivo, a.eligio,
                                            agrega=a.agrega)
    for x in notas:
        print(f"  {x}")
    return p, receta, registro, avisos, lugar


def procesar_arbol(nombre: str, sale: str | None, nuevo: dict | None,
                   anclas: tuple[str | None, str | None] | None = None) -> tuple[Path, dict, list[str]]:
    p = DATA / "arboles" / f"{nombre}.json"
    if anclas is not None:
        arbol, notas, avisos = agregar_en_arbol(leer(p), nuevo, *anclas, titulo=nuevo.get("title", ""))
    else:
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


def pases_sin_render(sets: list[str], arbol: str | None, lanzar: bool) -> None:
    """Los pases que quedaron sin render (sets, arbol, puentes) y, si `lanzar`, su render en segundo
    plano, de a uno (scripts/renderizar_pases.py). No espera: el comando termina enseguida."""
    if DATA.resolve() != (RAIZ / "data").resolve():
        print("\n(datos de prueba fuera de data/: no se calculan ni se lanzan pases)")
        return
    import renderizar_pases as RP
    a_mano = "python scripts/renderizar_pases.py " + " ".join(sets) + (f" --arbol {arbol}" if arbol else "")
    try:
        tiras, nombres = RP.pendientes(sets, arbol)
    except (OSError, ValueError, KeyError, SystemExit) as err:
        print(f"\npases sin render: no se pudieron calcular ({err}). A mano: {a_mano} --dry")
        return
    listas = [t for t in tiras if not RP.sin_importar(t)]
    print(f"\npases sin render: {sum(len(t.pares) for t in tiras)}")
    for t in tiras:
        print(f"  {' > '.join(nombres.get(c, c) for c in t.ids)}  [{t.contexto}, {t.tempo:g} BPM]"
              + ("  SIN IMPORTAR: no se renderiza" if RP.sin_importar(t) else ""))
    if not listas:
        return
    if not lanzar:
        print(f"para renderizarlos: {a_mano}")
        return
    try:
        pid = RP.lanzar_en_fondo(sets, arbol)
    except OSError as err:
        print(f"no se pudieron lanzar en segundo plano ({err}). A mano: {a_mano}")
        return
    print(f"renderizando en segundo plano, de a uno (pid {pid}); la salida va a {RP.LOG}. Al terminar quedan en "
          "data/medidas/pases.json y los WAV se borran; revisar_set.py lo confirma.")


def argumentos() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("set")
    ap.add_argument("--sale", help="el que sale (con --entra lo reemplaza; sin --entra sale sin reemplazo)")
    ap.add_argument("--entra", help="el que entra en su lugar; sin --entra, el que sale se saca sin reemplazo")
    ap.add_argument("--eligio", action="store_true", help="el DJ eligio el que entra de las Opciones de ese lugar")
    ap.add_argument("--agrega", help="el que entra sin sacar a nadie (con --en)")
    ap.add_argument("--en", type=int, help="el lugar (desde 1) que pasa a ocupar el agregado en el set")
    ap.add_argument("--tambien", nargs="*", default=[], help="otros sets que comparten el tema (ej. 169)")
    ap.add_argument("--arbol", help="arbol que lo lleva en sus ramas (ej. navidad)")
    ap.add_argument("--generos", nargs="*", help="generos aceptados (por defecto, los de peak time)")
    ap.add_argument("--escribir", action="store_true")
    ap.add_argument("--sin-render", action="store_true",
                    help="despues de --escribir, lista los pases sin render pero no los lanza")
    a = ap.parse_args()
    if bool(a.sale) == bool(a.agrega):
        ap.error("va --sale (cambiar o sacar) o --agrega con --en (agregar), uno de los dos")
    if a.agrega and a.en is None:
        ap.error("--agrega va con --en (el lugar que pasa a ocupar)")
    if a.en is not None and not a.agrega:
        ap.error("--en va con --agrega")
    if a.agrega and (a.entra or a.eligio):
        ap.error("--agrega no lleva --entra ni --eligio: no reemplaza a nadie")
    if a.eligio and not a.entra:
        ap.error("--eligio va con --entra")
    return a


def anclas_de(set_: str, en: int) -> tuple[str | None, str | None]:
    """Los dos temas entre los que entra el agregado (None = principio o final del set)."""
    ids = ids_de(leer(DATA / "set_targets" / f"set_{set_}.json")["tracks"])
    if not 1 <= en <= len(ids) + 1:
        sys.exit(f"--en {en} fuera del set {set_} (va de 1 a {len(ids) + 1})")
    return (ids[en - 2] if en > 1 else None), (ids[en - 1] if en <= len(ids) else None)


def _presentar(a: argparse.Namespace, pool: dict,
               anclas: tuple[str | None, str | None] | None) -> tuple[dict | None, str, str]:
    """El tema que entra (o None), el motivo para las notas y el titulo del que sale."""
    def titulo(cid: str) -> str:
        return pool[cid]["title"].split(" (")[0].strip() if cid in pool else cid
    entra = a.agrega or a.entra
    if entra and entra not in pool:
        sys.exit(f"{entra} no esta en data/pool.json ni en pool_sin_energia.json (correr scripts/dump_pool.py)")
    nuevo = None
    if entra:
        e = pool[entra]
        nuevo = {"artist": e["artist"].strip(), "title": e["title"].strip(), "content_id": entra}
        datos = f"({e['key']}, E{e.get('energy') if e.get('energy') is not None else '?'}, {e.get('genre')})"
    if a.agrega:
        antes, despues = anclas
        print(f"entra {nuevo['artist']} - {nuevo['title']} {datos} de #{a.en}, entre "
              f"{titulo(antes) if antes else 'el principio'} y {titulo(despues) if despues else 'el final'}, "
              "sin sacar a nadie")
        return nuevo, f"entra {titulo(entra)} de #{a.en} (agregado)", ""
    if a.entra:
        print(f"sale {titulo(a.sale)} | entra {nuevo['artist']} - {nuevo['title']} {datos}")
        return nuevo, f"{titulo(a.sale)} -> {titulo(a.entra)}", titulo(a.sale)
    print(f"sale {titulo(a.sale)}, sin reemplazo")
    return None, f"sale {titulo(a.sale)}", titulo(a.sale)


def main() -> None:
    a = argumentos()
    pool = por_id(DATA)   # con los E:? (data/pool_sin_energia.json)
    anclas = anclas_de(a.set, a.en) if a.agrega else None
    nuevo, motivo, titulo_sale = _presentar(a, pool, anclas)

    registro_original = leer(REGISTRO)
    registro, cambios, avisos, con_numero = registro_original, [], [], []
    lugar_principal = None
    for n in [a.set] + a.tambien:
        p, receta, registro, av, lugar = procesar_set(n, a, nuevo, pool, registro, motivo, anclas)
        cambios.append((p, receta))
        avisos += av
        con_numero += [f"{p.name}: {', '.join(t)}"] if (t := textos_con_lugar(receta, lugar)) else []
        if lugar_principal is None:
            lugar_principal = lugar  # el primero es el set principal
    if a.arbol:
        p, arbol, av = procesar_arbol(a.arbol, a.sale, nuevo, anclas)
        cambios.append((p, arbol))
        avisos += av
        # El arbol mezcla dos sets: solo cuentan los textos que nombran al set que cambia.
        con_numero += [f"{p.name}: {', '.join(t)}"] if (t := textos_con_lugar(arbol, lugar_principal, a.set)) else []
    if registro != registro_original:
        cambios.append((REGISTRO, registro))

    if titulo_sale:
        print("\nnombran al que sale (a mano):", "; ".join(nombran_al_que_sale(cambios, titulo_sale)) or "nadie")
    if not a.entra:
        # Al sacar o agregar se corren los numeros; un texto con #N puede hablar del orden viejo o de otra version.
        print("textos con un #N que se corrio (revisar a mano):", "; ".join(con_numero) or "ninguno")
    print("\nAVISOS:" if avisos else "\nsin avisos")
    for x in avisos:
        print("  -", x)
    if a.escribir:
        for p, d in cambios:
            escribir(p, d)
        print(f"\nescrito: {', '.join(p.name for p, _ in cambios)}")
        verificar(cambios)
        pases_sin_render([a.set] + a.tambien, a.arbol, lanzar=not a.sin_render)
    else:
        print("\n(sin --escribir no se toco nada)")


if __name__ == "__main__":
    main()
