# -*- coding: utf-8 -*-
"""Avisar si un tema ya estuvo en un set: lo que decide es que cuenta como el mismo."""
from plomo.usados import artistas, buscar, titulo_base, version


def _indice(*filas):
    return {titulo_base(t): ((artistas(a), version(t), d),) for a, t, d in filas}


def test_original_y_extended_son_el_mismo_tema():
    i = _indice(("Emi Galvan", "Around the World", "42. Mi Sonido"))
    assert buscar("Emi Galvan", "Around the World (Extended Mix)", i) == {
        "misma": ["42. Mi Sonido"], "otra_version": []}


def test_otra_mezcla_avisa_aparte():
    # Tuesday Maybe entro al 51 en la version de Guy J: no es el mismo archivo, pero
    # el DJ ya tuvo el tema, y darlo por nuevo es el error que esto evita.
    i = _indice(("Way Out West", "Tuesday Maybe (Guy J Extended Mix)", "51. Guy J"))
    assert buscar("Way Out West", "Tuesday Maybe (Extended Mix)", i) == {
        "misma": [], "otra_version": ["51. Guy J"]}


def test_mismo_titulo_de_otro_artista_no_cuenta():
    i = _indice(("Maik Loewen", "Middle of Nowhere", "12. Otro"))
    assert buscar("Enamour, Y Bryan", "Middle of Nowhere", i) == {
        "misma": [], "otra_version": []}


def test_alcanza_con_un_artista_en_comun_y_sin_tildes():
    i = _indice(("Sébastien Léger, Lost Miracle", "Extassy", "90. X"))
    assert buscar("Sebastien Leger", "Extassy (Original Mix)", i)["misma"] == ["90. X"]


def test_titulo_base_saca_remix_sello_y_feat():
    assert titulo_base("Dive (feat. Courtney Storm) (Extended Mix) [Colorize]") == "dive"
    assert titulo_base("Muse feat. Kate Morgan (L.GU. Extended Mix)") == "muse"
