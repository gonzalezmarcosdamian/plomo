"""
Post-import: aplica cues v8, energy score y restaura playlists
para tracks recien importados por Rekordbox desde Nuevos/2026-05.

Usa sqlcipher3 directamente para todos los writes — nunca pyrekordbox.
"""
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
import json
import random
import uuid as uuid_lib
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from plomo import config
from plomo.cue_engine import analyze_track, apply_cues_v8_direct
from plomo.energy import Momentos, comentario_energia, energia_con_respaldo, energy_label
import sqlcipher3

sys.path.insert(0, str(Path(__file__).parent))
from backfill_energy import medidor  # noqa: E402 - la medicion para cuando los cues no alcanzan

MAPPING_FILE = Path(__file__).parent.parent / "data" / "track_playlist_mapping.json"
PEN_SHARE = Path(r"C:\Users\gonza\AppData\Roaming\Pioneer\rekordbox\share")
PEN_ROOT = Path("D:/")


def safe_id():
    return str(random.randint(1500000000, 4000000000))


def copy_anlz_to_pen(con, content_id, title):
    row = con.execute(
        "SELECT AnalysisDataPath FROM djmdContent WHERE ID=?", (str(content_id),)
    ).fetchone()
    if not row or not row[0]:
        return
    import os, shutil
    rel = row[0].lstrip("/")
    local_src = PEN_SHARE / rel
    pen_dst = PEN_ROOT / rel.replace("/", "\\")
    if not local_src.exists() or pen_dst.exists():
        return
    pen_dst.parent.mkdir(parents=True, exist_ok=True)
    for f in local_src.parent.iterdir():
        shutil.copy2(f, pen_dst.parent / f.name)


def main():
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(MAPPING_FILE) as f:
        mapping = json.load(f)

    con = sqlcipher3.connect(str(config.REKORDBOX_DB_PATH))
    con.execute(f"PRAGMA key = '{config.SQLCIPHER_KEY}'")

    # SOLO lo que falta procesar, no todo el arbol.
    #
    # La consulta decia `FolderPath LIKE %Nuevos% OR LIKE %Inbox%`, y la
    # biblioteca entera vive bajo Music/2026/Nuevos/: o sea que "por carpeta"
    # significaba TODA la coleccion. Medido el 2026-09-28: 2851 tracks en vez de
    # los 32 del Inbox, y con el commit unico del final una corrida cortada por
    # tiempo deshace el trabajo entero. Esa corrida llego hasta la R y no dejo
    # nada.
    #
    # El filtro real es el ESTADO: un track sin `E:` en el comentario es uno que
    # todavia no paso por aca. Con --todo se fuerza el recalculo de lo que ya
    # tiene energia, que es lo que hacia siempre sin querer.
    solo_nuevos = "--todo" not in sys.argv
    # Sin BPM no hay analisis de Rekordbox todavia: Rekordbox crea la fila al
    # importar y la completa al analizar. Procesarla igual ponia la grilla de
    # cues a 122 por defecto y la marcaba con `E:`, asi que nunca se corregia.
    # Queda para la proxima corrida, cuando ya tenga BPM.
    new_tracks = con.execute("""
        SELECT c.ID, c.FileNameL, c.FolderPath, c.BPM
        FROM djmdContent c
        WHERE (c.FolderPath LIKE '%Nuevos%' OR c.FolderPath LIKE '%Inbox%')
          AND c.rb_local_deleted=0
          AND COALESCE(c.BPM, 0) > 0
    """).fetchall()
    if solo_nuevos:
        con_energia = {str(r[0]) for r in con.execute(
            "SELECT ID FROM djmdContent WHERE Commnt LIKE 'E:%' AND rb_local_deleted=0")}
        antes = len(new_tracks)
        new_tracks = [t for t in new_tracks if str(t[0]) not in con_energia]
        print(f"{antes} tracks en el arbol, {len(new_tracks)} sin energia todavia"
              f" (--todo los procesa a todos)")

    print(f"Procesando {len(new_tracks)} tracks...\n")

    motivos: dict[str, str] = {}   # por que un tema quedo E:?
    for cid, fname, fpath, bpm_raw in new_tracks:
        bpm = (bpm_raw or 12200) / 100
        fpath_fixed = fpath.replace("\\", "/") if fpath else fpath

        # Fix DeliveryControl + FolderPath
        con.execute(
            "UPDATE djmdContent SET DeliveryControl='on', FolderPath=?, updated_at=? WHERE ID=?",
            (fpath_fixed, ts, str(cid))
        )

        # Cues v8 via sqlcipher3 (nunca pyrekordbox)
        cues = None
        if fpath and Path(fpath).exists():
            try:
                cues = analyze_track(fpath, known_bpm=bpm)
                if cues:
                    n = apply_cues_v8_direct(con, int(cid), cues)
                    print(f"  cues [{cid}] {n} markers | {fname[:45]}")
            except Exception as e:
                print(f"  [WARN] cues [{cid}] {fname[:30]}: {e}")

        # Energy score
        # Sin drop o sin bajo en los cues, calculate_energy daba 1.4 (145 temas hasta el
        # 2026-12-17): energia_con_respaldo completa lo que falta midiendo el audio sobre la
        # grilla de Rekordbox, y si tampoco se puede deja E:? en vez de un numero inventado.
        if cues:
            def ms(seg):
                return int(seg * 1000) if seg is not None else None
            momentos = Momentos(ms(cues.bass_in), ms(cues.breakdown), ms(cues.drop), ms(cues.outro))
            score = energia_con_respaldo(bpm, momentos, medidor(con, str(cid), motivos))
            con.execute(
                "UPDATE djmdContent SET Commnt=?, updated_at=? WHERE ID=?",
                (comentario_energia(score), ts, str(cid))
            )
            label = energy_label(score) if score is not None else "?"
            por_que = f" ({motivos[str(cid)]})" if score is None and str(cid) in motivos else ""
            print(f"  meta [{cid}] {comentario_energia(score)} [{label:7}] | {fname[:45]}{por_que}")

        # Restaurar playlists
        if fname in mapping:
            max_sp = con.execute("SELECT MAX(rb_local_usn) FROM djmdSongPlaylist").fetchone()[0] or 0
            added = 0
            for pl_id, track_no in mapping[fname]["playlists"]:
                exists = con.execute(
                    "SELECT 1 FROM djmdSongPlaylist WHERE PlaylistID=? AND ContentID=? AND rb_local_deleted=0",
                    (pl_id, str(cid))
                ).fetchone()
                if not exists:
                    max_sp += 1
                    con.execute("""
                        INSERT INTO djmdSongPlaylist
                          (ID,PlaylistID,ContentID,TrackNo,UUID,
                           rb_data_status,rb_local_data_status,rb_local_deleted,
                           rb_local_synced,usn,rb_local_usn,created_at,updated_at)
                        VALUES (?,?,?,?,?,0,0,0,0,NULL,?,?,?)
                    """, (safe_id(), pl_id, str(cid), track_no,
                          str(uuid_lib.uuid4()), max_sp, ts, ts))
                    added += 1
            if added:
                print(f"         -> {added} playlists")

        # COMMIT POR TRACK. Estaba una sola vez al final del bucle: con la
        # consulta vieja eran ~2800 tracks y tres escrituras cada uno en una
        # transaccion unica sobre djmdCue, que es la tabla que ya se corrompio
        # una vez. Ademas hace la corrida reanudable: lo que se proceso, queda.
        con.commit()

    con.commit()          # el ultimo, por si algo quedo suelto

    # Copiar ANLZ al pen
    if (PEN_ROOT / "PIONEER").exists():
        print("\nCopiando ANLZ al pen...")
        for cid, fname, fpath, _ in new_tracks:
            copy_anlz_to_pen(con, str(cid), fname)

    # Verificacion final de integridad
    result = con.execute("PRAGMA integrity_check(5)").fetchone()[0]
    print(f"\nIntegridad DB: {result}")

    con.close()
    print("\nListo. Abri Rekordbox y hace sync al pen.")


if __name__ == "__main__":
    main()
