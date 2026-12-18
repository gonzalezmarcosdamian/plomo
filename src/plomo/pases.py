"""El registro de los pases medidos: cada sale > entra que paso por un render, con lo que midio.

POR QUE
-------
El revisor bloqueo 6 de las ultimas 8 compuertas, y en 3 faltaba renderizar un pase o un cruce
(docs/BITACORA.md, 2026-12-16 y 2026-12-17). Saber si un pase se escucho era buscar a mano en
postproduction/mixes un JSON cuyo plan tuviera esos dos temas seguidos. Ahora `mezclar.py` (y
`mezclar_lista.py`, que corre por adentro de mezclar.py) anota cada pase que mide en
`data/medidas/pases.json`, y `scripts/revisar_set.py` lista los pases de un set, su arbol y su
pool que no estan.

Un pase es el par (sale, entra) por content_id. Cada entrada guarda lo que mide mezclar.py en el
cambio: el golpe (ms entre los bombos de los dos temas), el salto de volumen, el blend, el pozo del
grave y los dos bajos, si dio ok, de que render salio y la fecha. Se guarda todo lo medido, no solo
lo bueno: un pase que marco REVISAR tambien se escucho.

Las funciones de armar entradas son puras. `anotar` es la unica que escribe, y escribe entero a un
temporal y lo cambia por el registro (os.replace), para que un corte no lo deje a medias.
"""
from __future__ import annotations

import json
import os
from collections.abc import Iterable, Sequence
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
REGISTRO = RAIZ / "data" / "medidas" / "pases.json"

QUE_ES = ("Cada pase (sale > entra, por content_id) que midio un render de mezclar.py o mezclar_lista.py: "
          "golpe (ms entre los bombos), volumen (salto en dB), blend, pozo del grave, dos bajos, si dio ok, "
          "de que render salio y la fecha. Lo escribe mezclar.py al terminar cada render y lo lee "
          "scripts/revisar_set.py para listar los pases que nunca se escucharon. Lo anterior al 2026-12-18 "
          "se sembro desde los JSON de postproduction/mixes con revisar_set.py --sembrar (por nombre: "
          "'por_nombre' true). Ver src/plomo/pases.py.")

# lo que mezclar.py mide en cada cambio -> como se llama en el registro
CAMPOS = {"flameo_ms": "golpe_ms", "salto_db": "volumen_db", "blend_db": "blend_db",
          "pozo_db": "pozo_db", "doble_bajo_db": "doble_bajo_db", "ok": "ok"}


def _relativa(ruta: Path | str) -> str:
    p = Path(ruta)
    try:
        return p.resolve().relative_to(RAIZ).as_posix()
    except ValueError:
        return p.as_posix()


def _sin_nan(v):
    """NaN (un tramo que no se pudo medir) va como null: el registro queda en JSON estricto."""
    return None if isinstance(v, float) and v != v else v


def entrada(sale: str, entra: str, sale_tema: str, entra_tema: str, medido: dict, render: Path | str,
            fecha: str, por_nombre: bool = False) -> dict:
    """Una entrada del registro a partir de un cambio de mezclar.py (`chequeo[k]`)."""
    e = {"sale": str(sale), "entra": str(entra), "sale_tema": sale_tema, "entra_tema": entra_tema, "fecha": fecha}
    e.update({nuevo: _sin_nan(medido[viejo]) for viejo, nuevo in CAMPOS.items() if viejo in medido})
    e["render"] = _relativa(render)
    if por_nombre:
        e["por_nombre"] = True
    return e


def _indices(cambio: str) -> tuple[int, int]:
    """'3->4' -> (2, 3): los indices (desde 0) del plan."""
    a, b = cambio.split("->")
    return int(a) - 1, int(b) - 1


def de_render(temas: Sequence[tuple[str, str]], chequeo: Iterable[dict], render: Path | str,
              fecha: str) -> list[dict]:
    """Las entradas de un render recien hecho. `temas` es (content_id, "Artista - Titulo") por cada
    tema del plan, en orden; `chequeo` es la lista de cambios que arma mezclar.py.

    Los pases con un id que no es numerico (un archivo suelto en mezclar_lista, un muzpa: sin
    importar) no se anotan: cuando se importe tendra otro id y la entrada no serviria."""
    out = []
    for ch in chequeo:
        i, j = _indices(ch["cambio"])
        (a, na), (b, nb) = temas[i], temas[j]
        if str(a).isdigit() and str(b).isdigit():
            out.append(entrada(a, b, na, nb, ch, render, fecha))
    return out


def de_informe(informe: dict, ids_por_nombre, render: Path | str, fecha: str) -> tuple[list[dict], list[str]]:
    """Las entradas de un JSON viejo de mezclar.py, que guarda los temas por nombre y no por id.

    `ids_por_nombre(nombre) -> list[str]` da los content_id vivos de ese "Artista - Titulo". Si un
    nombre da dos ids (el mismo tema importado dos veces) se anotan los dos. Devuelve tambien los
    nombres que no se encontraron."""
    plan = informe.get("plan") or []
    out, sin_id = [], []
    for ch in informe.get("transiciones") or []:
        i, j = _indices(ch["cambio"])
        if not (0 <= i < len(plan) and 0 <= j < len(plan)):
            continue
        na, nb = plan[i]["tema"], plan[j]["tema"]
        ids_a, ids_b = ids_por_nombre(na), ids_por_nombre(nb)
        sin_id += [n for n, ids in ((na, ids_a), (nb, ids_b)) if not ids]
        out += [entrada(a, b, na, nb, ch, render, fecha, por_nombre=True) for a in ids_a for b in ids_b]
    return out, sin_id


def leer(ruta: Path = REGISTRO) -> list[dict]:
    if not Path(ruta).exists():
        return []
    return list(json.loads(Path(ruta).read_text(encoding="utf-8")).get("pases", []))


def _clave(e: dict) -> tuple[str, str, str]:
    return e["sale"], e["entra"], e["render"]


def juntar(viejas: Sequence[dict], nuevas: Iterable[dict]) -> tuple[list[dict], int]:
    """El registro con las nuevas sumadas. La misma (sale, entra, render) se reemplaza en su lugar:
    volver a correr un render pisa su medida, no la duplica. Devuelve tambien cuantas entraron."""
    out = [dict(e) for e in viejas]
    donde = {_clave(e): k for k, e in enumerate(out)}
    nuevas_n = 0
    for e in nuevas:
        k = donde.get(_clave(e))
        if k is None:
            donde[_clave(e)] = len(out)
            out.append(dict(e))
            nuevas_n += 1
        else:
            out[k] = dict(e)
    return out, nuevas_n


def volcar(pases: Sequence[dict]) -> str:
    """Un pase por linea: el diff de git dice que pase entro, no 14 lineas de campos."""
    cuerpo = ",\n".join("    " + json.dumps(e, ensure_ascii=False) for e in pases)
    return (f'{{\n  "_que_es": {json.dumps(QUE_ES, ensure_ascii=False)},\n  "pases": [\n'
            f'{cuerpo}{chr(10) if cuerpo else ""}  ]\n}}\n')


def anotar(nuevas: Iterable[dict], ruta: Path = REGISTRO) -> int:
    """Suma las entradas al registro y lo verifica releyendo. Devuelve cuantas eran nuevas."""
    ruta = Path(ruta)
    todas, n = juntar(leer(ruta), nuevas)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".json.tmp")
    tmp.write_text(volcar(todas), encoding="utf-8")
    os.replace(tmp, ruta)
    if len(leer(ruta)) != len(todas):
        raise OSError(f"{ruta.name} no quedo con las {len(todas)} entradas esperadas")
    return n


def ultimo_por_par(pases: Iterable[dict]) -> dict[tuple[str, str], dict]:
    """(sale, entra) -> la medida mas nueva de ese pase (por fecha; a igual fecha, la ultima anotada)."""
    out: dict[tuple[str, str], dict] = {}
    for e in pases:
        par = (e["sale"], e["entra"])
        if par not in out or e.get("fecha", "") >= out[par].get("fecha", ""):
            out[par] = e
    return out
