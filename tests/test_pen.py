# -*- coding: utf-8 -*-
"""El lector del export.pdb y la comparacion del pen con la compu."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from plomo.pen import HEAP, Nodo, comparar, filas, lugares_de_fila  # noqa: E402

LP = 4096
FILA = 12          # una entrada de lista: indice, tema, lista


def pagina(n_filas: int, borradas: frozenset[int] = frozenset(), flags: int = 0x24) -> bytes:
    """Un pdb de dos paginas: la 0 de cabecera y la 1 con `n_filas` entradas de lista."""
    b = bytearray(LP * 2)
    base = LP
    struct.pack_into("<I", b, base + 12, 1)                   # siguiente: ella misma
    vivas = n_filas - len(borradas)
    empaquetado = n_filas | vivas << 13
    b[base + 0x18:base + 0x1B] = empaquetado.to_bytes(3, "little")
    b[base + 0x1B] = flags
    for k in range(n_filas):
        struct.pack_into("<III", b, base + HEAP + k * FILA, k + 1, 1000 + k, 7)
    for g in range((n_filas - 1) // 16 + 1):
        fin = base + LP - g * 0x24
        presentes = 0
        for j in range(16):
            k = g * 16 + j
            if k >= n_filas:
                break
            struct.pack_into("<H", b, fin - 6 - 2 * j, k * FILA)
            if k not in borradas:
                presentes |= 1 << j
        struct.pack_into("<H", b, fin - 4, presentes)
    return bytes(b)


@pytest.mark.unit
class TestFilas:
    def test_una_pagina_llena_de_entradas_se_lee_entera(self):
        # 284 = 0x11C: el byte 0x18 solo dice 28, que es lo que leia el lector viejo
        b = pagina(284)
        assert b[LP + 0x18] == 28
        assert lugares_de_fila(b, LP) == 284
        indices = [struct.unpack_from("<I", b, r)[0] for r in filas(b, LP, 1, 1)]
        assert indices == list(range(1, 285))

    def test_salta_las_filas_borradas(self):
        b = pagina(40, borradas=frozenset({0, 17, 39}))
        indices = [struct.unpack_from("<I", b, r)[0] for r in filas(b, LP, 1, 1)]
        assert len(indices) == 37 and 1 not in indices and 18 not in indices and 40 not in indices

    def test_una_pagina_de_indice_no_tiene_filas(self):
        assert list(filas(pagina(10, flags=0x64), LP, 1, 1)) == []


def lista(ruta: str, *temas: str) -> Nodo:
    return Nodo(ruta, tuple(ruta.split("/")), False, temas)


def carpeta(ruta: str) -> Nodo:
    return Nodo(ruta, tuple(ruta.split("/")), True)


@pytest.mark.unit
class TestComparar:
    def test_iguales(self):
        compu = [carpeta("Pro"), lista("Pro/168", "a", "b")]
        inf = comparar([carpeta("Pro"), lista("Pro/168", "a", "b ")], compu)
        assert inf.ok and len(inf.iguales) == 2

    def test_renombrada_falta_la_nueva_y_sobra_la_vieja(self):
        compu = [carpeta("Pro"), lista("Pro/168. NAVIDAD 2026", "a")]
        inf = comparar([carpeta("Pro"), lista("Pro/168. After Bibi", "a")], compu)
        assert [n.nombre for n in inf.faltan] == ["Pro / 168. NAVIDAD 2026"]
        assert [n.nombre for n in inf.viejas] == ["Pro / 168. After Bibi"]

    def test_una_carpeta_vieja_se_informa_sin_sus_hijas(self):
        pen = [carpeta("Pro"), carpeta("Pro/Navidad · Árbol"), lista("Pro/Navidad · Árbol/1 · Tronco", "a")]
        inf = comparar(pen, [carpeta("Pro")])
        assert [n.nombre for n in inf.viejas] == ["Pro / Navidad · Árbol"]

    def test_otros_temas_es_distinta(self):
        inf = comparar([lista("Pro/168", "a", "c")], [lista("Pro/168", "a", "b")])
        assert len(inf.distintas) == 1 and not inf.ok

    def test_dos_copias_en_el_pen_es_duplicada(self):
        inf = comparar([lista("Pro/168", "a"), lista("Pro/168", "a")], [lista("Pro/168", "a")])
        assert len(inf.duplicadas) == 1

    def test_nombre_repetido_en_la_compu_no_es_duplicada(self):
        compu = [lista("Pro/x", "a"), lista("Pro/x", "b")]
        inf = comparar([lista("Pro/x", "b"), lista("Pro/x", "a")], compu)
        assert inf.ok and len(inf.iguales) == 2

    def test_peak_y_peak_mas_son_listas_distintas(self):
        compu = [lista("Pro/[PEAK]", "a"), lista("Pro/[PEAK+]", "b")]
        assert comparar([lista("Pro/[PEAK]", "a"), lista("Pro/[PEAK+]", "b")], compu).ok

    def test_lo_que_no_cuelga_de_una_raiz_del_pen_no_se_espera(self):
        compu = [lista("Pro/168", "a"), lista("CUE Analysis Playlist")]
        assert comparar([lista("Pro/168", "a")], compu).ok
