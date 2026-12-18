"""respaldo_externo: que se copia, que queda afuera y que la verificacion encuentra lo que falta o se corrompio."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import respaldo_externo as R  # noqa: E402


def _arbol(base: Path) -> None:
    (base / "a").mkdir(parents=True)
    (base / "a" / "tema.mp3").write_bytes(b"x" * 1000)
    (base / ".env").write_text("SECRETO=1")
    (base / ".venv" / "lib").mkdir(parents=True)
    (base / ".venv" / "lib" / "x.py").write_text("x")
    (base / "master.db").write_bytes(b"db" * 500)


def test_quedan_afuera_secretos_regenerables_y_vistas(tmp_path, monkeypatch):
    _arbol(tmp_path)
    (tmp_path / "Vistas").mkdir()
    (tmp_path / "Vistas" / "hardlink.mp3").write_bytes(b"y")       # los hardlinks de la biblioteca: afuera por ruta
    monkeypatch.setattr(R, "RUTAS_FUERA", [tmp_path / "Vistas"])
    (tmp_path / "skills" / "vistas").mkdir(parents=True)
    (tmp_path / "skills" / "vistas" / "SKILL.md").write_text("x")    # misma palabra en otra ruta: se respalda
    assert [p.as_posix() for p in R.archivos(tmp_path)] == ["a/tema.mp3", "master.db", "skills/vistas/SKILL.md"]


def test_la_verificacion_ve_lo_que_falta_y_lo_corrompido(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    _arbol(src)
    (dst / "a").mkdir(parents=True)
    (dst / "a" / "tema.mp3").write_bytes(b"x" * 999 + b"z")      # mismo tamano, un byte distinto
    v = R.verificar(src, dst)
    assert v["distintos"] == [str(Path("a/tema.mp3"))]
    assert v["faltan"] == ["master.db"]
    assert v["ok"] == 0


def test_la_copia_buena_verifica_y_deja_el_manifiesto(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    _arbol(src)
    for rel in R.archivos(src):
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        (dst / rel).write_bytes((src / rel).read_bytes())
    v = R.verificar(src, dst)
    assert v["ok"] == 2 and not v["faltan"] and not v["distintos"]
    assert v["filas"][0].startswith("a/tema.mp3\t1000\t")


@pytest.mark.parametrize("destino", [r"C:\Respaldo", r"E:\OneDrive\x"])
def test_no_respalda_en_c_ni_en_onedrive(destino):
    with pytest.raises(SystemExit):
        R.destino_valido(Path(destino))


# --- solo en el Toshiba, nunca en el pen (2026-12-18) ---------------------------------------------
# el pen de Rekordbox tambien monta como D:, y el destino por defecto es "D:\Respaldo PC"

def test_corta_si_el_disco_es_un_pen_de_rekordbox(tmp_path):
    (tmp_path / "PIONEER" / "rekordbox").mkdir(parents=True)
    (tmp_path / R.TESTIGO).write_text("x")                     # ni con testigo: PIONEER manda
    with pytest.raises(SystemExit, match="pen de Rekordbox"):
        R.destino_valido(Path(r"D:\Respaldo PC"), raiz=tmp_path)


def test_sin_testigo_no_respalda_y_dice_como_marcarlo(tmp_path):
    with pytest.raises(SystemExit, match="--marcar-disco"):
        R.destino_valido(Path(r"D:\Respaldo PC"), raiz=tmp_path)


def test_con_testigo_sigue(tmp_path):
    (tmp_path / R.TESTIGO).write_text("x")
    R.destino_valido(Path(r"D:\Respaldo PC"), raiz=tmp_path)


def test_sin_disco_lo_dice(tmp_path):
    with pytest.raises(SystemExit, match="no hay ningun disco"):
        R.destino_valido(Path(r"D:\Respaldo PC"), raiz=tmp_path / "no_esta")


def test_marcar_un_disco_de_3_tb_crea_el_testigo(tmp_path):
    assert "testigo creado" in R.marcar_disco(tmp_path, total=3_000_592_982_016)
    assert (tmp_path / R.TESTIGO).read_text(encoding="utf-8").startswith("Este es el disco de respaldo")
    assert R.problema_del_disco(tmp_path) is None


def test_no_marca_un_disco_chico(tmp_path):
    with pytest.raises(SystemExit, match="mas de 2 TB"):
        R.marcar_disco(tmp_path, total=256 * 10 ** 9)            # un pen de 256 GB
    assert not (tmp_path / R.TESTIGO).exists()


def test_no_marca_un_pen_aunque_sea_grande(tmp_path):
    (tmp_path / "PIONEER").mkdir()
    with pytest.raises(SystemExit, match="pen de Rekordbox"):
        R.marcar_disco(tmp_path, total=4 * 10 ** 12)
    assert not (tmp_path / R.TESTIGO).exists()


def test_el_flag_marca_y_despues_valida(tmp_path, monkeypatch):
    monkeypatch.setattr(R.shutil, "disk_usage", lambda r: type("U", (), {"total": 3 * 10 ** 12})())
    R.destino_valido(Path(r"D:\Respaldo PC"), raiz=tmp_path, marcar=True)
    assert (tmp_path / R.TESTIGO).exists()
