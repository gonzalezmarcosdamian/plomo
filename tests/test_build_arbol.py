"""Las listas de puentes tienen que quedar iguales a la receta: sin restos de una version anterior."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from build_arbol import asignar_puentes  # noqa: E402


def test_un_puente_que_sigue_conserva_su_lista():
    destino, sobran = asignar_puentes({"1": "Aria > Permission"}, ["Aria > Permission"])
    assert destino == {"Aria > Permission": "1"}
    assert sobran == []


def test_un_puente_nuevo_usa_la_lista_del_que_salio():
    existentes = {"1": "Control > Get Down", "2": "Aria > Permission"}
    destino, sobran = asignar_puentes(existentes, ["Control > Nanda", "Aria > Permission"])
    assert destino == {"Control > Nanda": "1", "Aria > Permission": "2"}
    assert sobran == []


def test_prefiere_la_lista_que_sale_del_mismo_tema():
    existentes = {"1": "A Better Place > Reborn", "2": "Control > Get Down"}
    destino, _ = asignar_puentes(existentes, ["Control > Nanda", "A Better Place > Nanda"])
    assert destino == {"Control > Nanda": "2", "A Better Place > Nanda": "1"}


def test_si_no_hay_lista_libre_se_crea():
    destino, sobran = asignar_puentes({}, ["Control > Nanda"])
    assert destino == {"Control > Nanda": None}
    assert sobran == []


def test_avisa_las_que_sobran():
    existentes = {"1": "Aria > Permission", "2": "Control > Get Down"}
    destino, sobran = asignar_puentes(existentes, ["Aria > Permission"])
    assert destino == {"Aria > Permission": "1"}
    assert sobran == ["Control > Get Down"]
