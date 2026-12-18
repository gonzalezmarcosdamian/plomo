# -*- coding: utf-8 -*-
"""Entradas nuevas en docs/BITACORA.md sin perder el separador, y revision del formato.

POR QUE
-------
La bitacora va con lo nuevo arriba, una entrada por titulo `## AAAA-MM-DD (N) — titulo`, y un `---`
entre entrada y entrada. Insertando a mano lo que mas se pierde es el `---`: el 2026-12-18 faltaban
en trece lugares, y una entrada del 2026-12-01 habia quedado entre las del 11-28.

Uso:
    python scripts/bitacora.py nueva "titulo" --archivo texto.md   # arriba de todo, con fecha de hoy y (N)
    python scripts/bitacora.py nueva "titulo" --archivo texto.md --dry
    echo "texto" | python scripts/bitacora.py nueva "titulo"
    python scripts/bitacora.py revisar             # separadores que faltan y entradas fuera de orden
    python scripts/bitacora.py revisar --arreglar  # los agrega y las mueve enteras, sin tocar el texto

`nueva` numera con lo que ya hay ese dia: si hay (1) y (2), la nueva es (3); una entrada del dia sin
numero cuenta como una. `revisar` sale con codigo 1 si encuentra algo.

`--arreglar` solo cambia formato: agrega los `---` que faltan y mueve cada entrada fuera de orden
ENTERA arriba de la primera entrada en orden con fecha igual o menor (lo que se agrega tarde es lo
ultimo que se escribio: va arriba de su dia). En la bitacora no se edita lo viejo: antes de escribir
verifica que las lineas de texto sean las mismas, en otro orden y nada mas.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
BITACORA = RAIZ / "docs" / "BITACORA.md"
ENCABEZADO = re.compile(r"^## ")
FECHA = re.compile(r"^## (\d{4}-\d{2}-\d{2})")
# "(2)" y "(noche, 6)" numeran; "(empezado el 11 a la noche)" no.
NUMERO = re.compile(r"^## \d{4}-\d{2}-\d{2}\s*\((?:[^()]*,\s*)?(\d+)\)")
SEPARADOR = "---"


@dataclass(frozen=True)
class Entrada:
    indice: int              # posicion de la linea del encabezado (0 = primera linea)
    titulo: str              # el encabezado entero, sin el fin de linea
    fecha: dt.date | None
    numero: int | None

    @property
    def linea(self) -> int:
        return self.indice + 1


def _fin_de_linea(texto: str) -> str:
    return "\r\n" if "\r\n" in texto else "\n"


def _limpia(linea: str) -> str:
    return linea.rstrip("\r\n")


def entradas(lineas: list[str]) -> list[Entrada]:
    out = []
    for i, linea in enumerate(lineas):
        if not ENCABEZADO.match(linea):
            continue
        titulo = _limpia(linea)
        f, n = FECHA.match(titulo), NUMERO.match(titulo)
        fecha = None
        if f:
            try:
                fecha = dt.date.fromisoformat(f.group(1))
            except ValueError:
                fecha = None
        out.append(Entrada(i, titulo, fecha, int(n.group(1)) if n else None))
    return out


def _anterior_no_vacia(lineas: list[str], i: int) -> str | None:
    for k in range(i - 1, -1, -1):
        if _limpia(lineas[k]).strip():
            return _limpia(lineas[k]).strip()
    return None


def separadores_faltantes(lineas: list[str]) -> list[Entrada]:
    """Las entradas sin `---` arriba (la primera tambien: lo separa de la introduccion)."""
    return [e for e in entradas(lineas) if _anterior_no_vacia(lineas, e.indice) != SEPARADOR]


def _cadena_en_orden(es: list[Entrada]) -> set[int]:
    """Indices de la subsecuencia mas larga con fechas que no suben (lo nuevo arriba)."""
    con = [e for e in es if e.fecha]
    largo, previo = [1] * len(con), [-1] * len(con)
    for i in range(len(con)):
        for j in range(i):
            if con[j].fecha >= con[i].fecha and largo[j] + 1 > largo[i]:
                largo[i], previo[i] = largo[j] + 1, j
    if not con:
        return set()
    k, cadena = max(range(len(con)), key=lambda i: largo[i]), set()
    while k != -1:
        cadena.add(con[k].indice)
        k = previo[k]
    return cadena


def fuera_de_orden(lineas: list[str]) -> list[tuple[Entrada, Entrada | None]]:
    """Las entradas que rompen el orden por fecha, cada una con la entrada arriba de la cual va.

    Fuera de orden es lo que queda afuera de la cadena mas larga en orden: asi se marca la
    entrada que se metio mal y no a todas las que quedaron debajo de ella.
    """
    es = entradas(lineas)
    cadena = _cadena_en_orden(es)
    en_orden = [e for e in es if e.indice in cadena]
    out = []
    for e in es:
        if e.fecha and e.indice not in cadena:
            destino = next((x for x in en_orden if x.fecha <= e.fecha), None)
            out.append((e, destino))
    return out


def siguiente_numero(lineas: list[str], fecha: dt.date) -> int:
    del_dia = [e for e in entradas(lineas) if e.fecha == fecha]
    return max([len(del_dia)] + [e.numero or 0 for e in del_dia]) + 1


def _cuerpo(cuerpo: str) -> list[str]:
    texto = cuerpo.replace("\r\n", "\n").strip("\n")
    if any(ENCABEZADO.match(linea) for linea in texto.split("\n")):
        raise ValueError("el texto trae una linea '## ': seria otra entrada. Va solo el cuerpo.")
    return texto.split("\n") if texto.strip() else []


def con_entrada_nueva(texto: str, titulo: str, cuerpo: str, fecha: dt.date) -> tuple[str, str]:
    """(texto nuevo, encabezado): la entrada arriba de todo, con `---` antes y despues."""
    if not titulo.strip():
        raise ValueError("falta el titulo")
    fl = _fin_de_linea(texto)
    lineas = texto.splitlines(keepends=True)
    if lineas and not lineas[-1].endswith(("\n", "\r")):
        lineas[-1] += fl
    encabezado = f"## {fecha.isoformat()} ({siguiente_numero(lineas, fecha)}) — {titulo.strip()}"
    es = entradas(lineas)
    donde = es[0].indice if es else len(lineas)
    bloque = [encabezado, ""] + (_cuerpo(cuerpo) + [""] if cuerpo.strip() else [])
    if es:
        bloque += [SEPARADOR, ""]
    else:
        bloque = bloque[:-1]          # ultima entrada del archivo: sin linea en blanco colgando
    if _anterior_no_vacia(lineas, donde) != SEPARADOR:
        bloque = ([""] if donde and _limpia(lineas[donde - 1]).strip() else []) + [SEPARADOR, ""] + bloque
    nuevas = lineas[:donde] + [x + fl for x in bloque] + lineas[donde:]
    return "".join(nuevas), encabezado


def _bloques(lineas: list[str]) -> tuple[list[str], list[list[str]]]:
    """La introduccion y cada entrada con todo lo que tiene hasta la siguiente."""
    es = entradas(lineas)
    if not es:
        return lineas, []
    cortes = [e.indice for e in es] + [len(lineas)]
    return lineas[:cortes[0]], [lineas[a:b] for a, b in zip(cortes, cortes[1:])]


def _con_separador_al_final(bloque: list[str], fl: str) -> list[str]:
    """El bloque terminando en `---` y una linea en blanco, si no terminaba asi."""
    texto = [_limpia(x).strip() for x in bloque]
    ultimo = max((i for i, t in enumerate(texto) if t), default=0)
    if texto[ultimo] == SEPARADOR:
        return bloque
    sin_cola = bloque[:ultimo] + [_limpia(bloque[ultimo]) + fl]
    return sin_cola + [fl, SEPARADOR + fl, fl]


def mover_fuera_de_orden(lineas: list[str]) -> list[str]:
    """Cada entrada fuera de orden, entera, arriba de la primera en orden con fecha igual o menor."""
    fl = _fin_de_linea("".join(lineas))
    for _ in range(len(entradas(lineas))):
        malas = fuera_de_orden(lineas)
        if not malas:
            break
        mala, destino = malas[0]
        posicion = {e.indice: k for k, e in enumerate(entradas(lineas))}
        intro, bloques = _bloques(lineas)
        de = posicion[mala.indice]
        a = posicion[destino.indice] if destino else len(bloques)
        mover = bloques.pop(de)
        a -= 1 if a > de else 0
        if a < len(bloques):
            mover = _con_separador_al_final(mover, fl)
        bloques.insert(a, mover)
        lineas = intro + [x for b in bloques for x in b]
    return lineas


def agregar_separadores(lineas: list[str]) -> list[str]:
    fl = _fin_de_linea("".join(lineas))
    faltan = {e.indice for e in separadores_faltantes(lineas)}
    out: list[str] = []
    for i, linea in enumerate(lineas):
        if i in faltan:
            if out and _limpia(out[-1]).strip():
                out.append(fl)
            out += [SEPARADOR + fl, fl]
        out.append(linea)
    return out


def solo_formato(antes: str, despues: str) -> bool:
    """Las mismas lineas de texto (sin `---` ni lineas vacias), aunque en otro orden."""
    def texto(t: str) -> Counter:
        return Counter(x for x in (_limpia(y) for y in t.splitlines()) if x.strip() and x.strip() != SEPARADOR)
    return texto(antes) == texto(despues)


def arreglar(texto: str) -> str:
    lineas = texto.splitlines(keepends=True)
    nuevo = "".join(agregar_separadores(mover_fuera_de_orden(lineas)))
    if not solo_formato(texto, nuevo):
        raise RuntimeError("el arreglo cambiaba texto de las entradas: no se escribe")
    return nuevo


def informe(lineas: list[str]) -> list[str]:
    faltan, malas = separadores_faltantes(lineas), fuera_de_orden(lineas)
    out = [f"{len(entradas(lineas))} entradas"]
    out.append(f"separadores que faltan: {len(faltan)}")
    out += [f"  linea {e.linea}: {e.titulo[:110]}" for e in faltan]
    out.append(f"fuera de orden por fecha: {len(malas)}")
    for e, d in malas:
        donde = f"va arriba de la linea {d.linea} ({d.titulo[:60]})" if d else "va al final"
        out.append(f"  linea {e.linea}: {e.titulo[:80]}\n    {donde}")
    return out


def _leer(ruta: Path) -> str:
    with open(ruta, encoding="utf-8", newline="") as f:
        return f.read()


def _escribir(ruta: Path, texto: str) -> None:
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        f.write(texto)
    if _leer(ruta) != texto:
        sys.exit(f"{ruta.name} RELEIDO DISTINTO de lo que se quiso escribir")


def cmd_nueva(a: argparse.Namespace) -> None:
    ruta = Path(a.bitacora)
    if a.archivo:
        cuerpo = _leer(Path(a.archivo))
    elif not sys.stdin.isatty():
        cuerpo = sys.stdin.read()
    else:
        cuerpo = ""
    fecha = dt.date.fromisoformat(a.fecha) if a.fecha else dt.date.today()
    viejo = _leer(ruta)
    try:
        nuevo, encabezado = con_entrada_nueva(viejo, a.titulo, cuerpo, fecha)
    except ValueError as err:
        sys.exit(f"no se agrego: {err}")
    if a.dry:
        print(f"(dry) agregaria arriba de todo:\n{encabezado}")
        return
    _escribir(ruta, nuevo)
    primera = entradas(_leer(ruta).splitlines(keepends=True))[0]
    if primera.titulo != encabezado:
        sys.exit(f"la primera entrada leida es {primera.titulo!r}, no la nueva")
    print(f"agregada arriba de todo en {ruta.name}: {encabezado}"
          + ("" if cuerpo.strip() else "\n  (sin texto: completala a mano)"))


def cmd_revisar(a: argparse.Namespace) -> None:
    ruta = Path(a.bitacora)
    texto = _leer(ruta)
    lineas = texto.splitlines(keepends=True)
    print(f"{ruta.name}:")
    print("\n".join(informe(lineas)))
    problemas = bool(separadores_faltantes(lineas) or fuera_de_orden(lineas))
    if not a.arreglar or not problemas:
        sys.exit(1 if problemas else 0)
    try:
        nuevo = arreglar(texto)
    except RuntimeError as err:
        sys.exit(f"NO SE ARREGLO: {err}")
    _escribir(ruta, nuevo)
    despues = _leer(ruta).splitlines(keepends=True)
    print("\narreglado (solo formato, texto igual). Releido:\n" + "\n".join(informe(despues)))
    sys.exit(1 if separadores_faltantes(despues) or fuera_de_orden(despues) else 0)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    comun = argparse.ArgumentParser(add_help=False)
    comun.add_argument("--bitacora", default=str(BITACORA), help="por defecto docs/BITACORA.md")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("nueva", parents=[comun], help="entrada nueva arriba de todo")
    n.add_argument("titulo")
    n.add_argument("--archivo", help="el texto de la entrada (si no, se lee de stdin)")
    n.add_argument("--fecha", help="AAAA-MM-DD; por defecto hoy")
    n.add_argument("--dry", action="store_true", help="muestra el encabezado sin escribir")
    r = sub.add_parser("revisar", parents=[comun], help="separadores que faltan y entradas fuera de orden")
    r.add_argument("--arreglar", action="store_true", help="agrega los separadores y mueve las entradas")
    a = ap.parse_args(argv)
    cmd_nueva(a) if a.cmd == "nueva" else cmd_revisar(a)


if __name__ == "__main__":
    main()
