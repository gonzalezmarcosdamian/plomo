# -*- coding: utf-8 -*-
"""La duracion de la mezcla de una receta, y el nombre del set que le corresponde.

POR QUE
-------
El nombre del set lleva lo que dura su mezcla ("168. NAVIDAD 2026 — 2h11"). Se calculaba armando
a mano un JSON para mezclar_lista.py --plan, porque mezclar.py N --plan lee la lista de Rekordbox
si existe y, si la receta cambio despues, da la duracion de la version vieja. Esto mide la RECETA.

La duracion es la del plan de la mezcla (lo mismo que mezclar.py N --receta --plan): donde termina
el ultimo tema con la tecnica del DJ, al tempo mediano del set.

EL NOMBRE VA AL CUARTO DE HORA (2026-12-18)
-------------------------------------------
En pantalla se muestra la exacta (131:25 = 2h11). En el nombre va redondeada al cuarto de hora mas
cercano: 131:25 -> 2h15, 103:04 -> 1h45, 125:00 -> 2h. Con los minutos exactos, 9 de cada 11
cambios a un set obligaban a renombrarlo, y renombrar es lo mas caro del pen: la lista renombrada
entra como nueva y la vieja hay que borrarla a mano en las dos bibliotecas. Un tema que entra o sale
mueve la mezcla unos minutos y casi nunca cambia el cuarto de hora.

USO
---
    python scripts/duracion_set.py 168                # la duracion y el nombre que corresponde
    python scripts/duracion_set.py 168 169
    python scripts/duracion_set.py 168 --escribir     # y pone ese nombre en la receta (solo "name")

Solo lee master.db (mode=ro). --escribir cambia un solo campo de la receta y lo verifica releyendo;
Rekordbox, Spotify y el pen se actualizan despues con sus comandos de siempre.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

RAYA = " — "
# la duracion es lo que va despues de una raya y antes de otra raya o del final: "— 2h11", "— 2h —".
# Asi "168 x 150" o "Session 02" no se toman por duracion.
_DURACION = re.compile(r"(?<= — )\d+h(?:\d{2})?(?= — |$)")


from plomo.textos_set import CUARTO_DE_HORA, minutos_del_nombre  # noqa: E402,F401  (el redondeo vive ahi)


def duracion_texto(segundos: float) -> str:
    """'2h11': horas y minutos exactos, con los segundos truncados. Lo que se muestra en pantalla."""
    minutos = int(segundos // 60)
    return f"{minutos // 60}h{minutos % 60:02d}"


def duracion_nombre(segundos: float) -> str:
    """La duracion que va en el nombre: al cuarto de hora mas cercano, '2h15', '1h45', '2h'.

    A mitad de camino (7 min 30 s) sube."""
    horas, minutos = divmod(minutos_del_nombre(segundos), 60)
    return f"{horas}h{minutos:02d}" if minutos else f"{horas}h"


def nombre_con_duracion(nombre: str, segundos: float) -> str:
    """El nombre con su duracion cambiada por la nueva (al cuarto de hora); si no tenia, se agrega."""
    nuevo, cambios = _DURACION.subn(duracion_nombre(segundos), nombre, count=1)
    return nuevo if cambios else f"{nombre}{RAYA}{duracion_nombre(segundos)}"


def reescribir_nombre(texto: str, nuevo: str) -> str:
    """La receta con otro "name" y nada mas cambiado: mismo indent, acentos sin escapar, mismos
    finales de linea, y el salto final si lo tenia (129 de 135 recetas no lo tienen).

    Antes de tocar se comprueba que volver a escribir la receta tal cual da el mismo texto; si no
    (otro formato, como set_16 con listas en una linea), ValueError: reescribirla cambiaria todas
    las lineas y el diff no diria que lo unico que cambio es el nombre."""
    fin = "\r\n" if "\r\n" in texto else "\n"
    lf = texto.replace("\r\n", "\n")
    salto_final = "\n" if lf.endswith("\n") else ""
    datos = json.loads(lf)
    sangria = re.match(r'\{\n( +)"', lf)
    indent = len(sangria.group(1)) if sangria else None

    def volcar(d: dict) -> str:
        return json.dumps(d, ensure_ascii=False, indent=indent) + salto_final

    if indent is None or volcar(datos) != lf:
        raise ValueError("la receta no tiene el formato de json.dumps(indent=N, ensure_ascii=False): "
                         "no se reescribe")
    return volcar({**datos, "name": nuevo}).replace("\n", fin)


def segundos_de(temas: list) -> tuple[float, float]:
    """(tempo, segundos de mezcla) de esos temas, con el plan de mezclar.py."""
    from plomo.mezcla import medir_cacheado
    from plomo.mezcla_motor import planificar, tempo_mediano
    tempo = tempo_mediano(temas)
    return tempo, planificar(temas, [medir_cacheado(t) for t in temas], tempo)[-1].hasta


def calcular(numero: str) -> tuple[list, list, float, float]:
    """(todos los temas, los que cuentan para el nombre, tempo, segundos de mezcla de esos).

    El tema de entrada (`_entrada_mezclando`, opcional, para entrar mezclando desde el DJ anterior)
    no cuenta: el nombre dice lo que dura el set desde cero (plomo.textos_set.ids_para_el_nombre)."""
    from plomo.mezcla import TARGETS, leer_receta
    from plomo.textos_set import ids_para_el_nombre
    temas = leer_receta(numero)
    cuentan = set(ids_para_el_nombre(json.loads((TARGETS / f"set_{numero}.json").read_text(encoding="utf-8"))))
    medidos = [t for t in temas if t.content_id in cuentan]
    tempo, segundos = segundos_de(medidos)
    return temas, medidos, tempo, segundos


def nombre_en_rekordbox(numero: str) -> str | None:
    from plomo.mezcla import _abrir_db
    fila = _abrir_db().execute("select Name from djmdPlaylist where Name like ? and rb_local_deleted = 0",
                               (f"{numero}.%",)).fetchone()
    return fila[0] if fila else None


def escribir(ruta: Path, ids_medidos: list[str], nuevo: str) -> str:
    """Pone `nuevo` en el "name" de la receta y lo verifica releyendo el archivo."""
    # se relee: medir puede tardar minutos y otra sesion pudo tocar la receta mientras tanto
    texto = ruta.read_bytes().decode("utf-8")
    datos = json.loads(texto)
    if [str(t["content_id"]) for t in datos["tracks"]] != ids_medidos:
        raise SystemExit(f"{ruta.name} cambio de temas mientras se media: correrlo de nuevo")
    if datos.get("name") == nuevo:
        return "la receta ya dice eso"
    ruta.write_bytes(reescribir_nombre(texto, nuevo).encode("utf-8"))
    if json.loads(ruta.read_bytes().decode("utf-8")) != {**datos, "name": nuevo}:
        raise SystemExit(f"{ruta.name} no quedo como se esperaba: revisar con git diff")
    return "escrito en la receta y verificado"


def main() -> None:
    from plomo.mezcla import TARGETS
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("sets", nargs="+", help="numeros de set, ej. 168 169")
    ap.add_argument("--escribir", action="store_true", help='pone el nombre en la receta (solo "name")')
    a = ap.parse_args()
    for numero in a.sets:
        ruta = TARGETS / f"set_{numero}.json"
        temas, medidos, tempo, segundos = calcular(numero)
        viejo = json.loads(ruta.read_text(encoding="utf-8")).get("name", "")
        nuevo = nombre_con_duracion(viejo, segundos)
        if nuevo == viejo:
            estado = "la receta ya dice eso"
        elif a.escribir:
            estado = escribir(ruta, [t.content_id for t in temas], nuevo)
        else:
            estado = f"la receta dice: {viejo}  (--escribir para cambiarlo)"
        print(f"{numero}  {len(temas)} temas a {tempo:.2f} BPM  mezcla {int(segundos // 60)}:{int(segundos % 60):02d}"
              f" ({duracion_texto(segundos)} exacta, el nombre va al cuarto de hora)  ->  {nuevo}\n     {estado}")
        if len(medidos) < len(temas):
            _, con_entrada = segundos_de(temas)
            print(f"     sin contar el tema de entrada ({temas[0].titulo});"
                  f" entrando con el: {int(con_entrada // 60)}:{int(con_entrada % 60):02d}")
        en_rb = nombre_en_rekordbox(numero)
        if en_rb != nuevo:
            print(f"     Rekordbox: {en_rb or '(no esta)'}")


if __name__ == "__main__":
    main()
