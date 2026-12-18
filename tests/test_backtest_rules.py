"""La lectura de los corpus de scripts/backtest_rules.py (2026-12-18): key, BPM y energia se releen
de la biblioteca cuando el tema esta, se descartan BPM imposibles y la energia 1.4 del bug, y los
pases con key/BPM de Rekordbox en los dos temas se reportan aparte. Sin datos reales."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import backtest_rules as B  # noqa: E402
from plomo.matching import clave  # noqa: E402

INDICE = {clave("Emi Galvan", "Everlong (Original Mix)"): {"key": "5A", "bpm": 122.0, "energy": 6.1}}
EN_BIBLIOTECA = {"artist": "Emi Galvan", "title": "Everlong (Original Mix)", "key": "Am", "bpm": 122122,
                 "energy": 1.4}
AJENO = {"artist": "Otro", "title": "Tema", "key": "Am", "bpm": 122122, "energy": 1.4}


@pytest.mark.unit
class TestReleer:
    def test_energia_valida(self) -> None:
        assert B.energia_valida(5.2) == 5.2 and B.energia_valida(7) == 7.0
        assert B.energia_valida(1.4) is None and B.energia_valida(None) is None and B.energia_valida("x") is None

    def test_el_tema_de_la_biblioteca_trae_lo_de_rekordbox(self) -> None:
        datos, hecho = B.releer(EN_BIBLIOTECA, INDICE)
        assert datos == {"key": "5A", "bpm": 122.0, "energy": 6.1, "key_fuente": "rekordbox", "bpm_fuente": "rekordbox"}
        assert hecho == {"releidos": 1}

    def test_el_tema_ajeno_queda_con_el_archivo_limpio(self) -> None:
        datos, hecho = B.releer(AJENO, INDICE)
        assert datos == {"key": "8A", "bpm": None, "energy": None, "key_fuente": "archivo", "bpm_fuente": None}
        assert hecho == {"bpm_descartado": 1, "energia_1.4_descartada": 1}

    def test_crudo_es_la_lectura_de_antes(self) -> None:
        datos, hecho = B.releer(EN_BIBLIOTECA, None)
        assert (datos["key"], datos["bpm"], datos["energy"]) == ("8A", 122122, 1.4) and not hecho

    def test_un_id_sin_identificar_no_se_cruza(self) -> None:
        datos, _ = B.releer({**EN_BIBLIOTECA, "es_id": True, "bpm": 123}, INDICE)
        assert datos["key_fuente"] == "archivo" and datos["bpm"] == 123.0


def _t(key: str, bpm: float, fuente: str) -> dict:
    return {"artist": "a", "title": "t", "key": key, "bpm": bpm, "energy": None, "label": "",
            "key_fuente": fuente, "bpm_fuente": fuente}


@pytest.mark.unit
class TestMedir:
    def test_los_pases_con_rekordbox_en_los_dos_temas_van_aparte(self) -> None:
        tracks = [_t("8A", 122, "rekordbox"), _t("8A", 122, "rekordbox"), _t("1A", 130, "archivo"),
                  _t("1A", 130, "rekordbox")]
        m = B.medir([{"nombre": "x", "origen": "x", "tracks": tracks}])
        assert m["camelot"]["n"] == 3 and m["camelot_rb"]["n"] == 1 and m["camelot_rb"]["viol_pct"] == 0
        assert m["bpm"]["n"] == 3 and m["bpm_rb"]["n"] == 1

    def test_sin_temas_de_archivo_no_hay_nada_que_separar(self) -> None:
        tracks = [_t("8A", 122, "rekordbox"), _t("9A", 123, "rekordbox")]
        m = B.medir([{"nombre": "x", "origen": "x", "tracks": tracks}])
        assert "camelot_rb" not in m and "bpm_rb" not in m

    def test_el_veredicto_dice_el_dato_de_rekordbox_sin_cambiar(self) -> None:
        ref = {"camelot": {"n": 100, "viol_pct": .30}, "camelot_rb": {"n": 50, "viol_pct": .10}}
        v = {x["regla"]: x for x in B.veredictos({}, ref)}["armonia.max_camelot_dist"]
        assert v["veredicto"] == "REFUTADA" and v["n_referencia_rb"] == 50
        assert "key de Rekordbox en los dos temas" in v["detalle"]


@pytest.mark.unit
def test_corpus_referencia_relee_y_cuenta_lo_que_limpio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "data" / "setlists").mkdir(parents=True)
    setlist = {"dj": "X", "evento": "Y", "orden_confiable": True,
               "tracks": [{"pos": 1, **EN_BIBLIOTECA}, {"pos": 2, **AJENO}]}
    (tmp_path / "data" / "setlists" / "x.json").write_text(json.dumps(setlist), encoding="utf-8")
    monkeypatch.setattr(B, "RAIZ", tmp_path)
    s = B.corpus_referencia(INDICE)[0]
    assert [t["key"] for t in s["tracks"]] == ["5A", "8A"]
    assert s["limpieza"] == {"releidos": 1, "bpm_descartado": 1, "energia_1.4_descartada": 1}
    crudo = B.corpus_referencia(None)[0]
    assert [t["bpm"] for t in crudo["tracks"]] == [122122, 122122]
