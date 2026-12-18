# -*- coding: utf-8 -*-
"""El nombre del set lleva la duracion de SU mezcla, calculada desde la receta.

Hasta el 2026-12-17 se calculaba armando a mano un JSON para mezclar_lista.py --plan, porque
mezclar.py N --plan lee la lista de Rekordbox y, si la receta cambio, da la duracion vieja.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from duracion_set import (duracion_nombre, duracion_texto, escribir, nombre_con_duracion,  # noqa: E402
                          reescribir_nombre)


@pytest.mark.unit
@pytest.mark.parametrize("segundos, texto", [
    (131 * 60 + 25, "2h11"),          # el 168 v24
    (103 * 60 + 4, "1h43"),           # el 169 v18
    (137 * 60 + 9, "2h17"),           # el 168 v23
    (131 * 60 + 59.9, "2h11"),        # los segundos no suben el minuto: asi se nombraron siempre
    (120 * 60, "2h00"),
    (59 * 60 + 30, "0h59"),
])
def test_duracion_en_horas_y_minutos(segundos, texto):
    assert duracion_texto(segundos) == texto


# --- el nombre lleva la duracion al cuarto de hora (2026-12-18) ----------------------------------
# con los minutos exactos, 9 de cada 11 cambios obligaban a renombrar, y renombrar es lo mas caro del pen

@pytest.mark.unit
@pytest.mark.parametrize("segundos, texto", [
    (131 * 60 + 25, "2h15"),          # el 168 v24: 2h11
    (103 * 60 + 4, "1h45"),           # el 169 v18: 1h43
    (125 * 60, "2h"),                 # 2h05: la hora justa va sin minutos
    (137 * 60 + 9, "2h15"),           # el 168 v23: 2h17
    (127 * 60 + 29, "2h"),            # justo antes de la mitad baja
    (127 * 60 + 30, "2h15"),          # a mitad de camino sube
    (150 * 60, "2h30"),
    (172 * 60 + 40, "3h"),            # 2h52 -> 3h
    (52 * 60, "0h45"),
])
def test_la_duracion_del_nombre_va_al_cuarto_de_hora(segundos, texto):
    assert duracion_nombre(segundos) == texto


@pytest.mark.unit
def test_un_cambio_de_pocos_minutos_no_renombra():
    # 2h11 -> 2h17 era renombrar la lista en Rekordbox, en Spotify y en el pen; ahora queda igual
    nombre = nombre_con_duracion("168. NAVIDAD 2026 — 2h11", 131 * 60 + 25)
    assert nombre_con_duracion(nombre, 137 * 60 + 9) == nombre == "168. NAVIDAD 2026 — 2h15"


@pytest.mark.unit
def test_cambia_la_duracion_al_final():
    assert nombre_con_duracion("168. NAVIDAD 2026 — 2h17", 131 * 60 + 25) == "168. NAVIDAD 2026 — 2h15"
    assert nombre_con_duracion("169. NAVIDAD 2026 · tramo oscuro — 1h49", 103 * 60 + 4) == \
        "169. NAVIDAD 2026 · tramo oscuro — 1h45"


@pytest.mark.unit
def test_cambia_la_duracion_en_el_medio_y_deja_lo_que_sigue():
    assert nombre_con_duracion("169. 168 x 150 · con el tramo oscuro — 1h50 — 2026-12-12", 100 * 60) == \
        "169. 168 x 150 · con el tramo oscuro — 1h45 — 2026-12-12"
    assert nombre_con_duracion("165. After Bibi · Progressive bien arriba — 2h05 — Navidad", 125 * 60) == \
        "165. After Bibi · Progressive bien arriba — 2h — Navidad"


@pytest.mark.unit
def test_un_nombre_ya_redondeado_se_reconoce_como_duracion():
    # "2h" sin minutos tambien es duracion: no se agrega otra al final
    assert nombre_con_duracion("165. After Bibi — 2h — Navidad", 140 * 60) == "165. After Bibi — 2h15 — Navidad"


@pytest.mark.unit
def test_sin_duracion_la_agrega():
    assert nombre_con_duracion("170. Algo nuevo", 103 * 60 + 4) == "170. Algo nuevo — 1h45"


@pytest.mark.unit
def test_un_numero_del_nombre_no_es_la_duracion():
    # "168 x 150" o "Session 02" no son duraciones: solo lo que va despues de una raya
    assert nombre_con_duracion("169. 168 x 150", 100 * 60) == "169. 168 x 150 — 1h45"


def _receta(indent: int, nombre: str = "168. NAVIDAD 2026 — 2h17") -> dict:
    return {"name": nombre, "duration_h": 2.0, "bpm_range": [100, 140], "keep_order": True,
            "_nota": "v24 · sale Earthrise — 'no me gusta'",
            "tracks": [{"artist": "Kamilo Sanclemente", "title": "Empathy", "content_id": "142248341"}]}


@pytest.mark.unit
@pytest.mark.parametrize("indent", [1, 2])
def test_reescribir_cambia_solo_la_linea_del_nombre(indent):
    texto = json.dumps(_receta(indent), ensure_ascii=False, indent=indent) + "\n"
    nuevo = reescribir_nombre(texto, "168. NAVIDAD 2026 — 2h11")
    viejas, nuevas = texto.splitlines(), nuevo.splitlines()
    assert len(viejas) == len(nuevas)
    distintas = [(a, b) for a, b in zip(viejas, nuevas) if a != b]
    assert distintas == [(" " * indent + '"name": "168. NAVIDAD 2026 — 2h17",',
                          " " * indent + '"name": "168. NAVIDAD 2026 — 2h11",')]
    assert nuevo.endswith("}\n")


@pytest.mark.unit
def test_reescribir_respeta_los_finales_de_linea_de_windows():
    texto = (json.dumps(_receta(2), ensure_ascii=False, indent=2) + "\n").replace("\n", "\r\n")
    nuevo = reescribir_nombre(texto, "168. NAVIDAD 2026 — 2h11")
    assert nuevo.count("\r\n") == texto.count("\r\n")
    assert "\n" not in nuevo.replace("\r\n", "")
    assert json.loads(nuevo)["name"] == "168. NAVIDAD 2026 — 2h11"


@pytest.mark.unit
def test_reescribir_respeta_una_receta_sin_salto_final():
    # 129 de las 135 recetas (las que escribe el selector) terminan en "}" sin salto de linea
    texto = json.dumps(_receta(2), ensure_ascii=False, indent=2)
    nuevo = reescribir_nombre(texto, "168. NAVIDAD 2026 — 2h11")
    assert nuevo.endswith("}") and nuevo == texto.replace("— 2h17", "— 2h11")


@pytest.mark.unit
def test_reescribir_no_reformatea_un_json_con_otro_formato():
    # compacto, o con los acentos escapados: reescribirlo cambiaria todas las lineas
    for texto in (json.dumps(_receta(2), ensure_ascii=False) + "\n",
                  json.dumps(_receta(2), ensure_ascii=True, indent=2) + "\n",
                  # set_16: listas cortas en una linea, a mano
                  json.dumps(_receta(2), ensure_ascii=False, indent=2).replace("[\n    100,\n    140\n  ]",
                                                                              "[100, 140]")):
        with pytest.raises(ValueError):
            reescribir_nombre(texto, "168. NAVIDAD 2026 — 2h11")


@pytest.mark.unit
def test_escribir_cambia_solo_el_nombre_y_lo_verifica(tmp_path):
    ruta = tmp_path / "set_168.json"
    original = json.dumps(_receta(1), ensure_ascii=False, indent=1)          # sin salto final
    ruta.write_bytes(original.encode("utf-8"))
    estado = escribir(ruta, ["142248341"], "168. NAVIDAD 2026 — 2h11")
    assert estado == "escrito en la receta y verificado"
    assert ruta.read_bytes().decode("utf-8") == original.replace("— 2h17", "— 2h11")


@pytest.mark.unit
def test_escribir_no_toca_si_la_receta_cambio_de_temas_mientras_se_media(tmp_path):
    ruta = tmp_path / "set_168.json"
    original = json.dumps(_receta(2), ensure_ascii=False, indent=2) + "\n"
    ruta.write_bytes(original.encode("utf-8"))
    with pytest.raises(SystemExit, match="cambio de temas"):
        escribir(ruta, ["142248341", "otro"], "168. NAVIDAD 2026 — 2h11")
    assert ruta.read_bytes().decode("utf-8") == original


@pytest.mark.unit
def test_escribir_con_el_mismo_nombre_no_reescribe(tmp_path):
    ruta = tmp_path / "set_168.json"
    ruta.write_bytes(json.dumps(_receta(2), ensure_ascii=False, indent=2).encode("utf-8"))
    antes = ruta.stat().st_mtime_ns
    assert escribir(ruta, ["142248341"], "168. NAVIDAD 2026 — 2h17") == "la receta ya dice eso"
    assert ruta.stat().st_mtime_ns == antes
