"""
Construye / reconstruye un set en Rekordbox DB a partir de un target JSON.

Debe correrse DESPUES de:
  1. plan_set.py --batch  (genero el batch)
  2. muzpa_download.py --batch ...  (descargo)
  3. import_all.py + Rekordbox import + post_import.py  (importo a la DB)

Uso:
  python scripts/build_set.py 16          # construye set 16
  python scripts/build_set.py 16 --dry    # muestra el orden sin escribir
  python scripts/build_set.py 16 --renombrar  # ademas le pone a la playlist el nombre de la receta
  python scripts/build_set.py --all       # construye todos los sets con target JSON
  python scripts/build_set.py 16 --sin-backup  # sin backup propio: lo hizo quien llama (pasar_a_rekordbox)

Escribiendo hace un backup verificado (backup.py) salvo con --sin-backup, y corta con menos de
5 GB libres. Una lista ya igual a la receta (mismos temas, mismo orden) no se reescribe. Los
errores salen con codigo != 0, para que pasar_a_rekordbox corte. docs/sets_log.md se escribe
solo si la entrada del set cambia (la fecha de armado sola no cuenta) y conserva las notas
escritas a mano debajo de la tabla.
"""
import re
import subprocess
import sys
import json
import random
import uuid as uuid_lib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from plomo import config
from plomo.rules import R
from plomo.set_builder import SetConfig, Movement, build_set
# Sin RekordboxDB: abria pyrekordbox (y hacia otro backup) solo para agregar el nodo del XML,
# con sqlcipher3 escribiendo la misma base al lado. El nodo se escribe sin abrir la base.
from plomo.rekordbox_db import (PocoEspacioError, agregar_nodo_xml, exigir_espacio, marcar_cambio,
                                next_usn as _next_usn)
import sqlcipher3

SETS_ARMADOS_PARENT = "1975667623"

TARGETS_DIR = Path(__file__).parent.parent / "data" / "set_targets"
SETS_LOG = Path(__file__).parent.parent / "docs" / "sets_log.md"


def safe_id() -> str:
    return str(random.randint(1500000000, 4000000000))


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def db_connect():
    con = sqlcipher3.connect(str(config.REKORDBOX_DB_PATH))
    con.execute(f"PRAGMA key = '{config.SQLCIPHER_KEY}'")
    return con


class AmbiguousPlaylistError(Exception):
    """Mas de una playlist comparte el mismo numero de set."""


class BuildError(Exception):
    """El set no se puede armar: sin receta o sin ningun tema en la base. Sale con codigo != 0."""


def respaldar(motivo: str) -> None:
    """Backup verificado con backup.py; si falla no se escribe nada."""
    r = subprocess.run([sys.executable, str(Path(__file__).parent / "backup.py"), motivo])
    if r.returncode != 0:
        sys.exit("ERROR: el backup fallo (ver arriba): no se escribe nada.")


def exigir_lugar() -> None:
    """Corta con menos de 5 GB libres en el disco de la base o del backup."""
    try:
        exigir_espacio([config.REKORDBOX_DB_PATH.parent, config.BACKUP_FOLDER])
    except PocoEspacioError as err:
        sys.exit(f"ERROR: {err}")


def find_playlist(con, set_num: int) -> tuple[str, str] | None:
    # Los nombres llevan el numero con dos digitos ("09. Progressive Dark"),
    # asi que buscar "9.%" no matchea nada: find_playlist devolvia None y
    # build_one creaba una playlist NUEVA en vez de reconstruir la existente.
    # Se prueban las dos formas porque conviven "09." y "74.".
    rows = con.execute(
        "SELECT ID, Name FROM djmdPlaylist"
        " WHERE (Name LIKE ? OR Name LIKE ?) AND rb_local_deleted=0"
        " ORDER BY Name",
        (f"{set_num:02d}.%", f"{set_num}.%")
    ).fetchall()
    if not rows:
        return None
    if len(rows) > 1:
        # Antes devolvia rows[0] sin ORDER BY: con numeros duplicados podia
        # reconstruir —y borrar— el set equivocado.
        nombres = "\n".join(f"    - {r[1]}" for r in rows)
        raise AmbiguousPlaylistError(
            f"El numero {set_num} corresponde a {len(rows)} playlists:\n{nombres}\n"
            f"  Renombra las que sobren para que el numero sea unico."
        )
    return (rows[0][0], rows[0][1])


def next_usn(con, n: int = 1) -> int:
    """El primero de `n` numeros de cambio nuevos; deja el contador de Rekordbox al dia.

    Vive en plomo.rekordbox_db (con el porque); se deja aca porque build_arbol, mover_a_carpeta,
    ordenar_playlists y armar_sessions lo importan de este modulo.
    """
    return _next_usn(con, n)


def create_playlist(con, name: str, parent_id: str = SETS_ARMADOS_PARENT) -> str:
    pl_id = safe_id()
    ts = now_str()
    con.execute("""INSERT INTO djmdPlaylist
        (ID, Seq, Name, ImagePath, Attribute, ParentID, SmartList, UUID,
         rb_data_status, rb_local_data_status, rb_local_deleted, rb_local_synced,
         usn, rb_local_usn, created_at, updated_at)
        VALUES (?,0,?,NULL,0,?,NULL,?,0,0,0,0,NULL,?,?,?)""",
        (pl_id, name, parent_id, str(uuid_lib.uuid4()), next_usn(con), ts, ts))
    return pl_id


def crear_lista(con, name: str, parent_id: str, xml_path: Path | None = None) -> str:
    """Crea la lista con su nodo en masterPlaylists6.xml (sin el, Rekordbox la muestra vacia)."""
    pl_id = create_playlist(con, name, parent_id)
    con.commit()
    agregar_nodo_xml(int(pl_id), int(parent_id), xml_path=xml_path)
    return pl_id


def rename_playlist(con, pl_id: str, name: str, ts: str) -> None:
    con.execute("UPDATE djmdPlaylist SET Name=?, rb_local_synced=0, rb_local_usn=?, updated_at=?"
                " WHERE ID=?", (name, next_usn(con), ts, pl_id))


def resolve_parent(con, nombre: str | None) -> str:
    """Carpeta destino de la playlist. El target puede pedir una por nombre."""
    if not nombre:
        return SETS_ARMADOS_PARENT
    row = con.execute(
        "SELECT ID FROM djmdPlaylist WHERE Name=? AND Attribute=1 AND rb_local_deleted=0",
        (nombre,),
    ).fetchone()
    if not row:
        raise SystemExit(
            f"No existe la carpeta '{nombre}'. Creala con:\n"
            f'  python scripts/create_folder.py "{nombre}" --parent "Sets Armados"'
        )
    return row[0]


def load_target(set_num: int) -> dict | None:
    path = TARGETS_DIR / f"set_{set_num:02d}.json"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def resolve_tracks(con, target: dict) -> list[dict]:
    """
    Para cada track en target['tracks']:
    - Si tiene content_id: lo usa directamente
    - Si no: busca en djmdContent por artist + title
    Retorna lista de tracks con content_id resuelto y metadata real de la DB.
    """
    resolved = []
    for t in target.get("tracks", []):
        cid = t.get("content_id")

        KEY_JOIN = "LEFT JOIN djmdKey k ON k.ID = c.KeyID"
        KEY_COL = "COALESCE(k.ScaleName, '?')"

        if not cid:
            artist = t.get("artist", "")
            title = t.get("title", "")
            rows = con.execute(f"""
                SELECT c.ID, a.Name, c.Title, c.BPM, c.Commnt, {KEY_COL}
                FROM djmdContent c
                LEFT JOIN djmdArtist a ON a.ID = c.ArtistID
                {KEY_JOIN}
                WHERE c.rb_local_deleted = 0
                  AND LOWER(c.Title) LIKE LOWER(?)
                  AND LOWER(COALESCE(a.Name,'')) LIKE LOWER(?)
            """, (f"%{title}%", f"%{artist.split()[0]}%")).fetchall()

            if not rows:
                rows = con.execute(f"""
                    SELECT c.ID, a.Name, c.Title, c.BPM, c.Commnt, {KEY_COL}
                    FROM djmdContent c
                    LEFT JOIN djmdArtist a ON a.ID=c.ArtistID
                    {KEY_JOIN}
                    WHERE c.rb_local_deleted=0 AND LOWER(c.Title) LIKE LOWER(?)
                """, (f"%{title}%",)).fetchall()

            if not rows:
                print(f"  [warn] No encontrado en DB: {artist} - {title}")
                continue

            cid = str(rows[0][0])
            db_artist = rows[0][1] or artist
            db_title = rows[0][2] or title
            bpm_raw = rows[0][3] or 12200
            commnt = rows[0][4] or ""
            db_key = rows[0][5] or "?"
        else:
            row = con.execute(f"""
                SELECT a.Name, c.Title, c.BPM, c.Commnt, {KEY_COL}
                FROM djmdContent c
                LEFT JOIN djmdArtist a ON a.ID=c.ArtistID
                {KEY_JOIN}
                WHERE c.ID=? AND c.rb_local_deleted=0
            """, (str(cid),)).fetchone()
            if not row:
                print(f"  [warn] content_id {cid} no encontrado en DB")
                continue
            db_artist, db_title, bpm_raw, commnt, db_key = row
            db_artist = db_artist or t.get("artist", "?")
            db_title = db_title or t.get("title", "?")
            bpm_raw = bpm_raw or 12200
            db_key = db_key or "?"

        # Energy: from Commnt if available, else BPM proxy
        def _bpm_proxy(b: float) -> float:
            if b < 118: return 2.5
            if b < 120: return 3.5
            if b < 122: return 5.0
            if b < 124: return 5.5
            if b < 126: return 6.0
            return 6.5

        bpm_val = (bpm_raw or 12200) / 100
        energy = t.get("energy", _bpm_proxy(bpm_val))
        if commnt:
            # El comentario es "E:7.9 [peak] | v1:7.0": hay que sacar el numero,
            # no el resto de la linea. Antes se hacia split("|")[0] menos "E:",
            # que dejaba "7.9 [peak]", float() fallaba y el tema caia al proxy
            # por BPM. O sea que TODO tema etiquetado [mid] o [peak] --los que el
            # DJ mas trabajo-- entraba al solver con la energia de un tema
            # cualquiera de su BPM, y en un set sin keep_order eso lo ordenaba mal
            # sin avisar.
            m = re.search(r"E:\s*([0-9]+(?:\.[0-9]+)?)", commnt)
            if m:
                energy = float(m.group(1))

        resolved.append({
            "id": str(cid),
            "artist": db_artist,
            "title": db_title,
            "bpm": bpm_raw / 100,
            "energy": energy,
            "key": db_key,
        })

    return resolved


def ids_de(con, playlist_id: str) -> list[str]:
    return [str(c) for (c,) in con.execute(
        "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID=? AND rb_local_deleted=0 ORDER BY TrackNo",
        (playlist_id,))]


def actualizar_lista(con, playlist_id: str, tracks: list[dict], ts: str) -> bool:
    """Rearma la lista solo si cambian los temas o el orden. Devuelve si la reescribio.

    Rearmar una lista igual deja una lapida por fila (soft delete) y sube numeros de cambio sin
    que cambie nada: el 2026-12-17 djmdSongPlaylist tenia 77 mil lapidas contra 9 mil vivas.
    """
    if ids_de(con, playlist_id) == [str(t["id"]) for t in tracks]:
        return False
    rebuild_playlist(con, playlist_id, tracks, ts)
    return True


def rebuild_playlist(con, playlist_id: str, tracks: list[dict], ts: str) -> int:
    viejas = con.execute(
        "SELECT ID FROM djmdSongPlaylist WHERE PlaylistID=? AND rb_local_deleted=0",
        (playlist_id,),
    ).fetchall()
    # uno por fila que se borra, uno por fila nueva y uno para la playlist, que tambien cambio
    max_usn = next_usn(con, len(viejas) + len(tracks) + 1) - 1
    max_usn += 1
    con.execute("UPDATE djmdPlaylist SET rb_local_synced=0, rb_local_usn=?, updated_at=? WHERE ID=?",
                (max_usn, ts, playlist_id))
    # Soft delete, no DELETE fisico: el sync por USN del pen necesita el
    # tombstone para enterarse de que la fila se fue. Sin esto el pen acumula
    # las entradas viejas y aparecen duplicados en las playlists exportadas.
    for (row_id,) in viejas:
        max_usn += 1
        con.execute(
            "UPDATE djmdSongPlaylist SET rb_local_deleted=1, rb_local_synced=0,"
            " rb_local_usn=?, updated_at=? WHERE ID=?",
            (max_usn, ts, row_id),
        )
    for i, t in enumerate(tracks, 1):
        max_usn += 1
        con.execute("""
            INSERT INTO djmdSongPlaylist
              (ID, PlaylistID, ContentID, TrackNo, UUID,
               rb_data_status, rb_local_data_status, rb_local_deleted,
               rb_local_synced, usn, rb_local_usn, created_at, updated_at)
            VALUES (?,?,?,?,?,0,0,0,0,NULL,?,?,?)
        """, (safe_id(), playlist_id, t["id"], i,
              str(uuid_lib.uuid4()), max_usn, ts, ts))
    return len(tracks)


def print_tracklist(tracks: list[dict], name: str) -> None:
    print(f"\n{name} ({len(tracks)} tracks):")
    for i, t in enumerate(tracks, 1):
        print(f"  {i:>2}. E:{t['energy']:.1f} {t['bpm']:.0f}bpm {str(t.get('key','?')):<4} | "
              f"{t['artist'][:18]:18} — {t['title'][:36]}")


SETS_LOG_VACIO = "# Sets Log\n\nDocumento vivo — sets armados por fecha.\n"
ARMADO = re.compile(r"^\*\*Armado:\*\*.*$", re.M)


def entrada_sets_log(set_num: int, name: str, tracks: list[dict], target: dict, fecha: str) -> str:
    """La seccion del set en docs/sets_log.md, con la fecha de armado que se le pase."""
    bpm_range = target.get("bpm_range", ["?", "?"])
    lineas = [f"\n## Set {set_num:02d}. {name}",
              f"**Armado:** {fecha}  ",
              f"**Duracion:** {target.get('duration_h', '?')}h  ",
              f"**Tracks:** {len(tracks)}  ",
              f"**BPM range:** {bpm_range[0]}-{bpm_range[1]}  ",
              "",
              "| # | Artist | Title | BPM | E |",
              "|---|--------|-------|-----|---|"]
    lineas += [f"| {i} | {t['artist']} | {t['title']} | {t['bpm']:.0f} | {t['energy']:.1f} |"
               for i, t in enumerate(tracks, 1)]
    return "\n".join(lineas) + "\n\n"


FILA_TABLA = re.compile(r"^\| (#|\d+) \||^\|---\|")


def notas_a_mano(seccion: str) -> str:
    """Lo escrito debajo de la tabla de temas de una seccion ('' si no hay nada)."""
    lineas = seccion.split("\n")
    tabla = [k for k, linea in enumerate(lineas) if FILA_TABLA.match(linea)]
    return "\n".join(lineas[tabla[-1] + 1:]).strip("\n") if tabla else ""


def con_entrada(contenido: str, set_num: int, seccion: str) -> str:
    """El log con la seccion del set reemplazada (hasta el proximo `## `) o agregada al final.

    Al reemplazar se regenera el encabezado y la tabla, y se conserva lo que haya escrito a
    mano debajo de la tabla (pedido, identidad, rueda, audit: lo tienen el 154, 155, 156, 159 y
    164), que antes se borraba en el siguiente build_set. Y se queda con el separador que la
    seccion ya tenia: pegarle siempre el de una seccion nueva sumaba una linea en blanco por
    corrida donde el log estaba escrito a mano.
    """
    marker = f"## Set {set_num:02d}."
    if marker not in contenido:
        return contenido + seccion
    start = contenido.index(marker)
    sigue = contenido.find("\n## ", start + 1)
    fin = len(contenido) if sigue == -1 else sigue
    viejo = contenido[start:fin]
    cola = viejo[len(viejo.rstrip("\n")):]
    notas = notas_a_mano(viejo)
    bloque = seccion.strip("\n") + (f"\n\n{notas}" if notas else "")
    return contenido[:start] + bloque + cola + contenido[fin:]


def update_sets_log(set_num: int, name: str, tracks: list[dict], target: dict,
                    log: Path | None = None) -> bool:
    """Agrega o actualiza la entrada del set en docs/sets_log.md. True si escribio.

    Antes reescribia el archivo en cada corrida, y una lista que no habia cambiado dejaba
    igual una fecha de "Armado" nueva: el diff de cada commit traia sets_log.md aunque el set
    fuera el mismo. Ahora escribe solo si cambia algo mas que esa fecha, y lo dice.
    """
    log = log or SETS_LOG
    actual = log.read_text(encoding="utf-8") if log.exists() else SETS_LOG_VACIO
    seccion = entrada_sets_log(set_num, name, tracks, target, datetime.now().strftime("%Y-%m-%d"))
    nuevo = con_entrada(actual, set_num, seccion)
    if log.exists() and ARMADO.sub("", nuevo) == ARMADO.sub("", actual):
        print(f"\n{log.name} sin cambios: Set {set_num:02d} ya estaba igual (no se reescribio)")
        return False
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(nuevo, encoding="utf-8")
    print(f"\n{log.name} actualizado: Set {set_num:02d}")
    return True


def build_one(set_num: int, dry: bool = False, rename: bool = False) -> None:
    target = load_target(set_num)
    if not target:
        raise BuildError(f"No existe data/set_targets/set_{set_num:02d}.json")

    con = db_connect()
    try:
        _build(con, set_num, target, dry, rename)
    finally:
        # sin commit, lo que quedo a medias por un error se descarta al cerrar
        con.close()


def _build(con, set_num: int, target: dict, dry: bool, rename: bool) -> None:
    playlist = find_playlist(con, set_num)
    pl_name = playlist[1] if playlist else target.get("name", f"{set_num}. Set")
    destino = target.get("carpeta") or "Sets Armados"
    # La carpeta se busca antes de escribir nada: si no existe, el dry ya lo dice
    parent_id = None if playlist else resolve_parent(con, target.get("carpeta"))

    print(f"\n{'='*60}")
    print(f"BUILD SET {set_num}: {pl_name}")

    # Resolver tracks desde DB. Antes de crear la lista: si no se resolvia ninguno, quedaba
    # creada vacia y el script decia ERROR saliendo con 0.
    tracks = resolve_tracks(con, target)
    if not tracks:
        raise BuildError("No se pudo resolver ningun track")
    faltan = len(target.get("tracks", [])) - len(tracks)
    if faltan:
        print(f"  [warn] {faltan} temas de la receta no estan en la DB: la lista queda distinta a la receta")

    # Diversidad de artistas: el tope de la receta, o el de la regla (era un 3 escrito aca, con la
    # regla en 4 desde la v1.5.0)
    max_per_artist = target.get("max_per_artist", R.get("repeticion.max_por_artista_en_set"))
    from collections import Counter
    artist_count: Counter = Counter()
    filtered = []
    for t in tracks:
        primary = t["artist"].split(",")[0].strip().split("&")[0].strip()
        if artist_count[primary] < max_per_artist:
            filtered.append(t)
            artist_count[primary] += 1
        else:
            print(f"  [div] Removido (max {max_per_artist}/artista): {t['artist']} - {t['title']}")
    tracks = filtered

    # Ordenar con el algoritmo de movimientos si hay config
    movements_cfg = target.get("movements")
    if target.get("keep_order"):
        # El orden del JSON es curaduria humana: se respeta tal cual.
        # El algoritmo optimiza energia + Camelot, pero no ve las razones
        # de un bajon deliberado de BPM o de sostener una key tres tracks.
        print("  [keep_order] Se respeta el orden del target, sin reordenar")
    elif movements_cfg:
        movements = [
            Movement(
                m["name"],
                m["e_min"], m["e_max"], m.get("e_center", (m["e_min"] + m["e_max"]) / 2),
                m["fraction"],
                anchor_ids=m.get("anchor_ids", [])
            )
            for m in movements_cfg
        ]
        set_config = SetConfig(name=pl_name, movements=movements)
        tracks = build_set(tracks, set_config)
    else:
        # Fallback: ordenar por energia (arco progresivo simple)
        tracks = sorted(tracks, key=lambda t: t["energy"])

    print_tracklist(tracks, pl_name)

    # La playlist se encuentra por numero, asi que al cambiarle el nombre a la receta (la
    # duracion real, despues de mezclar) Rekordbox se quedaba con el viejo: el 157 decia 1h47
    # con 96 minutos de mezcla (2026-10-20). Solo con --renombrar: en 14 de 120 recetas el
    # nombre bueno es el de Rekordbox (el 150 lleva ahi el que aprobo el DJ y en la receta uno
    # viejo), y renombrar siempre los pisaba.
    nuevo_nombre = target.get("name")
    renombrar = bool(rename and playlist and nuevo_nombre and nuevo_nombre != pl_name)

    if dry:
        if not playlist:
            # El --dry creaba la lista vacia (en la DB y en el XML) antes de mirar
            # el flag: medido con el 154 el 2026-10-19. Un dry no escribe.
            print(f"  [dry] Playlist no encontrada — se crearia: {pl_name}  [en {destino}]")
        elif ids_de(con, playlist[0]) == [t["id"] for t in tracks]:
            print("\n  [dry] la lista ya es igual a la receta: no se reescribiria")
        if renombrar:
            print(f"\n  [dry] se renombraria: {pl_name!r} -> {nuevo_nombre!r}")
        print("\n[DRY RUN] No se escribio nada en la DB")
        return

    ts = now_str()
    if playlist:
        pl_id = playlist[0]
    else:
        pl_id = crear_lista(con, pl_name, parent_id)
        print(f"  [info] Playlist no encontrada — creada: {pl_name}  [en {destino}]")
    if renombrar:
        rename_playlist(con, pl_id, nuevo_nombre, ts)
        print(f"  renombrada: {pl_name!r} -> {nuevo_nombre!r}")
        pl_name = nuevo_nombre
    cambio = actualizar_lista(con, pl_id, tracks, ts)
    con.commit()
    # Sin fecha nueva en el XML el Sync Manager da la lista por sincronizada y el pen queda viejo
    if renombrar or cambio:
        marcar_cambio([pl_id])

    print(f"\nPlaylist reconstruida: {len(tracks)} tracks" if cambio
          else f"\nPlaylist igual a la receta ({len(tracks)} tracks): no se reescribio")
    update_sets_log(set_num, pl_name, tracks, target)
    print("Listo. Abri Rekordbox y hace sync al pen.")


def preparar_escritura(motivo: str, sin_backup: bool) -> None:
    """Rekordbox cerrado, lugar en disco y backup, antes de abrir la base para escribir."""
    # Regla del proyecto: ningun script escribe master.db con Rekordbox abierto
    # (la base queda bloqueada o se escribe contra un WAL que Rekordbox tiene
    # en uso). Hasta ahora era una advertencia en la doc; aca se chequea. El
    # dry-run solo lee, asi que ese si puede correr con Rekordbox abierto.
    from plomo.rekordbox_app import esta_abierto
    if esta_abierto():
        sys.exit("ERROR: Rekordbox esta abierto. Cerralo y volve a correr "
                 "(--dry si se puede con Rekordbox abierto).")
    exigir_lugar()
    if sin_backup:
        print("  [sin backup propio: lo hizo quien llama]")
    else:
        respaldar(motivo)


def _build_all(dry: bool) -> None:
    targets = sorted(TARGETS_DIR.glob("set_*.json"))
    if not targets:
        sys.exit("ERROR: No hay targets en data/set_targets/")
    fallaron = []
    for f in targets:
        num = int(f.stem.replace("set_", ""))
        try:
            build_one(num, dry=dry)
        except (BuildError, AmbiguousPlaylistError) as err:
            print(f"ERROR en el set {num}: {err}")
            fallaron.append(num)
    if fallaron:
        sys.exit(f"ERROR: {len(fallaron)} sets no se armaron: {fallaron}")


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] == "--help":
        print(__doc__)
        return

    dry = "--dry" in sys.argv
    sin_backup = "--sin-backup" in sys.argv

    if sys.argv[1] == "--all":
        if not dry:
            preparar_escritura("antes_build_set_all", sin_backup)
        _build_all(dry)
        return

    try:
        set_num = int(sys.argv[1])
    except ValueError:
        sys.exit(f"ERROR: '{sys.argv[1]}' no es un numero de set valido")
    if not (TARGETS_DIR / f"set_{set_num:02d}.json").exists():
        sys.exit(f"ERROR: No existe data/set_targets/set_{set_num:02d}.json")

    if not dry:
        preparar_escritura(f"antes_build_set_{set_num}", sin_backup)
    try:
        build_one(set_num, dry=dry, rename="--renombrar" in sys.argv)
    except (BuildError, AmbiguousPlaylistError) as err:
        sys.exit(f"ERROR: {err}")


if __name__ == "__main__":
    main()
