"""pasar_a_rekordbox arma los pasos en orden y sabe que listas tiene que encontrar en Rekordbox."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from pasar_a_rekordbox import listas_esperadas, pasos  # noqa: E402


def _nombres(cmds):
    return [" ".join([Path(c[1]).name] + c[2:]) for c in cmds]


def test_escribe_con_backup_primero_y_cues_al_final():
    n = _nombres(pasos(["168", "169"], "navidad", {"168"}, dry=False))
    assert n == [
        "backup.py antes_pasar_168_169",
        "build_set.py 168 --renombrar",
        "build_set.py 169 --renombrar",
        "build_arbol.py navidad --escribir",
        "recuear.py 168 --receta --con-pool",
        "recuear.py 169 --receta",
    ]


def test_en_dry_no_hay_backup_y_nada_escribe():
    n = _nombres(pasos(["168"], "navidad", set(), dry=True))
    assert n == ["build_set.py 168 --renombrar --dry", "build_arbol.py navidad", "recuear.py 168 --receta --dry"]


def test_sin_arbol_no_lo_toca():
    assert not any("build_arbol" in x for x in _nombres(pasos(["170"], None, set(), dry=False)))


def test_listas_esperadas_suma_pool_y_ramas():
    recetas = {
        "168": {"name": "168. X", "tracks": [{"content_id": 1}, {"content_id": "2"}],
                "_pool": {"nombre": "168 · pool", "tracks": [{"content_id": 3}]}},
        "169": {"name": "169. Y", "tracks": [{"content_id": 2}], "_pool": {"nombre": "169 · pool", "tracks": []}},
    }
    arbol = {"ramas": [{"lista": "2B · 168", "tracks": [{"content_id": 1}]}]}
    assert listas_esperadas(recetas, arbol, {"168"}) == [
        ("168. X", ["1", "2"]), ("169. Y", ["2"]), ("168 · pool", ["3"]), ("2B · 168", ["1"]),
    ]


def test_el_pool_solo_si_se_pide():
    recetas = {"168": {"name": "168. X", "tracks": [], "_pool": {"nombre": "168 · pool", "tracks": [{"content_id": 3}]}}}
    assert listas_esperadas(recetas, None, set()) == [("168. X", [])]
