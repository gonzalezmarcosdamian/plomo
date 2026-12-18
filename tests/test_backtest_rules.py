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
        # una regla dura (el BPM) se sigue juzgando como tope; el dato de Rekordbox es aparte
        ref = {"bpm": {"n": 100, "viol_pct": .30}, "bpm_rb": {"n": 50, "viol_pct": .10}}
        v = {x["regla"]: x for x in B.veredictos({}, ref)}["bpm.max_salto"]
        assert v["veredicto"] == "REFUTADA" and v["n_referencia_rb"] == 50
        assert "BPM de Rekordbox en los dos temas" in v["detalle"]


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


# -- desde la v1.23.1: la rueda como costo, solo pases consecutivos, separacion -------------------
# los conteos de los pros con key de Rekordbox de los que salio la tabla (sin el +1)
PROS_RB = {0: 102, 1: 69, 2: 41, 3: 30, 4: 35, 5: 30, 6: 13}


def _camelot_rb(dist: dict[int, int]) -> dict:
    n = sum(dist.values())
    return {"n": n, "dist": dist, "viol_pct": sum(c for d, c in dist.items() if d > 2) / n, "media": 0}


@pytest.mark.unit
class TestReglaDeCosto:
    def test_la_tabla_de_la_rueda_sigue_a_los_pros(self) -> None:
        aj = B.ajuste_costo(PROS_RB, B.R.get("armonia.costo_por_distancia"))
        assert aj["ok"] and aj["n"] == 320 and [f["d"] for f in aj["filas"]] == list(range(8))

    def test_una_distancia_que_se_aparta_pide_ajuste(self) -> None:
        # si los pros dieran la mitad de saltos de 3 de los que da la tabla, el 3 tendria que costar mas
        aj = B.ajuste_costo({**PROS_RB, 3: 5}, B.R.get("armonia.costo_por_distancia"))
        assert not aj["ok"] and [f["d"] for f in aj["filas"] if not f["ok"]] == [3]

    def test_la_rueda_no_se_juzga_como_tope(self) -> None:
        ref = {"camelot": {"n": 2000, "viol_pct": .39}, "camelot_rb": _camelot_rb(PROS_RB)}
        v = {x["regla"]: x for x in B.veredictos({}, ref)}["armonia.max_camelot_dist"]
        assert v["veredicto"] == "COSTO QUE SIGUE A LOS PROS" and not v["dura"]
        assert "no se juzga como tope" in v["detalle"] and "REFUTADA" not in v["veredicto"]

    def test_con_pocos_pases_no_se_decide(self) -> None:
        ref = {"camelot_rb": _camelot_rb({0: 10, 1: 8, 3: 5})}
        v = {x["regla"]: x for x in B.veredictos({}, ref)}["armonia.max_camelot_dist"]
        assert v["veredicto"] == "MUESTRA INSUFICIENTE"

    def test_si_la_regla_vuelve_a_ser_dura_se_juzga_como_tope(self, monkeypatch: pytest.MonkeyPatch) -> None:
        original = B.R.es_dura
        monkeypatch.setattr(B.R, "es_dura", lambda r: True if r == "armonia.max_camelot_dist" else original(r))
        ref = {"camelot": {"n": 2000, "viol_pct": .39}}
        v = {x["regla"]: x for x in B.veredictos({}, ref)}["armonia.max_camelot_dist"]
        assert v["veredicto"] == "REFUTADA"


def _sep_set(temas: list[tuple], dj: str = "") -> dict:
    """temas: (artista, titulo) o (artista, titulo, es_id); la posicion es el orden."""
    return {"dj": dj, "tracks": [{"artist": t[0], "title": t[1], "pos": i, "es_id": len(t) > 2 and t[2]}
                                 for i, t in enumerate(temas, 1)]}


@pytest.mark.unit
class TestSeparacion:
    def test_pegados_y_a_menos_de_tres(self) -> None:
        pegados = _sep_set([("Alfa", "uno"), ("Alfa", "dos"), ("Beta", "tres")])
        a_dos = _sep_set([("Alfa", "uno"), ("Ceta", "x"), ("Alfa", "dos")])
        lejos = _sep_set([("Alfa", "uno"), ("Ceta", "x"), ("Delta", "y"), ("Eta", "z"), ("Equis", "w"),
                          ("Alfa", "dos")])
        m = B.separacion([pegados, a_dos, lejos], separacion_minima=3)
        assert m["n_sets"] == 3 and m["n"] == 3
        assert m["sets_pegan_pct"] == pytest.approx(1 / 3) and m["sets_menos_de_3_pct"] == pytest.approx(2 / 3)
        assert m["rep_pegadas_pct"] == pytest.approx(1 / 3) and m["rep_menos_de_5_pct"] == pytest.approx(2 / 3)
        assert m["viol_pct"] == pytest.approx(2 / 3)

    def test_con_separacion_uno_no_hay_violaciones(self) -> None:
        m = B.separacion([_sep_set([("Alfa", "uno"), ("Alfa", "dos")])], separacion_minima=1)
        assert m["viol_pct"] == 0 and m["sets_pegan_pct"] == 1

    def test_el_remixer_cuenta_como_productor(self) -> None:
        m = B.separacion([_sep_set([("Alfa", "uno"), ("Beta", "dos (Alfa Remix)")])])
        assert m["sets_pegan_pct"] == 1

    def test_el_mismo_tema_listado_dos_veces_no_es_repeticion(self) -> None:
        m = B.separacion([_sep_set([("Alfa", "uno"), ("Alfa", "uno"), ("Beta", "dos")])])
        assert m["n"] == 0 and m["sets_pegan_pct"] == 0

    def test_lo_sin_identificar_ocupa_lugar_pero_no_es_nadie(self) -> None:
        m = B.separacion([_sep_set([("ID", "ID", True), ("ID", "ID", True), ("Alfa", "uno"), ("Equis", "x", True),
                                    ("Alfa", "dos")])])
        assert m["n"] == 1 and m["sets_pegan_pct"] == 0 and m["sets_menos_de_3_pct"] == 1

    def test_las_producciones_del_dj_del_set_no_cuentan(self) -> None:
        s = _sep_set([("Guy J", "uno"), ("Guy J", "dos"), ("Guy Mantzur", "tres"), ("Guy Mantzur", "cuatro")],
                     dj="Guy J b2b Guy Mantzur")
        assert B.separacion([s])["n"] == 0

    def test_medir_separa_los_b2b(self) -> None:
        solo = _sep_set([("Alfa", "uno"), ("Alfa", "dos")], dj="X")
        b2b = _sep_set([("Beta", "uno"), ("Ceta", "dos")], dj="Y b2b Z")
        m = B.medir([{**solo, "nombre": "s", "origen": "s"}, {**b2b, "nombre": "b", "origen": "b"}])
        assert m["separacion"]["n_sets"] == 1 and m["separacion_con_b2b"]["n_sets"] == 2

    def test_la_separacion_se_juzga_contra_los_pros(self) -> None:
        ref = {"separacion": {"n_sets": 50, "n": 100, "viol_pct": 0.0, "sets_pegan_pct": .3,
                              "sets_menos_de_3_pct": .5, "rep_pegadas_pct": .2, "rep_menos_de_3_pct": .3,
                              "rep_menos_de_5_pct": .45}}
        v = {x["regla"]: x for x in B.veredictos({}, ref)}["repeticion.separacion_minima"]
        assert v["veredicto"] == "SOSTENIDA" and "pros 30% de los sets pega dos" in v["detalle"]


@pytest.mark.unit
def test_un_hueco_no_es_una_transicion() -> None:
    tracks = [{**_t("8A", 122, "archivo"), "pos": 1}, {**_t("9A", 122, "archivo"), "pos": 2},
              {**_t("3A", 122, "archivo"), "pos": 4}]
    m = B.medir([{"nombre": "x", "origen": "x", "tracks": tracks}])
    assert m["camelot"]["n"] == 1 and m["camelot"]["dist"] == {1: 1}
