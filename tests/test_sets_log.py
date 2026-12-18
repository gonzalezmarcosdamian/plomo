# -*- coding: utf-8 -*-
"""build_set.update_sets_log escribe docs/sets_log.md solo si la entrada del set cambio.

Antes lo reescribia en cada corrida y le ponia la fecha del dia a la entrada aunque la lista fuera
la misma: cada commit arrastraba sets_log.md. Todo en tmp_path: el sets_log.md real no se toca.
"""
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "src"))

import build_set as bs  # noqa: E402

TRACKS = [{"artist": "Emi Galvan", "title": "Empathy (Extended Mix)", "bpm": 123.0, "energy": 6.04},
          {"artist": "NUFECTS", "title": "Inferno (Extended Mix)", "bpm": 122.6, "energy": 5.9}]
TARGET = {"duration_h": 2.0, "bpm_range": [100, 140]}
# Como la deja el propio script: cada seccion entra con "\n## Set" detras de los "\n\n" de la anterior.
OTRO = "\n## Set 07. Otro\n**Armado:** 2026-01-01  \n\nno se toca\n\n"


@pytest.mark.unit
def test_la_entrada_tiene_el_formato_de_siempre():
    assert bs.entrada_sets_log(168, "168. NAVIDAD", TRACKS, TARGET, "2026-12-18") == (
        "\n## Set 168. 168. NAVIDAD\n**Armado:** 2026-12-18  \n**Duracion:** 2.0h  \n**Tracks:** 2  \n"
        "**BPM range:** 100-140  \n\n| # | Artist | Title | BPM | E |\n|---|--------|-------|-----|---|\n"
        "| 1 | Emi Galvan | Empathy (Extended Mix) | 123 | 6.0 |\n"
        "| 2 | NUFECTS | Inferno (Extended Mix) | 123 | 5.9 |\n\n")


@pytest.mark.unit
def test_reemplaza_solo_la_seccion_del_set():
    log = "# Sets Log\n\n## Set 05. Viejo\nvieja\n\n" + OTRO
    nuevo = bs.con_entrada(log, 5, "\n## Set 05. Nuevo\nnueva\n\n")
    assert nuevo == "# Sets Log\n\n## Set 05. Nuevo\nnueva\n\n" + OTRO


@pytest.mark.unit
def test_reemplazar_conserva_el_separador_y_no_suma_lineas():
    # escrito a mano con una sola linea en blanco antes del siguiente: antes ganaba una por corrida
    log = "# Sets Log\n\n## Set 05. X\nfila\n\n## Set 07. Otro\n"
    una = bs.con_entrada(log, 5, "\n## Set 05. X\nfila\n\n")
    assert una == log and bs.con_entrada(una, 5, "\n## Set 05. X\nfila\n\n") == log


NOTAS = "**Pedido:** \"armame un set con lo nuevo de simon\"\n**Rueda:** 11A 11A 12A, todos a distancia <= 1."


@pytest.mark.unit
def test_conserva_lo_escrito_a_mano_debajo_de_la_tabla():
    # el 154, 155, 156, 159 y 164 tienen notas debajo de la tabla: el build_set siguiente las borraba
    vieja = bs.entrada_sets_log(154, "154. Apertura", TRACKS[:1], TARGET, "2026-10-19")
    log = "# Sets Log\n" + vieja.rstrip("\n") + "\n\n" + NOTAS + "\n\n" + OTRO
    nuevo = bs.con_entrada(log, 154, bs.entrada_sets_log(154, "154. Apertura", TRACKS, TARGET, "2026-12-18"))
    assert "| 2 | NUFECTS |" in nuevo and nuevo.endswith("| 2 | NUFECTS | Inferno (Extended Mix) | 123 | 5.9 |\n\n"
                                                         + NOTAS + "\n\n" + OTRO)


@pytest.mark.unit
def test_con_notas_y_la_misma_lista_no_escribe(tmp_path):
    log = tmp_path / "sets_log.md"
    vieja = bs.entrada_sets_log(154, "154. Apertura", TRACKS, TARGET, "2026-10-19")
    log.write_text("# Sets Log\n" + vieja.rstrip("\n") + "\n\n" + NOTAS + "\n\n" + OTRO, encoding="utf-8")
    antes = log.read_bytes()
    assert bs.update_sets_log(154, "154. Apertura", TRACKS, TARGET, log) is False
    assert log.read_bytes() == antes


@pytest.mark.unit
def test_agrega_al_final_un_set_que_no_estaba():
    assert bs.con_entrada("# Sets Log\n", 9, "\n## Set 09. X\n").endswith("# Sets Log\n\n## Set 09. X\n")


@pytest.mark.unit
def test_la_segunda_corrida_igual_no_escribe(tmp_path, capsys):
    log = tmp_path / "sets_log.md"
    assert bs.update_sets_log(168, "168. NAVIDAD", TRACKS, TARGET, log) is True
    antes = log.read_bytes()
    assert bs.update_sets_log(168, "168. NAVIDAD", TRACKS, TARGET, log) is False
    assert log.read_bytes() == antes
    assert "sin cambios" in capsys.readouterr().out


@pytest.mark.unit
def test_si_solo_cambiaria_la_fecha_no_escribe(tmp_path):
    log = tmp_path / "sets_log.md"
    vieja = bs.entrada_sets_log(168, "168. NAVIDAD", TRACKS, TARGET, "2026-12-01")
    log.write_text("# Sets Log\n" + vieja + OTRO, encoding="utf-8")
    antes = log.read_bytes()
    assert bs.update_sets_log(168, "168. NAVIDAD", TRACKS, TARGET, log) is False
    assert log.read_bytes() == antes          # la fecha de armado sigue siendo la del 1/12


@pytest.mark.unit
def test_un_tema_distinto_escribe_y_no_toca_las_otras(tmp_path):
    log = tmp_path / "sets_log.md"
    vieja = bs.entrada_sets_log(168, "168. NAVIDAD", TRACKS[:1], TARGET, "2026-12-01")
    log.write_text("# Sets Log\n" + vieja + OTRO, encoding="utf-8")
    assert bs.update_sets_log(168, "168. NAVIDAD", TRACKS, TARGET, log) is True
    texto = log.read_text(encoding="utf-8")
    assert "| 2 | NUFECTS |" in texto and "**Tracks:** 2" in texto and texto.endswith(OTRO)


@pytest.mark.unit
def test_sin_archivo_lo_crea(tmp_path):
    log = tmp_path / "docs" / "sets_log.md"
    assert bs.update_sets_log(5, "05. X", TRACKS, TARGET, log) is True
    assert log.read_text(encoding="utf-8").startswith(bs.SETS_LOG_VACIO + "\n## Set 05. 05. X")
