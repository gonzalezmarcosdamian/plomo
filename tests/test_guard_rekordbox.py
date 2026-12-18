# -*- coding: utf-8 -*-
"""El guardian de Rekordbox: que corta, que deja pasar, y que la lista no se quede vieja.

La lista de scripts que escriben se actualizo a mano dos veces y las dos veces quedo atras: en
septiembre faltaban siete, y en diciembre faltaban build_arbol, recuear, mover_a_carpeta,
ordenar_playlists, armar_sessions y sync_pen. El ultimo test recorre scripts/ buscando
escrituras y falla si aparece una que el guardian no conoce.
"""
import ast
import importlib.util
import io
import json
import re
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
HOOK = RAIZ / "scripts" / "hooks" / "guard_rekordbox.py"

_spec = importlib.util.spec_from_file_location("guard_rekordbox", HOOK)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


# ----------------------------------------------------------------- que corta y que deja pasar


@pytest.mark.unit
@pytest.mark.parametrize("cmd,esperado", [
    ("python scripts/build_arbol.py navidad --escribir", ["build_arbol.py"]),
    ("./.venv/Scripts/python.exe scripts/recuear.py 168 --receta", ["recuear.py"]),
    ("python scripts/mover_a_carpeta.py Trabajados 165", ["mover_a_carpeta.py"]),
    ("python scripts/ordenar_playlists.py", ["ordenar_playlists.py"]),
    ("python scripts/armar_sessions.py", ["armar_sessions.py"]),
    ("python scripts/sync_pen.py", ["sync_pen.py"]),
    ("python scripts/pasar_a_rekordbox.py 168 169 --arbol navidad", ["pasar_a_rekordbox.py"]),
    ("python scripts/mejorar_sets.py 150", ["mejorar_sets.py"]),
    ("python scripts/reemplazar.py 168 --posiciones 3", ["reemplazar.py"]),
    ("python scripts/reordenar_groove.py 168", ["reordenar_groove.py"]),
    ("cd /c/x && python -u scripts/backfill_energy.py", ["backfill_energy.py"]),
    ("python scripts/tidy_library.py --dry --si", ["tidy_library.py"]),
    (r'"C:\Users\gonza\Documents\plomo\.venv\Scripts\python.exe" "C:\Users\gonza\Documents\plomo\scripts\build_set.py" 168',
     ["build_set.py"]),
    # el --dry de un tramo no vale para el otro: antes con un --dry en cualquier lado pasaba todo
    ("python scripts/build_set.py 168 --dry; python scripts/build_set.py 169", ["build_set.py"]),
    ("python scripts/build_set.py 168 2>&1 | tail -5", ["build_set.py"]),
])
def test_corta_lo_que_escribe(cmd, esperado):
    assert guard.invocados(cmd) == esperado


@pytest.mark.unit
@pytest.mark.parametrize("cmd", [
    "sed -n 12,22p scripts/fix_missing_paths.py",
    "cat scripts/recuear.py | head",
    "git diff scripts/sync_pen.py",
    "python scripts/build_set.py 168 --dry",
    "python scripts/recuear.py 168 --receta --dry 2>&1 | tail -3",
    "python scripts/build_arbol.py navidad",               # sin --escribir solo lee
    "python scripts/tidy_library.py",                      # sin --si solo lee
    "python scripts/pasar_a_rekordbox.py 168 --verificar",
    "python scripts/sync_pen.py --dry",
    "python -m pytest tests/test_build_arbol.py tests/test_recuear.py",
    "python scripts/mi_build_set.py",                      # otro script que termina igual
    "python scripts/importar.py",                          # cierra Rekordbox el mismo
])
def test_deja_pasar_lo_que_no_escribe(cmd):
    assert guard.invocados(cmd) == []


def _salida_de_main(monkeypatch, cmd: str, corriendo: bool | None) -> int:
    monkeypatch.setattr(guard, "rekordbox_corriendo", lambda: corriendo)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": cmd}})))
    with pytest.raises(SystemExit) as fin:
        guard.main()
    return fin.value.code


@pytest.mark.unit
@pytest.mark.parametrize("cmd,corriendo,codigo", [
    ("python scripts/recuear.py 168 --receta", True, 2),     # escribe con Rekordbox abierto: corta
    ("python scripts/recuear.py 168 --receta", False, 0),
    ("python scripts/recuear.py 168 --receta", None, 0),     # sin psutil no se traba todo
    ("python scripts/recuear.py 168 --dry", True, 0),
])
def test_main_corta_solo_si_escribe_y_rekordbox_esta_abierto(monkeypatch, cmd, corriendo, codigo):
    assert _salida_de_main(monkeypatch, cmd, corriendo) == codigo


@pytest.mark.unit
def test_el_hook_deja_pasar_una_lectura_sin_mirar_procesos():
    evento = json.dumps({"tool_name": "Bash", "tool_input": {"command": "sed -n 1,5p scripts/build_set.py"}})
    r = subprocess.run([sys.executable, str(HOOK)], input=evento, capture_output=True, text=True)
    assert r.returncode == 0


# ----------------------------------------------------------------- la lista contra scripts/

SQL_ESCRIBE = re.compile(r"\b(UPDATE\s+\w+\s+SET|INSERT\s+(?:OR\s+\w+\s+)?INTO|DELETE\s+FROM|REPLACE\s+INTO"
                         r"|ALTER\s+TABLE|DROP\s+TABLE|VACUUM)\b", re.I)
LLAMADAS_QUE_ESCRIBEN = {"marcar_cambio", "RekordboxDB", "Rekordbox6Database",
                         "apply_cues_v8_direct", "apply_cues_v8"}
TOCA_LA_BASE = re.compile(r"sqlcipher3|REKORDBOX_DB_PATH|db_connect|RekordboxDB|Rekordbox6Database")


def _nombre(func: ast.expr) -> str | None:
    if isinstance(func, ast.Attribute):
        return func.attr
    return func.id if isinstance(func, ast.Name) else None


def _textos(nodo: ast.AST) -> list[str]:
    return [n.value for n in ast.walk(nodo) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def _docstrings(arbol: ast.Module) -> set[int]:
    """ids de los nodos que son docstrings: un script que NOMBRA a otro en su ayuda no lo corre."""
    out = set()
    for n in ast.walk(arbol):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            primero = n.body[0]
            if isinstance(primero, ast.Expr) and isinstance(primero.value, ast.Constant):
                out.add(id(primero.value))
    return out


def _parsear(src: str) -> ast.Module:
    # algunos scripts tienen "\s" en strings comunes: avisa, pero no es asunto de este test
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", (DeprecationWarning, SyntaxWarning))
        return ast.parse(src)


def escrituras_directas(ruta: Path) -> set[str]:
    """Por que se considera que el script escribe master.db o masterPlaylists6.xml."""
    src = ruta.read_text(encoding="utf-8", errors="replace")
    toca = bool(TOCA_LA_BASE.search(src))
    razones = set()
    for n in ast.walk(_parsear(src)):
        if not isinstance(n, ast.Call):
            continue
        nombre = _nombre(n.func)
        if nombre in LLAMADAS_QUE_ESCRIBEN:
            razones.add(nombre)
        elif nombre == "commit" and toca and not n.args:
            razones.add("commit()")
        elif nombre in ("execute", "executemany", "executescript") and toca and n.args \
                and any(SQL_ESCRIBE.search(t) for t in _textos(n.args[0])):
            razones.add("SQL")
    return razones


def corre_a(ruta: Path, escritores: set[str]) -> set[str]:
    """Los escritores que este script lanza por subprocess (pasar_a_rekordbox corre build_set)."""
    src = ruta.read_text(encoding="utf-8", errors="replace")
    if "subprocess" not in src:
        return set()
    arbol = _parsear(src)
    docs = _docstrings(arbol)
    textos = [n.value for n in ast.walk(arbol)
              if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]
    return {e for e in escritores for t in textos if re.search(r"(?:^|[/\\])" + re.escape(e) + r"$", t)}


def scripts_que_escriben() -> dict[str, set[str]]:
    rutas = sorted((RAIZ / "scripts").glob("*.py"))
    directos = {r.name: escrituras_directas(r) for r in rutas}
    escritores = {n for n, rr in directos.items() if rr} | set(guard.ESCRIBEN)
    out = {n: rr for n, rr in directos.items() if rr}
    for r in rutas:
        lanzados = corre_a(r, escritores - {r.name})
        if lanzados:
            out.setdefault(r.name, set()).update(f"corre {x}" for x in lanzados)
    return out


@pytest.mark.unit
def test_todo_script_que_escribe_la_base_esta_en_la_lista_del_guardian():
    faltan = {n: sorted(rr) for n, rr in scripts_que_escriben().items()
              if n not in guard.ESCRIBEN and n not in guard.EXCEPTUADOS}
    assert not faltan, ("Estos scripts escriben master.db o masterPlaylists6.xml y el guardian no los "
                        f"bloquea con Rekordbox abierto. Sumalos a ESCRIBEN en {HOOK.name}: {faltan}")


@pytest.mark.unit
def test_el_detector_ve_los_que_faltaban():
    # si el detector se rompe y no ve nada, el test de arriba pasaria igual
    encontrados = scripts_que_escriben()
    for nombre in ("build_arbol.py", "recuear.py", "mover_a_carpeta.py", "ordenar_playlists.py",
                   "armar_sessions.py", "sync_pen.py", "pasar_a_rekordbox.py", "importar.py"):
        assert nombre in encontrados, nombre


@pytest.mark.unit
def test_la_lista_no_nombra_scripts_que_no_existen():
    # Un script que se archiva sigue en la lista (el hook matchea por nombre y se puede correr
    # desde scripts/archive/). Un nombre que no esta en ningun lado es un renombrado que dejo
    # al script nuevo sin proteger.
    fantasmas = sorted(n for n in set(guard.ESCRIBEN) | set(guard.EXCEPTUADOS)
                       if not (RAIZ / "scripts" / n).exists()
                       and not (RAIZ / "scripts" / "archive" / n).exists())
    assert not fantasmas, f"El guardian nombra scripts que no estan en scripts/ ni en scripts/archive/: {fantasmas}"


@pytest.mark.unit
def test_los_exceptuados_dicen_por_que():
    for nombre, motivo in guard.EXCEPTUADOS.items():
        assert nombre not in guard.ESCRIBEN and len(motivo) > 20
