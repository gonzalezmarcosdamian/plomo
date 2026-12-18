"""
Auditoria completa de la DB de Rekordbox + limpieza de duplicados.

Verifica:
  - Duplicados por titulo (mismo titulo, mismo artista)
  - Tracks huerfanos (en playlists pero borrados de djmdContent)
  - Tracks sin archivo en disco
  - Playlists vacias
  - Cues sin track padre
  - Entradas de djmdSongPlaylist con ContentID invalido

Uso:
  python scripts/db_audit.py            # solo reporta (abre la base en solo lectura)
  python scripts/db_audit.py --dry      # lo mismo: queda por compatibilidad
  python scripts/db_audit.py --aplicar  # reporta y limpia

Hasta el 2026-12-18 escribia por defecto (da de baja duplicados, reasigna sus entradas de lista y
mueve sus archivos) y --dry era el flag para no tocar nada: correrlo sin argumentos limpiaba sin
backup y sin mirar si Rekordbox estaba abierto. Con --aplicar: Rekordbox cerrado, 5 GB libres,
backup verificado (backup.py), un numero de cambio del contador de Rekordbox por fila tocada
(rekordbox_db.next_usn) y un commit por tema.
"""
import sys
import os
import re
import shutil
import unicodedata
from datetime import date, datetime
from pathlib import Path
from collections import defaultdict
from urllib.parse import quote

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent))
from plomo import config
from plomo.rekordbox_app import esta_abierto
from plomo.rekordbox_db import PocoEspacioError, exigir_espacio, next_usn
import sqlcipher3

from backup import BackupFallido, respaldar  # noqa: E402

MOTIVO_BACKUP = "antes_db_audit"


def db_connect(solo_lectura: bool = True):
    if solo_lectura:
        # mode=ro: leer no molesta a otra sesion que este escribiendo
        uri = "file:///" + quote(str(config.REKORDBOX_DB_PATH).replace("\\", "/")) + "?mode=ro"
        con = sqlcipher3.connect(uri, uri=True, timeout=5)
    else:
        con = sqlcipher3.connect(str(config.REKORDBOX_DB_PATH))
    con.execute(f"PRAGMA key = '{config.SQLCIPHER_KEY}'")
    return con


def preparar() -> None:
    """Rekordbox cerrado, lugar en disco y backup verificado; si algo falta, no se abre para escribir."""
    if esta_abierto():
        raise SystemExit("ERROR: Rekordbox esta abierto: pisaria al cerrarse lo que escriba ahora. "
                         "Cerralo desde System Tray -> Quit y volve a correr.")
    try:
        exigir_espacio([config.REKORDBOX_DB_PATH.parent, config.BACKUP_FOLDER])
        respaldar(MOTIVO_BACKUP)
    except (PocoEspacioError, BackupFallido) as err:
        raise SystemExit(f"ERROR: {err}\nNo se escribe nada.")


def _ahora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def dar_de_baja(con, tabla: str, fila_id: str) -> None:
    """rb_local_deleted=1 con su numero de cambio: sin el, el sync al pen no se entera de la baja."""
    con.execute(f"UPDATE {tabla} SET rb_local_deleted=1, rb_local_usn=?, updated_at=? WHERE ID=?",
                (next_usn(con), _ahora(), str(fila_id)))


def quitar_duplicado(con, cid: str, keep_id: str) -> None:
    """Pasa las entradas de lista de `cid` a `keep_id` y da de baja `cid` con sus cues. Sin commit.

    Sin reasignar, los sets que usaban el track REMOVE lo pierden. Cada fila tocada lleva su
    numero de cambio.
    """
    entradas = con.execute(
        "SELECT ID, PlaylistID FROM djmdSongPlaylist WHERE ContentID=? AND rb_local_deleted=0",
        (str(cid),)).fetchall()
    for sp_id, pl_id in entradas:
        ya_esta = con.execute(
            "SELECT COUNT(*) FROM djmdSongPlaylist WHERE ContentID=? AND PlaylistID=? AND rb_local_deleted=0",
            (str(keep_id), str(pl_id))).fetchone()[0]
        if ya_esta:
            # KEEP ya esta en esa lista: solo se da de baja la entrada duplicada
            dar_de_baja(con, "djmdSongPlaylist", sp_id)
        else:
            con.execute("UPDATE djmdSongPlaylist SET ContentID=?, rb_local_usn=?, updated_at=? WHERE ID=?",
                        (str(keep_id), next_usn(con), _ahora(), str(sp_id)))
    dar_de_baja(con, "djmdContent", cid)
    for (cue_id,) in con.execute("SELECT ID FROM djmdCue WHERE ContentID=? AND rb_local_deleted=0",
                                 (str(cid),)).fetchall():
        dar_de_baja(con, "djmdCue", cue_id)


def norm_field(text: str) -> str:
    """
    Normaliza artista/titulo para comparar duplicados.

    El match exacto en minusculas dejaba pasar duplicados reales:
      - acentos:            'Simon Vuarambon'  vs 'Simon Vuarambón'
      - separador:          'GMJ & Matter'     vs 'GMJ, Matter'
      - sufijo de mix:      'Forgotten'        vs 'Forgotten (Original Mix)'
      - espacios de sobra:  'Running  (Original Mix)'

    Los remixes con nombre propio se conservan distintos: solo se quitan los
    parentesis de 'Original'/'Extended', nunca '(Cid Inc. Remix)'.
    """
    s = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    s = s.lower()
    s = re.sub(r"\((original|extended)[^)]*\)", "", s)
    s = re.sub(r"\s*-\s*(original|extended)\s+mix\b", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def archive_duplicate_file(folder_path: str) -> bool:
    """
    Mueve el archivo de un duplicado eliminado fuera de las carpetas que
    Rekordbox monitorea. Devuelve True si lo movio.

    Solo toca archivos bajo MUSIC_NEW_FOLDER (el Inbox): el resto de la
    biblioteca esta organizada y no se reescanea.
    """
    if not folder_path:
        return False

    src = Path(folder_path.replace("/", os.sep))
    inbox = Path(config.MUSIC_NEW_FOLDER)
    try:
        src.relative_to(inbox)
    except ValueError:
        return False  # no esta en el Inbox, no hace falta moverlo
    if not src.exists():
        return False

    dest_dir = inbox.parent / f"_dups_removidos_{date.today().isoformat()}"
    dest_dir.mkdir(exist_ok=True)
    dest = dest_dir / src.name
    if dest.exists():
        dest = dest_dir / f"{src.stem}_{src.stat().st_size}{src.suffix}"
    shutil.move(str(src), str(dest))
    return True


def check_duplicates(con, aplicar: bool = False):
    """Detecta tracks con mismo titulo + artista. Conserva el que esta en mas playlists."""
    print("\n=== DUPLICADOS ===")

    rows = con.execute("""
        SELECT c.ID, a.Name, c.Title, c.BPM, c.FolderPath, c.rb_local_deleted
        FROM djmdContent c
        LEFT JOIN djmdArtist a ON a.ID = c.ArtistID
        WHERE c.rb_local_deleted = 0
        ORDER BY c.Title, a.Name
    """).fetchall()

    # Agrupar por (titulo normalizado, artista normalizado)
    groups = defaultdict(list)
    for cid, artist, title, bpm, fpath, deleted in rows:
        if not title:
            continue
        key = (norm_field(title), norm_field(artist))
        groups[key].append((cid, artist, title, bpm, fpath))

    duplicates = {k: v for k, v in groups.items() if len(v) > 1}

    if not duplicates:
        print("  Sin duplicados encontrados.")
        return 0

    print(f"  {len(duplicates)} grupos con duplicados:")
    total_removed = 0

    for (title_key, artist_key), tracks in sorted(duplicates.items()):
        # Contar cuantas playlists tiene cada uno
        playlist_counts = {}
        for cid, artist, title, bpm, fpath in tracks:
            cnt = con.execute(
                "SELECT COUNT(*) FROM djmdSongPlaylist WHERE ContentID=? AND rb_local_deleted=0",
                (str(cid),)
            ).fetchone()[0]
            playlist_counts[cid] = cnt

        # Conservar el que tiene mas playlists; empate: el de mayor ID (mas nuevo)
        keep_id = max(tracks, key=lambda t: (playlist_counts[t[0]], t[0]))[0]

        to_remove = [t for t in tracks if t[0] != keep_id]

        for cid, artist, title, bpm, fpath in to_remove:
            in_playlists = playlist_counts[cid]
            fname = Path(fpath).name if fpath else "?"
            print(f"  REMOVE [{cid}] {artist or '?'} - {title}")
            print(f"         playlists={in_playlists}  file={fname}")
            print(f"         KEEP  [{keep_id}] (playlists={playlist_counts[keep_id]})")

            if aplicar:
                try:
                    quitar_duplicado(con, str(cid), str(keep_id))
                    con.commit()          # commit por tema: lo hecho queda si algo corta
                except Exception as e:  # noqa: BLE001 — un tema que falla no corta la tanda
                    con.rollback()
                    print(f"         [ERROR] {e} (deshecho, no se movio el archivo)")
                    continue
                # El archivo se mueve recien con la baja confirmada. Sin esto el borrado no es
                # definitivo: un archivo sin fila en el Inbox se vuelve a importar como track nuevo.
                try:
                    if archive_duplicate_file(fpath):
                        print("         archivo movido fuera del Inbox")
                except OSError as e:
                    print(f"         [WARN] dado de baja, pero el archivo no se movio: {e}")
            total_removed += 1

    print(f"\n  Total a eliminar: {total_removed} tracks duplicados")
    return total_removed


def check_orphan_playlist_entries(con, aplicar: bool = False):
    """Entradas en djmdSongPlaylist que apuntan a ContentID inexistente o borrado."""
    print("\n=== PLAYLIST ENTRIES HUERFANAS ===")

    rows = con.execute("""
        SELECT sp.ID, sp.PlaylistID, sp.ContentID, p.Name
        FROM djmdSongPlaylist sp
        LEFT JOIN djmdPlaylist p ON p.ID = sp.PlaylistID
        LEFT JOIN djmdContent c ON c.ID = sp.ContentID
        WHERE sp.rb_local_deleted = 0
          AND (c.ID IS NULL OR c.rb_local_deleted = 1)
    """).fetchall()

    if not rows:
        print("  Sin entradas huerfanas.")
        return 0

    print(f"  {len(rows)} entradas huerfanas:")
    for sp_id, pl_id, cid, pl_name in rows:
        print(f"  [{sp_id}] Playlist '{pl_name}' -> ContentID {cid} (no existe)")
    if aplicar:
        dar_de_baja_todas(con, "djmdSongPlaylist", [r[0] for r in rows])

    return len(rows)


def dar_de_baja_todas(con, tabla: str, ids: list) -> int:
    """Una baja y un commit por fila. Devuelve cuantas fallaron (cada fallo se deshace)."""
    fallos = 0
    for fila_id in ids:
        try:
            dar_de_baja(con, tabla, fila_id)
            con.commit()
        except Exception as e:  # noqa: BLE001
            con.rollback()
            fallos += 1
            print(f"  [ERROR] baja de {tabla} {fila_id}: {e}")
    return fallos


def check_missing_files(con):
    """Tracks cuyo archivo fisico no existe en disco."""
    print("\n=== ARCHIVOS FALTANTES ===")

    rows = con.execute("""
        SELECT c.ID, a.Name, c.Title, c.FolderPath
        FROM djmdContent c
        LEFT JOIN djmdArtist a ON a.ID = c.ArtistID
        WHERE c.rb_local_deleted = 0
          AND c.FolderPath IS NOT NULL
    """).fetchall()

    missing = []
    for cid, artist, title, fpath in rows:
        if not fpath:
            continue
        # RB usa forward slashes, Windows necesita backslash
        local_path = Path(fpath.replace("/", os.sep))
        if not local_path.exists():
            missing.append((cid, artist, title, fpath))

    if not missing:
        print("  Todos los archivos existen en disco.")
        return 0

    print(f"  {len(missing)} tracks sin archivo:")
    for cid, artist, title, fpath in missing:
        print(f"  [{cid}] {artist or '?'} - {title}")
        print(f"         {fpath}")

    return len(missing)


def check_orphan_cues(con, aplicar: bool = False):
    """Cues cuyo ContentID no existe o esta borrado."""
    print("\n=== CUES HUERFANOS ===")

    rows = con.execute("""
        SELECT cue.ID, cue.ContentID
        FROM djmdCue cue
        LEFT JOIN djmdContent c ON c.ID = cue.ContentID
        WHERE cue.rb_local_deleted = 0
          AND (c.ID IS NULL OR c.rb_local_deleted = 1)
    """).fetchall()

    if not rows:
        print("  Sin cues huerfanos.")
        return 0

    print(f"  {len(rows)} cues huerfanos:")
    for cue_id, cid in rows[:10]:
        print(f"  Cue [{cue_id}] -> ContentID {cid} (no existe)")
    if len(rows) > 10:
        print(f"  ... y {len(rows)-10} mas")

    if aplicar:
        dar_de_baja_todas(con, "djmdCue", [r[0] for r in rows])

    return len(rows)


def check_empty_playlists(con):
    """Playlists sin tracks activos."""
    print("\n=== PLAYLISTS VACIAS ===")

    rows = con.execute("""
        SELECT p.ID, p.Name
        FROM djmdPlaylist p
        WHERE p.rb_local_deleted = 0
          AND p.Attribute = 0
          AND NOT EXISTS (
              SELECT 1 FROM djmdSongPlaylist sp
              WHERE sp.PlaylistID = p.ID AND sp.rb_local_deleted = 0
          )
    """).fetchall()

    if not rows:
        print("  Sin playlists vacias.")
        return 0

    print(f"  {len(rows)} playlists vacias:")
    for pl_id, name in rows:
        print(f"  [{pl_id}] {name}")

    return len(rows)


def check_tracks_without_cues(con):
    """Tracks activos que no tienen cues asignados."""
    print("\n=== TRACKS SIN CUES ===")

    rows = con.execute("""
        SELECT c.ID, a.Name, c.Title
        FROM djmdContent c
        LEFT JOIN djmdArtist a ON a.ID = c.ArtistID
        WHERE c.rb_local_deleted = 0
          AND NOT EXISTS (
              SELECT 1 FROM djmdCue cue
              WHERE cue.ContentID = c.ID AND cue.rb_local_deleted = 0
          )
    """).fetchall()

    if not rows:
        print("  Todos los tracks tienen cues.")
        return 0

    print(f"  {len(rows)} tracks sin cues:")
    for cid, artist, title in rows[:20]:
        print(f"  [{cid}] {artist or '?'} - {title}")
    if len(rows) > 20:
        print(f"  ... y {len(rows)-20} mas")

    return len(rows)


def stats(con):
    """Estadisticas generales de la libreria."""
    print("\n=== ESTADISTICAS GENERALES ===")

    total = con.execute(
        "SELECT COUNT(*) FROM djmdContent WHERE rb_local_deleted=0"
    ).fetchone()[0]
    with_energy = con.execute(
        "SELECT COUNT(*) FROM djmdContent WHERE rb_local_deleted=0 AND Commnt LIKE 'E:%'"
    ).fetchone()[0]
    with_cues = con.execute("""
        SELECT COUNT(DISTINCT ContentID) FROM djmdCue WHERE rb_local_deleted=0
    """).fetchone()[0]
    playlists = con.execute(
        "SELECT COUNT(*) FROM djmdPlaylist WHERE rb_local_deleted=0 AND Attribute=0"
    ).fetchone()[0]
    total_playlist_entries = con.execute(
        "SELECT COUNT(*) FROM djmdSongPlaylist WHERE rb_local_deleted=0"
    ).fetchone()[0]

    print(f"  Tracks activos:          {total}")
    print(f"  Con energy score:        {with_energy} ({with_energy*100//total if total else 0}%)")
    print(f"  Con cues:                {with_cues} ({with_cues*100//total if total else 0}%)")
    print(f"  Playlists activas:       {playlists}")
    print(f"  Entradas en playlists:   {total_playlist_entries}")


def modo(argv: list[str]) -> bool:
    """True si hay que escribir. --dry y --aplicar juntos no se adivinan: se corta."""
    if "--aplicar" in argv and "--dry" in argv:
        raise SystemExit("ERROR: --dry y --aplicar juntos. Sin flags (o con --dry) solo reporta; "
                         "--aplicar limpia.")
    return "--aplicar" in argv


def main():
    aplicar = modo(sys.argv[1:])
    print(f"DB Audit — {'APLICAR (limpia)' if aplicar else 'SOLO REPORTE (no modifica nada)'}")
    print(f"DB: {config.REKORDBOX_DB_PATH}")

    if aplicar:
        preparar()
    con = db_connect(solo_lectura=not aplicar)
    try:
        stats(con)

        dup_removed = check_duplicates(con, aplicar)
        orphan_sp = check_orphan_playlist_entries(con, aplicar)
        missing_files = check_missing_files(con)
        orphan_cues = check_orphan_cues(con, aplicar)
        empty_pl = check_empty_playlists(con)
        no_cues = check_tracks_without_cues(con)

        print("\n=== RESUMEN ===")
        print(f"  Duplicados {'eliminados' if aplicar else 'a eliminar'}:          {dup_removed}")
        print(f"  Playlist entries huerfanas:     {orphan_sp}")
        print(f"  Archivos faltantes en disco:    {missing_files}")
        print(f"  Cues huerfanos:                 {orphan_cues}")
        print(f"  Playlists vacias:               {empty_pl}")
        print(f"  Tracks sin cues:                {no_cues}")

        if not aplicar:
            print("\n[SOLO REPORTE] No se modifico nada. Para limpiar: --aplicar, con Rekordbox cerrado.")
        elif dup_removed or orphan_sp or orphan_cues:
            print("\nDB actualizada (un commit por tema). Abri Rekordbox y hace sync al pen.")
        else:
            print("\nDB sin cambios necesarios.")

        # Verificacion final de integridad
        result = con.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        con.close()
    print(f"\nIntegridad SQLite: {result}")
    if aplicar and result != "ok":
        raise SystemExit(f"ERROR: la base no paso el integrity_check. No abras Rekordbox: el backup "
                         f"'{MOTIVO_BACKUP}' mas nuevo esta en {config.BACKUP_FOLDER}.")


if __name__ == "__main__":
    main()
