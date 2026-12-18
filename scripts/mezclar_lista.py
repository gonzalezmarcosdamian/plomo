"""
Renderiza una lista de temas que no es un set de Rekordbox: pases de prueba, cruces de un
arbol, o temas que todavia no se importaron (archivo suelto con bpm y key).

  {"orden": [{"content_id": "142248341"},
             {"content_id": "x", "archivo": "C:/.../tema.mp3", "bpm": 123, "key": "9A",
              "artist": "A", "title": "T"}]}

Uso (mismos flags que mezclar.py):
  python scripts/mezclar_lista.py pase.json NOMBRE                 # render a postproduction/mixes/NOMBRE
  python scripts/mezclar_lista.py pase.json NOMBRE --transicion 1  # solo el primer cambio
  python scripts/mezclar_lista.py pase.json NOMBRE --plan          # duracion, sin renderizar

Corre mezclar.py por adentro, asi que cada pase medido queda en data/medidas/pases.json igual que
con mezclar.py (los de un archivo suelto sin content_id numerico no: al importarse cambia el id).

Vivia en una carpeta temporal como mezclar_arch.py (2026-12-16).
"""
import json
import runpy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import plomo.mezcla as M  # noqa: E402
from plomo.grilla import grilla  # noqa: E402


def _tema(con, x: dict) -> "M.Tema":
    if not x.get("archivo"):
        return M._tema(con, str(x["content_id"]))
    from mutagen.mp3 import MP3
    beats, numero, bpm, _ = grilla(x["archivo"], float(x["bpm"]))
    return M.Tema(str(x["content_id"]), x.get("artist", ""), x.get("title", ""), Path(x["archivo"]), bpm, x["key"],
                  MP3(x["archivo"]).info.length, beats, numero, {})


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    lista, nombre = sys.argv[1], sys.argv[2]
    if "--receta" in sys.argv[3:]:
        # mezclar.py --receta lee la receta del set y se saltearia la lista de este JSON
        sys.exit("--receta es de mezclar.py N; aca los temas son los de la lista")
    orden = json.loads(Path(lista).read_text(encoding="utf-8"))["orden"]
    M.leer_set = lambda _: (lambda con: [_tema(con, x) for x in orden])(M._abrir_db())
    sys.argv = ["mezclar.py", nombre] + sys.argv[3:]
    runpy.run_path(str(RAIZ / "scripts" / "mezclar.py"), run_name="__main__")


if __name__ == "__main__":
    main()
