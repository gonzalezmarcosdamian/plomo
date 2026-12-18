"""Hook PreToolUse: bloquea escrituras a master.db con Rekordbox abierto.

Rekordbox carga master.db en memoria al abrir y la vuelca al cerrar. Cualquier
cambio externo hecho mientras corre se pierde en silencio — o peor, deja la DB
inconsistente. Este proyecto ya perdio una biblioteca entera asi.

El hook lee la llamada a Bash, ve si invoca un script que escribe en la DB, y si
`rekordbox.exe` esta corriendo la corta antes de que pase nada. Cuenta tambien lo
que escribe masterPlaylists6.xml (`marcar_cambio`): Rekordbox lo pisa igual al cerrar.

Se instala en `.claude/settings.json` como hook PreToolUse sobre Bash.
Salir con codigo 2 bloquea la llamada y le muestra el mensaje al modelo.

`tests/test_guard_rekordbox.py` recorre scripts/ buscando escrituras y falla si
aparece un script que escribe y no esta en ESCRIBEN ni en EXCEPTUADOS.
"""
from __future__ import annotations

import json
import re
import sys

# Scripts que escriben en master.db. Si agregas uno nuevo que escriba, sumalo
# aca: la lista es la unica cosa que separa un descuido de perder la biblioteca.
ESCRIBEN = {
    "post_import.py", "build_set.py", "backfill_energy.py",
    "setup_playlists.py", "create_folder.py",
    "build_collection.py", "import_all.py",
    "remove_loops.py", "drop_cues.py",
    "fix_missing_paths.py", "fix_playlist_root.py", "fix_db_wal.py",
    "restore_playlist_tracks.py", "restore_playlists_from_dead.py",
    "repair_db.py", "recover_db.py", "vacuum_db.py",
    "tidy_library.py", "strip_anlz_loops.py",
    # db_audit hace soft-delete de tracks, reasigna entradas de playlist y mueve
    # archivos. Desde el 2026-12-18 escribe solo con --aplicar (ESCRIBE_SOLO_CON).
    "db_audit.py", "undo_import.py",
    # Toda la ola de scripts nuevos de septiembre estaba sin proteger: la lista
    # se actualizo por ultima vez con db_audit.py y nadie la volvio a mirar.
    # Estos escriben en djmdPlaylist, djmdSongPlaylist, djmdCue o djmdContent y
    # ninguno se bloqueaba con Rekordbox abierto.
    "mi_sonido.py", "cue_medio.py", "armar_pen.py",
    "recalcular_energia.py", "organizar_sets.py",
    # Los que viven en scripts/archive/: one-offs ya corridos que escriben la base.
    # El hook matchea por nombre de archivo, asi que siguen cubiertos ahi; un
    # script que se archiva NO sale de la lista (se puede volver a correr a mano).
    # El test verifica que cada nombre exista en scripts/ o en scripts/archive/.
    "_remove_epika.py", "_remove_track.py", "build_set_v2.py", "apply_energy_v2.py",
    "rebuild_all_sets.py", "reorder_sets_energy.py", "build_setlist_sets.py", "fix_cues.py",
    # archivados el 2026-12-18 (sin referencias en codigo, docs, agentes ni skills)
    "build_pools.py", "fix_folders.py", "reorganize_library.py", "borrar_candidatos.py",
    "limpiar_metadata.py",
    # 2026-12-17: la ola de noviembre-diciembre tambien habia quedado afuera.
    # build_arbol, recuear, mover_a_carpeta, ordenar_playlists y armar_sessions
    # escriben djmdPlaylist/djmdSongPlaylist/djmdCue; sync_pen marca listas en
    # masterPlaylists6.xml. pasar_a_rekordbox, mejorar_sets, reemplazar y
    # reordenar_groove no escriben ellos: corren build_set/build_arbol/recuear
    # por subprocess, y el hook solo ve el comando de afuera.
    "build_arbol.py", "recuear.py", "mover_a_carpeta.py", "ordenar_playlists.py",
    "armar_sessions.py", "sync_pen.py", "pasar_a_rekordbox.py", "mejorar_sets.py",
    "reemplazar.py", "reordenar_groove.py",
    # 2026-12-17: borra las lapidas de djmdCue/djmdSongPlaylist y compacta (VACUUM).
    "purgar_borrados.py",
}
# Escriben la base pero no se bloquean, con el porque. El test de la lista los
# acepta solo si estan aca.
EXCEPTUADOS = {
    "importar.py": "cierra Rekordbox el mismo antes de escribir y lo vuelve a abrir para importar; "
                   "cortarlo con Rekordbox abierto rompe el comando unico del pipeline",
}
# Flags que dejan a cualquier script de la lista en solo lectura.
SOLO_LECTURA = ("--dry", "--dry-run", "--check")
# Flags propios de un script que lo dejan en solo lectura.
LEE_CON = {
    "pasar_a_rekordbox.py": ("--verificar",),
    "sync_pen.py": ("--verificar",),
}
# Scripts que por defecto solo leen y escriben recien con un flag: sin el flag
# pasan aunque no digan --dry. Antes esto era un caso especial de tidy_library
# escrito sobre el comando entero.
ESCRIBE_SOLO_CON = {
    "tidy_library.py": "--si",
    "build_arbol.py": "--escribir",
    "purgar_borrados.py": "--si",
    "db_audit.py": "--aplicar",
}
# Lo que corta un comando en tramos. `2>&1` se saca antes: no separa nada.
_REDIRECCION = re.compile(r"\d*>&\d+")
_SEPARADOR = re.compile(r"&&|\|\||[;|&\n]")


def _patron(script: str) -> re.Pattern:
    """El tramo EJECUTA el script: lo corre python, o se lo llama como ./ruta.

    Solo cuenta si se ejecuta, no si se lo nombra: antes bastaba con que el
    nombre apareciera en el comando, y `sed -n 12,22p scripts/fix_missing_paths.py`
    —leer el archivo— quedaba bloqueado. Un guardarrail que corta operaciones
    inofensivas se termina desactivando. El nombre tiene que ir entero, despues
    de una barra o al principio: `mi_build_set.py` no es `build_set.py`.
    """
    nombre = r"(?:[^\s\"';|&]*[/\\])?" + re.escape(script) + r"(?=[\s\"';|&]|$)"
    return re.compile(r"(?:\bpython[\w.]*[\"']?\s+(?:-[^\s]+\s+)*[\"']?|^\s*\.{1,2}[/\\])" + nombre)


_PATRONES = {s: _patron(s) for s in ESCRIBEN}


def _solo_lee(script: str, tramo: str) -> bool:
    flags = {t.strip("\"'") for t in tramo.split()}
    if script in ESCRIBE_SOLO_CON:
        return ESCRIBE_SOLO_CON[script] not in flags
    return any(f in flags for f in SOLO_LECTURA + LEE_CON.get(script, ()))


def invocados(cmd: str) -> list[str]:
    """Los scripts de ESCRIBEN que el comando corre en modo de escribir.

    Se mira tramo por tramo: antes un `--dry` en cualquier parte del comando
    dejaba pasar todo, y `build_set.py 168 --dry; build_set.py 169` escribia el
    169 con Rekordbox abierto.
    """
    out: list[str] = []
    for tramo in _SEPARADOR.split(_REDIRECCION.sub(" ", cmd)):
        for script, patron in _PATRONES.items():
            if script not in out and patron.search(tramo) and not _solo_lee(script, tramo):
                out.append(script)
    return sorted(out)


def rekordbox_corriendo() -> bool | None:
    """True/False, o None si no se puede saber (sin psutil)."""
    try:
        import psutil
        return any(p.info["name"] and "rekordbox" in p.info["name"].lower()
                   for p in psutil.process_iter(["name"]))
    except Exception:
        return None


def main() -> None:
    try:
        evento = json.load(sys.stdin)
    except Exception:
        sys.exit(0)  # sin evento parseable, no es asunto del hook

    cmd = (evento.get("tool_input") or {}).get("command", "")
    if not cmd:
        sys.exit(0)

    escriben = invocados(cmd)
    if not escriben:
        sys.exit(0)
    corriendo = rekordbox_corriendo()
    if corriendo is None:
        sys.exit(0)  # sin psutil no bloqueamos: peor seria trabar todo

    if corriendo:
        print(
            f"BLOQUEADO: {', '.join(escriben)} escribe en master.db y "
            "rekordbox.exe esta corriendo.\n"
            "Rekordbox tiene la DB en memoria y sobrescribe todo cambio "
            "externo al cerrar.\n"
            "Cerrar Rekordbox desde System Tray -> Quit (no con la X) y "
            "volver a intentar.",
            file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
