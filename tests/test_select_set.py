"""Tests de las funciones puras de select_set — la regla de artista y Camelot.

Son las que deciden si dos temas del mismo productor pueden convivir en un set.
Un bug aca no rompe nada visible: produce un set malo en silencio.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from plomo.rules import R  # noqa: E402
import inspect  # noqa: E402

import select_set as S  # noqa: E402
from select_set import arc_target, cam_dist, camelot, names  # noqa: E402


@pytest.mark.unit
class TestNames:
    def test_artista_simple(self) -> None:
        assert names("Dilby", "Sensei (Original Mix)") == {"dilby"}

    def test_separa_colaboraciones(self) -> None:
        assert names("Kamilo Sanclemente & Jossem", "Inner Motion") == {
            "kamilo sanclemente",
            "jossem",
        }

    def test_remixer_cuenta_como_artista(self) -> None:
        # Kyotto aparece como artista en un tema y como remixer en otro:
        # el set no puede llevar los dos.
        a = names("KYOTTO", "Trigger")
        b = names("Cary Crank", "Inner Atlas (Kyotto Remix)")
        assert a & b == {"kyotto"}

    def test_sufijo_extended_no_rompe_el_match(self) -> None:
        # Regresion: "Marsh Extended" y "Marsh's Extended" no matcheaban con
        # "marsh", asi que el solver podia meter los dos temas de mas energia
        # de la biblioteca (E8.6 y E8.3) en el mismo set.
        whiteroom = names("Andy Moor & Adam White", "The Whiteroom (Marsh Extended Mix)")
        attraction = names("Ferry Corsten, Marsh", "Attraction (Marsh's Extended Mix)")
        assert "marsh" in whiteroom
        assert "marsh" in attraction
        assert whiteroom & attraction == {"marsh"}

    def test_remixer_entre_corchetes(self) -> None:
        assert "sultan + shepard" in names(
            "Lane 8", "Survive (feat. Channy Leaneagh) [Sultan + Shepard Remix]"
        )

    def test_ignora_palabras_de_version(self) -> None:
        assert names("Dilby", "Sensei (Extended Mix)") == {"dilby"}


@pytest.mark.unit
class TestCamelot:
    def test_parsea_key_valida(self) -> None:
        assert camelot("8A") == (8, "A")
        assert camelot("12B") == (12, "B")

    def test_key_invalida(self) -> None:
        assert camelot("?") is None
        assert camelot("") is None

    def test_misma_key_distancia_cero(self) -> None:
        assert cam_dist("8A", "8A") == 0

    def test_vecino_distancia_uno(self) -> None:
        assert cam_dist("8A", "9A") == 1
        assert cam_dist("8A", "7A") == 1

    def test_cruza_el_cero(self) -> None:
        assert cam_dist("12A", "1A") == 1
        assert cam_dist("1A", "12A") == 1

    def test_relativa_mayor_cuesta_un_paso_y_entra(self) -> None:
        # Cambiar de modo sin cambiar de numero cuesta UN paso, no cero: 8A y 8B
        # comparten las notas pero no el color, y el solver lo cobra como
        # cualquier otro movimiento: lo mismo que un paso de rueda.
        assert cam_dist("8A", "8B") == 1
        assert S.costo_cam(cam_dist("8A", "8B")) == S.costo_cam(cam_dist("8A", "9A"))

    def test_salto_lejano(self) -> None:
        assert cam_dist("4A", "9A") == 5

    def test_key_desconocida_es_incompatible(self) -> None:
        assert cam_dist("8A", "?") == 99


@pytest.mark.unit
class TestArcoDeEnergia:
    def test_arranca_abajo_y_sube_al_pico(self) -> None:
        # Donde cae el pico se LEE de la regla. Estaba escrito 0.82 aca adentro,
        # la regla paso a 0.6 cuando se midio que 0.85 se acoplaba a la zona de
        # retroceso, y el test quedo fallando por copiar un numero que no le
        # pertenece. Un test que duplica una regla la convierte en dos reglas.
        n = 12
        pico = R.get("energia.pico_en_pct")
        arco = [arc_target(i, n, 4.0, 7.0) for i in range(n)]
        assert arco[0] == pytest.approx(4.0)
        assert arco.index(max(arco)) == round(pico * (n - 1))
        assert max(arco) == pytest.approx(7.0, abs=0.2)

    def test_el_cierre_baja_del_pico(self) -> None:
        n = 12
        assert arc_target(n - 1, n, 4.0, 7.0) < 7.0


@pytest.mark.unit
class TestAcentos:
    def test_el_mismo_productor_con_y_sin_acento_es_uno_solo(self) -> None:
        # Rekordbox guarda el mismo nombre de las dos formas segun de donde vino
        # el archivo. Sin normalizar, el tope por artista los deja convivir: el
        # 2026-09-29 el mejor candidato para acompanar a Go era otro Leger, con
        # Leger ya en el set.
        a = names("Sébastien Léger, Lost Miracle", "Dodonpachi (Original Mix)")
        b = names("Sebastien Leger, Roy Rosenfeld", "Panko Day (Extended Mix)")
        assert a & b == {"sebastien leger"}

    def test_tambien_en_el_remixer(self) -> None:
        a = names("Simon Vuarambón", "Afrika")
        b = names("Tantum, Hyunji-A", "Keep My Letters (Simon Vuarambon Remix)")
        assert a & b == {"simon vuarambon"}


def _tema(i: str, artista: str, key: str, bpm: float = 122.0, e: float = 6.0) -> dict:
    return {"id": i, "artist": artista, "title": f"Tema {i} (Original Mix)", "key": key,
            "bpm": bpm, "energy": e, "genre": "Progressive House", "label": "Sello"}


def _armar(pool: list[dict], n: int, **kw):
    """El solver sobre un pool de juguete: energia plana, beam chico."""
    return S.select(pool, n, 6.0, 6.0, beam=50, **kw)


@pytest.mark.unit
class TestRuedaComoCosto:
    """armonia.max_camelot_dist dejo de ser filtro en la v1.23.0: los pros pasan de 2 en
    el 34% de sus pases. El salto lo cobra armonia.costo_por_distancia."""

    def test_la_tabla_de_costo_sale_de_las_reglas(self) -> None:
        tabla = {int(k): float(v) for k, v in R.get("armonia.costo_por_distancia").items()}
        assert S.COSTO_CAM == tabla
        assert S.costo_cam(0) == 0.0
        assert S.costo_cam(99) == max(tabla.values())

    def test_sin_tope_un_salto_lejos_entra_si_es_lo_unico(self, monkeypatch) -> None:
        # 1A -> 5A son 4 pasos. Con el tope duro de 2 esto era SIN SOLUCION.
        monkeypatch.setattr(S, "CAM_DURO", False)
        best = _armar([_tema("x", "Uno", "1A"), _tema("y", "Dos", "5A")], 2)
        assert best is not None
        assert {t["id"] for t in best[1]} == {"x", "y"}

    def test_un_set_puede_pedir_tope_y_se_respeta(self, monkeypatch) -> None:
        # el 159 va de a un paso con max_camelot=1 en su config
        monkeypatch.setattr(S, "CAM_DURO", False)
        pool = [_tema("x", "Uno", "1A"), _tema("y", "Dos", "5A")]
        assert _armar(pool, 2, max_cam=2) is None

    def test_si_la_regla_vuelve_a_ser_dura_filtra(self, monkeypatch) -> None:
        monkeypatch.setattr(S, "CAM_DURO", True)
        monkeypatch.setattr(S, "MAX_CAM", 2)
        pool = [_tema("x", "Uno", "1A"), _tema("y", "Dos", "5A")]
        assert _armar(pool, 2) is None

    def test_a_igual_todo_elige_el_salto_mas_barato(self, monkeypatch) -> None:
        # desde 8A: 9A es un paso (0.4), 1A son cinco (1.2)
        monkeypatch.setattr(S, "CAM_DURO", False)
        pool = [_tema("a", "Uno", "8A"), _tema("b", "Dos", "9A"), _tema("c", "Tres", "1A")]
        best = _armar(pool, 2, inicio_fijo=["a"])
        assert [t["id"] for t in best[1]] == ["a", "b"]

    def test_el_primero_paga_el_empalme_con_el_set_anterior(self, monkeypatch) -> None:
        # Antes `entrada` era un filtro a 2 y el nombre lo pisaba el monticulo despues del
        # primer candidato. Ahora el primer tema paga costo_cam contra lo que viene sonando.
        # cerca2 va antes en el pool: sin el costo del empalme ganaria el empate (cerca2, cerca).
        monkeypatch.setattr(S, "CAM_DURO", False)
        pool = [_tema("lejos", "Uno", "2A"), _tema("cerca2", "Dos", "9A"), _tema("cerca", "Tres", "8A")]
        best = _armar(pool, 2, entrada={"key": "8A", "bpm": 122.0})
        assert [t["id"] for t in best[1]] == ["cerca", "cerca2"]


@pytest.mark.unit
class TestRepeticion:
    def test_el_tope_por_artista_por_defecto_es_el_de_la_regla(self) -> None:
        # era 1 por defecto con la regla en 4 desde la v1.5.0
        tope = R.get("repeticion.max_por_artista_en_set")
        assert inspect.signature(S.select).parameters["max_per_artist"].default == tope
        assert S.MAX_POR_ARTISTA == tope

    def test_dos_del_mismo_productor_pueden_ir_pegados(self, monkeypatch) -> None:
        # Los pros pegan un productor en el 44.5% de sus sets: "momentos de a pares".
        # Con MIN_GAP=3 esto obligaba a separarlos aunque el set sonara peor.
        monkeypatch.setattr(S, "CAM_DURO", False)
        monkeypatch.setattr(S, "SEPARACION_MIN", 1)
        pool = [_tema("d1", "Dilby", "8A"), _tema("d2", "Dilby", "8A"), _tema("o", "Otro", "1A")]
        best = _armar(pool, 3, max_per_artist=2)
        ids = [t["id"] for t in best[1]]
        assert abs(ids.index("d1") - ids.index("d2")) == 1

    def test_la_separacion_se_aplica_si_la_regla_la_sube(self, monkeypatch) -> None:
        monkeypatch.setattr(S, "CAM_DURO", False)
        monkeypatch.setattr(S, "SEPARACION_MIN", 2)
        pool = [_tema("d1", "Dilby", "8A"), _tema("d2", "Dilby", "8A"), _tema("o", "Otro", "1A")]
        ids = [t["id"] for t in _armar(pool, 3, max_per_artist=2)[1]]
        assert abs(ids.index("d1") - ids.index("d2")) == 2

    def test_el_tope_sigue_mandando(self, monkeypatch) -> None:
        monkeypatch.setattr(S, "CAM_DURO", False)
        pool = [_tema("d1", "Dilby", "8A"), _tema("d2", "Dilby", "8A")]
        assert _armar(pool, 2, max_per_artist=1) is None
