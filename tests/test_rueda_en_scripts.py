"""La rueda como costo fuera del solver (reglas 1.23.1): reemplazar, reordenar_set,
reordenar_groove y sim_sonido_propio cobran cada pase con select_set.costo_cam y solo
topean si el set lo pide (max_camelot en su config) o si la regla vuelve a ser dura.
Tambien los numeros que dejaron de estar copiados a mano. Sin datos reales ni base."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import plomo.rules as reglas  # noqa: E402
from plomo.rules import R, pedido_del_set  # noqa: E402
import select_set as S  # noqa: E402

RUEDA = "armonia.max_camelot_dist"


def _tema(i: str, key: str, bpm: float = 122.0, e: float = 6.0, artista: str | None = None) -> dict:
    return {"id": i, "artist": artista or f"Artista {i}", "title": f"Tema {i}", "key": key,
            "bpm": bpm, "energy": e, "label": "", "genre": "Progressive House"}


@pytest.fixture
def regla_dura(monkeypatch: pytest.MonkeyPatch):
    """La regla de la rueda vuelta a duro=true, sin tocar el archivo."""
    original = R.es_dura
    monkeypatch.setattr(R, "es_dura", lambda ruta: True if ruta == RUEDA else original(ruta))


# -- plomo.rules ------------------------------------------------------------------------
@pytest.mark.unit
class TestTope:
    def test_la_rueda_no_tiene_tope_porque_es_costo(self) -> None:
        assert not R.es_dura(RUEDA) and R.tope(RUEDA) is None

    def test_lo_que_pide_el_set_manda(self) -> None:
        assert R.tope(RUEDA, 1) == 1 and R.tope(RUEDA, 0) == 0

    def test_si_la_regla_vuelve_a_ser_dura_rige_su_valor(self, regla_dura) -> None:
        assert R.tope(RUEDA) == R.get(RUEDA)

    def test_una_regla_dura_da_su_valor(self) -> None:
        assert R.es_dura("bpm.max_salto") and R.tope("bpm.max_salto") == R.get("bpm.max_salto")


@pytest.mark.unit
class TestPedidoDelSet:
    def _configs(self, tmp_path: Path) -> Path:
        (tmp_path / "a.json").write_text(json.dumps({"sets": [{"num": 159, "max_camelot": 2},
                                                              {"num": 160}]}), encoding="utf-8")
        (tmp_path / "b.json").write_text(json.dumps({"sets": [{"num": 159, "max_camelot": 1}]}),
                                         encoding="utf-8")
        (tmp_path / "roto.json").write_text("{no es json", encoding="utf-8")
        (tmp_path / "lista.json").write_text("[1, 2]", encoding="utf-8")
        return tmp_path

    def test_encuentra_el_pedido_y_gana_el_mas_estricto(self, tmp_path: Path) -> None:
        assert pedido_del_set(159, "max_camelot", self._configs(tmp_path)) == 1

    def test_un_set_que_no_pide_nada_da_none(self, tmp_path: Path) -> None:
        carpeta = self._configs(tmp_path)
        assert pedido_del_set(160, "max_camelot", carpeta) is None
        assert pedido_del_set(999, "max_camelot", carpeta) is None

    def test_los_configs_reales_del_159_y_el_154_piden_uno(self) -> None:
        assert pedido_del_set(159, "max_camelot") == 1 and pedido_del_set(154, "max_camelot") == 1
        assert pedido_del_set(168, "max_camelot") is None


# -- reemplazar -------------------------------------------------------------------------
@pytest.mark.unit
class TestReemplazarPase:
    def test_sin_tope_cualquier_salto_entra_y_paga_la_tabla(self) -> None:
        import reemplazar
        a, b = _tema("a", "8A"), _tema("b", "3A")
        d = S.cam_dist("8A", "3A")
        assert d > R.get(RUEDA) and reemplazar.pase(a, b, None) == S.costo_cam(d)

    def test_con_tope_lo_que_lo_pasa_no_entra(self) -> None:
        import reemplazar
        a = _tema("a", "8A")
        assert reemplazar.pase(a, _tema("b", "10A"), 1) is None
        assert reemplazar.pase(a, _tema("c", "9A"), 1) == S.costo_cam(1)

    def test_el_bpm_sigue_siendo_tope(self) -> None:
        import reemplazar
        a = _tema("a", "8A", bpm=120.0)
        assert reemplazar.pase(a, _tema("b", "8A", bpm=120.0 + R.get("bpm.max_salto") + 1), None) is None

    def test_quedarse_en_la_key_es_lo_mas_barato(self) -> None:
        import reemplazar
        a = _tema("a", "8A")
        assert reemplazar.pase(a, _tema("b", "8A"), None) < reemplazar.pase(a, _tema("c", "10A"), None)


# -- reordenar_set ----------------------------------------------------------------------
@pytest.mark.unit
class TestReordenarSet:
    def test_sin_tope_un_salto_de_rueda_no_es_flojo(self) -> None:
        import reordenar_set as RS
        seq = [_tema("a", "8A"), _tema("b", "3A")]
        assert RS.flojas(seq) == 0 and RS.flojas(seq, tope=2) == 1

    def test_el_tope_es_el_del_config(self) -> None:
        import reordenar_set as RS
        assert RS.tope_rueda(159) == 1 and RS.tope_rueda(168) is None and RS.tope_rueda() is None

    def test_con_tope_evita_el_salto_que_sin_tope_acepta(self) -> None:
        import reordenar_set as RS
        # mismos temas: con tope 1 el orden tiene que quedar de a un paso
        temas = [_tema("a", "8A", e=5.0), _tema("b", "9A", e=5.5), _tema("c", "10A", e=6.0),
                 _tema("d", "11A", e=6.5)]
        seq, peor = RS.reordenar([dict(t) for t in temas], beam=200, tope=1)
        assert peor <= 1 and [t["id"] for t in seq] == ["a", "b", "c", "d"]

    def test_un_set_tocado_no_se_reordena_sin_forzar(self, monkeypatch: pytest.MonkeyPatch,
                                                     capsys: pytest.CaptureFixture) -> None:
        import reordenar_set as RS
        llamado = []
        monkeypatch.setattr(RS, "cargar", lambda *a, **k: llamado.append(a) or None)
        monkeypatch.setattr(sys, "argv", ["reordenar_set.py", "150", "159", "--dry"])
        RS.main()
        assert not llamado and capsys.readouterr().out.count("lo toco el DJ") == 2
        monkeypatch.setattr(sys, "argv", ["reordenar_set.py", "150", "--dry", "--forzar"])
        RS.main()
        assert len(llamado) == 1


# -- reordenar_groove -------------------------------------------------------------------
def _datos_groove(tmp_path: Path, num: int, keys: list[str]) -> None:
    datos = tmp_path / "data"
    (datos / "set_targets").mkdir(parents=True)
    pool = [_tema(str(i), k, e=5.0 + i * 0.3) for i, k in enumerate(keys)]
    (datos / "pool.json").write_text(json.dumps(pool), encoding="utf-8")
    (datos / "groove_index.json").write_text(json.dumps(
        {"tracks": {t["id"]: [14.0, 50.0] for t in pool}, "desvios": [1.0, 1.0]}), encoding="utf-8")
    (datos / "energia_percibida.json").write_text("{}", encoding="utf-8")
    (datos / "set_targets" / f"set_{num}.json").write_text(json.dumps(
        {"name": f"{num}. prueba", "tracks": [{"artist": t["artist"], "title": t["title"],
                                                "content_id": t["id"]} for t in pool]}), encoding="utf-8")


@pytest.mark.unit
class TestReordenarGroove:
    def test_sin_tope_ordena_aunque_haya_que_saltar(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                     capsys: pytest.CaptureFixture) -> None:
        import reordenar_groove as RG
        _datos_groove(tmp_path, 901, ["8A", "8A", "3A", "3A"])
        monkeypatch.setattr(RG, "RAIZ", tmp_path)
        monkeypatch.setattr(sys, "argv", ["reordenar_groove.py", "901", "--dry", "--beam", "50"])
        RG.main()
        out = capsys.readouterr().out
        assert "sin tope, costo por distancia" in out and "--dry" in out

    def test_con_cam_pedido_no_hay_orden_posible(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        import reordenar_groove as RG
        _datos_groove(tmp_path, 902, ["8A", "8A", "3A", "3A"])
        monkeypatch.setattr(RG, "RAIZ", tmp_path)
        monkeypatch.setattr(sys, "argv", ["reordenar_groove.py", "902", "--dry", "--cam", "2", "--beam", "50"])
        with pytest.raises(SystemExit, match="SIN SOLUCION"):
            RG.main()

    def test_un_set_tocado_no_se_escribe_sin_forzar(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        import reordenar_groove as RG
        _datos_groove(tmp_path, 150, ["8A", "9A", "10A"])
        monkeypatch.setattr(RG, "RAIZ", tmp_path)
        monkeypatch.setattr(sys, "argv", ["reordenar_groove.py", "150", "--beam", "50"])
        antes = (tmp_path / "data" / "set_targets" / "set_150.json").read_text(encoding="utf-8")
        with pytest.raises(SystemExit, match="lo toco el DJ"):
            RG.main()
        assert (tmp_path / "data" / "set_targets" / "set_150.json").read_text(encoding="utf-8") == antes


# -- sim_sonido_propio ------------------------------------------------------------------
@pytest.mark.unit
class TestSimSonidoPropio:
    POOL = [_tema("a", "8A", e=5.0), _tema("b", "3A", e=5.5)]

    def test_los_defaults_son_los_de_la_regla(self) -> None:
        import sim_sonido_propio as SIM
        import inspect
        params = inspect.signature(SIM.select_adj).parameters
        assert params["max_per_artist"].default == R.get("repeticion.max_por_artista_en_set")
        assert params["max_bpm_jump"].default is None and params["max_cam"].default is None

    def test_sin_tope_el_salto_entra_y_paga(self) -> None:
        import sim_sonido_propio as SIM
        mejor = SIM.select_adj([dict(t) for t in self.POOL], 2, 5.0, 5.5, beam=10)
        assert mejor is not None and len(mejor[1]) == 2

    def test_con_tope_pedido_no_hay_solucion(self) -> None:
        import sim_sonido_propio as SIM
        assert SIM.select_adj([dict(t) for t in self.POOL], 2, 5.0, 5.5, beam=10, max_cam=2) is None


# -- copias a mano que pasaron a la regla -----------------------------------------------
@pytest.mark.unit
class TestNumerosDeLaRegla:
    def test_build_arbol_toma_el_tope_por_artista_de_la_regla(self) -> None:
        import build_arbol
        assert build_arbol.TOPE_ARTISTA == R.get("repeticion.max_por_artista_en_set")

    def test_set_desde_setlist_toma_el_bpm_de_la_regla(self) -> None:
        import set_desde_setlist
        assert set_desde_setlist.MAX_BPM == R.get("bpm.max_salto")

    def test_perfilar_gusto_copia_la_tolerancia_de_groove_de_la_regla(self, tmp_path: Path,
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
        import perfilar_gusto as PG
        receta = {"referencia": {"secciones": [{"densidad": 14.0}, {"densidad": 12.0}],
                                 "balance": {"sub": 50.0, "aire": 5.5, "medio": 15.0}}}
        (tmp_path / "123.json").write_text(json.dumps(receta), encoding="utf-8")
        monkeypatch.setattr(PG, "LIB", tmp_path)
        g = PG.groove_index()
        assert g["referencia_salto_mediano"] == R.get("groove.salto_tolerado")
        assert g["tracks"] == {"123": [13.0, 50.0]}


def test_reglas_es_el_modulo_que_importan_los_scripts() -> None:
    assert reglas.R is R
