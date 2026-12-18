# -*- coding: utf-8 -*-
"""estado_sets junta receta, Spotify, Rekordbox, revisar_set y el pen sin escribir nada."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import estado_sets as E  # noqa: E402
from pasar_a_rekordbox import Lista  # noqa: E402

RECETA = {"name": "168. NAVIDAD 2026 — 2h11", "_nota": "v24 (2026-12-17): sale Earthrise",
          "tracks": [{"content_id": "1", "artist": "A", "title": "Uno"},
                     {"content_id": "2", "artist": "B", "title": "Dos"},
                     {"content_id": "3", "artist": "C", "title": "Tres"}],
          "_pool": {"nombre": "168 · Pool", "tracks": [{"content_id": "9"}]}}
MATCHES = {"1": {"uri": "u1", "nombre": "A - Uno"}, "2": {"uri": "u2", "nombre": "B - Dos"}}


@pytest.mark.unit
@pytest.mark.parametrize("nota, version", [
    ("v24 (2026-12-17): sale Earthrise", "v24"),
    (["v3: lo nuevo", "v2: lo viejo"], "v3"),
    ("sin numero", None),
    (None, None),
])
def test_la_version_sale_del_principio_del_nota(nota, version):
    assert E.version_de(nota) == version


@pytest.mark.unit
def test_la_linea_de_la_receta():
    assert E.linea_receta("168", RECETA, True) == "  168  v24 · 3 temas · pool 1 · 168. NAVIDAD 2026 — 2h11"
    assert E.linea_receta("168", RECETA, False) == "  168  v24 · 3 temas · 168. NAVIDAD 2026 — 2h11"


@pytest.mark.unit
def test_el_pool_por_defecto_es_el_que_tiene_nombre():
    assert E.pools_por_defecto({"168": RECETA, "169": {"tracks": []}}) == {"168"}


@pytest.mark.unit
def test_los_temas_sin_match_se_cuentan_aparte_sin_buscar():
    assert E.uris_de_receta(RECETA, MATCHES) == (["u1", "u2"], ["C - Tres"])


@pytest.mark.unit
def test_spotify_igual_a_la_receta_coincide():
    ok, lineas = E.comparar_spotify(RECETA, RECETA["name"], ["u1", "u2"], MATCHES, None)
    assert ok and lineas[0].startswith("coincide: ") and "1 sin match guardado" in lineas[0]


@pytest.mark.unit
def test_spotify_distinto_dice_que_cambio_y_si_lo_toco_el_dj():
    previo = {"uris": ["u1", "u2"], "fecha": "2026-12-17"}
    ok, lineas = E.comparar_spotify(RECETA, RECETA["name"], ["u2", "u1", "u7"], MATCHES, previo)
    assert not ok and lineas[0].startswith("NO coincide")
    assert any("u7" in x and "(en Spotify, no en la receta)" in x for x in lineas)
    assert lineas[-1].endswith("(Spotify manda: bajarlo a la receta)")


@pytest.mark.unit
def test_spotify_como_se_publico_dice_que_falta_publicar():
    ok, lineas = E.comparar_spotify(RECETA, RECETA["name"], ["u1"], MATCHES, {"uris": ["u1"]})
    assert not ok and lineas[-1] == "  Spotify sigue como se publico: falta publicar la receta"


@pytest.mark.unit
def test_otro_nombre_en_spotify_no_coincide():
    ok, lineas = E.comparar_spotify(RECETA, "168. NAVIDAD 2026 — 2h17", ["u1", "u2"], MATCHES, None)
    assert not ok and "el nombre en Spotify es" in lineas[1]


@pytest.mark.unit
def test_de_revisar_set_quedan_los_encabezados():
    salida = "\n== 1. Pases sin escuchar que cortan: 3 de 144 (74 medidos)\n  A > B\n== 2. Textos viejos: 0\n"
    assert E.encabezados_revisar(salida) == ["  == 1. Pases sin escuchar que cortan: 3 de 144 (74 medidos)",
                                             "  == 2. Textos viejos: 0"]


@pytest.mark.unit
def test_el_resumen_de_rekordbox_separa_el_nombre_viejo_de_los_temas_distintos():
    bien = Lista("168. X", ["1"], ["1"], 1)
    nombre_viejo = Lista("2B · 168", ["1"], ["1"], 1, "2B · 168 · 23'")
    otros_temas = Lista("169. Y", ["1", "2"], ["2", "1"], 1)
    assert E.resumen_rekordbox([bien]) == "  TODO IGUAL A LA RECETA"
    assert E.resumen_rekordbox([bien, nombre_viejo]) == \
        "  1 con los temas bien y el nombre viejo (se renombran en la proxima pasada)"
    assert E.resumen_rekordbox([bien, nombre_viejo, otros_temas]).startswith("  1 de 3 listas con otros temas")


@pytest.mark.unit
def test_sin_pen_lo_dice(monkeypatch, tmp_path):
    import sync_pen
    monkeypatch.setattr(sync_pen, "CARPETA_PEN", tmp_path / "PIONEER" / "rekordbox")
    monkeypatch.setattr(sync_pen, "pendiente_sin_pen", lambda: ({}, None))
    assert E.estado_pen()[0] == "  pen no conectado"


@pytest.mark.unit
def test_sin_pen_muestra_el_pendiente_con_lo_que_hay_que_borrar(monkeypatch, tmp_path):
    # 2026-12-18: sin el pen se sabe igual que hay que borrar las ramas viejas de Navidad
    import sync_pen
    p = {"pen_leido": {"cuando": "2026-12-17 14:32:00", "leido": True},
         "llevar": [{"lista": "Pro / 2B · 168 · Fogbows", "por": "falta", "desde": "2026-12-18 16:00:00"}],
         "borrar": [{"lista": "Pro / 2B · 168 · Fogbows · 23'", "como": "la borra sync_pen",
                     "desde": "2026-12-18 16:00:00"}]}
    monkeypatch.setattr(sync_pen, "CARPETA_PEN", tmp_path / "PIONEER" / "rekordbox")
    monkeypatch.setattr(sync_pen, "pendiente_sin_pen", lambda: (p, None))
    lineas = E.estado_pen()
    assert lineas[1].startswith("  pen: llevar 1, borrar 1 viejas (desde 18/12 16:00)")
    assert "    BORRAR del pen (la borra sync_pen): Pro / 2B · 168 · Fogbows · 23'" in lineas


@pytest.mark.unit
def test_sin_pen_y_sin_base_muestra_lo_guardado(monkeypatch, tmp_path):
    import sync_pen
    from plomo import pen_pendiente
    monkeypatch.setattr(sync_pen, "CARPETA_PEN", tmp_path / "PIONEER" / "rekordbox")
    monkeypatch.setattr(sync_pen, "pendiente_sin_pen", lambda: (_ for _ in ()).throw(RuntimeError("base tomada")))
    monkeypatch.setattr(pen_pendiente, "leer", lambda archivo=None: {"borrar": [{"lista": "x", "desde": "2026-12-18 10:00:00"}]})
    lineas = E.estado_pen()
    assert "borrar 1 viejas" in lineas[1] and "sin recalcular: RuntimeError: base tomada" in lineas[-1]


@pytest.mark.unit
def test_sin_permiso_de_spotify_lo_dice_y_sigue(monkeypatch):
    import spotify_sync
    monkeypatch.setattr(spotify_sync, "acceso", lambda: sys.exit("falta el permiso de usuario"))
    assert E.estado_spotify(["168"], {"168": RECETA}) == ["  sin leer: falta el permiso de usuario"]


@pytest.mark.unit
def test_con_el_pen_enchufado_muestra_lo_de_sync_pen_verificar(monkeypatch, tmp_path):
    import sync_pen
    from plomo import rekordbox_app
    from plomo.pen import Informe
    (tmp_path / "export.pdb").write_bytes(b"x")
    monkeypatch.setattr(sync_pen, "CARPETA_PEN", tmp_path)
    monkeypatch.setattr(rekordbox_app, "esta_abierto", lambda: False)
    monkeypatch.setattr(sync_pen, "informe", lambda carpeta: (None, Informe((), (), (), (), ())))
    assert E.estado_pen() == ["  pen: igual a la compu", "      iguales: 0"]


@pytest.mark.unit
def test_con_rekordbox_abierto_no_lee_el_pen(monkeypatch, tmp_path):
    import sync_pen
    from plomo import rekordbox_app
    (tmp_path / "export.pdb").write_bytes(b"x")
    monkeypatch.setattr(sync_pen, "CARPETA_PEN", tmp_path)
    monkeypatch.setattr(rekordbox_app, "esta_abierto", lambda: True)
    monkeypatch.setattr(sync_pen, "informe", lambda carpeta: pytest.fail("no tenia que leer el pen"))
    assert "Rekordbox esta abierto" in E.estado_pen()[0]
