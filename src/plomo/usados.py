# -*- coding: utf-8 -*-
"""En que sets estuvo alguna vez un tema, aunque el DJ lo haya sacado despues.

POR QUE EXISTE
El 2026-12-14 los tres reemplazos del 168 ya habian estado en sets suyos y los
habia sacado: "estas incluyendo temas que ya hemos tenido en sets, no quiere
decir que no los podaos tener pero ya los he sacado alguna vez". `tocados` no lo
veia: mira lo que paso por el CDJ, no lo que entro y salio de una lista.

INFORMA, NO FILTRA. El mismo dijo que se pueden tener. Lo que no puede pasar es
proponerlo como nuevo sin avisarle.

Mira las listas numeradas de Rekordbox y todas las versiones de
data/set_targets en git, porque un tema que saco ya no esta en la version de hoy.

`otra_version` existe por Tuesday Maybe: tenia la mezcla de Guy J en el 51, y
comparar el titulo entero la daba por nunca usada.

Uso:
    python -m plomo.usados "Way Out West" "Tuesday Maybe"
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import sqlcipher3

from . import config
from .tocados import normalizar

RAIZ = Path(__file__).resolve().parents[2]
TARGETS = "data/set_targets"

# Los unicos sets que salieron a la pista. "los set que toque son 150 y 159
# solamente ... cualquier otro set puede ser reutilizado" (el DJ, 2026-12-17).
# Avisar de los demas era ruido: lo hacia dudar de temas que puede usar.
SETS_TOCADOS = frozenset({"150", "159"})
_NUMERO = re.compile(r"(?:set )?(\d+)")


def en_sets_tocados(donde: list[str]) -> list[str]:
    """De las listas donde estuvo un tema ('150. Session ...', 'set 159'), los sets tocados, sin repetir."""
    nums = {m.group(1) for d in donde if (m := _NUMERO.match(d))}
    return sorted(nums & SETS_TOCADOS, key=int)
_SET_NUMERADO = re.compile(r"^\d{2,3}\.\s")
_SIN_REMIX = re.compile(r"\((original|extended)[^)]*\)", re.I)
_PARENTESIS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_FEAT = re.compile(r"\s(feat|ft)\.?\s.*$", re.I)


def titulo_base(titulo: str) -> str:
    """El tema sin version: 'Tuesday Maybe (Guy J Extended Mix)' -> 'tuesdaymaybe'."""
    return normalizar(_FEAT.sub("", _PARENTESIS.sub("", titulo or "")))


def version(titulo: str) -> str:
    """El tema con su remix, sin que 'Original Mix' o 'Extended Mix' lo hagan otro."""
    return normalizar(_SIN_REMIX.sub("", titulo or ""))


def artistas(texto: str) -> frozenset[str]:
    partes = re.split(r",|&| feat\.? | ft\.? | x ", texto or "", flags=re.I)
    return frozenset(filter(None, (normalizar(p) for p in partes)))


def _de_rekordbox() -> list[tuple[str, str, str]]:
    con = sqlcipher3.connect(f"file:{config.REKORDBOX_DB_PATH}?mode=ro", uri=True)
    try:
        con.execute(f"PRAGMA key='{config.SQLCIPHER_KEY}'")
        con.execute("PRAGMA cipher_compatibility=4")
        filas = con.execute("""
            SELECT a.Name, c.Title, p.Name
              FROM djmdSongPlaylist sp
              JOIN djmdPlaylist p ON p.ID = sp.PlaylistID
              JOIN djmdContent  c ON c.ID = sp.ContentID
              LEFT JOIN djmdArtist a ON a.ID = c.ArtistID
             WHERE sp.rb_local_deleted = 0 AND p.rb_local_deleted = 0
        """).fetchall()
    finally:
        con.close()
    return [(a or "", t or "", p) for a, t, p in filas if _SET_NUMERADO.match(p or "")]


def _de_git() -> list[tuple[str, str, str]]:
    """Los temas de cada version que tuvo cada set, incluidas las que ya no estan."""
    salida = subprocess.run(
        ["git", "log", "--all", "--format=%H", "--name-only", "--", TARGETS],
        cwd=RAIZ, capture_output=True, encoding="utf-8", check=True).stdout
    commit, versiones = "", set()
    for linea in salida.splitlines():
        if re.fullmatch(r"[0-9a-f]{40}", linea):
            commit = linea
        elif linea.startswith(TARGETS):
            versiones.add(f"{commit}:{linea}")
    orden = sorted(versiones)
    datos = subprocess.run(
        ["git", "cat-file", "--batch"], cwd=RAIZ, check=True, capture_output=True,
        input="".join(f"{v}\n" for v in orden).encode()).stdout
    filas, i = [], 0
    for v in orden:
        fin = datos.index(b"\n", i)
        cabecera = datos[i:fin].split()
        i = fin + 1
        if cabecera[-1] == b"missing":     # el commit lo borro
            continue
        largo = int(cabecera[2])
        cuerpo, i = datos[i:i + largo], i + largo + 1
        try:
            receta = json.loads(cuerpo)
        except ValueError:                 # una receta vieja a medio escribir no es un set
            continue
        nombre = Path(v.split(":", 1)[1]).stem.replace("set_", "set ")
        temas = receta.get("tracks", []) if isinstance(receta, dict) else []
        filas += [(t.get("artist", ""), t.get("title", ""), nombre)
                  for t in temas if isinstance(t, dict)]
    return filas


@lru_cache(maxsize=1)
def _indice() -> dict[str, tuple[tuple[frozenset[str], str, str], ...]]:
    indice: dict[str, set] = {}
    for artista, titulo, donde in _de_rekordbox() + _de_git():
        base = titulo_base(titulo)
        if base:
            indice.setdefault(base, set()).add((artistas(artista), version(titulo), donde))
    return {k: tuple(v) for k, v in indice.items()}


def buscar(artista: str, titulo: str, indice: dict | None = None) -> dict[str, list[str]]:
    """{"misma": [sets], "otra_version": [sets]}. Vacios = nunca estuvo en un set."""
    indice = _indice() if indice is None else indice
    quienes, esta = artistas(artista), version(titulo)
    hallados = [(v == esta, donde) for a, v, donde in indice.get(titulo_base(titulo), ())
                if a & quienes]
    return {"misma": sorted({d for igual, d in hallados if igual}),
            "otra_version": sorted({d for igual, d in hallados if not igual})}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit('uso: python -m plomo.usados "Artista" "Titulo"')
    sys.stdout.reconfigure(encoding="utf-8")
    r = buscar(sys.argv[1], sys.argv[2])
    print("misma version:", ", ".join(r["misma"]) or "nunca")
    print("otra version: ", ", ".join(r["otra_version"]) or "nunca")
