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
