# -*- coding: utf-8 -*-
"""Los cues salen de la estructura de la mezcla: caen en los compases de la grilla, no en el reloj."""
import sqlite3

import numpy as np
import pytest

from plomo.cues_mezcla import NOMBRES_DEL_ENGINE, cues_a_mano, cues_de_estructura
from plomo.mezcla import Estructura

COMPASES = 0.37 + np.arange(200) * 1.967     # la grilla arranca en 0.37 s, no en 0


def _e(breakdown=(64, 80), drop=80):
    return Estructura(bombo=np.ones(200), bajo=np.ones(200), bass_in=16, fin_bombo=128,
                      breakdown=breakdown, drop=drop)


@pytest.mark.unit
class TestCuesDeEstructura:
    def test_cada_cue_cae_en_su_compas_de_la_grilla(self):
        c = cues_de_estructura(COMPASES, _e())
        assert c.first_beat == pytest.approx(COMPASES[0])
        assert c.bass_in == pytest.approx(COMPASES[16])
        assert c.breakdown == pytest.approx(COMPASES[64])
        assert c.drop == pytest.approx(COMPASES[80])
        assert c.outro == pytest.approx(COMPASES[112])      # mix_out: 16 antes del fin del bombo

    def test_sin_breakdown_no_hay_breakdown_ni_drop_ni_medio(self):
        c = cues_de_estructura(COMPASES, _e(breakdown=None, drop=None), medios=np.ones(200))
        assert c.breakdown is None and c.drop is None and c.drop_mid is None

    def test_el_medio_cae_en_frase_entre_el_drop_y_el_mix_out(self):
        c = cues_de_estructura(COMPASES, _e(), medios=np.ones(200))
        assert c.drop_mid == pytest.approx(COMPASES[96])

    def test_sin_medios_no_hay_medio(self):
        assert cues_de_estructura(COMPASES, _e()).drop_mid is None


@pytest.mark.unit
class TestCuesAMano:
    def _con(self, filas):
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE djmdCue (ContentID TEXT, Comment TEXT, InMsec INT, rb_local_deleted INT)")
        con.executemany("INSERT INTO djmdCue VALUES ('7', ?, ?, ?)", filas)
        return con

    def test_los_del_engine_no_cuentan(self):
        con = self._con([(n, 1000, 0) for n in NOMBRES_DEL_ENGINE])
        assert cues_a_mano(con, "7") == []

    def test_uno_puesto_a_mano_aparece_y_los_borrados_no(self):
        con = self._con([("Mix-OUT", 1000, 0), ("subida linda", 61500, 0), ("viejo", 2000, 1)])
        assert cues_a_mano(con, "7") == ["subida linda @ 61.5s"]


# --- cache: el recueo no vuelve a decodificar un tema que no cambio (2026-12-18) ----------------
# recuear 168 --receta --con-pool --dry tardaba 66 s para 78 temas que daban todos "igual"

from dataclasses import replace  # noqa: E402

import plomo.mezcla as M  # noqa: E402
from plomo import cues_mezcla as CM  # noqa: E402
from tests.test_mezcla_cache import N_COMPASES, PASO, _audio_sintetico  # noqa: E402


@pytest.fixture
def tema(tmp_path):
    archivo = tmp_path / "tema.mp3"
    archivo.write_bytes(b"audio de mentira")
    beats = np.arange(N_COMPASES * 4) * PASO
    return M.Tema("111", "Artista", "Titulo", archivo, 120.0, "8A", float(len(beats) * PASO), beats,
                  np.tile([1, 2, 3, 4], N_COMPASES), {})


@pytest.fixture
def cargas(monkeypatch):
    """Cuenta las veces que se decodifica el audio."""
    llamadas = []
    audio = _audio_sintetico()

    def cargar(archivo):
        llamadas.append(str(archivo))
        return audio

    monkeypatch.setattr(M, "_cargar_analisis", cargar)
    return llamadas


@pytest.fixture
def caches(tmp_path):
    return tmp_path / "estructura.json", tmp_path / "medios.json"


def _sin_cache(tema):
    y = _audio_sintetico()
    return CM.cues_de_estructura(tema.compases, M.medir(tema, y), CM.medios_por_compas(y, M.SR_ANALISIS, tema.compases))


@pytest.mark.unit
class TestCacheDeCues:
    def test_la_segunda_vez_no_lee_el_audio_y_da_lo_mismo(self, tema, cargas, caches):
        primera = CM.analizar(tema, *caches)
        segunda = CM.analizar(tema, *caches)
        assert len(cargas) == 1
        assert primera == segunda == _sin_cache(tema)
        assert primera.drop_mid is not None or primera.breakdown is not None   # no compara dos vacios

    def test_si_cambia_el_archivo_se_vuelve_a_medir(self, tema, cargas, caches):
        CM.analizar(tema, *caches)
        tema.archivo.write_bytes(b"audio de mentira, reexportado")
        CM.analizar(tema, *caches)
        assert len(cargas) == 2

    def test_si_cambia_la_grilla_se_vuelve_a_medir(self, tema, cargas, caches):
        # el DJ corrige la grilla en Rekordbox: los compases son otros
        CM.analizar(tema, *caches)
        CM.analizar(replace(tema, beats=tema.beats + 0.01), *caches)
        assert len(cargas) == 2

    def test_lo_que_midio_la_mezcla_se_aprovecha(self, tema, cargas, caches):
        # bombo y bajo los comparte con mezclar.py: solo faltan los medios, se lee una vez mas y listo
        M.medir_cacheado(tema, caches[0])
        antes = caches[0].read_bytes()
        CM.analizar(tema, *caches)
        CM.analizar(tema, *caches)
        assert len(cargas) == 2
        assert caches[0].read_bytes() == antes

    def test_un_tema_sin_bombo_falla_igual_sin_decodificarse_otra_vez(self, tema, caches, monkeypatch):
        llamadas = []
        monkeypatch.setattr(M, "_cargar_analisis", lambda a: llamadas.append(a) or np.zeros(int(140 * M.SR_ANALISIS)))
        for _ in range(2):
            with pytest.raises(ValueError):
                CM.analizar(tema, *caches)
        assert len(llamadas) == 1

    def test_un_cache_roto_se_vuelve_a_medir(self, tema, cargas, caches):
        caches[1].write_text("{ no es json", encoding="utf-8")
        with pytest.warns(UserWarning):
            assert CM.analizar(tema, *caches) == _sin_cache(tema)
        assert len(cargas) == 1
