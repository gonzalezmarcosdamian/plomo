"""
Post-import: cues v8 y energia para los temas que todavia no tienen `E:` en el comentario.

    python scripts/post_import.py               # Rekordbox cerrado: backup verificado y escribe
    python scripts/post_import.py --dry         # lista que procesaria; abre la base en solo lectura
    python scripts/post_import.py --todo        # recalcula tambien lo que ya tiene energia
    python scripts/post_import.py --sin-backup  # el backup lo hizo quien llama (importar.py)

Antes de escribir: Rekordbox cerrado, 5 GB libres y un backup verificado (backup.py), salvo con
--sin-backup, que es para importar.py: hace su backup al arrancar la misma corrida. Cada tema
lleva un numero de cambio del contador de Rekordbox (rekordbox_db.next_usn) y se commitea solo.

Usa sqlcipher3 directamente para todos los writes — nunca pyrekordbox.

Desde el 2026-12-18 ya no restaura listas desde data/track_playlist_mapping.json (era del 22/5, sus
12 listas ya no existen y reinsertaba filas en listas inexistentes si se volvia a bajar uno de esos
74 archivos), ni copia ANLZ a D:\\PIONEER: el pen lo maneja el Sync Manager (sync_pen.py) y D:
puede ser el disco externo.
"""
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from plomo import config
from plomo.cue_engine import analyze_track, apply_cues_v8_direct
from plomo.energy import Momentos, comentario_energia, energia_con_respaldo, energy_label
from plomo.rekordbox_app import esta_abierto
from plomo.rekordbox_db import PocoEspacioError, exigir_espacio, next_usn
import sqlcipher3

sys.path.insert(0, str(Path(__file__).parent))
from backfill_energy import medidor  # noqa: E402 - la medicion para cuando los cues no alcanzan
from backup import BackupFallido, respaldar  # noqa: E402

MOTIVO_BACKUP = "antes_post_import"


def conectar(solo_lectura: bool):
    if solo_lectura:
        # mode=ro: leer no molesta a otra sesion que este escribiendo
        uri = "file:///" + quote(str(config.REKORDBOX_DB_PATH).replace("\\", "/")) + "?mode=ro"
        con = sqlcipher3.connect(uri, uri=True, timeout=5)
    else:
        con = sqlcipher3.connect(str(config.REKORDBOX_DB_PATH))
    con.execute(f"PRAGMA key = '{config.SQLCIPHER_KEY}'")
    return con


def preparar(sin_backup: bool) -> None:
    """Rekordbox cerrado, lugar en disco y backup verificado; si algo falta, no se abre la base.

    Rekordbox abierto tiene la base en memoria y pisa al cerrarse lo que se escriba ahora.
    """
    if esta_abierto():
        raise SystemExit("ERROR: Rekordbox esta abierto: pisaria al cerrarse lo que escriba ahora. "
                         "Cerralo desde System Tray -> Quit y volve a correr.")
    try:
        exigir_espacio([config.REKORDBOX_DB_PATH.parent, config.BACKUP_FOLDER])
        if sin_backup:
            print("Backup: lo hizo quien llama (--sin-backup).")
        else:
            respaldar(MOTIVO_BACKUP)
    except (PocoEspacioError, BackupFallido) as err:
        raise SystemExit(f"ERROR: {err}\nNo se escribe nada.")


def pendientes(con, todo: bool) -> list[tuple]:
    """(ID, FileNameL, FolderPath, BPM) de lo que falta procesar, no todo el arbol.

    La consulta decia `FolderPath LIKE %Nuevos% OR LIKE %Inbox%`, y la biblioteca entera vive bajo
    Music/2026/Nuevos/: "por carpeta" significaba TODA la coleccion (2851 tracks en vez de los 32
    del Inbox, medido el 2026-09-28). El filtro real es el ESTADO: sin `E:` en el comentario
    todavia no paso por aca. Con `todo` se recalcula tambien lo que ya tiene energia.

    Sin BPM no hay analisis de Rekordbox todavia: Rekordbox crea la fila al importar y la completa
    al analizar. Procesarla igual ponia la grilla de cues a 122 por defecto y la marcaba con `E:`,
    asi que nunca se corregia. Queda para la proxima corrida, cuando ya tenga BPM.
    """
    filas = con.execute("""
        SELECT c.ID, c.FileNameL, c.FolderPath, c.BPM
        FROM djmdContent c
        WHERE (c.FolderPath LIKE '%Nuevos%' OR c.FolderPath LIKE '%Inbox%')
          AND c.rb_local_deleted=0
          AND COALESCE(c.BPM, 0) > 0
    """).fetchall()
    if todo:
        return filas
    con_energia = {str(r[0]) for r in con.execute(
        "SELECT ID FROM djmdContent WHERE Commnt LIKE 'E:%' AND rb_local_deleted=0")}
    return [t for t in filas if str(t[0]) not in con_energia]


def _cues(cid: str, fname: str, fpath: str | None, bpm: float, con):
    """Analiza el audio y escribe los cues v8. None si no hay archivo o el analisis falla."""
    if not (fpath and Path(fpath).exists()):
        return None
    try:
        cues = analyze_track(fpath, known_bpm=bpm)
    except Exception as e:  # noqa: BLE001 — el analisis de audio falla en archivos raros
        print(f"  [WARN] cues [{cid}] {fname[:30]}: {e}")
        return None
    if cues:
        n = apply_cues_v8_direct(con, int(cid), cues)
        print(f"  cues [{cid}] {n} markers | {fname[:45]}")
    return cues


def procesar_tema(con, cid, fname, fpath, bpm_raw, ts: str, motivos: dict[str, str]) -> None:
    """Escribe un tema: ruta con '/', cues v8 y energia, con UN numero de cambio y sin commit.

    El numero sale del contador de Rekordbox (next_usn) y no del MAX(rb_local_usn) de una tabla: con
    eso el 157 quedo en 102485 con el contador en 105981 y el sync al pen no vio el cambio. Un tema
    que ya estaba en el pen (procesado en una corrida posterior al sync) necesita el numero nuevo
    para que su energia y sus cues lleguen.
    """
    cid = str(cid)
    fname = fname or cid
    bpm = (bpm_raw or 12200) / 100
    usn = next_usn(con)
    con.execute(
        "UPDATE djmdContent SET DeliveryControl='on', FolderPath=?, rb_local_usn=?, updated_at=? WHERE ID=?",
        (fpath.replace("\\", "/") if fpath else fpath, usn, ts, cid))

    cues = _cues(cid, fname, fpath, bpm, con)
    if not cues:
        return
    # Sin drop o sin bajo en los cues, calculate_energy daba 1.4 (145 temas hasta el 2026-12-17):
    # energia_con_respaldo completa lo que falta midiendo el audio sobre la grilla de Rekordbox, y
    # si tampoco se puede deja E:? en vez de un numero inventado.
    def ms(seg):
        return int(seg * 1000) if seg is not None else None
    momentos = Momentos(ms(cues.bass_in), ms(cues.breakdown), ms(cues.drop), ms(cues.outro))
    score = energia_con_respaldo(bpm, momentos, medidor(con, cid, motivos))
    con.execute("UPDATE djmdContent SET Commnt=?, rb_local_usn=?, updated_at=? WHERE ID=?",
                (comentario_energia(score), usn, ts, cid))
    label = energy_label(score) if score is not None else "?"
    por_que = f" ({motivos[cid]})" if score is None and cid in motivos else ""
    print(f"  meta [{cid}] {comentario_energia(score)} [{label:7}] | {fname[:45]}{por_que}")


def procesar(con, tracks: list[tuple]) -> int:
    """Un commit por tema. Devuelve cuantos fallaron (cada fallo se deshace entero)."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    motivos: dict[str, str] = {}   # por que un tema quedo E:?
    fallos = 0
    for cid, fname, fpath, bpm_raw in tracks:
        try:
            procesar_tema(con, cid, fname, fpath, bpm_raw, ts, motivos)
            # COMMIT POR TRACK: una transaccion unica sobre djmdCue, la tabla que ya se corrompio
            # una vez, y una corrida cortada deshacia todo. Asi lo procesado queda.
            con.commit()
        except Exception as e:  # noqa: BLE001 — un tema que falla no corta la tanda
            con.rollback()
            fallos += 1
            print(f"  [ERROR] [{cid}] {(fname or '')[:45]}: {e} (deshecho, queda para la proxima)")
    return fallos


def main():
    dry = "--dry" in sys.argv
    todo = "--todo" in sys.argv

    if dry:
        con = conectar(solo_lectura=True)
        try:
            tracks = pendientes(con, todo)
        finally:
            con.close()
        print(f"[DRY] {len(tracks)} tracks para procesar (--todo los procesa a todos):")
        for cid, fname, _, bpm_raw in tracks:
            print(f"  [{cid}] {(bpm_raw or 0) / 100:6.2f} BPM | {(fname or '')[:60]}")
        print("\n[DRY] No se escribio nada.")
        return

    preparar(sin_backup="--sin-backup" in sys.argv)
    con = conectar(solo_lectura=False)
    try:
        tracks = pendientes(con, todo)
        print(f"Procesando {len(tracks)} tracks{' (--todo)' if todo else ' sin energia todavia'}...\n")
        fallos = procesar(con, tracks)
        integridad = con.execute("PRAGMA integrity_check(5)").fetchone()[0]
    finally:
        con.close()

    print(f"\nIntegridad DB: {integridad}")
    if fallos:
        print(f"{fallos} tema(s) fallaron y quedaron sin tocar: la proxima corrida los reintenta.")
    if integridad != "ok":
        # codigo != 0: importar.py corta aca y no archiva el Inbox
        raise SystemExit("ERROR: la base no paso el integrity_check. No abras Rekordbox: "
                         f"el backup de esta corrida esta en {config.BACKUP_FOLDER}.")
    print("\nListo. Abri Rekordbox y hace sync al pen.")


if __name__ == "__main__":
    main()
