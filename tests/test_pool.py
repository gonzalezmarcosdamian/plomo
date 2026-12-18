"""plomo.pool.por_id: encuentra los temas E:? ademas de los que tienen energia."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from plomo.pool import CON_ENERGIA, SIN_ENERGIA, por_id  # noqa: E402


def _escribir(carpeta: Path, nombre: str, temas: list[dict]) -> None:
    (carpeta / nombre).write_text(json.dumps(temas), encoding="utf-8")


def test_junta_los_con_energia_y_los_e_desconocida(tmp_path):
    _escribir(tmp_path, CON_ENERGIA, [{"id": "1", "key": "8A", "energy": 5.6}])
    _escribir(tmp_path, SIN_ENERGIA, [{"id": 2, "key": "9A", "energy": None}])
    temas = por_id(tmp_path)
    assert set(temas) == {"1", "2"}
    assert temas["2"]["energy"] is None


def test_sin_el_archivo_de_los_e_desconocida_anda_igual(tmp_path):
    _escribir(tmp_path, CON_ENERGIA, [{"id": "1", "energy": 5.6}])
    assert list(por_id(tmp_path)) == ["1"]


def test_si_un_id_esta_en_los_dos_gana_el_que_tiene_energia(tmp_path):
    _escribir(tmp_path, CON_ENERGIA, [{"id": "1", "energy": 5.6}])
    _escribir(tmp_path, SIN_ENERGIA, [{"id": "1", "energy": None}])
    assert por_id(tmp_path)["1"]["energy"] == 5.6
