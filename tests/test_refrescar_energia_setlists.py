"""scripts/refrescar_energia_setlists.py (2026-12-18): la energia de los setlists de referencia se
relee de la biblioteca de hoy. Un `E:?` es faltante, no cero; un tema que no esta en la biblioteca
conserva lo que tenia y queda marcado. Sin datos reales."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import refrescar_energia_setlists as R  # noqa: E402

BIBLIOTECA = {
    "Sirch - Grey Matter": {"energy": 5.9},      # era 1.4, el bug
    "Dilby - Remember Me": {"energy": None},     # era 1.4, hoy E:?
    "Emi Galvan - Everlong": {"energy": 6.1},
    "Guy J - Nirvana": {"energy": 6.9},
    "Nuevo - En La Biblioteca": {"energy": 4.4},
}


def buscar(t: dict) -> dict | None:
    return BIBLIOTECA.get(f"{t['artist']} - {t['title']}")


def _t(artista: str, titulo: str, energia: float | None, **extra) -> dict:
    return {"pos": 1, "artist": artista, "title": titulo, "es_id": False, "key": "8A", "bpm": 122.0,
            "energy": energia, "fuente_datos": "biblioteca", **extra}


DOC = {"dj": "X", "evento": "Y", "tracks": [
    _t("Sirch", "Grey Matter", 1.4),
    _t("Dilby", "Remember Me", 1.4),
    _t("Emi Galvan", "Everlong", 6.1),
    _t("Guy J", "Nirvana", 5.6),
    _t("Nuevo", "En La Biblioteca", None, fuente_datos="muzpa"),
    _t("Ajeno", "Con Energia Vieja", 5.0),
    _t("Ajeno", "Sin Nada", None, fuente_datos=None),
    {"pos": 8, "artist": "ID", "title": "ID", "es_id": True, "key": None, "bpm": None, "energy": None,
     "fuente_datos": None},
]}


@pytest.mark.unit
class TestRefrescar:
    def test_no_toca_el_original(self) -> None:
        antes = copy.deepcopy(DOC)
        R.refrescar(DOC, buscar, "2026-12-18")
        assert DOC == antes

    def test_la_energia_es_la_de_hoy(self) -> None:
        nuevo, _ = R.refrescar(DOC, buscar, "2026-12-18")
        assert [t["energy"] for t in nuevo["tracks"]] == [5.9, None, 6.1, 6.9, 4.4, 5.0, None, None]
        assert nuevo["energia_refrescada"] == "2026-12-18"

    def test_un_e_sin_medir_queda_faltante_y_marcado(self) -> None:
        nuevo, _ = R.refrescar(DOC, buscar, "2026-12-18")
        dilby = nuevo["tracks"][1]
        assert dilby["energy"] is None and dilby["energia_sin_medir"] is True
        assert not any(t.get("energia_sin_medir") for i, t in enumerate(nuevo["tracks"]) if i != 1)

    def test_lo_que_no_esta_en_la_biblioteca_conserva_y_se_marca(self) -> None:
        nuevo, _ = R.refrescar(DOC, buscar, "2026-12-18")
        ajeno, sin_nada = nuevo["tracks"][5], nuevo["tracks"][6]
        assert ajeno["energy"] == 5.0 and ajeno["energia_vieja"] is True
        assert "energia_vieja" not in sin_nada and "energia_vieja" not in nuevo["tracks"][2]

    def test_solo_cambia_la_energia(self) -> None:
        nuevo, _ = R.refrescar(DOC, buscar, "2026-12-18")
        for a, b in zip(DOC["tracks"], nuevo["tracks"]):
            assert {k: v for k, v in b.items() if k not in R.CAMPOS_DE_ENERGIA} == \
                   {k: v for k, v in a.items() if k not in R.CAMPOS_DE_ENERGIA}

    def test_cuenta_que_paso_con_cada_tema(self) -> None:
        _, cuenta = R.refrescar(DOC, buscar, "2026-12-18")
        assert cuenta == {"del_bug_a_numero": 1, "del_bug_a_sin_medir": 1, "igual": 1, "cambia": 1,
                          "gana": 1, "sin_biblioteca_con_energia": 1, "sin_biblioteca": 1}

    def test_una_marca_vieja_se_va_si_el_tema_ya_se_midio(self) -> None:
        doc = {"tracks": [_t("Emi Galvan", "Everlong", None, energia_sin_medir=True, energia_vieja=True)]}
        nuevo, _ = R.refrescar(doc, buscar, "2026-12-18")
        assert nuevo["tracks"][0] == {k: v for k, v in _t("Emi Galvan", "Everlong", 6.1).items()}

    def test_correrlo_dos_veces_da_lo_mismo(self) -> None:
        una, _ = R.refrescar(DOC, buscar, "2026-12-18")
        dos, cuenta = R.refrescar(una, buscar, "2026-12-18")
        assert dos == una and cuenta["cambia"] == 0 and cuenta["gana"] == 0
