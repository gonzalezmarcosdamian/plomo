"""Combina las ramas ganadoras de varios especialistas en una base nueva.

Cada rama es una copia completa de la base con SOLO las pistas de un especialista
cambiadas. Esto toma de cada rama lo que difiere de la base (pistas cambiadas,
agregadas o sacadas, y buses/retornos/master si la rama es del mezclador) y lo aplica
sobre la base. Si dos ramas cambiaron la misma pista de forma distinta, es un choque:
no se resuelve solo, porque elegir una es una decision que tiene que quedar escrita.

La combinacion se MIDE despues: dos mejoras por separado no siempre suman (ver el
metodo factorial en el agente `aprendizaje`).

    python scripts/combinar.py data/estudio/calco_interlocutor.json \\
        data/estudio/ramas/r1_bateria_b.json data/estudio/ramas/r1_bajo_a.json \\
        --salida data/estudio/ramas/v1.json
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SECCIONES = ("buses", "retornos", "master")
TIEMPOS = {0, 4, 8, 12}          # todo el mundo pega en el tiempo: eso no es un evento propio
MINIMO_COMPARTIDO = 0.5


def diferencias(base: dict, rama: dict) -> dict[str, object]:
    """{'pistas.bajo': {...} | None (sacada), 'buses': {...}} con lo que la rama cambio."""
    cambios: dict[str, object] = {}
    pb, pr = base.get("pistas", {}), rama.get("pistas", {})
    for k in pb.keys() | pr.keys():
        if pb.get(k) != pr.get(k):
            cambios[f"pistas.{k}"] = copy.deepcopy(pr.get(k))
    for s in SECCIONES:
        if base.get(s) != rama.get(s):
            cambios[s] = copy.deepcopy(rama.get(s))
    return cambios


def _pasos(pista: dict, bpm: float) -> set[int]:
    """Semicorcheas (0-15) donde ataca la pista, fuera de los tiempos."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from plomo import estudio
    notas = estudio.notas_de({**pista, "_bpm": bpm})
    return {int(round((n.inicio % 4) * 4)) % 16 for n in notas} - TIEMPOS


def solapados(base: dict, ramas: dict[str, dict]) -> list[str]:
    """Pistas nuevas o cambiadas por ramas DISTINTAS que atacan en los mismos contratiempos:
    puede ser un solo evento del tema real construido dos veces desde dos stems."""
    bpm = base.get("bpm", 120)
    tocadas = []
    for nombre, rama in ramas.items():
        for clave, valor in diferencias(base, rama).items():
            if clave.startswith("pistas.") and valor:
                pasos = _pasos(valor, bpm)
                if pasos:
                    tocadas.append((nombre, clave.split(".", 1)[1], pasos))
    avisos = []
    for i, (r1, p1, s1) in enumerate(tocadas):
        for r2, p2, s2 in tocadas[i + 1:]:
            comun = s1 & s2
            if r1 != r2 and len(comun) >= 2 and len(comun) >= MINIMO_COMPARTIDO * min(len(s1), len(s2)):
                avisos.append(f"{p1} ({r1}) y {p2} ({r2}) atacan en los pasos {sorted(comun)}: "
                              "¿el mismo evento dos veces? Decidir por ablacion, no a ojo")
    return avisos


def combinar(base: dict, ramas: dict[str, dict]) -> tuple[dict, dict[str, str], list[str]]:
    nueva = copy.deepcopy(base)
    origen: dict[str, str] = {}
    choques: list[str] = []
    valores: dict[str, object] = {}
    for nombre, rama in ramas.items():
        for clave, valor in diferencias(base, rama).items():
            if clave in valores and valores[clave] != valor:
                choques.append(f"{clave}: {origen[clave]} y {nombre}")
                continue
            valores[clave], origen[clave] = valor, nombre
    for clave, valor in valores.items():
        if clave.startswith("pistas."):
            pista = clave.split(".", 1)[1]
            if valor is None:
                nueva["pistas"].pop(pista, None)
            else:
                nueva["pistas"][pista] = valor
        elif valor is None:
            nueva.pop(clave, None)
        else:
            nueva[clave] = valor
    nueva["linaje"] = list(base.get("linaje", [])) + [list(ramas)]
    return nueva, origen, choques


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", type=Path)
    ap.add_argument("ramas", type=Path, nargs="+")
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args()
    leer = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    nueva, origen, choques = combinar(leer(a.base), {p.stem: leer(p) for p in a.ramas})
    if choques:
        sys.exit("  choques (elegir a mano y volver a correr):\n    " + "\n    ".join(choques))
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(nueva, ensure_ascii=False, indent=1), encoding="utf-8")
    for clave, rama in sorted(origen.items()):
        print(f"  {clave:<24} <- {rama}")
    for aviso in solapados(leer(a.base), {p.stem: leer(p) for p in a.ramas}):
        print(f"  AVISO: {aviso}")
    print(f"  {a.salida}")


if __name__ == "__main__":
    main()
