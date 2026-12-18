"""Borra de verdad los cues y entradas de lista dados de baja, y compacta la base.

Cada vez que un script reescribe una lista o los cues de un tema, la fila vieja no se borra:
queda con rb_local_deleted=1 (una lapida). El 2026-12-17 master.db tenia 108 mil lapidas en
djmdCue contra 30 mil cues vivos, y 77 mil en djmdSongPlaylist contra 9 mil entradas vivas:
126 MB, de los que mas de la mitad no se usaba, copiados en cada backup.

Solo toca djmdCue y djmdSongPlaylist, y solo las filas con rb_local_deleted=1. Las bajas de
djmdContent y djmdPlaylist quedan (son pocas y otras tablas las pueden nombrar). Hacerlo con el
pen recien sincronizado: el Sync Manager usa las lapidas nuevas para saber que sacar del pen.

Uso:
  python scripts/purgar_borrados.py          # cuenta, no toca nada (solo lectura)
  python scripts/purgar_borrados.py --si     # Rekordbox cerrado: backup, borra, VACUUM, verifica

Con --si: corta si Rekordbox esta abierto o quedan menos de 5 GB; hace un backup verificado
(backup.py); borra en una transaccion que se deshace si cambia algo vivo; vacia el -wal,
compacta en el lugar (VACUUM, sin copiar archivos encima de la base) y verifica integridad y
cuentas. Si algo da mal despues de borrar, dice como volver al backup.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import sqlcipher3  # noqa: E402

from plomo import config  # noqa: E402

TABLAS = ("djmdCue", "djmdSongPlaylist")
VIVAS = ("djmdContent", "djmdPlaylist", "djmdSongPlaylist", "djmdCue")
MOTIVO_BACKUP = "antes_purgar_borrados"


def conectar(solo_lectura: bool):
    ruta = str(config.REKORDBOX_DB_PATH)
    if solo_lectura:
        con = sqlcipher3.connect(f"file:{ruta.replace(chr(92), '/')}?mode=ro", uri=True)
    else:
        # autocommit: las transacciones las abre y cierra purgar(), y VACUUM no corre adentro de una
        con = sqlcipher3.connect(ruta, isolation_level=None)
    con.execute(f"PRAGMA key='{config.SQLCIPHER_KEY}'")
    return con


def vivas(con) -> dict[str, int]:
    return {t: con.execute(f"SELECT COUNT(*) FROM {t} WHERE rb_local_deleted=0").fetchone()[0] for t in VIVAS}


def lapidas(con) -> dict[str, int]:
    return {t: con.execute(f"SELECT COUNT(*) FROM {t} WHERE rb_local_deleted=1").fetchone()[0] for t in TABLAS}


def disparadores(con) -> list[str]:
    """Triggers sobre las tablas a purgar: si los hay no se sabe que harian al borrar, y se corta."""
    marcas = ",".join("?" * len(TABLAS))
    return [r[0] for r in con.execute(
        f"SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name IN ({marcas})", TABLAS)]


def megas() -> float:
    return sum(p.stat().st_size for p in (Path(str(config.REKORDBOX_DB_PATH) + s) for s in ("", "-wal"))
               if p.exists()) / 1e6


def preparar() -> None:
    """Rekordbox cerrado, lugar en disco y backup verificado; si algo falta, no se toca la base."""
    from plomo.rekordbox_app import esta_abierto
    from plomo.rekordbox_db import PocoEspacioError, exigir_espacio
    if esta_abierto():
        sys.exit("ERROR: Rekordbox esta abierto. Cerralo y volve a correr.")
    try:
        exigir_espacio([config.REKORDBOX_DB_PATH.parent, config.BACKUP_FOLDER])
    except PocoEspacioError as err:
        sys.exit(f"ERROR: {err}")
    r = subprocess.run([sys.executable, str(Path(__file__).parent / "backup.py"), MOTIVO_BACKUP])
    if r.returncode != 0:
        sys.exit("ERROR: el backup fallo (ver arriba): no se toca nada.")


def purgar(con, antes: dict[str, int]) -> dict[str, int]:
    """Borra las lapidas en una transaccion; si cambia alguna cuenta viva, la deshace."""
    borradas = {}
    con.execute("BEGIN IMMEDIATE")
    try:
        for t in TABLAS:
            borradas[t] = con.execute(f"DELETE FROM {t} WHERE rb_local_deleted=1").rowcount
        despues = vivas(con)
        if despues != antes:
            raise RuntimeError(f"cambiaron filas vivas: antes {antes}, despues {despues}")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return borradas


def compactar(con) -> str:
    """Vacia el -wal en la base y compacta en el lugar. Devuelve el integrity_check."""
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.execute("VACUUM")
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return con.execute("PRAGMA integrity_check").fetchone()[0]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--si", action="store_true", help="borrar de verdad (sin esto solo cuenta)")
    a = ap.parse_args()

    con = conectar(solo_lectura=True)
    try:
        antes, lap, trig = vivas(con), lapidas(con), disparadores(con)
    finally:
        con.close()
    print(f"base: {megas():.1f} MB")
    for t in TABLAS:
        print(f"  {t}: {lap[t]} dadas de baja, {antes[t]} vivas")
    if trig:
        sys.exit(f"CORTA: hay triggers sobre {TABLAS}: {trig}. No se sabe que harian al borrar.")
    if not a.si:
        print("\n[solo cuenta] para borrarlas: --si, con Rekordbox cerrado")
        return
    if not any(lap.values()):
        print("no hay nada que purgar")
        return

    preparar()
    con = conectar(solo_lectura=False)
    try:
        borradas = purgar(con, antes)
        print(f"\nborradas: {borradas}")
        integridad = compactar(con)
        final = vivas(con)
    finally:
        con.close()
    bien = integridad == "ok" and final == antes
    print(f"integridad: {integridad} | vivas iguales: {final == antes} | base: {megas():.1f} MB")
    if not bien:
        from plomo.rekordbox_db import instrucciones_restaurar
        print(f"\nALGO NO DIO: {final} contra {antes}.")
        print(instrucciones_restaurar(config.REKORDBOX_DB_PATH, None))
        print(f"El backup de esta corrida es el '{MOTIVO_BACKUP}' mas nuevo de {config.BACKUP_FOLDER}.")
        sys.exit(1)
    print("listo")


if __name__ == "__main__":
    main()
