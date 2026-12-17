"""
Pasa sets (y su arbol) de la receta a Rekordbox en un comando, y lo lee de vuelta.

Antes eran seis comandos y un script de verificacion suelto que vivia en una carpeta
temporal (2026-12-16): backup.py -> build_set N --renombrar por set -> build_arbol
--escribir -> recuear N --receta [--con-pool] -> leer Rekordbox contra las recetas.
Ahora es uno, corta en el primer paso que falla, y la verificacion es siempre la misma.

Uso:
  python scripts/pasar_a_rekordbox.py 168 169 --arbol navidad --pool 168 --dry
  python scripts/pasar_a_rekordbox.py 168 169 --arbol navidad --pool 168
  python scripts/pasar_a_rekordbox.py 168 169 --arbol navidad --pool 168 --verificar  # solo lee

Rekordbox tiene que estar cerrado para escribir (lo chequea). La verificacion abre la
base en solo lectura, asi que se puede correr con Rekordbox abierto.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

TARGETS = RAIZ / "data" / "set_targets"
ARBOLES = RAIZ / "data" / "arboles"


def _leer(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def pasos(sets: list[str], arbol: str | None, pools: set[str], dry: bool) -> list[list[str]]:
    """Los comandos en orden. En --dry, los mismos en su version que no escribe (sin backup)."""
    py = [sys.executable]
    s = str(RAIZ / "scripts")
    out = [] if dry else [py + [f"{s}/backup.py", "antes_pasar_" + "_".join(sets)]]
    for n in sets:
        out.append(py + [f"{s}/build_set.py", n, "--renombrar"] + (["--dry"] if dry else []))
    if arbol:
        out.append(py + [f"{s}/build_arbol.py", arbol] + ([] if dry else ["--escribir"]))
    for n in sets:
        out.append(py + [f"{s}/recuear.py", n, "--receta"] + (["--con-pool"] if n in pools else [])
                   + (["--dry"] if dry else []))
    return out


def listas_esperadas(recetas: dict[str, dict], arbol: dict | None, pools: set[str]) -> list[tuple[str, list[str]]]:
    """(nombre de la lista, content_ids en orden) para cada lista que tiene que haber en Rekordbox."""
    ids = lambda tracks: [str(t["content_id"]) for t in tracks]
    out = [(r["name"], ids(r["tracks"])) for r in recetas.values()]
    for n in sorted(pools):
        pool = recetas[n].get("_pool")
        if pool and pool.get("nombre"):
            out.append((pool["nombre"], ids(pool["tracks"])))
    for rama in (arbol or {}).get("ramas", []):
        out.append((rama["lista"], ids(rama["tracks"])))
    return out


def verificar(esperadas: list[tuple[str, list[str]]]) -> int:
    """Lee Rekordbox (solo lectura) y compara. Devuelve cuantas listas no coinciden."""
    import sqlcipher3
    from plomo import config
    ruta = str(config.REKORDBOX_DB_PATH).replace("\\", "/")
    c = sqlcipher3.connect(f"file:{ruta}?mode=ro", uri=True)
    c.execute(f"PRAGMA key='{config.SQLCIPHER_KEY}'")
    mal, todos = 0, set()
    for nombre, want in esperadas:
        todos |= set(want)
        # las ramas llevan los minutos al final del nombre ("2B · 168 · Fogbows · 31 min")
        r = c.execute("SELECT ID FROM djmdPlaylist WHERE (Name=? OR Name LIKE ?) AND rb_local_deleted=0 AND Attribute=0",
                      (nombre, nombre + " · %")).fetchall()
        got = None
        if len(r) == 1:
            got = [str(x[0]) for x in c.execute(
                "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID=? AND rb_local_deleted=0 ORDER BY TrackNo",
                (r[0][0],))]
        ok = got == want
        mal += not ok
        detalle = "" if ok else f"  (listas con ese nombre: {len(r)}, temas en Rekordbox: {len(got or [])})"
        print(f"  {'ok ' if ok else 'MAL'} {len(want):>3}  {nombre}{detalle}")
    q = ",".join("?" * len(todos))
    loops = c.execute(f"SELECT COUNT(*) FROM djmdCue WHERE rb_local_deleted=0 AND OutMsec>0 AND ContentID IN ({q})",
                      list(todos)).fetchone()[0]
    sin_cues = c.execute(f"SELECT COUNT(*) FROM djmdContent c WHERE c.ID IN ({q}) AND NOT EXISTS (SELECT 1 FROM djmdCue x "
                         "WHERE x.ContentID=c.ID AND x.rb_local_deleted=0)", list(todos)).fetchone()[0]
    integridad = c.execute("PRAGMA quick_check").fetchone()[0]
    print(f"  temas: {len(todos)} | sin cues: {sin_cues} | loops: {loops} | integridad: {integridad}")
    return mal + (loops > 0) + (integridad != "ok")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="+", help="numeros de set, ej. 168 169")
    ap.add_argument("--arbol", help="nombre del arbol en data/arboles, ej. navidad")
    ap.add_argument("--pool", nargs="*", default=[], help="sets cuyo _pool tambien lleva cues y se verifica")
    ap.add_argument("--dry", action="store_true", help="corre todo en modo ensayo, no escribe")
    ap.add_argument("--verificar", action="store_true", help="solo lee Rekordbox contra las recetas")
    a = ap.parse_args()
    pools = set(a.pool)
    recetas = {n: _leer(TARGETS / f"set_{n}.json") for n in a.sets}
    arbol = _leer(ARBOLES / f"{a.arbol}.json") if a.arbol else None

    if not a.verificar:
        if not a.dry:
            from plomo import rekordbox_app
            if rekordbox_app.esta_abierto():
                sys.exit("Rekordbox esta abierto: cerralo antes de escribir (o usa --dry / --verificar).")
        for cmd in pasos(a.sets, a.arbol, pools, a.dry):
            nombre = " ".join([Path(cmd[1]).name] + cmd[2:])
            print(f"\n== {nombre}", flush=True)
            r = subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
            ultimas = [l for l in (r.stdout + r.stderr).splitlines() if l.strip() and "warn" not in l.lower()][-4:]
            print("\n".join("   " + l for l in ultimas))
            if r.returncode != 0:
                sys.exit(f"\nCORTA: '{nombre}' salio con {r.returncode}. Lo anterior ya se escribio; hay backup.")
        if a.dry:
            print("\n(dry: no se escribio nada)")
            return

    print("\n== Rekordbox contra las recetas")
    mal = verificar(listas_esperadas(recetas, arbol, pools))
    print("\nTODO IGUAL A LA RECETA" if not mal else f"\n{mal} PROBLEMAS")
    sys.exit(1 if mal else 0)


if __name__ == "__main__":
    main()
