"""limpiar_cache: que se borra y que se queda, sin tocar la base ni el disco real."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import limpiar_cache as lc  # noqa: E402

HORA = 3600
VIEJA = 10 * HORA


def _wav(ruta: Path, segundos: float = 1.0) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    sf.write(ruta, np.zeros(int(44100 * segundos), dtype=np.float32), 44100)
    return ruta


def _envejecer(ruta: Path, segundos: float) -> None:
    t = time.time() - segundos
    os.utime(ruta, (t, t))


# --- la clave tiene que ser la de separar.py, o se borra lo que no es

def test_clave_es_la_que_usa_separar(tmp_path, monkeypatch):
    import separar
    # mas de 40 caracteres, acentos, & y corchetes: el recorte y la limpieza tienen que coincidir
    archivo = _wav(tmp_path / "musica" / "Sébastien Léger & Lost Miracle - Ramses (Extended Mix) [Label].wav")
    demucs = tmp_path / "python.exe"
    demucs.write_text("")
    monkeypatch.setattr(separar, "PYTHON_DEMUCS", demucs)
    monkeypatch.setattr(separar, "CACHE", tmp_path / "cache")

    def demucs_falso(args, **_):
        salida = tmp_path / "cache" / separar.MODELO / Path(args[-1]).stem
        salida.mkdir(parents=True)
        for n in ("drums", "bass", "other", "vocals"):
            (salida / f"{n}.wav").write_bytes(b"")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(separar.subprocess, "run", demucs_falso)
    stems = separar.separar(archivo, 0.0, 45.0)
    assert stems["drums"].parent.name == lc.clave(archivo, 0.0, 45.0, archivo.stat().st_mtime)
    assert stems["drums"].parent.name.startswith(lc.base(archivo) + "_")
    assert lc.SUFIJO == f"_s{separar.SHIFTS}"


def test_la_ventana_de_stems_desc_es_la_del_limpiador():
    src = (Path(lc.__file__).parent / "stems_desc.py").read_text(encoding="utf-8")
    assert f"VENTANA_S = {lc.VENTANA_DESC}\n" in src


# --- separaciones

FUENTES = {("Tema_A", 1790000000)}
MEDIDAS = {"Tema_B_200_45_1790000001_s0"}
CITADAS = {"Ref_0_446_1792419586_s0"}
PROTEGIDAS = {"Navidad_X"}


@pytest.mark.parametrize("nombre, edad, borrar, contiene", [
    ("Tema_B_200_45_1790000001_s0", VIEJA, True, "medida"),
    ("Tema_A_100_45_1790000000_s0", VIEJA, False, "no esta medida"),
    ("Tema_A_100_45_1790000000_s0", 60, False, "menos de una hora"),
    ("Tema_A_100_30_1790000000", VIEJA, True, "formato viejo"),
    ("Viejo_180_19", VIEJA, True, "formato viejo"),
    ("Render_0_35_1795000000_s0", VIEJA, True, "ningun archivo"),
    ("Tema_A_100_45_1700000000_s0", VIEJA, True, "ningun archivo"),      # el archivo cambio de fecha
    ("Ref_0_446_1792419586_s0", VIEJA, False, "citada"),
    ("Navidad_X_250_45_1790000002_s0", VIEJA, False, "protegido"),
    ("Navidad_X_250_30_1790000002", VIEJA, False, "protegido"),          # protegido gana al formato
])
def test_motivo_stems(nombre, edad, borrar, contiene):
    b, motivo = lc.motivo_stems(nombre, edad, CITADAS, MEDIDAS, PROTEGIDAS, FUENTES)
    assert b is borrar
    assert contiene in motivo


def test_protegido_gana_aunque_este_medido():
    b, motivo = lc.motivo_stems("Navidad_X_250_45_1790000002_s0", VIEJA, set(),
                                {"Navidad_X_250_45_1790000002_s0"}, {"Navidad_X"}, set())
    assert not b and "protegido" in motivo


def test_fuente_con_digitos_en_el_nombre():
    # nombres de ejemplo que no existen: uno real en un test lo "citaria" y no se borraria nunca
    assert lc._fuente("Art__Otra__19_26_-_Tema__Mix_220_45_1780000000_s0") == (
        "Art__Otra__19_26_-_Tema__Mix", 1780000000)
    assert lc._fuente("Track_2_100_45_1790000000_s0") == ("Track_2", 1790000000)
    assert lc._fuente("Viejo_180_19") is None


def test_ventanas_medidas(tmp_path):
    (tmp_path / "stems_cuerpo.json").write_text(json.dumps({"1": {"desde": 257.9}, "2": {"desde": 10.0}}))
    (tmp_path / "stems_final.json").write_text(json.dumps({"1": {"antes": {"desde": 262.1}, "salida": {"desde": 308.2}}}))
    assert lc.ventanas_medidas(tmp_path) == {"1": [257.9, 262.1, 308.2], "2": [10.0]}


def test_ventanas_medidas_sin_archivos(tmp_path):
    assert lc.ventanas_medidas(tmp_path) == {}


def test_clasificar_stems_usa_la_edad_de_la_carpeta(tmp_path):
    d = tmp_path / "Tema_B_200_45_1790000001_s0"
    d.mkdir()
    (d / "drums.wav").write_bytes(b"x" * 10)
    _envejecer(d, VIEJA)
    [item] = lc.clasificar_stems([d], time.time(), set(), MEDIDAS, set(), set())
    assert item.borrar and item.bytes == 10 and item.categoria == "stems"


# --- protegidos y citas

def test_ids_en_encuentra_ids_anidados():
    obj = {"tracks": [{"content_id": "117129270"}, {"content_id": 206315618}],
           "_pool": {"tracks": [{"content_id": "27462322"}]}, "lugares": [{"ids": ["20894273"]}],
           "paralelo": "22", "fecha": "2026-12-16", "spotify": "2QhCJVsg8IKHiLiNHwJC9H", "ok": True}
    assert lc.ids_en(obj) == {"117129270", "206315618", "27462322", "20894273"}


def test_ids_protegidos(tmp_path):
    (tmp_path / "set_targets").mkdir()
    (tmp_path / "set_configs").mkdir()
    (tmp_path / "arboles").mkdir()
    (tmp_path / "set_targets" / "set_165.json").write_text(json.dumps({"tracks": [{"content_id": "11111"}]}))
    (tmp_path / "set_configs" / "165_after.json").write_text(json.dumps({"orden": [{"content_id": "22222"}]}))
    (tmp_path / "arboles" / "navidad.json").write_text(json.dumps({"ramas": [{"tracks": [{"content_id": "33333"}]}]}))
    assert lc.ids_protegidos(["165"], ["navidad"], tmp_path) == {"11111", "22222", "33333"}


def test_ids_protegidos_falta_la_receta(tmp_path):
    (tmp_path / "set_configs").mkdir()
    with pytest.raises(SystemExit):
        lc.ids_protegidos(["999"], [], tmp_path)


def test_citados_encuentra_rutas_escritas(tmp_path):
    a = tmp_path / "a.py"
    a.write_text('STEMS = RAIZ / "postproduction/stems/htdemucs/Ref_0_446_1792419586_s0"\n'
                 'OTRA = r"C:\\x\\htdemucs\\Otra_Ref_10_35_1792419586_s0\\drums.wav"')
    nombres = {"Ref_0_446_1792419586_s0", "Otra_Ref_10_35_1792419586_s0", "Nadie_1_45_1790000000_s0"}
    assert lc.citados(nombres, [a, tmp_path / "no_existe.md"]) == {
        "Ref_0_446_1792419586_s0", "Otra_Ref_10_35_1792419586_s0"}


def test_archivos_del_repo_sin_tests_ni_ignorados(tmp_path):
    import subprocess
    if subprocess.run(["git", "--version"], capture_output=True).returncode:
        pytest.skip("sin git")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for rel in ("scripts/a.py", "docs/b.md", "tests/test_x.py", "postproduction/c.json", "data/ign/d.json",
                "data/e.json", "data/f.wav"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x")
    (tmp_path / ".gitignore").write_text("data/ign/\n")
    rels = {p.relative_to(tmp_path).as_posix() for p in lc.archivos_del_repo(tmp_path)}
    assert rels == {"scripts/a.py", "docs/b.md", "data/e.json"}


def test_indice_fuentes_saltea_los_recortes(tmp_path, monkeypatch):
    musica = tmp_path / "musica"
    a = _wav(musica / "Tema A.wav")
    stems = tmp_path / "stems"
    _wav(stems / "Tema_A_100_45_1790000000_s0.wav")
    monkeypatch.setattr(lc, "STEMS", stems)
    assert lc.indice_fuentes([musica, tmp_path]) == {("Tema_A", int(a.stat().st_mtime))}


# --- base (solo lectura): con sqlite comun y las mismas tablas

@pytest.fixture
def con():
    c = sqlite3.connect(":memory:")
    c.executescript("""
        create table djmdContent (ID text, FolderPath text, rb_local_deleted int);
        create table djmdPlaylist (ID text, Name text, rb_local_deleted int);
        create table djmdSongPlaylist (PlaylistID text, ContentID text, rb_local_deleted int);
        insert into djmdContent values ('1', 'C:/m/uno.mp3', 0), ('2', 'C:/m/dos.mp3', 1), ('3', 'C:/m/tres.mp3', 0);
        insert into djmdPlaylist values ('p1', '168 · Pool · NAVIDAD', 0), ('p2', '150. Otro', 0), ('p3', '168 viejo', 1);
        insert into djmdSongPlaylist values ('p1', '1', 0), ('p1', '3', 1), ('p2', '2', 0), ('p3', '3', 0);
    """)
    yield c
    c.close()


def test_rutas_de_ignora_los_borrados(con):
    assert lc.rutas_de(con, {"1", "2", "9"}) == {"1": Path("C:/m/uno.mp3")}


def test_ids_de_listas(con):
    assert lc.ids_de_listas(con, ["168"]) == {"1"}


# --- recortes y transiciones

def test_recortes(tmp_path):
    viejo = _wav(tmp_path / "A_1_45_1790000000_s0.wav")
    nuevo = _wav(tmp_path / "B_1_45_1790000000_s0.wav")
    _envejecer(viejo, VIEJA)
    items = {i.ruta.name: i for i in lc.clasificar_recortes(tmp_path, time.time())}
    assert items[viejo.name].borrar and not items[nuevo.name].borrar


def test_transiciones(tmp_path):
    con_json = _wav(tmp_path / "166v1_mix_transicion_1.wav")
    con_json.with_suffix(".json").write_text("{}")
    sin_json = _wav(tmp_path / "166v1_mix_transicion_2.wav")
    reciente = _wav(tmp_path / "168_mix_transicion_3.wav")
    reciente.with_suffix(".json").write_text("{}")
    entero = _wav(tmp_path / "150_mix.wav")
    for f in (con_json, sin_json, entero):
        _envejecer(f, 20 * 86400)
    items = {i.ruta.name: i for i in lc.clasificar_transiciones(tmp_path, time.time(), 7)}
    assert items[con_json.name].borrar
    assert not items[sin_json.name].borrar
    assert not items[reciente.name].borrar
    assert entero.name not in items           # un mix entero no es una transicion


def test_borrar_solo_lo_marcado(tmp_path):
    d = tmp_path / "carpeta"
    d.mkdir()
    (d / "x.wav").write_bytes(b"12345")
    f = tmp_path / "queda.wav"
    f.write_bytes(b"1")
    items = [lc.Item("stems", d, 5, True, "m"), lc.Item("recortes", f, 1, False, "m")]
    hechos, liberado, errores = lc.borrar(items)
    assert (hechos, liberado, errores) == (1, 5, [])
    assert not d.exists() and f.exists()


def test_borrar_sigue_si_uno_falla(tmp_path):
    falta = tmp_path / "no_existe.wav"
    otro = tmp_path / "otro.wav"
    otro.write_bytes(b"12")
    hechos, liberado, errores = lc.borrar([lc.Item("recortes", falta, 3, True, "m"),
                                           lc.Item("recortes", otro, 2, True, "m")])
    assert (hechos, liberado) == (1, 2) and len(errores) == 1 and not otro.exists()
