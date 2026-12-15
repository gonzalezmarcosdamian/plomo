# -*- coding: utf-8 -*-
"""Lee el historial del CDJ del pen y lo guarda en data/tandas_pen/, cruzado con la compu.

POR QUE EXISTE (2026-12-15)
El CDJ graba cada tanda en el export.pdb del pen (tablas 11 y 12: HISTORY 001, 002...).
Es lo unico que dice que sono y en que orden: el 15/12 mostro que el DJ toco del #4 al #10
del 168 sin Impossible. Pero Rekordbox lo BORRA del pen en el sync, asi que hay que leerlo
antes de abrir Rekordbox. Los cuatro archivos que habia se armaron a mano.

QUE GUARDA
Por tanda: los temas en orden con su ContentID de la compu, el set del que salieron (la
lista numerada que mas temas comparte) con la posicion de cada uno, y los que se salteo
dentro del tramo que toco. Que se salteo un tema es lo que sono, no un veto: se pregunta.
El cruce es por artista y titulo (los ContentID del pen son otros); si hay dos candidatos,
desempata el nombre de archivo, que Rekordbox recorta en el pen. Si sigue empatado, el tema
queda con `ambiguo` y sin content_id, igual que en las tandas armadas a mano.

La fecha del archivo es la de la lectura: el CDJ graba con su reloj (31/12/2020).

Uso:
    python scripts/historial_cdj.py                     # lee D: y guarda si hay tandas nuevas
    python scripts/historial_cdj.py --dry               # muestra sin guardar
    python scripts/historial_cdj.py --pdb copia/export.pdb --fecha 2026-12-15
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from plomo.matching import clave  # noqa: E402
from plomo.pen import PDB_PEN, Pen, Tema, leer_pen, norm  # noqa: E402

TANDAS = RAIZ / "data" / "tandas_pen"
SET_NUMERADO = re.compile(r"^\s*\d+\.")


@dataclass(frozen=True)
class EnCompu:
    id: str
    titulo: str
    artista: str
    archivo: str


@dataclass(frozen=True)
class Cruce:
    content_id: str | None
    artista: str | None
    ambiguo: tuple[str, ...] | None


def indexar(contenidos: list[EnCompu]) -> tuple[dict[str, list[EnCompu]], dict[str, list[EnCompu]]]:
    """({clave artista+titulo: temas}, {titulo normalizado: temas})."""
    por_clave: dict[str, list[EnCompu]] = {}
    por_titulo: dict[str, list[EnCompu]] = {}
    for c in contenidos:
        por_clave.setdefault(clave(c.artista, c.titulo), []).append(c)
        por_titulo.setdefault(norm(c.titulo), []).append(c)
    return por_clave, por_titulo


def _raiz_archivo(nombre: str) -> str:
    return norm(PurePosixPath(nombre).stem)


def cruzar(tema: Tema, por_clave: dict, por_titulo: dict) -> Cruce:
    """El tema del pen en la compu: por artista y titulo, desempatando por archivo.

    Si el artista no coincide y solo coincide el titulo, lo tiene que confirmar el archivo: un
    "Aura" de otro artista no es este "Aura". Sin confirmacion queda ambiguo, no se adivina.
    """
    candidatos = por_clave.get(clave(tema.artista, tema.titulo))
    solo_titulo = not candidatos
    if solo_titulo:
        candidatos = por_titulo.get(norm(tema.titulo), [])
    if len(candidatos) > 1 or (solo_titulo and candidatos):
        del_pen = _raiz_archivo(tema.ruta)
        por_archivo = [c for c in candidatos if del_pen and _raiz_archivo(c.archivo).startswith(del_pen)]
        if solo_titulo and not por_archivo:
            return Cruce(None, None, tuple(sorted(c.id for c in candidatos)))
        candidatos = por_archivo or candidatos
    if len(candidatos) == 1:
        return Cruce(candidatos[0].id, candidatos[0].artista, None)
    if not candidatos:
        return Cruce(None, None, None)
    return Cruce(None, None, tuple(sorted(c.id for c in candidatos)))


def set_de_referencia(ids: list[str | None], sets: dict[str, tuple[str, list[str]]]) -> str | None:
    """La lista numerada que mas temas comparte con la tanda; empate: el set mas nuevo."""
    tocados = {i for i in ids if i}
    if not tocados:
        return None

    def puntaje(sid: str) -> tuple[int, int]:
        nombre, temas = sets[sid]
        m = re.match(r"\s*(\d+)", nombre)
        return len(tocados & set(temas)), int(m.group(1)) if m else -1

    mejor = max(sets, key=puntaje, default=None)
    return mejor if mejor is not None and puntaje(mejor)[0] > 0 else None


def salteados(posiciones: list[int | None]) -> list[int]:
    """Posiciones del set que quedaron afuera dentro del tramo que se toco."""
    vistas = [p for p in posiciones if p]
    if not vistas:
        return []
    return [p for p in range(min(vistas), max(vistas) + 1) if p not in set(vistas)]


def armar_historia(nombre: str, temas: list[Tema], por_clave: dict, por_titulo: dict,
                   sets: dict[str, tuple[str, list[str]]], titulos: dict[str, str]) -> dict:
    cruces = [cruzar(t, por_clave, por_titulo) for t in temas]
    sid = set_de_referencia([c.content_id for c in cruces], sets)
    orden = sets[sid][1] if sid else []
    pos = [orden.index(c.content_id) + 1 if c.content_id in orden else None for c in cruces]
    historia = {
        "nombre_en_pen": nombre,
        "temas": [{"pos": i, "title": t.titulo, "content_id": c.content_id, "artist": c.artista,
                   "ambiguo": list(c.ambiguo) if c.ambiguo else None, "pos_en_set": p}
                  for i, (t, c, p) in enumerate(zip(temas, cruces, pos, strict=True), 1)],
    }
    if sid:
        historia["set"] = {"id": sid, "nombre": sets[sid][0],
                           "salteados": [{"pos": p, "title": titulos.get(orden[p - 1], "?")}
                                         for p in salteados(pos)]}
    return historia


def huella(historia: dict) -> tuple[str, ...]:
    """Lo que identifica una tanda entre lecturas: los titulos del pen en orden.

    Del pen y no del cruce con la compu: un import nuevo puede cambiar el cruce y la misma tanda
    se guardaba otra vez como nueva.
    """
    return tuple(norm(t.get("title")) for t in historia["temas"])


def amplia(h: tuple[str, ...], vistas: set[tuple[str, ...]]) -> bool:
    """La tanda es una ya guardada mas los temas que el CDJ le sumo despues."""
    return any(len(v) < len(h) and h[:len(v)] == v for v in vistas)


def ya_guardadas(carpeta: Path) -> set[tuple[str, ...]]:
    out = set()
    for f in sorted(carpeta.glob("pen_*.json")):
        for h in json.loads(f.read_text(encoding="utf-8")).get("historias", []):
            out.add(huella(h))
    return out


def contexto(historias: list[dict]) -> str:
    partes = []
    for h in historias:
        s = h.get("set")
        texto = f"{h['nombre_en_pen']}: {len(h['temas'])} temas"
        if s:
            posiciones = [t["pos_en_set"] for t in h["temas"] if t["pos_en_set"]]
            texto += f" de {s['nombre']} (#{min(posiciones)} a #{max(posiciones)})"
            if s["salteados"]:
                texto += ", sin " + ", ".join(f"#{x['pos']} {x['title']}" for x in s["salteados"])
        partes.append(texto)
    return ("; ".join(partes) + ". Es lo que sono, no una opinion suya: lo salteado se pregunta, "
            "no es un veto.")


def leer_compu() -> tuple[list[EnCompu], dict[str, tuple[str, list[str]]]]:
    import sqlcipher3
    from plomo import config
    con = sqlcipher3.connect(f"file:{config.REKORDBOX_DB_PATH}?mode=ro", uri=True)
    con.execute(f"PRAGMA key='{config.SQLCIPHER_KEY}'")
    con.execute("PRAGMA cipher_compatibility=4")
    contenidos = [EnCompu(str(i), t or "", a or "", f or "") for i, t, a, f in con.execute(
        "SELECT c.ID, c.Title, a.Name, c.FileNameL FROM djmdContent c "
        "LEFT JOIN djmdArtist a ON a.ID=c.ArtistID WHERE c.rb_local_deleted=0")]
    sets: dict[str, tuple[str, list[str]]] = {}
    for pid, nombre in con.execute("SELECT ID, Name FROM djmdPlaylist WHERE Attribute=0 AND rb_local_deleted=0"):
        if SET_NUMERADO.match(nombre or ""):
            sets[str(pid)] = (nombre, [str(r[0]) for r in con.execute(
                "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID=? AND rb_local_deleted=0 ORDER BY TrackNo",
                (pid,))])
    con.close()
    return contenidos, sets


def tandas_nuevas(pen: Pen, carpeta: Path = TANDAS) -> list[dict]:
    """Las tandas del pen cruzadas con la compu, sin las que ya estan guardadas."""
    if not pen.historias:
        return []
    contenidos, sets = leer_compu()
    por_clave, por_titulo = indexar(contenidos)
    titulos = {c.id: c.titulo for c in contenidos}
    vistas = ya_guardadas(carpeta)
    historias = [armar_historia(h.nombre, [pen.temas[t] for t in h.temas if t in pen.temas],
                                por_clave, por_titulo, sets, titulos) for h in pen.historias if h.temas]
    nuevas = [h for h in historias if huella(h) not in vistas]
    for h in nuevas:
        if amplia(huella(h), vistas):
            h["amplia_una_guardada"] = True
    return nuevas


def guardar(historias: list[dict], pdb: Path, fecha: str, carpeta: Path = TANDAS) -> Path:
    destino = carpeta / f"pen_{fecha}.json"
    n = 2
    while destino.exists():
        destino = carpeta / f"pen_{fecha}_{n}.json"
        n += 1
    datos = {"fuente": f"{pdb.as_posix()} (tablas 11-12, historial del CDJ), leido el {fecha} "
                       "con scripts/historial_cdj.py",
             "contexto": contexto(historias), "historias": historias}
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return destino


def resumen(historias: list[dict]) -> list[str]:
    lineas = []
    for h in historias:
        s = h.get("set")
        lineas.append(f"{h['nombre_en_pen']}" + (f"  (de {s['nombre']})" if s else "  (sin set de referencia)")
                      + ("  AMPLIA UNA YA GUARDADA" if h.get("amplia_una_guardada") else ""))
        for t in h["temas"]:
            donde = f"#{t['pos_en_set']}" if t["pos_en_set"] else "  -"
            marca = "  AMBIGUO" if t["ambiguo"] else ("  NO ESTA EN LA COMPU" if not t["content_id"] else "")
            lineas.append(f"  {t['pos']:2d}. {donde:>4} {t['title']}{marca}")
        if s and s["salteados"]:
            lineas.append("  salteados: " + ", ".join(f"#{x['pos']} {x['title']}" for x in s["salteados"]))
    return lineas


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pdb", type=Path, default=PDB_PEN)
    ap.add_argument("--fecha", default=dt.date.today().isoformat())
    ap.add_argument("--dry", action="store_true", help="mostrar sin guardar")
    a = ap.parse_args()
    if not a.pdb.exists():
        raise SystemExit(f"no esta {a.pdb}: el pen no esta enchufado")
    pen = leer_pen(a.pdb)
    nuevas = tandas_nuevas(pen)
    print(f"{a.pdb}: {len(pen.historias)} tandas en el pen, {len(nuevas)} sin guardar")
    print("\n".join(resumen(nuevas)))
    if nuevas and not a.dry:
        print(f"guardado: {guardar(nuevas, a.pdb, a.fecha)}")


if __name__ == "__main__":
    main()
