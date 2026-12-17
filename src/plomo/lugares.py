"""
Los lugares de un set guardados como numero (#N), y como se corren cuando entra o sale un tema.

Un numero de lugar aparece en `_opciones.lugares[].lugar` de cada receta, en el `lugar` de
data/opciones_ofrecidas.json, en los indices de los caminos de un arbol y en textos. Cuando entra
o sale un tema, todos los de despues cambian de numero. En la v22, v23 y v24 del 168 se corrieron
a mano y Plasma quedo en el lugar de Inferno cuando habia sido ofrecido por Metro (docs/BITACORA.md,
2026-12-17 (6)). Este modulo hace esa cuenta una sola vez y para todos.

La idea: un lugar es el de su ocupante. Si el tema sale sin reemplazo, el lugar deja de existir;
si se reemplaza 1 por 1, el lugar sigue (con otro tema, y lo que se ofrecio para el queda pasado);
si entra uno nuevo, los de despues bajan un numero. El que llama dice cuales fueron reemplazos:
con solo el orden viejo y el nuevo no se puede saber si un tema nuevo "ocupa" el lugar del que
salio o es un agregado, y adivinarlo es lo que salio mal a mano.

Todas las funciones son puras: devuelven copias nuevas y no tocan lo que reciben.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence

Mapa = dict[int, int | None]

# Campos de texto que son historia o palabras del DJ: un "#8" ahi habla del set de esa fecha y no
# se corrige nunca. _nota de la receta y pendiente del arbol se escriben de nuevo en cada version.
HISTORIALES = frozenset({"_nota", "pendiente", "textual"})
_NUMERO = re.compile(r"#(\d+)")
_VERSION = re.compile(r"\s*(v\d+)\b")


def _sin_repetidos(ids: Sequence[str], cual: str) -> None:
    repetidos = [c for c, k in Counter(ids).items() if k > 1]
    if repetidos:
        # Con un tema dos veces no se sabe de cual de los dos es cada lugar: se corta en vez de adivinar.
        raise ValueError(f"orden {cual}: tema repetido {repetidos}, los lugares no se pueden seguir")


def mapa_lugares(viejo: Sequence, nuevo: Sequence, reemplazos: Mapping | None = None) -> Mapa:
    """lugar viejo (desde 1) -> lugar nuevo, o None si el lugar ya no existe.

    `reemplazos` es {sale: entra} para los cambios 1 por 1: el lugar del que sale pasa a ser el del
    que entra. Un tema que falta en el nuevo y no esta en `reemplazos` salio sin reemplazo.
    """
    v, n = [str(x) for x in viejo], [str(x) for x in nuevo]
    _sin_repetidos(v, "viejo")
    _sin_repetidos(n, "nuevo")
    r = {str(k): str(x) for k, x in (reemplazos or {}).items()}
    donde = {cid: i for i, cid in enumerate(n, 1)}
    mapa = {i: donde.get(r.get(cid, cid)) for i, cid in enumerate(v, 1)}
    destinos = [x for x in mapa.values() if x is not None]
    if len(destinos) != len(set(destinos)):
        # Pasa si un reemplazo apunta a un tema que ya estaba en el set: dos lugares en uno.
        raise ValueError("dos lugares viejos caen en el mismo lugar nuevo: revisar los reemplazos")
    return mapa


def lugares_cambiados(viejo: Sequence, nuevo: Sequence, mapa: Mapa) -> frozenset[int]:
    """Lugares viejos que siguen existiendo pero con otro tema (los reemplazos)."""
    return frozenset(num for num, n in mapa.items() if n is not None and str(viejo[num - 1]) != str(nuevo[n - 1]))


def correr_opciones(opciones: dict | None, mapa: Mapa,
                    cambiados: frozenset[int] = frozenset()) -> tuple[dict | None, list[str]]:
    """`_opciones` de una receta con los lugares corridos, y lo que paso con cada uno.

    Sale de `_opciones` el lugar que ya no existe y el que cambio de tema: sus opciones eran para
    reemplazar a un tema que ya no esta, y opciones_spotify cortaria por "pasadas" si quedaran.
    """
    if not opciones:
        return opciones, []
    lugares, notas = [], []
    for lug in opciones.get("lugares", []):
        num, k = lug["lugar"], len(lug.get("ids", []))
        n = mapa.get(num, num)
        if n is None:
            notas.append(f"#{num}: el lugar ya no existe; salen sus {k} opciones de _opciones")
            continue
        if num in cambiados:
            notas.append(f"#{num}: el lugar cambio de tema; sus {k} opciones quedaron resueltas y salen de _opciones")
            continue
        if n != num:
            notas.append(f"#{num} -> #{n}")
        lugares.append({**lug, "lugar": n, "ids": list(lug.get("ids", []))})
    return {**opciones, "lugares": lugares}, notas


def _con_nota(o: dict, clave: str, texto: str) -> dict:
    """Agrega la nota sin pisar otra de la misma version (dos cambios en la misma vuelta)."""
    previa = o.get(clave)
    return {**o, clave: f"{previa} | {texto}" if previa else texto}


def correr_ofertas(registro: dict, set_: str, mapa: Mapa, version: str, motivo: str) -> tuple[dict, list[str]]:
    """opciones_ofrecidas con los lugares de `set_` corridos segun `mapa`.

    La movida lleva `_renumerado_<version>`. La de un lugar que desaparece queda con `lugar` None y
    `lugar_original`, como se hizo a mano con las 8 del #8 del 168 en la v24: asi no se confunde con
    el tema que hoy tiene ese numero.
    """
    ofrecidos, notas = [], []
    for o in registro.get("ofrecidos", []):
        num = o.get("lugar")
        if o.get("set") != set_ or num is None or num not in mapa or mapa[num] == num:
            ofrecidos.append(dict(o))
            continue
        n, quien = mapa[num], o.get("titulo") or o.get("content_id")
        if n is None:
            texto = (f"ofrecido para el #{num}; desde la {version} ese lugar no existe ({motivo}): "
                     f"'lugar' queda vacio para que no se confunda con el #{num} de hoy")
            ofrecidos.append(_con_nota({**o, "lugar": None, "lugar_original": num}, f"_lugar_{version}", texto))
            notas.append(f"{quien}: #{num} ya no existe (queda sin lugar)")
        else:
            texto = f"era el #{num}; desde la {version} es el #{n} ({motivo})"
            ofrecidos.append(_con_nota({**o, "lugar": n}, f"_renumerado_{version}", texto))
            notas.append(f"{quien}: #{num} -> #{n}")
    return {**registro, "ofrecidos": ofrecidos}, notas


def _marcar(registro: dict, elige, clave: str, texto: str, extra: dict) -> tuple[dict, int]:
    marcadas = 0
    ofrecidos = []
    for o in registro.get("ofrecidos", []):
        if elige(o):
            ofrecidos.append(_con_nota({**o, **extra}, clave, texto))
            marcadas += 1
        else:
            ofrecidos.append(dict(o))
    return ({**registro, "ofrecidos": ofrecidos}, marcadas) if marcadas else (registro, 0)


def marcar_elegido(registro: dict, set_: str, lugar: int, cid: str, version: str, nota: str) -> tuple[dict, int]:
    """La oferta de `cid` para ese lugar de ese set pasa a elegida. Devuelve cuantas marco."""
    def elige(o: dict) -> bool:
        return (o.get("set") == set_ and o.get("lugar") == lugar and str(o.get("content_id")) == str(cid)
                and not o.get("elegido"))
    return _marcar(registro, elige, f"_elegido_{version}", nota, {"elegido": True})


def marcar_salida(registro: dict, set_: str, cid: str, version: str, motivo: str) -> tuple[dict, int]:
    """Deja dicho en la oferta elegida de `cid` que salio del set (lo que a mano se llamo 'sacado')."""
    def elige(o: dict) -> bool:
        return o.get("set") == set_ and str(o.get("content_id")) == str(cid) and bool(o.get("elegido"))
    return _marcar(registro, elige, f"_salio_{version}", motivo, {})


def _correr_borde(b: int, mapa: Mapa, largo_nuevo: int) -> int:
    """Un borde de tramo (indice de slice, desde 0) pasa a apuntar al primer tema que sigue."""
    if b < 0:
        raise ValueError(f"borde negativo {b}: correrlo a mano")
    for i in range(b, len(mapa)):
        if mapa[i + 1] is not None:
            return mapa[i + 1] - 1
    return largo_nuevo


def correr_caminos(caminos: dict, clave: str, mapa: Mapa, largo_nuevo: int) -> tuple[dict, list[str]]:
    """Caminos de un arbol con los indices de la rama `clave` corridos.

    Un tramo es [rama], [rama, desde] o [rama, desde, hasta] (build_arbol.desplegar). Un borde que
    apuntaba al tema que salio pasa al siguiente. Avisa si un tramo queda vacio.
    """
    nuevos, avisos = {}, []
    for nombre, tramos in caminos.items():
        corridos = []
        for tr in tramos:
            if tr[0] != clave or len(tr) == 1:
                corridos.append(list(tr))
                continue
            nuevo = [tr[0]] + [_correr_borde(b, mapa, largo_nuevo) for b in tr[1:]]
            hasta = nuevo[2] if len(nuevo) > 2 else largo_nuevo
            if nuevo[1] >= hasta:
                avisos.append(f"camino {nombre}: el tramo de {clave} quedo vacio ({tr} -> {nuevo})")
            corridos.append(nuevo)
        nuevos[nombre] = corridos
    return nuevos, avisos


def _nombra_desde(texto: str, desde: int) -> bool:
    return any(int(x) >= desde for x in _NUMERO.findall(texto))


def menciones_de_lugar(d, desde: int, excluir: Iterable[str] = HISTORIALES, ruta: str = "",
                       y_nombra: str | None = None) -> list[str]:
    """Campos de texto (fuera de tracks) que nombran un lugar #N con N >= desde.

    No se corrigen solos: un "#8" puede hablar de la numeracion de otra version (el pool del 168
    sigue armado sobre la v21). Se listan para revisarlos a mano. Con `y_nombra` solo cuentan los
    textos que tambien nombran ese set: en el arbol, "165 #11-#16" habla del 165, que no cambio.
    """
    excluir = frozenset(excluir)
    del_set = re.compile(rf"(?<!\d){re.escape(y_nombra)}(?!\d)") if y_nombra else None
    out: list[str] = []
    if isinstance(d, dict):
        for k, v in d.items():
            if k == "tracks" or k in excluir:
                continue
            sub = f"{ruta}.{k}" if ruta else str(k)
            if del_set is None and _nombra_desde(str(k), desde):
                out.append(sub)
                continue
            out += menciones_de_lugar(v, desde, excluir, sub, y_nombra)
    elif isinstance(d, list):
        for i, v in enumerate(d):
            out += menciones_de_lugar(v, desde, excluir, f"{ruta}[{i}]", y_nombra)
    elif isinstance(d, str) and _nombra_desde(d, desde) and (del_set is None or del_set.search(d)):
        out.append(ruta)
    return out


def version_de(nota: str | None) -> str | None:
    """La version con la que arranca el _nota de una receta ('v24 (2026-12-17): ...')."""
    m = _VERSION.match(nota or "")
    return m.group(1) if m else None


def version_siguiente(nota: str | None) -> str:
    v = version_de(nota)
    return f"v{int(v[1:]) + 1}" if v else "v1"


def problemas_de_opciones(opciones: dict, ids: Sequence) -> list[str]:
    """Lo que esta mal en `_opciones` contra el orden de hoy del set, antes de publicarlas."""
    ids = [str(x) for x in ids]
    problemas, donde = [], {}
    for lug in opciones.get("lugares", []):
        num = lug.get("lugar")
        if num is None:
            problemas.append(f"un lugar sin numero (opciones {lug.get('ids')}): quedo de un tema que salio")
        elif not 1 <= num <= len(ids):
            problemas.append(f"#{num} fuera del set ({len(ids)} temas): renumerar con cambiar_tema")
        for cid in map(str, lug.get("ids", [])):
            if cid in ids:
                problemas.append(f"{cid} ya esta en el set (#{ids.index(cid) + 1}): no es una opcion")
            if cid in donde:
                problemas.append(f"{cid} esta ofrecido en dos lugares (#{donde[cid]} y #{num})")
            donde.setdefault(cid, num)
    return problemas
