"""pasar_a_rekordbox arma los pasos en orden y sabe que listas tiene que encontrar en Rekordbox."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from pasar_a_rekordbox import (  # noqa: E402
    faltan_en_rekordbox, ids_sin_importar, listas_esperadas, pasos, resumen,
)


def _nombres(cmds):
    return [" ".join([Path(c[1]).name] + c[2:]) for c in cmds]


def test_escribe_con_backup_primero_y_cues_al_final():
    n = _nombres(pasos(["168", "169"], "navidad", {"168"}, dry=False))
    assert n == [
        "backup.py antes_pasar_168_169",
        "build_set.py 168 --renombrar --sin-backup",
        "build_set.py 169 --renombrar --sin-backup",
        "build_arbol.py navidad --escribir --sin-backup",
        "recuear.py 168 169 --receta --pool 168 --sin-backup",
    ]


def test_un_solo_recueo_con_todos_los_sets():
    # un recueo por set media dos veces los temas compartidos: 11 de los 19 del 169 (2026-12-18)
    n = _nombres(pasos(["168", "169"], None, set(), dry=True))
    assert [x for x in n if x.startswith("recuear.py")] == ["recuear.py 168 169 --receta --dry"]


def test_un_solo_backup_por_corrida():
    # cada paso hacia el suyo: ~500 MB por corrida con el disco al 96% (2026-12-17)
    n = _nombres(pasos(["168", "169"], "navidad", {"168"}, dry=False))
    assert sum(x.startswith("backup.py") for x in n) == 1
    assert all(x.endswith("--sin-backup") for x in n if not x.startswith("backup.py"))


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


# --- lo que se muestra de cada paso -------------------------------------------------------------

def test_muestra_los_avisos_aunque_no_esten_al_final():
    salida = "\n".join(["BUILD SET 168", "  [warn] content_id 5 no encontrado en DB", "a", "b", "c", "d", "e"])
    assert resumen(salida) == ["  [warn] content_id 5 no encontrado en DB", "b", "c", "d", "e"]


def test_los_avisos_de_cada_script_se_ven():
    salida = "\n".join([
        "  [div] Removido (max 3/artista): X - Y",
        "  OJO, sobra un puente que no esta en la receta: 'A > B'",
        "Tema NO SE PUDO MEDIR: sin grilla",
        "2 temas de la receta no estan en Rekordbox y quedan sin cues: muzpa:1",
        "ERROR: No se pudo resolver ningun track",
    ] + ["relleno"] * 10)
    r = resumen(salida)
    assert len(r) == 5 + 4
    assert r[:5] == salida.splitlines()[:5]


def test_un_aviso_al_final_no_se_repite():
    assert resumen("a\n[warn] x\nb") == ["a", "[warn] x", "b"]


def test_las_lineas_vacias_no_cuentan():
    assert resumen("a\n\n  \nb\n") == ["a", "b"]


# --- ids antes de escribir --------------------------------------------------------------------

def test_detecta_un_id_sin_importar_y_no_la_nota():
    # el grep de "muzpa:" daba positivo por el texto de _nota aunque todos los ids fueran reales
    recetas = {"168": {"name": "168. X", "_nota": "el 3 vino de muzpa:123, ya importado",
                       "tracks": [{"content_id": 1}, {"content_id": "2"}]}}
    assert ids_sin_importar(listas_esperadas(recetas, None, set()), None) == []
    recetas["168"]["tracks"].append({"content_id": "muzpa:77"})
    assert ids_sin_importar(listas_esperadas(recetas, None, set()), None) == [("168. X", "muzpa:77")]


def test_mira_los_puentes_del_arbol():
    arbol = {"ramas": [], "puentes": [{"sale": "1", "entra": "muzpa:9", "sale_titulo": "A", "entra_titulo": "B"}]}
    assert ids_sin_importar([], arbol) == [("puente A > B", "muzpa:9")]


def test_faltan_en_rekordbox_los_que_no_estan_o_estan_borrados():
    import sqlite3
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE djmdContent (ID TEXT, rb_local_deleted INTEGER)")
    con.executemany("INSERT INTO djmdContent VALUES (?, ?)", [("1", 0), ("2", 1)])
    esperadas = [("168. X", ["1", "2", "3"]), ("169. Y", ["1"])]
    assert faltan_en_rekordbox(con, esperadas, None) == [("168. X", "2"), ("168. X", "3")]


def test_los_warnings_de_librerias_no_inundan():
    # librosa avisa por cada tema que lee; lo que importa son los avisos de los scripts
    salida = "\n".join(["x.py:1: UserWarning: PySoundFile failed. Trying audioread instead."] * 30 + ["fin"])
    assert resumen(salida) == salida.splitlines()[-4:]


def test_los_warnings_de_stderr_no_tapan_el_final_de_stdout():
    # el dry del 2026-12-17: las ultimas 4 eran DeprecationWarning de audioread y no se veia
    # "19 temas ya tienen estos cues"
    stdout = "tema 1\ntema 2\n19 temas ya tienen estos cues: no se reescriben\n--dry: 0 temas se escribirian"
    stderr = "x.py:16: DeprecationWarning: 'aifc' is deprecated\n  import aifc"
    assert resumen(stdout, stderr) == stdout.splitlines()


def test_si_el_paso_falla_se_ve_el_final_de_stderr():
    stderr = "Traceback (most recent call last):\n  File x\nsqlite3.DatabaseError: database disk image is malformed"
    assert resumen("ok", stderr, fallo=True)[-1] == "sqlite3.DatabaseError: database disk image is malformed"
    assert resumen("ok", stderr) == ["ok"]


def test_un_error_en_stderr_se_ve_aunque_no_falle():
    assert resumen("ok", "ERROR: algo") == ["ok", "ERROR: algo"]


# --- verificar: el nombre exacto, o la misma lista con el nombre viejo ----------------------------

def _con_listas(listas: dict[str, tuple[str, list[str]]]):
    import sqlite3
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE djmdPlaylist (ID TEXT, Name TEXT, Attribute INTEGER, rb_local_deleted INTEGER)")
    con.execute("CREATE TABLE djmdSongPlaylist (PlaylistID TEXT, ContentID TEXT, TrackNo INTEGER, rb_local_deleted INTEGER)")
    for pl, (nombre, ids) in listas.items():
        con.execute("INSERT INTO djmdPlaylist VALUES (?, ?, 0, 0)", (pl, nombre))
        con.executemany("INSERT INTO djmdSongPlaylist VALUES (?, ?, ?, 0)", [(pl, i, k) for k, i in enumerate(ids, 1)])
    return con


def test_la_lista_con_su_nombre_y_sus_temas_esta_bien():
    from pasar_a_rekordbox import lista_en_rekordbox
    x = lista_en_rekordbox(_con_listas({"1": ("2B · 168 · Fogbows", ["5", "6"])}), "2B · 168 · Fogbows", ["5", "6"])
    assert x.ok and x.otro_nombre is None


def test_una_rama_con_los_minutos_viejos_tiene_los_temas_pero_no_el_nombre():
    # hasta el 2026-12-18 las ramas llevaban " · 31'": antes se daban por buenas, ahora se renombran
    from pasar_a_rekordbox import lista_en_rekordbox
    x = lista_en_rekordbox(_con_listas({"1": ("2B · 168 · Fogbows · 31'", ["5", "6"])}), "2B · 168 · Fogbows", ["5", "6"])
    assert not x.ok and x.hay == ["5", "6"] and x.otro_nombre == "2B · 168 · Fogbows · 31'"
    assert "se renombra en la proxima pasada" in x.linea()


def test_un_set_con_la_duracion_vieja_se_encuentra_por_su_numero():
    from pasar_a_rekordbox import lista_en_rekordbox
    con = _con_listas({"1": ("168. NAVIDAD 2026 — 2h11", ["5"]), "2": ("1680. Otro", ["9"])})
    x = lista_en_rekordbox(con, "168. NAVIDAD 2026 — 2h15", ["5"])
    assert x.otro_nombre == "168. NAVIDAD 2026 — 2h11" and x.hay == ["5"] and not x.ok


def test_una_lista_que_no_esta():
    from pasar_a_rekordbox import lista_en_rekordbox
    x = lista_en_rekordbox(_con_listas({}), "170. Nuevo", ["5"])
    assert not x.ok and x.candidatas == 0 and x.hay is None
