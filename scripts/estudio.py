"""Renderiza una receta del estudio (sin Live): master a -9 LUFS y un stem por bus.

    python scripts/estudio.py data/estudio/calco_interlocutor.json --etiqueta v0
    python scripts/estudio.py <receta> --etiqueta rama_a --set pistas.bajo.ganancia_db=-2
    python scripts/estudio.py <receta> --etiqueta solo_bajo --solo bajo,kick
    python scripts/estudio.py --patches Pads        # lista patches de Surge por carpeta

Sale en postproduction/render/estudio/<receta>/<etiqueta>.wav, con
<etiqueta>_stems/{bateria,bajo,melodico}.wav y <etiqueta>.json (LUFS, true peak, cambios).
Ver docs/ESTUDIO.md.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo import estudio, vst  # noqa: E402

SALIDA = RAIZ / "postproduction" / "render" / "estudio"


def _listar_patches(prefijo: str) -> None:
    claves = [k for k in vst.indice_patches() if k.lower().startswith(prefijo.lower())]
    for k in claves:
        print(f"  {k}")
    print(f"\n  {len(claves)} patches")


def seco(receta: dict) -> dict:
    """La receta sin envios ni retornos, en `<nombre>_seco`: lo que pone el color lo pone Live."""
    fuera = {**receta, "retornos": {}, "nombre": receta["nombre"] + "_seco"}
    fuera["pistas"] = {k: {c: v for c, v in p.items() if c != "envios"} for k, p in receta["pistas"].items()}
    return fuera


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("receta", type=Path, nargs="?")
    ap.add_argument("--etiqueta", default="v0")
    ap.add_argument("--set", dest="cambios", action="append", default=[],
                    help="camino.en.la.receta=valor_json (se puede repetir)")
    ap.add_argument("--solo", help="pistas separadas por coma")
    ap.add_argument("--patches", metavar="PREFIJO", help="lista los patches de Surge")
    ap.add_argument("--rerender", help="pistas (coma) que se renderizan de nuevo aunque esten en cache")
    ap.add_argument("--sin-cache", dest="sin_cache", action="store_true",
                    help="renderiza todas las pistas de nuevo (para medir el ruido entre replicas)")
    ap.add_argument("--seco", action="store_true",
                    help="sin envios ni retornos (reverb, delay): los stems para los efectos de Live (live_efectos.py)")
    args = ap.parse_args()

    if args.patches is not None:
        _listar_patches(args.patches)
        return
    if args.receta is None or not args.receta.exists():
        sys.exit(f"no existe la receta {args.receta}")

    receta = estudio.aplicar_cambios(json.loads(args.receta.read_text(encoding="utf-8")), args.cambios)
    if args.seco:
        receta = seco(receta)
        args.cambios = args.cambios + ["sin envios ni retornos"]
    t = time.time()
    resultado = estudio.render(receta, solo=args.solo.split(",") if args.solo else None,
                               usar_cache=not args.sin_cache,
                               rerender=set(args.rerender.split(",")) if args.rerender else None)
    destino = estudio.guardar(resultado, SALIDA / receta["nombre"], args.etiqueta, receta, args.cambios)
    info = resultado["info"]
    print(f"  {destino.relative_to(RAIZ)}  ({time.time() - t:.0f} s)")
    print(f"  LUFS {info['lufs']}  true peak {info['true_peak_dbtp']} dBTP  "
          f"limitador {info['umbral_limitador_db']} dB  "
          f"(pico antes del master {info['pico_antes_del_master_db']} dB)")


if __name__ == "__main__":
    main()
