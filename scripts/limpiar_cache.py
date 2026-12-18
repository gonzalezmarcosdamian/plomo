"""
Libera espacio borrando solo lo que se rehace solo: separaciones de Demucs ya medidas o que
nadie puede volver a pedir, los recortes que Demucs usa de entrada y los WAV de transiciones
viejas cuyo informe JSON queda al lado.

QUE MIRA
--------
  stems         postproduction/stems/htdemucs/<clave>/   lo que deja separar.py (4 stems por tramo)
  recortes      postproduction/stems/<clave>.wav          la entrada de Demucs: separar.py la escribe
                                                          antes de separar y nadie la vuelve a leer
  transiciones  postproduction/mixes/*_mix_transicion_N.wav con su .json al lado (mezclar.py
                --transicion N; el JSON guarda el plan y las medidas del pase)

CUANDO SE BORRA UNA SEPARACION
------------------------------
La clave de separar.py es <archivo[:40]>_<desde>_<dur>_<fecha del archivo>_s0. Se borra si:
  - es una ventana de stems_desc.py ya medida en data/medidas/stems_cuerpo.json o stems_final.json.
    El parecido de un par (plomo.parecido.Vara) se calcula de esas medidas por tema, no de los
    stems: un par nuevo no vuelve a separar nada;
  - o nadie la puede volver a pedir: formato viejo (sin _s0) o no hay ningun archivo con ese
    nombre y esa fecha (un render pisado, un tema que cambio de fecha).
Se queda si:
  - esta citada por nombre en un archivo del repo (scripts, docs, data versionada; no tests/ ni
    lo ignorado por git): alguien la lee por ruta;
  - es de un tema protegido (--proteger NNN, --arbol X): los que se van a volver a medir;
  - su archivo existe y la ventana no esta medida (sin medir, o la usa otro consumidor);
  - se escribio hace menos de una hora (puede ser una corrida en curso).

Rehacer una separacion tarda 8.8 s de mediana (201 casos del 15 al 17/12, p90 16.7 s), y medir
una ventana con stems_desc.py, 14.5 s.

USO
---
  python scripts/limpiar_cache.py --proteger 165 166 167 168 169 --arbol navidad          # muestra
  python scripts/limpiar_cache.py --proteger 165 166 167 168 169 --arbol navidad --borrar

Solo lee master.db (mode=ro), para saber que archivo es cada tema medido o protegido.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src")]

STEMS = RAIZ / "postproduction" / "stems"
DEMUCS = STEMS / "htdemucs"
MIXES = RAIZ / "postproduction" / "mixes"
MEDIDAS = RAIZ / "data" / "medidas"
SUFIJO = "_s0"              # separar.SHIFTS = 0; lo fija tests/test_limpiar_cache.py
VENTANA_DESC = 45           # stems_desc.VENTANA_S
EN_CURSO_S = 3600           # lo escrito hace menos de una hora puede ser una corrida en curso
DIAS_TRANSICION = 7         # una transicion recien hecha puede estar esperando la escucha del DJ
AUDIO = {".mp3", ".wav", ".flac", ".aiff", ".aif", ".m4a"}
TEXTO = {".py", ".md", ".json", ".txt", ".toml", ".yaml", ".yml", ".ps1"}
NO_CITAN = {"postproduction", "tests"}
FICHA = re.compile(r"[\w\-]{12,}")
DIGITOS = re.compile(r"^\d{5,12}$")


@dataclass(frozen=True)
class Item:
    categoria: str
    ruta: Path
    bytes: int
    borrar: bool
    motivo: str


# --- claves de separar.py

def limpio(texto: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in texto)


def base(archivo: Path) -> str:
    return limpio(archivo.stem[:40].strip())


def clave(archivo: Path, desde: float, dur: float, mtime: float) -> str:
    """El nombre de carpeta que separar.separar(archivo, desde, dur) usa para ese archivo."""
    return limpio(f"{archivo.stem[:40].strip()}_{int(desde)}_{int(dur)}_{int(mtime)}{SUFIJO}")


def tamano(ruta: Path) -> int:
    if ruta.is_file():
        return ruta.stat().st_size
    return sum(f.stat().st_size for f in ruta.rglob("*") if f.is_file())


# --- lo que dice el repo

def archivos_del_repo(raiz: Path = RAIZ) -> list[Path]:
    """Los archivos de texto que git considera del repo (versionados o nuevos sin ignorar).

    Afuera quedan tests/, que usa nombres de ejemplo, y lo ignorado: scratch y resultados. El
    2026-12-18 la unica cita en un ignorado era data/recetas/color_melodico_21.json, que anota de
    que carpeta salio cada medida ya guardada; nadie abre esas carpetas por esa ruta."""
    r = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                       capture_output=True, check=True)
    rutas = [Path(p) for p in r.stdout.decode("utf-8").split("\0") if p]
    return [raiz / p for p in rutas if p.suffix.lower() in TEXTO and p.parts[0] not in NO_CITAN]


def citados(nombres: set[str], archivos: list[Path]) -> set[str]:
    """Los nombres de carpeta que aparecen escritos en alguno de esos archivos."""
    encontrados: set[str] = set()
    for a in archivos:
        try:
            texto = a.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        encontrados |= nombres.intersection(FICHA.findall(texto))
    return encontrados


def ventanas_medidas(medidas: Path = MEDIDAS) -> dict[str, list[float]]:
    """content_id -> los `desde` de cada ventana de stems_desc.py ya guardada."""
    def leer(nombre: str) -> dict:
        p = medidas / nombre
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    out: dict[str, list[float]] = defaultdict(list)
    for cid, d in leer("stems_cuerpo.json").items():
        out[cid].append(float(d["desde"]))
    for cid, d in leer("stems_final.json").items():
        out[cid].extend(float(d[k]["desde"]) for k in ("antes", "salida") if k in d)
    return dict(out)


def ids_en(obj) -> set[str]:
    """Todo lo que parece un content_id en un JSON (se filtra despues contra la base)."""
    if isinstance(obj, dict):
        return set().union(*(ids_en(v) for v in obj.values())) if obj else set()
    if isinstance(obj, list):
        return set().union(*(ids_en(v) for v in obj)) if obj else set()
    if isinstance(obj, int) and not isinstance(obj, bool):
        obj = str(obj)
    return {obj} if isinstance(obj, str) and DIGITOS.match(obj) else set()


def ids_protegidos(sets: list[str], arboles: list[str], data: Path = RAIZ / "data") -> set[str]:
    """Los temas de las recetas, configs (su pool, reservas, opciones) y arboles nombrados."""
    archivos = [data / "arboles" / f"{a}.json" for a in arboles]
    for n in sets:
        archivos += [data / "set_targets" / f"set_{n}.json", *(data / "set_configs").glob(f"{n}_*.json")]
    ids: set[str] = set()
    for a in archivos:
        if not a.exists():
            raise SystemExit(f"no existe {a}: revisar --proteger / --arbol")
        ids |= ids_en(json.loads(a.read_text(encoding="utf-8")))
    return ids


# --- lo que dice la base (solo lectura)

def ids_de_listas(con, sets: list[str]) -> set[str]:
    """Los temas de las listas de Rekordbox que empiezan con el numero del set (pool, opciones)."""
    ids: set[str] = set()
    for n in sets:
        ids |= {str(c) for (c,) in con.execute(
            "select sp.ContentID from djmdSongPlaylist sp join djmdPlaylist p on p.ID = sp.PlaylistID "
            "where p.Name like ? and p.rb_local_deleted = 0 and sp.rb_local_deleted = 0", (f"{n}%",))}
    return ids


def rutas_de(con, ids: set[str]) -> dict[str, Path]:
    lista = sorted(ids)
    out: dict[str, Path] = {}
    for i in range(0, len(lista), 500):
        trozo = lista[i:i + 500]
        q = f"select ID, FolderPath from djmdContent where rb_local_deleted = 0 and ID in ({','.join('?' * len(trozo))})"
        out |= {str(c): Path(fp) for c, fp in con.execute(q, trozo) if fp}
    return out


# --- clasificar

def indice_fuentes(raices: list[Path]) -> set[tuple[str, int]]:
    """(base, fecha) de cada audio que hoy podria pedirle algo a separar.py."""
    out: set[tuple[str, int]] = set()
    for r in raices:
        for carpeta, subdirs, archivos in os.walk(r):
            subdirs[:] = [d for d in subdirs if Path(carpeta, d) != STEMS]
            for a in archivos:
                p = Path(carpeta) / a
                if p.suffix.lower() in AUDIO:
                    try:
                        out.add((base(p), int(p.stat().st_mtime)))
                    except OSError:
                        continue
    return out


def _fuente(nombre: str) -> tuple[str, int] | None:
    m = re.match(rf"^(.+?)_\d+_\d+_(\d{{9,11}}){SUFIJO}$", nombre)
    return (m.group(1), int(m.group(2))) if m else None


def motivo_stems(nombre: str, edad_s: float, citadas: set[str], medidas: set[str],
                 bases_protegidas: set[str], fuentes: set[tuple[str, int]]) -> tuple[bool, str]:
    """(borrar, motivo) de una carpeta de separacion."""
    if edad_s < EN_CURSO_S:
        return False, "escrita hace menos de una hora"
    if nombre in citadas:
        return False, "citada por nombre en el repo"
    if any(nombre.startswith(b + "_") for b in bases_protegidas):
        return False, "tema protegido (se va a volver a medir)"
    if nombre in medidas:
        return True, "ventana medida y guardada en data/medidas/stems_*.json"
    if not nombre.endswith(SUFIJO):
        return True, "formato viejo de clave: separar.py ya no la pide"
    f = _fuente(nombre)
    if f is None or f not in fuentes:
        return True, "ningun archivo con ese nombre y esa fecha: nadie la vuelve a pedir"
    return False, "su archivo existe y la ventana no esta medida"


def clasificar_stems(carpetas: list[Path], ahora: float, citadas: set[str], medidas: set[str],
                     bases_protegidas: set[str], fuentes: set[tuple[str, int]]) -> list[Item]:
    items = []
    for d in carpetas:
        borrar, motivo = motivo_stems(d.name, ahora - d.stat().st_mtime, citadas, medidas,
                                      bases_protegidas, fuentes)
        items.append(Item("stems", d, tamano(d), borrar, motivo))
    return items


def clasificar_recortes(stems: Path, ahora: float) -> list[Item]:
    items = []
    for f in sorted(stems.glob("*.wav")):
        reciente = ahora - f.stat().st_mtime < EN_CURSO_S
        items.append(Item("recortes", f, f.stat().st_size, not reciente,
                          "escrito hace menos de una hora" if reciente
                          else "entrada de Demucs: separar.py la reescribe si hace falta"))
    return items


def clasificar_transiciones(mixes: Path, ahora: float, dias: float) -> list[Item]:
    items = []
    for f in sorted(mixes.glob("*_mix_transicion_*.wav")):
        if not f.with_suffix(".json").exists():
            borrar, motivo = False, "sin su .json: el render no queda registrado"
        elif ahora - f.stat().st_mtime < dias * 86400:
            borrar, motivo = False, f"de los ultimos {dias:g} dias: puede estar esperando escucha"
        else:
            borrar, motivo = True, "el .json queda; mezclar.py --transicion N la rehace"
        items.append(Item("transiciones", f, f.stat().st_size, borrar, motivo))
    return items


# --- mostrar y borrar

def gb(n: int) -> str:
    return f"{n / 1e9:.2f} GB"


def informe(items: list[Item], detalle: bool) -> None:
    for cat in ("stems", "recortes", "transiciones"):
        de_cat = [i for i in items if i.categoria == cat]
        if not de_cat:
            continue
        va = [i for i in de_cat if i.borrar]
        print(f"\n== {cat}: se borran {len(va)} ({gb(sum(i.bytes for i in va))}), "
              f"quedan {len(de_cat) - len(va)} ({gb(sum(i.bytes for i in de_cat if not i.borrar))})")
        por_motivo: dict[tuple[bool, str], list[Item]] = defaultdict(list)
        for i in de_cat:
            por_motivo[(i.borrar, i.motivo)].append(i)
        for (borrar, motivo), grupo in sorted(por_motivo.items(), key=lambda kv: (not kv[0][0], kv[0][1])):
            print(f"  {'BORRA' if borrar else 'QUEDA'} {len(grupo):4d}  {gb(sum(i.bytes for i in grupo)):>9}  {motivo}")
            if detalle:
                for i in sorted(grupo, key=lambda x: x.ruta.name):
                    print(f"           {i.bytes / 1e6:7.1f} MB  {i.ruta.name}")
    va = [i for i in items if i.borrar]
    print(f"\nTOTAL a borrar: {len(va)} ({gb(sum(i.bytes for i in va))})")


def borrar(items: list[Item]) -> tuple[int, int, list[str]]:
    hechos, liberado, errores = 0, 0, []
    for i in (x for x in items if x.borrar):
        try:
            if i.ruta.is_dir():
                shutil.rmtree(i.ruta)
            else:
                i.ruta.unlink()
        except OSError as err:
            errores.append(f"{i.ruta}: {err}")
            continue
        hechos, liberado = hechos + 1, liberado + i.bytes
    return hechos, liberado, errores


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry", action="store_true", help="solo mostrar (es lo que hace sin --borrar)")
    ap.add_argument("--borrar", action="store_true", help="borrar lo marcado BORRA")
    ap.add_argument("--proteger", nargs="*", default=[], help="sets cuyos temas conservan sus stems")
    ap.add_argument("--arbol", nargs="*", default=[], help="arboles (data/arboles/X.json) protegidos")
    ap.add_argument("--dias", type=float, default=DIAS_TRANSICION, help="edad minima de una transicion")
    ap.add_argument("--solo", nargs="*", choices=["stems", "recortes", "transiciones"],
                    default=["stems", "recortes", "transiciones"])
    ap.add_argument("--detalle", action="store_true", help="listar cada archivo")
    a = ap.parse_args()
    if a.dry and a.borrar:
        sys.exit("--dry y --borrar a la vez: elegir uno")
    ahora = time.time()
    items: list[Item] = []
    if "stems" in a.solo and DEMUCS.exists():
        from plomo import config
        from plomo.mezcla import _abrir_db
        carpetas = sorted(d for d in DEMUCS.iterdir() if d.is_dir())
        medidas_por_id = ventanas_medidas()
        con = _abrir_db()
        protegidos = ids_protegidos(a.proteger, a.arbol) | ids_de_listas(con, a.proteger)
        rutas = rutas_de(con, protegidos | set(medidas_por_id))
        con.close()
        medidas = {clave(rutas[c], d, VENTANA_DESC, rutas[c].stat().st_mtime)
                   for c, ds in medidas_por_id.items() if c in rutas and rutas[c].exists() for d in ds}
        bases = {base(rutas[c]) for c in protegidos if c in rutas}
        print(f"temas protegidos: {len(bases)} con archivo; ventanas medidas: {len(medidas)}")
        fuentes = indice_fuentes([config.MUSIC_LIBRARY_ROOT, RAIZ / "postproduction", config.DOWNLOADS_FOLDER])
        citadas = citados({d.name for d in carpetas}, archivos_del_repo())
        items += clasificar_stems(carpetas, ahora, citadas, medidas, bases, fuentes)
    if "recortes" in a.solo:
        items += clasificar_recortes(STEMS, ahora)
    if "transiciones" in a.solo:
        items += clasificar_transiciones(MIXES, ahora, a.dias)
    informe(items, a.detalle)
    if not a.borrar:
        print("\n(solo mostrar; para borrar, lo mismo con --borrar)")
        return
    hechos, liberado, errores = borrar(items)
    print(f"\nborrados {hechos}, liberados {gb(liberado)}")
    for e in errores:
        print(f"  ERROR {e}")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
