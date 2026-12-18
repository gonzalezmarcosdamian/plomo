"""El juez de los pros v2 (plomo.juez_pros): las piezas con datos sinteticos y los controles con
los datos reales.

Controles positivos: el 150, el 159 y el 168 v24, que el DJ toco y le gustan, congelados en
data/juez_controles.json -> no FUERA. Controles negativos pedidos: el 168 en escalera de Camelot
y un set al azar con semilla fija -> FUERA. Los negativos NO se cumplen con estos datos y quedan
como xfail estricto con el porque: si un juez futuro los cumple, el test avisa.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from plomo import juez_pros as J  # noqa: E402
from plomo.camelot import distance, parse  # noqa: E402
from plomo.matching import clave  # noqa: E402

SEMILLA = 20261218


def _fila(medida: str, ok: bool) -> J.Fila:
    return J.Fila(medida, 0.0, 0.0, 0.0, 1.0, ok)


def _juicio(nombre: str, p: float, fuera: tuple[str, ...] = ()) -> J.Juicio:
    return J.Juicio(nombre, tuple(_fila(m, m not in fuera) for m in ("quieta", "dos")), p)


# --- piezas, sin datos -------------------------------------------------------------------------

@pytest.mark.unit
class TestEntradas:
    def test_bpm_valido_descarta_lo_imposible(self) -> None:
        assert J.bpm_valido(123) == 123.0
        assert J.bpm_valido(122122) is None and J.bpm_valido(74) is None
        assert J.bpm_valido(None) is None and J.bpm_valido("x") is None

    def test_la_key_de_rekordbox_pisa_a_la_de_la_tienda(self) -> None:
        indice = {clave("Emi Galvan", "Everlong (Original Mix)"): {"key": "5A", "bpm": 122.0}}
        tracks = [
            {"pos": 1, "artist": "Emi Galvan", "title": "Everlong (Original Mix)", "key": "Am", "bpm": 122122},
            {"pos": 2, "artist": "Otro", "title": "Tema", "key": "Am", "bpm": 123},
            {"pos": 3, "artist": "Otro", "title": "Raro", "key": "Am", "bpm": 122122},
        ]
        p = J.pistas_setlist(tracks, indice)
        assert [(x["pos"], x["key"], x["bpm"], x["fuente"]) for x in p] == [
            (1, "5A", 122.0, "rekordbox"), (2, "8A", 123.0, "tienda")]  # el 3 no tiene BPM creible

    def test_un_id_no_se_cruza_y_el_nombre_de_muzpa_si(self) -> None:
        indice = {clave("A", "B (C Remix)"): {"key": "5A", "bpm": 122.0}}
        tracks = [{"pos": 1, "artist": "A", "title": "B (C Remix)", "es_id": True, "key": None, "bpm": None},
                  {"pos": 2, "artist": "a", "title": "b", "key": "Am", "bpm": 120, "muzpa_fullname": "A - B (C Remix)"}]
        assert [x["fuente"] for x in J.pistas_setlist(tracks, indice)] == ["rekordbox"]


@pytest.mark.unit
class TestVentanas:
    @staticmethod
    def _pistas(posiciones: list[int]) -> list[dict]:
        return [{"pos": p, "key": "8A", "bpm": 122.0, "fuente": "tienda"} for p in posiciones]

    def test_un_hueco_corta_la_ventana(self) -> None:
        vs = J.cortar(self._pistas(list(range(1, 11)) + list(range(12, 17))))
        assert vs and all(v[-1]["pos"] <= 10 for v in vs)   # los 5 de despues del hueco no llegan a 8

    def test_largo_maximo_y_minimo(self) -> None:
        vs = J.cortar(self._pistas(list(range(1, 31))))
        assert max(len(v) for v in vs) == J.LARGO_VENTANA and min(len(v) for v in vs) == J.MINIMO_VENTANA

    def test_la_ventana_dice_de_donde_salio_la_key(self) -> None:
        v = self._pistas(range(1, 9))
        assert J._ventana("x", v).fuente == "tienda"
        assert J._ventana("x", v[:4] + [dict(t, fuente="rekordbox") for t in v[4:]]).fuente == "mezcla"

    def test_tandas_del_pen_ya_importadas_no_se_cuentan_dos_veces(self, tmp_path: Path) -> None:
        historial = {"h1": [{"id": i} for i in ("9", "123", "45", "67")]}
        (tmp_path / "pen.json").write_text(
            '{"historias": [{"temas": [{"content_id": "45"}, {"content_id": "67"}]},'
            ' {"temas": [{"content_id": "23"}, {"content_id": "45"}]}]}', encoding="utf-8")
        nuevas = J.tandas_pen(historial, {"23": {"key": "8A", "bpm": 122.0}}, tmp_path)
        assert list(nuevas) == ["pen#2"]          # "23,45" no es "123,45"
        assert nuevas["pen#2"][0] == {"id": "23", "key": "8A", "bpm": 122.0}


@pytest.mark.unit
class TestCalibracion:
    @staticmethod
    def _ventanas(origen: str, n: int, quieta: float) -> list[J.Ventana]:
        m = {"quieta": quieta, "dos": 0.1, "bpm_sube": 0.0}
        return [J.Ventana(origen, m, "tienda") for _ in range(n)]

    def test_cada_ventana_se_mide_contra_los_otros_origenes(self) -> None:
        vs = self._ventanas("a", 10, .3) + self._ventanas("b", 10, .3) + self._ventanas("c", 10, .3)
        vs += self._ventanas("raro", 2, .9)
        r = J.rarezas(vs)
        assert r[:30] == (0,) * 30 and r[30:] == (1, 1)   # bpm_sube informa, no cuenta

    def test_un_solo_origen_no_se_puede_calibrar(self) -> None:
        assert J.rarezas(self._ventanas("a", 10, .3)) == ()

    def test_p_es_la_fraccion_de_ventanas_igual_o_mas_raras(self) -> None:
        ref = J.Referencia("x", (), (0, 0, 1, 2))
        assert [ref.p(k) for k in range(4)] == [1.0, .5, .25, 0.0]


@pytest.mark.unit
class TestVeredicto:
    @pytest.mark.parametrize("p_pros, p_dj, texto, fuera", [
        (.5, .5, "OK", False),
        (.05, .5, "fuera de los pros, dentro de lo que tocas", False),
        (.5, .05, "dentro de los pros, fuera de lo que tocas", False),
        (.05, .05, "FUERA (de los pros y de lo que tocas)", True),
    ])
    def test_fuera_solo_si_fuera_de_las_dos(self, p_pros: float, p_dj: float, texto: str, fuera: bool) -> None:
        v = J.Veredicto({J.PROS: _juicio(J.PROS, p_pros, ("dos",)), J.DJ: _juicio(J.DJ, p_dj, ("dos",))})
        assert v.texto == texto and v.fuera is fuera

    def test_sin_tandas_del_dj_no_hay_fuera(self) -> None:
        v = J.Veredicto({J.PROS: _juicio(J.PROS, .01, ("dos",))}, "no se pudo leer")
        assert not v.fuera and not v.ok and "sin tus tandas" in v.texto

    def test_juzgar_con_referencias_inyectadas(self) -> None:
        rng = np.random.default_rng(0)
        vs = [J.Ventana(f"s{i % 5}", J.medidas(list(rng.choice(["7A", "8A", "9A"], 12)), [122.0] * 12), "tienda")
              for i in range(50)]
        ref = J.referencia(J.PROS, vs)
        refs = J.Referencias({J.PROS: ref, J.DJ: J.referencia(J.DJ, vs)})
        v = J.juzgar(["8A"] * 12, [122.0] * 12, refs=refs)
        assert set(v.juicios) == {J.PROS, J.DJ}
        assert "quieta" in v.pros.medidas_fuera   # todo quieto: fuera de lo que mezcla al azar


# --- con los datos reales ---------------------------------------------------------------------

@pytest.fixture(scope="module")
def refs() -> J.Referencias:
    r = J.referencias(True)
    if J.PROS not in r.por_nombre:
        pytest.skip("sin data/setlists")
    if r.sin_dj:
        pytest.skip(f"sin las tandas del DJ: {r.sin_dj}")
    return r


@pytest.fixture(scope="module")
def controles() -> dict[str, dict]:
    if not J.CONTROLES.exists():
        pytest.skip("sin data/juez_controles.json")
    return J.controles()


def _escalera_ordenada(keys: list[str], bpms: list[float]) -> tuple[list[str], list[float]]:
    orden = sorted(range(len(keys)), key=lambda i: parse(keys[i]))
    return [keys[i] for i in orden], [bpms[i] for i in orden]


def _escalera_mas_uno(keys: list[str], bpms: list[float]) -> tuple[list[str], list[float]]:
    """Desde la key mas baja, siempre +1 en la rueda si hay; si no, la relativa; si no, la misma;
    si no, la mas cercana hacia arriba."""
    resto = list(range(len(keys)))
    actual = min(resto, key=lambda i: parse(keys[i]))
    orden = [actual]
    resto.remove(actual)
    while resto:
        n0, l0 = parse(keys[actual])

        def costo(i: int, n0: int = n0, l0: int = l0, a: int = actual) -> tuple[int, int, int]:
            n1, l1 = parse(keys[i])
            sube = (n1 - n0) % 12
            tipo = 0 if (sube == 1 and l1 == l0) else 1 if (sube == 0 and l1 != l0) else 2 if sube == 0 else 3
            return tipo, sube, distance(keys[a], keys[i])
        actual = min(resto, key=costo)
        orden.append(actual)
        resto.remove(actual)
    return [keys[i] for i in orden], [bpms[i] for i in orden]


def _azar_del_pool(semilla: int, n: int = 20) -> tuple[list[str], list[float]]:
    from plomo.pool import por_id
    pool = por_id()
    ids = sorted(i for i, t in pool.items() if J.camelot(t.get("key")) and J.bpm_valido(t.get("bpm")))
    elegidos = np.random.default_rng(semilla).choice(ids, size=n, replace=False)
    return [J.camelot(pool[i]["key"]) for i in elegidos], [float(pool[i]["bpm"]) for i in elegidos]


@pytest.mark.integration
class TestCalibracionReal:
    def test_el_juez_no_rechaza_a_los_sets_reales(self, refs: J.Referencias) -> None:
        ref = refs.por_nombre[J.PROS]
        rechazadas = np.mean([ref.p(r) < J.ALFA for r in ref.rarezas])
        assert rechazadas <= J.ALFA

    def test_la_regla_v1_rechazaba_a_la_mayoria_de_los_sets_reales(self, refs: J.Referencias) -> None:
        """Por que la v2: 'FUERA si una medida sale del p10-p90' rechazaba al 58% (2026-12-18)."""
        assert np.mean([r >= 1 for r in refs.por_nombre[J.PROS].rarezas]) > .5

    def test_se_sabe_de_donde_sale_la_key_de_cada_ventana(self, refs: J.Referencias) -> None:
        f = refs.por_nombre[J.PROS].fuentes()
        assert set(f) <= {"rekordbox", "tienda", "mezcla"} and f.get("rekordbox", 0) + f.get("mezcla", 0) > 0
        assert set(refs.por_nombre[J.DJ].fuentes()) == {"rekordbox"}


@pytest.mark.integration
class TestControles:
    @pytest.mark.parametrize("nombre", ["150", "159", "168 v24"])
    def test_lo_que_toco_y_le_gusta_no_da_fuera(self, refs: J.Referencias, controles: dict, nombre: str) -> None:
        c = controles[nombre]
        assert not J.juzgar(c["keys"], c["bpms"], refs=refs).fuera

    def test_la_escalera_ordenada_queda_fuera_de_lo_que_toca(self, refs: J.Referencias, controles: dict) -> None:
        v = J.juzgar(*_escalera_ordenada(controles["168 v24"]["keys"], controles["168 v24"]["bpms"]), refs=refs)
        assert not v.dj.dentro

    def test_la_escalera_mas_uno_queda_fuera_de_los_pros(self, refs: J.Referencias, controles: dict) -> None:
        v = J.juzgar(*_escalera_mas_uno(controles["168 v24"]["keys"], controles["168 v24"]["bpms"]), refs=refs)
        assert not v.pros.dentro

    @pytest.mark.xfail(strict=True, reason=(
        "Pedido: el 168 en escalera da FUERA. No se cumple: la escalera ordenada es la misma forma "
        "que el 150 (11A->3A con repetidos; quieta 0.65 contra 0.53, tres_o_mas 0 en los dos) y "
        "queda dentro de los pros (24% de sus ventanas igual de raras); la +1 queda dentro de lo que "
        "toca el DJ (31%), que hace escaleras de hasta 6 pasos. Separarlas pide un umbral hecho a "
        "medida de los controles."))
    @pytest.mark.parametrize("escalera", [_escalera_ordenada, _escalera_mas_uno])
    def test_pedido_la_escalera_da_fuera(self, refs: J.Referencias, controles: dict, escalera) -> None:
        assert J.juzgar(*escalera(controles["168 v24"]["keys"], controles["168 v24"]["bpms"]), refs=refs).fuera

    @pytest.mark.xfail(strict=True, reason=(
        "Pedido: un set al azar con semilla fija da FUERA. Con la semilla 20261218 da OK, y de 300 "
        "semillas solo el 14% da FUERA: la key de los pros se mueve casi como al azar y estas "
        "medidas no lo separan. Elegir una semilla que de FUERA seria forzar el control."))
    def test_pedido_un_set_al_azar_da_fuera(self, refs: J.Referencias) -> None:
        assert J.juzgar(*_azar_del_pool(SEMILLA), refs=refs).fuera
