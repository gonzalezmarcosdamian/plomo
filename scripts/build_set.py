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
"""
import re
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
from plomo.set_builder import SetConfig, Movement, build_set
from plomo.rekordbox_db import RekordboxDB, marcar_cambio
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

    Rekordbox numera cada cambio con agentRegistry.localUpdateCount, y la fila cambiada guarda
    ese numero en rb_local_usn (asi lo hace pyrekordbox: increment_local_usn). El sync al pen
    lleva lo que esta por encima del ultimo sync. Antes se tomaba el MAX(rb_local_usn) de la
    tabla: el 2026-10-20 el 157 quedo en 102485-102500 con el contador en 105981, y dos syncs
    seguidos dejaron el pen con la version vieja (las listas NUEVAS si entraban). Se arranca
    tambien arriba de lo que ya hay en las tablas, que algun script dejo por encima del
    contador (djmdContent llegaba a 108134).
    """
    contador = con.execute("SELECT int_1 FROM agentRegistry WHERE registry_id='localUpdateCount'").fetchone()[0]
    techo = max([contador or 0] + [con.execute(f"SELECT MAX(rb_local_usn) FROM {t}").fetchone()[0] or 0
                                   for t in ("djmdPlaylist", "djmdSongPlaylist", "djmdContent")])
    con.execute("UPDATE agentRegistry SET int_1=? WHERE registry_id='localUpdateCount'", (techo + n,))
    return techo + 1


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


def update_sets_log(set_num: int, name: str, tracks: list[dict], target: dict) -> None:
    """Agrega o actualiza la entrada del set en docs/sets_log.md."""
    SETS_LOG.parent.mkdir(parents=True, exist_ok=True)

    date_str = datetime.now().strftime("%Y-%m-%d")
    duration_h = target.get("duration_h", "?")
    bpm_range = target.get("bpm_range", ["?", "?"])

    # Contar origenes
    in_library = sum(1 for t in target.get("tracks", []) if t.get("content_id"))
    total = len(tracks)

    section = f"\n## Set {set_num:02d}. {name}\n"
    section += f"**Armado:** {date_str}  \n"
    section += f"**Duracion:** {duration_h}h  \n"
    section += f"**Tracks:** {total}  \n"
    section += f"**BPM range:** {bpm_range[0]}-{bpm_range[1]}  \n"
    section += "\n| # | Artist | Title | BPM | E |\n"
    section += "|---|--------|-------|-----|---|\n"
    for i, t in enumerate(tracks, 1):
        section += f"| {i} | {t['artist']} | {t['title']} | {t['bpm']:.0f} | {t['energy']:.1f} |\n"
    section += "\n"

    # Leer log existente
    if SETS_LOG.exists():
        content = SETS_LOG.read_text(encoding="utf-8")
    else:
        content = "# Sets Log\n\nDocumento vivo — sets armados por fecha.\n"

    # Reemplazar entrada existente o agregar nueva
    marker = f"## Set {set_num:02d}."
    if marker in content:
        # Encontrar y reemplazar la seccion existente
        start = content.index(marker)
        # Buscar el proximo ## o fin
        next_section = content.find("\n## ", start + 1)
        if next_section == -1:
            content = content[:start] + section.lstrip("\n")
        else:
            content = content[:start] + section.lstrip("\n") + content[next_section:]
    else:
        content += section

    SETS_LOG.write_text(content, encoding="utf-8")
    print(f"\nsets_log.md actualizado: Set {set_num:02d}")


def build_one(set_num: int, dry: bool = False, rename: bool = False) -> None:
    target = load_target(set_num)
    if not target:
        print(f"ERROR: No existe data/set_targets/set_{set_num:02d}.json")
        return

    con = db_connect()
    playlist = find_playlist(con, set_num)
    new_playlist = False

    if playlist:
        pl_id, pl_name = playlist
    elif dry:
        # El --dry creaba la lista vacia (en la DB y en el XML) antes de mirar
        # el flag: medido con el 154 el 2026-10-19. Un dry no escribe.
        pl_id, pl_name = None, target.get("name", f"{set_num}. Set")
        destino = target.get("carpeta") or "Sets Armados"
        print(f"  [dry] Playlist no encontrada — se crearia: {pl_name}  [en {destino}]")
    else:
        pl_name = target.get("name", f"{set_num}. Set")
        parent_id = resolve_parent(con, target.get("carpeta"))
        destino = target.get("carpeta") or "Sets Armados"
        print(f"  [info] Playlist no encontrada — creando: {pl_name}  [en {destino}]")
        with RekordboxDB() as db:
            pl_id = create_playlist(con, pl_name, parent_id)
            con.commit()
            db.add_node_to_xml(int(pl_id), int(parent_id))
        new_playlist = True

    print(f"\n{'='*60}")
    print(f"BUILD SET {set_num}: {pl_name}")

    # Resolver tracks desde DB
    tracks = resolve_tracks(con, target)
    if not tracks:
        print("ERROR: No se pudo resolver ningun track")
        con.close()
        return

    # Diversidad de artistas: max 3 tracks del mismo artista
    max_per_artist = target.get("max_per_artist", 3)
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
        if renombrar:
            print(f"\n  [dry] se renombraria: {pl_name!r} -> {nuevo_nombre!r}")
        print("\n[DRY RUN] No se escribio nada en la DB")
        con.close()
        return

    ts = now_str()
    if renombrar:
        rename_playlist(con, pl_id, nuevo_nombre, ts)
        print(f"  renombrada: {pl_name!r} -> {nuevo_nombre!r}")
        pl_name = nuevo_nombre
    antes = ids_de(con, pl_id)
    n = rebuild_playlist(con, pl_id, tracks, ts)
    con.commit()
    # Sin fecha nueva en el XML el Sync Manager da la lista por sincronizada y el pen queda viejo
    if renombrar or antes != ids_de(con, pl_id):
        marcar_cambio([pl_id])
    con.close()

    print(f"\nPlaylist reconstruida: {n} tracks")
    update_sets_log(set_num, pl_name, tracks, target)
    print("Listo. Abri Rekordbox y hace sync al pen.")


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] == "--help":
        print(__doc__)
        return

    dry = "--dry" in sys.argv

    # Regla del proyecto: ningun script escribe master.db con Rekordbox abierto
    # (la base queda bloqueada o se escribe contra un WAL que Rekordbox tiene
    # en uso). Hasta ahora era una advertencia en la doc; aca se chequea. El
    # dry-run solo lee, asi que ese si puede correr con Rekordbox abierto.
    if not dry:
        from plomo.rekordbox_app import esta_abierto
        if esta_abierto():
            print("ERROR: Rekordbox esta abierto. Cerralo y volve a correr "
                  "(--dry si se puede con Rekordbox abierto).")
            sys.exit(1)

    if sys.argv[1] == "--all":
        targets = sorted(TARGETS_DIR.glob("set_*.json"))
        if not targets:
            print("No hay targets en data/set_targets/")
            return
        for f in targets:
            num = int(f.stem.replace("set_", ""))
            build_one(num, dry=dry)
        return

    try:
        set_num = int(sys.argv[1])
    except ValueError:
        print(f"ERROR: '{sys.argv[1]}' no es un numero de set valido")
        return

    build_one(set_num, dry=dry, rename="--renombrar" in sys.argv)


if __name__ == "__main__":
    main()
