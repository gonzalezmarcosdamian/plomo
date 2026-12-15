# -*- coding: utf-8 -*-
"""El pen de Rekordbox: leer su export.pdb y compararlo con la biblioteca de la compu.

export.pdb es DeviceSQL de Pioneer (la spec es rekordbox_pdb.ksy de Deep Symmetry): no es
SQLite y pyrekordbox no lo lee. exportLibrary.db (la OneLibrary) va cifrado con otra clave.
Rekordbox escribe los dos RECIEN AL CERRARSE: leer despues de cerrarlo, o se ve el pen de antes.

EL CONTADOR DE FILAS (2026-12-15)
Los bytes 0x18-0x1A de cada pagina son dos contadores empaquetados: 13 bits de "lugares de
fila" (los usados alguna vez, borrados incluidos) y 11 de filas vivas. El lector viejo tomaba
el byte 0x18 solo, que es la parte baja del primero: una pagina con 284 lugares (0x11C) se
leia como 28. Las entradas de listas son filas de 12 bytes y una pagina de 4 KB guarda 284,
asi que el corte pegaba justo ahi: 21 a 23 listas por pen con temas de menos.
"""
from __future__ import annotations

import re
import struct
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

PDB_PEN = Path("D:/PIONEER/rekordbox/export.pdb")
T_TEMAS, T_ARTISTAS, T_ARBOL, T_ENTRADAS = 0, 2, 7, 8
T_HISTORIAS, T_ENTRADAS_HISTORIA = 11, 12
HEAP = 0x28
GRUPO = 0x24                  # 16 offsets de fila + 2 bytes de presentes + 2 de relleno
FILAS_POR_GRUPO = 16
PAGINA_INDICE = 0x40          # flag de pagina de indice: no tiene filas
MASCARA_LUGARES = 0x1FFF      # 13 bits
STR_TITULO, STR_RUTA = 17, 20
RAIZ = 0


# ------------------------------------------------------------------ DeviceSQL


def cadena(b: bytes, o: int) -> str:
    """DeviceSQL string: corta ASCII (bit 0 en 1), larga ASCII (0x40) o UTF-16 (0x90)."""
    k = b[o]
    if k & 1:
        n = k >> 1
        return b[o + 1:o + n].decode("ascii", "replace")
    n = struct.unpack_from("<H", b, o + 1)[0]
    txt = b[o + 4:o + n]
    return txt.decode("utf-16-le" if k == 0x90 else "ascii", "replace")


def lugares_de_fila(b: bytes, base: int) -> int:
    """Cuantos lugares de fila tiene la pagina: los 13 bits bajos de 0x18-0x1A."""
    empaquetado = b[base + 0x18] | b[base + 0x19] << 8 | b[base + 0x1A] << 16
    return empaquetado & MASCARA_LUGARES


def filas(b: bytes, lp: int, primera: int, ultima: int) -> Iterator[int]:
    """Offsets absolutos de las filas vivas de una tabla, recorriendo sus paginas."""
    p, vistas = primera, set()
    while p not in vistas:
        vistas.add(p)
        base = p * lp
        sig = struct.unpack_from("<I", b, base + 12)[0]
        n = lugares_de_fila(b, base)
        if b[base + 0x1B] & PAGINA_INDICE == 0 and n:
            for g in range((n - 1) // FILAS_POR_GRUPO + 1):
                fin = base + lp - g * GRUPO
                presentes = struct.unpack_from("<H", b, fin - 4)[0]
                for k in range(FILAS_POR_GRUPO):
                    if g * FILAS_POR_GRUPO + k >= n:
                        break
                    if presentes & (1 << k):
                        yield base + HEAP + struct.unpack_from("<H", b, fin - 6 - 2 * k)[0]
        if p == ultima:
            break
        p = sig


def tablas(b: bytes) -> tuple[int, dict[int, tuple[int, int]]]:
    """(largo de pagina, {tipo de tabla: (primera pagina, ultima)})."""
    lp, ntab = struct.unpack_from("<II", b, 4)
    out = {}
    for i in range(ntab):
        tipo, _, prim, ult = struct.unpack_from("<IIII", b, 0x1C + 16 * i)
        out[tipo] = (prim, ult)
    return lp, out


# ------------------------------------------------------------------ el pen


@dataclass(frozen=True)
class Tema:
    id: int
    titulo: str
    artista: str
    ruta: str          # ruta en el pen; Rekordbox recorta el nombre del archivo


@dataclass(frozen=True)
class Lista:
    id: int
    nombre: str
    padre: int
    es_carpeta: bool
    orden: int


@dataclass(frozen=True)
class Historia:
    """Una tanda grabada por el CDJ: HISTORY 001, 002... con los temas en el orden que sonaron."""
    id: int
    nombre: str
    temas: tuple[int, ...]


@dataclass(frozen=True)
class Pen:
    temas: dict[int, Tema] = field(default_factory=dict)
    listas: dict[int, Lista] = field(default_factory=dict)
    entradas: dict[int, tuple[int, ...]] = field(default_factory=dict)   # lista -> temas en orden
    historias: tuple[Historia, ...] = ()


def _artistas(b: bytes, lp: int, rango: tuple[int, int]) -> dict[int, str]:
    out = {}
    for r in filas(b, lp, *rango):
        subtipo, _, aid = struct.unpack_from("<HHI", b, r)
        ofs = struct.unpack_from("<H", b, r + 0x0A)[0] if subtipo == 0x64 else b[r + 9]
        out[aid] = cadena(b, r + ofs)
    return out


def _ordenadas(pares: Iterable[tuple[int, int, int]]) -> dict[int, tuple[int, ...]]:
    """{grupo: (tema, tema, ...)} ordenado por indice, desde (grupo, indice, tema)."""
    juntas: dict[int, list[tuple[int, int]]] = {}
    for grupo, i, tid in pares:
        juntas.setdefault(grupo, []).append((i, tid))
    return {g: tuple(t for _, t in sorted(v)) for g, v in juntas.items()}


def leer_pen(ruta: Path = PDB_PEN) -> Pen:
    b = ruta.read_bytes()
    lp, tab = tablas(b)
    artistas = _artistas(b, lp, tab[T_ARTISTAS]) if T_ARTISTAS in tab else {}
    temas = {}
    for r in filas(b, lp, *tab[T_TEMAS]):
        aid, tid = struct.unpack_from("<II", b, r + 0x44)
        ofs = struct.unpack_from("<21H", b, r + 0x5E)
        temas[tid] = Tema(tid, cadena(b, r + ofs[STR_TITULO]), artistas.get(aid, ""), cadena(b, r + ofs[STR_RUTA]))
    listas = {}
    for r in filas(b, lp, *tab[T_ARBOL]):
        padre, _, orden, pid, carpeta = struct.unpack_from("<IIIII", b, r)
        listas[pid] = Lista(pid, cadena(b, r + 20), padre, bool(carpeta), orden)
    entradas = _ordenadas((pid, i, tid) for i, tid, pid in
                          (struct.unpack_from("<III", b, r) for r in filas(b, lp, *tab[T_ENTRADAS])))
    historias: tuple[Historia, ...] = ()
    if T_HISTORIAS in tab and T_ENTRADAS_HISTORIA in tab:
        nombres = {struct.unpack_from("<I", b, r)[0]: cadena(b, r + 4) for r in filas(b, lp, *tab[T_HISTORIAS])}
        temas_h = _ordenadas((hid, i, tid) for tid, hid, i in
                             (struct.unpack_from("<III", b, r) for r in filas(b, lp, *tab[T_ENTRADAS_HISTORIA])))
        historias = tuple(Historia(h, nombres.get(h, f"HISTORY {h}"), temas_h.get(h, ()))
                          for h in sorted(set(nombres) | set(temas_h)))
    return Pen(temas, listas, entradas, historias)


# ------------------------------------------------------------------ pen contra compu


def norm(s: str | None) -> str:
    """Para cruzar nombres de fuentes distintas (OCR, Muzpa): sin tildes, sin signos, minusculas."""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def igual_nombre(s: str | None) -> str:
    """Para comparar el pen con la compu, que llevan el mismo texto: solo espacios y mayusculas.

    norm() no sirve aca: junta "[PEAK]" con "[PEAK+]", que son dos listas distintas.
    """
    return " ".join(unicodedata.normalize("NFC", s or "").split()).casefold()


@dataclass(frozen=True)
class Nodo:
    """Una lista o carpeta, de cualquiera de los dos lados, con su ruta desde la raiz."""
    id: str
    ruta: tuple[str, ...]
    es_carpeta: bool
    temas: tuple[str, ...] = ()     # titulos en orden

    @property
    def clave(self) -> tuple[str, ...]:
        return tuple(igual_nombre(n) for n in self.ruta)

    @property
    def nombre(self) -> str:
        return " / ".join(self.ruta)


def nodos(listas: dict, padre_de: dict, nombre_de: dict, es_carpeta: dict, temas: dict) -> list[Nodo]:
    """Nodos con su ruta, desde diccionarios por id. Corta ciclos y huerfanos."""
    out = []
    for i in listas:
        ruta, actual, vistos = [], i, set()
        while actual in nombre_de and actual not in vistos:
            vistos.add(actual)
            ruta.append(nombre_de[actual])
            actual = padre_de.get(actual)
        out.append(Nodo(str(i), tuple(reversed(ruta)), es_carpeta[i], tuple(temas.get(i, ()))))
    return out


def nodos_del_pen(pen: Pen) -> list[Nodo]:
    titulos = {lid: tuple(pen.temas[t].titulo if t in pen.temas else "?" for t in ts)
               for lid, ts in pen.entradas.items()}
    return nodos(pen.listas, {i: x.padre for i, x in pen.listas.items()},
                 {i: x.nombre for i, x in pen.listas.items()},
                 {i: x.es_carpeta for i, x in pen.listas.items()}, titulos)


def nodos_de_la_compu(con) -> list[Nodo]:
    """Listas y carpetas vivas de master.db (conexion sqlcipher ya abierta y con clave)."""
    filas_ = con.execute("SELECT ID, Name, ParentID, Attribute FROM djmdPlaylist WHERE rb_local_deleted=0").fetchall()
    temas: dict[str, list[str]] = {}
    for pid, titulo in con.execute(
            "SELECT s.PlaylistID, c.Title FROM djmdSongPlaylist s JOIN djmdContent c ON c.ID=s.ContentID "
            "WHERE s.rb_local_deleted=0 ORDER BY s.PlaylistID, s.TrackNo"):
        temas.setdefault(str(pid), []).append(titulo or "")
    ids = {str(i): (n, str(p), a) for i, n, p, a in filas_}
    return nodos(ids, {i: v[1] for i, v in ids.items()}, {i: v[0] for i, v in ids.items()},
                 {i: v[2] == 1 for i, v in ids.items()}, temas)


@dataclass(frozen=True)
class Informe:
    iguales: tuple[Nodo, ...]
    faltan: tuple[Nodo, ...]                       # de la compu, no estan en el pen
    distintas: tuple[tuple[Nodo, Nodo], ...]       # (compu, pen) con otros temas
    duplicadas: tuple[tuple[Nodo, ...], ...]       # misma ruta mas de una vez en el pen
    viejas: tuple[Nodo, ...]                       # del pen, su ruta ya no existe en la compu

    @property
    def ok(self) -> bool:
        return not (self.faltan or self.distintas or self.duplicadas or self.viejas)


def _por_clave(nodos_: Iterable[Nodo]) -> dict[tuple[str, ...], list[Nodo]]:
    out: dict[tuple[str, ...], list[Nodo]] = {}
    for n in nodos_:
        out.setdefault(n.clave, []).append(n)
    return out


def _mismos_temas(a: Nodo, b: Nodo) -> bool:
    return tuple(map(igual_nombre, a.temas)) == tuple(map(igual_nombre, b.temas))


def _mismo(c: Nodo, p: Nodo) -> bool:
    return c.es_carpeta == p.es_carpeta and (c.es_carpeta or _mismos_temas(c, p))


def comparar(pen: list[Nodo], compu: list[Nodo], raices: Iterable[str] = ()) -> Informe:
    """Lo que el Sync Manager lleva (todo lo que cuelga de las raices del pen) contra el pen.

    `raices`: nombres de raiz que se esperan ademas de las que el pen tiene ahora. Sin eso, una raiz
    que desaparece del pen (borrada o renombrada en la compu) deja de esperarse y el pen da "ok".
    Una carpeta vieja se informa sola: sus hijas se van con ella.
    """
    claves_raiz = {n.clave[0] for n in pen if n.clave} | {igual_nombre(r) for r in raices}
    en_pen = _por_clave(pen)
    en_compu = _por_clave(n for n in compu if n.clave and n.clave[0] in claves_raiz)
    iguales, faltan, distintas, duplicadas = [], [], [], []
    for clave, de_compu in en_compu.items():
        copias = en_pen.get(clave, [])
        if len(copias) > len(de_compu):
            duplicadas.append(tuple(copias))
            continue
        # Con nombres repetidos, cada lista busca primero su par por temas; recien lo que queda se
        # aparea en orden (distinta) o falta. Asi una copia no le quita el par a otra.
        libres, sin_par = list(copias), []
        for c in de_compu:
            par = next((p for p in libres if _mismo(c, p)), None)
            if par is None:
                sin_par.append(c)
            else:
                libres.remove(par)
                iguales.append(c)
        distintas += list(zip(sin_par, libres))
        faltan += sin_par[len(libres):]
    claves_compu = {n.clave for n in compu}
    viejas_todas = [n for n in pen if n.clave not in claves_compu]
    carpetas_viejas = {n.clave for n in viejas_todas if n.es_carpeta}
    viejas = [n for n in viejas_todas
              if not any(n.clave[:k] in carpetas_viejas for k in range(1, len(n.clave)))]
    return Informe(tuple(iguales), tuple(faltan), tuple(distintas), tuple(duplicadas), tuple(viejas))
