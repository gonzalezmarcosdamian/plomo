"""scripts/ingest_history.py (2026-12-18): que tanda del historial de Rekordbox entra a data/tocados.

Las tandas que Rekordbox importa del CDJ al abrir con el pen llegan con todas sus filas a la misma
hora (la de la importacion, dentro de 0.3 s) y el filtro viejo las descartaba como "dura 0 min":
eran 70 de las 115 historias. Sin base real: filas armadas a mano.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import ingest_history as I  # noqa: E402


def _fila(n: int, hora: str, comentario: str | None = "E:5.0") -> tuple:
    return (n, hora, f"Artista {n}", f"Tema {n}", "8A", 122.0, comentario, "Sello")


def _real(n: int, cada_min: int = 7, desde: str = "2026-06-12 23:00") -> list[tuple]:
    """n temas tocados de a uno cada `cada_min` minutos."""
    from datetime import datetime, timedelta
    t0 = datetime.fromisoformat(desde)
    return [_fila(i + 1, str(t0 + timedelta(minutes=cada_min * i)) + ".000 +00:00") for i in range(n)]


def _en_bloque(n: int) -> list[tuple]:
    """n temas importados del CDJ: todas las filas en el mismo segundo."""
    return [_fila(i + 1, f"2026-11-09 00:35:24.{i:03d} +00:00") for i in range(n)]


@pytest.mark.unit
class TestEnBloque:
    def test_la_importacion_del_cdj_es_en_bloque(self) -> None:
        assert I.en_bloque(_en_bloque(13))

    def test_una_tanda_tocada_no_es_en_bloque(self) -> None:
        assert not I.en_bloque(_real(8))

    def test_un_solo_tema_no_es_en_bloque(self) -> None:
        assert not I.en_bloque(_en_bloque(1))


@pytest.mark.unit
class TestEvaluar:
    def test_la_tanda_del_cdj_entra_aunque_no_tenga_horas(self) -> None:
        ok, motivo, stats = I.evaluar(_en_bloque(13))
        assert ok and motivo == "ok"
        assert stats == {"duracion_min": None, "hueco_mediano_min": None}

    def test_la_tanda_del_cdj_corta_tambien_tiene_piso(self) -> None:
        ok, motivo, _ = I.evaluar(_en_bloque(I.MIN_TRACKS - 1))
        assert not ok and motivo.startswith("solo")

    def test_una_tanda_tocada_de_cinco_temas_entra(self) -> None:
        ok, _, stats = I.evaluar(_real(5, cada_min=7))
        assert ok and stats["duracion_min"] == 28.0 and stats["hueco_mediano_min"] == 7.0

    def test_la_carga_de_decks_no_entra(self) -> None:
        filas = [_fila(i + 1, f"2026-06-12 23:{i // 2:02d}:{30 * (i % 2):02d}.000 +00:00") for i in range(60)]
        ok, motivo, _ = I.evaluar(filas)
        assert not ok and "carga de decks" in motivo

    def test_la_tanda_tocada_corta_en_minutos_no_entra(self) -> None:
        ok, motivo, _ = I.evaluar(_real(5, cada_min=3))
        assert not ok and motivo.startswith("dura")

    def test_el_piso_de_temas_se_puede_cambiar(self) -> None:
        assert not I.evaluar(_en_bloque(6), min_tracks=8)[0]
        assert I.evaluar(_en_bloque(8), min_tracks=8)[0]


@pytest.mark.unit
class TestPartir:
    def test_una_pausa_larga_parte_la_sesion(self) -> None:
        filas = _real(6) + _real(6, desde="2026-06-13 04:00")
        assert [len(t) for t in I.partir(filas)] == [6, 6]

    def test_la_tanda_en_bloque_no_se_parte(self) -> None:
        assert len(I.partir(_en_bloque(20))) == 1


@pytest.mark.unit
class TestTandas:
    def test_la_tanda_del_cdj_lleva_la_fecha_del_nombre_y_sin_horas(self) -> None:
        sesiones = {7: {"nombre": "HISTORY 2026-11-08 (2)", "filas": _en_bloque(13)}}
        (archivo, doc), = [(a, d) for a, d, _ in I.tandas(sesiones) if d]
        assert archivo == "2026-11-08_7_1.json"
        assert doc["registro"] == "cdj" and doc["hora_confiable"] is False and doc["orden_confiable"] is True
        assert doc["fecha"] == "2026-11-08" and doc["n"] == 13
        assert {t["hora"] for t in doc["tracks"]} == {None}
        assert [t["pos"] for t in doc["tracks"]] == list(range(1, 14))

    def test_la_tanda_tocada_conserva_sus_horas(self) -> None:
        sesiones = {3: {"nombre": "HISTORY 2026-06-12", "filas": _real(9)}}
        (archivo, doc), = [(a, d) for a, d, _ in I.tandas(sesiones) if d]
        assert archivo == "2026-06-12_3_1.json"
        assert doc["registro"] == "rekordbox" and doc["hora_confiable"] is True
        assert doc["tracks"][0]["hora"] == "2026-06-12 23:00:00"

    def test_una_sesion_partida_numera_sus_tandas(self) -> None:
        sesiones = {5: {"nombre": "HISTORY 2026-06-17", "filas": _real(3) + _real(6, desde="2026-06-13 04:00")}}
        resultado = I.tandas(sesiones)
        assert [(d is not None, etiqueta) for _, d, etiqueta in resultado] == [
            (False, "HISTORY 2026-06-17 [1/2]"), (True, "HISTORY 2026-06-17 [2/2]")]
        assert resultado[1][0] == "2026-06-13_5_2.json"


@pytest.mark.unit
class TestEnergia:
    def test_lee_el_numero_del_comentario(self) -> None:
        assert I.energia("E:5.6 | algo") == 5.6 and I.energia("E:7.1") == 7.1

    def test_un_e_sin_medir_es_faltante_no_cero(self) -> None:
        assert I.energia("E:?") is None and I.energia("E:? | algo") is None

    def test_sin_comentario_no_hay_energia(self) -> None:
        assert I.energia(None) is None and I.energia("otra cosa") is None
