"""Arreglo: de un loop a un tema. Reparte las pistas de una receta-loop por secciones.

Por que existe. El DJ sobre calco-v1 (2026-11-28): "parece algo hecho por humano...
todavia no es un tema", y despues "hace una maqueta con mas cosas", "voces mete
tambien". Un loop de 16 compases no es un tema: le falta FORMA — capas que entran y
salen, un breakdown donde los medios suben, un agujero antes del drop, una capa que
crece. Esto separa las dos cosas: el loop (que mejoran las rondas de agentes) y la
forma (un JSON de secciones). Cuando el loop mejora, el arreglo se regenera igual.

Reglas que vienen de lo medido:
- el loop se repite desde el arranque de CADA seccion (una seccion es una frase);
- la humanizacion se aplica al tema entero, no al loop: repetida cada 16 compases,
  una capa identica es "suena a robot" (`APRENDIZAJES.md`);
- una pista sin notas en una seccion no dispara sidechain ahi (el bombo que no suena
  no agacha al pad del breakdown).

Una pista de la forma es una VARIANTE de una del loop (`"de": "pad"`, con `cambios`) o
PROPIA (`"propia": true`, notas relativas al arranque de su seccion: voces, riser).

    python scripts/arreglo.py data/estudio/versiones/calco_v1.json data/estudio/formas/drop_largo.json
    python scripts/estudio.py data/estudio/arreglos/drop_largo.json --etiqueta a1
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo import estudio  # noqa: E402

PULSOS_POR_COMPAS = 4
SALIDA = RAIZ / "data" / "estudio" / "arreglos"


def notas_crudas(pista: dict) -> list[list]:
    """Las notas del loop sin transponer ni humanizar (eso se aplica al tema entero)."""
    notas = [list(n) for n in pista.get("notas", [])]
    if "patron" in pista:
        notas += [[n.inicio, n.dur, n.altura, n.vel] for n in estudio.patron(pista["patron"])]
    if "midi" in pista:
        from plomo.midi import leer
        filtro = set(pista.get("notas_midi", []))
        notas += [[i, d, a, v] for i, d, a, v in leer(RAIZ / pista["midi"])[2] if not filtro or a in filtro]
    return sorted(notas, key=lambda n: n[0])


def teselar(notas: list[list], inicio: float, largo: float, ciclo: float) -> list[list]:
    """El loop repetido desde `inicio` durante `largo` pulsos; lo que cae afuera no entra."""
    fuera, k = [], 0
    while k * ciclo < largo:
        for t, d, a, v in notas:
            rel = t + k * ciclo
            if rel < largo:
                fuera.append([round(inicio + rel, 6), d, a, v])
        k += 1
    return fuera


def teselar_autos(autos: list[dict], arranques: list[float], ciclo: float) -> list[dict]:
    """La automatizacion del loop corrida a cada ciclo que suena."""
    fuera = []
    for a in autos:
        nueva = {k: v for k, v in a.items() if k != "puntos"}
        nueva["puntos"] = [[round(c + x, 6), y] for c in arranques for x, y in a["puntos"] if x <= ciclo]
        fuera.append(nueva)
    return fuera


def autos_por_seccion(autos: list[dict], tramos: list[tuple[float, float]]) -> list[dict]:
    """La automatizacion una vez por tramo, relativa a su arranque y tan larga como el tramo.

    Es la de una pista propia y la de una variante con `"auto_seccion": true`. Sin esto, una
    rampa de intro de 32 compases se cortaba en los 16 del loop y se repetia, y entre un
    ciclo y el siguiente la curva interpolaba hacia el primer punto: en a3 los hats del
    breakdown bajaban a -22, volvian a subir solos hasta 0 dB y se cortaban en el compas 17."""
    fuera = []
    for a in autos:
        nueva = {k: v for k, v in a.items() if k != "puntos"}
        nueva["puntos"] = [[round(ini + x, 6), y] for ini, largo in tramos for x, y in a["puntos"] if x <= largo]
        fuera.append(nueva)
    return fuera


def en_rango(notas: list[list], inicio: float, rangos: list[list[float]] | None) -> list[list]:
    """Solo las notas que arrancan adentro de algun [desde, hasta) en pulsos, relativos al
    arranque de la seccion. Es como una capa sale a mitad de seccion (la bateria que se
    apaga en los primeros 8 compases del breakdown) o entra en bloques (el bajo)."""
    if not rangos:
        return notas
    return [n for n in notas if any(a <= n[0] - inicio < b for a, b in rangos)]


def _spec(nombre: str, loop: dict, forma: dict) -> tuple[dict, bool]:
    """(spec de la pista, es_propia)."""
    extra = forma.get("pistas", {}).get(nombre)
    if extra is None:
        return copy.deepcopy(loop["pistas"][nombre]), False
    if extra.get("propia"):
        return {k: v for k, v in copy.deepcopy(extra).items() if k != "propia"}, True
    base = copy.deepcopy(loop["pistas"][extra["de"]])
    base.update(copy.deepcopy(extra.get("cambios", {})))
    return base, False


def armar(loop: dict, forma: dict) -> dict:
    ciclo = loop["compases"] * PULSOS_POR_COMPAS
    receta = {k: copy.deepcopy(v) for k, v in loop.items() if k not in ("pistas", "referencia")}
    receta.update({"nombre": forma["nombre"], "circular": False, "pistas": {},
                   "arreglo": {"loop": loop.get("version", loop["nombre"]), "forma": forma["nombre"],
                               "secciones": [(s["nombre"], s["compases"]) for s in forma["secciones"]]}})
    if "master" in forma:        # el master de un tema largo no es el del loop (ventana, no integrado)
        receta["master"] = {**receta.get("master", {}), **copy.deepcopy(forma["master"])}
    inicio = 0.0
    activas: dict[str, list[tuple[float, float]]] = {}
    for s in forma["secciones"]:
        largo = s["compases"] * PULSOS_POR_COMPAS
        for p in s["pistas"]:
            activas.setdefault(p, []).append((inicio, largo))
        inicio += largo
    receta["compases"] = int(inicio / PULSOS_POR_COMPAS)
    for nombre, tramos in activas.items():
        spec, propia = _spec(nombre, loop, forma)
        crudas = notas_crudas(spec)
        extra = forma.get("pistas", {}).get(nombre) or {}
        rangos = extra.get("rango_pulsos")
        seccional = propia or bool(extra.get("auto_seccion"))
        for clave in ("rango_pulsos", "auto_seccion"):
            spec.pop(clave, None)
        notas = []
        for ini, largo in tramos:
            de_seccion = (teselar(crudas, ini, largo, largo + 1) if propia
                          else teselar(crudas, ini, largo, ciclo))
            notas += en_rango(de_seccion, ini, rangos)
        autos = spec.get("automatizacion", [])
        if autos and seccional:
            spec["automatizacion"] = autos_por_seccion(autos, tramos)
        elif autos:
            arranques = [ini + k * ciclo for ini, largo in tramos for k in range(int(-(-largo // ciclo)))]
            spec["automatizacion"] = teselar_autos(autos, arranques, ciclo)
        for clave in ("patron", "midi", "notas_midi"):
            spec.pop(clave, None)
        spec["notas"] = sorted(notas, key=lambda n: n[0])
        receta["pistas"][nombre] = spec
    return receta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("loop", type=Path)
    ap.add_argument("forma", type=Path)
    ap.add_argument("--salida", type=Path)
    a = ap.parse_args()
    leer = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    receta = armar(leer(a.loop), leer(a.forma))
    destino = (a.salida or SALIDA / f"{receta['nombre']}.json").resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(receta, ensure_ascii=False, indent=1), encoding="utf-8")
    seg = receta["compases"] * PULSOS_POR_COMPAS * 60 / receta["bpm"]
    print(f"  {destino.relative_to(RAIZ)}: {receta['compases']} compases ({seg // 60:.0f}:{seg % 60:02.0f}), "
          f"{len(receta['pistas'])} pistas")
    for nombre, comp in receta["arreglo"]["secciones"]:
        print(f"    {nombre:<12} {comp:3d} compases")


if __name__ == "__main__":
    main()
