"""Fase 0: calibrar el instrumento ANTES de repartir una ronda.

Por que existe. La ronda 1 del estudio (2026-11-28) se lanzo sin esto, y a mitad de
ronda aparecieron, de a uno, cuatro defectos de la vara: el real contra si mismo da
0.66 y no 0; el render con Surge no es determinista; la referencia se media con otra
ventana (0.448 s antes y ~18 compases); y el tempo se adivinaba (77-81 BPM en vez de
122 en dos ramas). Cinco agentes leyeron numeros contra una vara mal puesta y hubo que
remedir la ronda entera. Ver la auditoria del `arquitecto` en
`data/aprendizaje/rondas/r1_reportes.md`.

Lo que hace, en orden:
1. sella la version del instrumento (hash de los scripts que miden y renderizan);
2. corta el real con la ventana EXACTA del render y el control (los 16 compases
   siguientes del mismo tema);
3. renderiza N replicas de la base y las mide, igual que el control, con el bpm de
   la receta;
4. escribe `ruido.json` (dispersion entre replicas) y `calibracion.json` con las
   compuertas: si el ruido de la distancia pasa de `RUIDO_MAX`, no se reparte.

    python scripts/calibrar.py data/estudio/calco_interlocutor.json --base v1 --replicas 5
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

import comparar_calco as cc  # noqa: E402

RUIDO_MAX = 0.03
version_instrumento = cc.version_instrumento


def _cortar_control(receta: dict) -> Path:
    """Los 16 compases siguientes del mismo tema: lo mejor que puede dar un calco."""
    destino = cc.CARPETA / receta["nombre"] / "control_real.wav"
    r = receta["referencia"]
    dur = cc._dur(receta["bpm"], receta["compases"])
    y = cc._mezcla(Path(r["archivo"]), r["desde"] + dur, dur)
    sf.write(destino, y.T, cc.SR, subtype="PCM_24")
    return destino


def ruido_por_pista(a: argparse.Namespace, receta: dict, ref: dict, inst: dict) -> dict:
    """Cuanto ruido aporta cada pista de sinte: replicas que re-renderizan SOLO esa pista
    (el resto sale del cache). Una rama se juzga con el ruido de las pistas que cambio.

    Por que (2026-11-28): con el pad Melon el ruido de la v1 dio 0.142 re-renderizando
    todo, y frenaba tambien a las ramas que no tocan el pad (mezcla, master), cuyo ruido
    de render es cero."""
    sintes = [k for k, v in receta["pistas"].items() if v.get("fuente", {}).get("tipo") != "sample"]
    fuera = {}
    for pista in sintes:
        etiquetas = [a.base] + [f"{a.base}_pp_{pista}_{k}" for k in range(1, a.por_pista + 1)]
        for e in etiquetas[1:]:
            _renderizar(a.receta, e, rerender=pista)
        medidas = [cc.medir_rama(receta, e, ref, bpm_fijo=True, instrumento=inst) for e in etiquetas]
        dims: dict[str, list[float]] = {}
        for m in medidas:
            for f in m["filas"]:
                dims.setdefault(f["dimension"], []).append(float(f["propio"]))
            dims.setdefault("distancia", []).append(float(m["distancia"]))
        fuera[pista] = {d: {"rango": float(max(v) - min(v))} for d, v in dims.items()}
        print(f"  {pista:<12} ruido de la distancia {fuera[pista]['distancia']['rango']:.3f}")
    destino = cc.CARPETA / receta["nombre"] / "ruido_por_pista.json"
    destino.write_text(json.dumps(fuera, ensure_ascii=False, indent=1), encoding="utf-8")
    return fuera


def _renderizar(receta_ruta: Path, etiqueta: str, sin_cache: bool = False, rerender: str | None = None) -> None:
    """Las replicas van SIN cache: miden el ruido completo (Surge + Demucs), que es la
    cota con la que se juzga una rama cuya pista cambiada se renderiza de nuevo."""
    extra = (["--sin-cache"] if sin_cache else []) + (["--rerender", rerender] if rerender else [])
    r = subprocess.run([sys.executable, str(RAIZ / "scripts" / "estudio.py"), str(receta_ruta),
                        "--etiqueta", etiqueta, *extra], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"  fallo el render de {etiqueta}:\n{r.stderr[-1500:]}")
    print(f"  {r.stdout.strip().splitlines()[0]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("receta", type=Path)
    ap.add_argument("--base", required=True, help="etiqueta de la base de la ronda")
    ap.add_argument("--replicas", type=int, default=5)
    ap.add_argument("--por-pista", dest="por_pista", type=int, default=0,
                    help="replicas por pista de sinte (re-renderiza solo esa); 0 = no")
    ap.add_argument("--solo-por-pista", dest="solo_por_pista", action="store_true",
                    help="no repite el control ni las replicas globales")
    a = ap.parse_args()
    receta = json.loads(a.receta.read_text(encoding="utf-8"))
    inst = version_instrumento()
    print(f"  instrumento {inst['hash']}")

    ref = cc.perfil(cc.ventana_ref(receta), 0.0, receta["bpm"], receta["compases"],
                    es_ref=False, bpm_fijo=True)
    if a.solo_por_pista:
        ruido_por_pista(a, receta, ref, inst)
        return
    _cortar_control(receta)
    control = cc.medir_rama(receta, "control_real", ref, bpm_fijo=True, instrumento=inst)
    etiquetas = [a.base] + [f"{a.base}_rep{k}" for k in range(2, a.replicas + 1)]
    for e in etiquetas:
        _renderizar(a.receta, e, sin_cache=(e != a.base))   # la base con cache: comparte pistas con las ramas
    medidas = [cc.medir_rama(receta, e, ref, bpm_fijo=True, instrumento=inst) for e in etiquetas]
    ruido = cc.ruido(receta, etiquetas)["dimensiones"]

    ruido_dist = ruido["distancia"]["rango"]
    ruidosas = sorted({f["dimension"] for f in control["filas"] if abs(f["desvio"]) > 1} |
                      {d for d, v in ruido.items() if d != "distancia" and v["rango"] > 0 and
                       any(f["dimension"] == d and v["rango"] > abs(f["ref"]) * 0.25 + 1e-9
                           for f in control["filas"])})
    compuertas = {"ruido_distancia_ok": ruido_dist <= RUIDO_MAX,
                  "control_existe": True,
                  "replicas": len(etiquetas)}
    salida = {"fecha": date.today().isoformat(), "receta": receta["nombre"], "base": a.base,
              "instrumento": inst, "piso_control": control["distancia"],
              "distancia_base": [m["distancia"] for m in medidas],
              "ruido_distancia": round(ruido_dist, 3), "dimensiones_ruidosas": ruidosas,
              "compuertas": compuertas}
    destino = cc.CARPETA / receta["nombre"] / "calibracion.json"
    destino.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\n  piso (el real contra si mismo): {control['distancia']:.3f}")
    print(f"  base {a.base}: {', '.join(f'{m:.3f}' for m in salida['distancia_base'])}  "
          f"(ruido de la distancia {ruido_dist:.3f})")
    print(f"  dimensiones ruidosas: {', '.join(ruidosas)}")
    if not compuertas["ruido_distancia_ok"]:
        print(f"\n  ALTO: el ruido de la distancia ({ruido_dist:.3f}) pasa de {RUIDO_MAX}. "
              "Un efecto menor que eso no se puede leer: arreglar el determinismo antes de repartir.")
    print(f"  {destino.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
