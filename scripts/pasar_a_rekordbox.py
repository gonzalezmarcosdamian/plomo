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

Antes de escribir (y en --dry) corta si algun content_id de las recetas o del arbol no es
numerico (un muzpa: sin importar) o no esta en Rekordbox, y si quedan menos de 5 GB libres.
Hace UN backup verificado y les pasa --sin-backup a los pasos: antes cada uno hacia el suyo,
~500 MB por corrida con el disco al 96% (2026-12-17).

Antes de escribir (y en --dry) corre scripts/revisar_set.py con los mismos sets, arbol y pool: pases
sin escuchar, textos viejos y la bitacora contra la receta. Si encuentra algo, corta con el informe;
`--forzar` sigue igual, y es para cuando lo pide el DJ (2026-12-18).
"""
import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

TARGETS = RAIZ / "data" / "set_targets"
ARBOLES = RAIZ / "data" / "arboles"


def _leer(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def pasos(sets: list[str], arbol: str | None, pools: set[str], dry: bool) -> list[list[str]]:
    """Los comandos en orden. En --dry, los mismos en su version que no escribe (sin backup).

    Escribiendo, el backup va primero y es el unico: los demas pasos llevan --sin-backup.
    """
    py = [sys.executable]
    s = str(RAIZ / "scripts")
    modo = ["--dry"] if dry else ["--sin-backup"]
    out = [] if dry else [py + [f"{s}/backup.py", "antes_pasar_" + "_".join(sets)]]
    for n in sets:
        out.append(py + [f"{s}/build_set.py", n, "--renombrar"] + modo)
    if arbol:
        out.append(py + [f"{s}/build_arbol.py", arbol] + ([] if dry else ["--escribir", "--sin-backup"]))
    # un solo recueo con todos los sets: los temas compartidos se miden y se escriben una vez
    con_pool = [n for n in sets if n in pools]
    out.append(py + [f"{s}/recuear.py", *sets, "--receta"] + (["--pool", *con_pool] if con_pool else []) + modo)
    return out


# Lo que los scripts imprimen cuando algo no salio como la receta. Son las marcas de cada uno y no
# un "warn" cualquiera: librosa avisa por cada tema que lee y eso tapaba todo (por eso antes se
# escondia toda linea con "warn", y con ella el "[warn] content_id ... no encontrado" de build_set).
AVISO = re.compile(r"\[warn\]|\[div\]|\bERROR\b|\bOJO\b|NO SE PUDO|no estan en Rekordbox|no se toca|\bFALLA\b"
                   r"|se renombra")


def _elegir(texto: str, ultimas: int) -> list[str]:
    lineas = [l for l in texto.splitlines() if l.strip()]
    cola = set(range(max(0, len(lineas) - ultimas), len(lineas)))
    return [l for i, l in enumerate(lineas) if i in cola or AVISO.search(l)]


def resumen(stdout: str, stderr: str = "", ultimas: int = 4, fallo: bool = False) -> list[str]:
    """Las lineas de un paso que se muestran, en el orden en que salieron.

    De stdout, los avisos y las ultimas. De stderr, los avisos, y las ultimas solo si el paso
    fallo (el traceback o el sys.exit): en una corrida sana el final de stderr son los
    DeprecationWarning de audioread, que tapaban el final de stdout.
    """
    return _elegir(stdout, ultimas) + _elegir(stderr, ultimas if fallo else 0)


def _por_lista(esperadas: list[tuple[str, list[str]]], arbol: dict | None) -> list[tuple[str, str]]:
    """(lista, content_id) de todo lo que se va a escribir, puentes del arbol incluidos."""
    pares = [(nombre, str(i)) for nombre, ids in esperadas for i in ids]
    for p in (arbol or {}).get("puentes", []):
        nombre = f"puente {p.get('sale_titulo', '?')} > {p.get('entra_titulo', '?')}"
        pares += [(nombre, str(p["sale"])), (nombre, str(p["entra"]))]
    return list(dict.fromkeys(pares))


def ids_sin_importar(esperadas: list[tuple[str, list[str]]], arbol: dict | None) -> list[tuple[str, str]]:
    """Los content_id que no son numericos: un muzpa:NNN que todavia no se cambio por el id real.

    Mira solo los content_id. El control de antes era un grep de "muzpa:" sobre el JSON entero y
    daba positivo por el texto de `_nota` aunque todos los ids fueran reales.
    """
    return [(lista, i) for lista, i in _por_lista(esperadas, arbol) if not i.isdigit()]


def faltan_en_rekordbox(con, esperadas: list[tuple[str, list[str]]], arbol: dict | None) -> list[tuple[str, str]]:
    """Los content_id numericos que no estan vivos en djmdContent (borrados o reasignados)."""
    pares = [(lista, i) for lista, i in _por_lista(esperadas, arbol) if i.isdigit()]
    unicos = sorted({i for _, i in pares})
    vivos = set()
    for k in range(0, len(unicos), 500):           # el limite de variables de SQLite
        tanda = unicos[k:k + 500]
        vivos |= {str(r[0]) for r in con.execute(
            f"SELECT ID FROM djmdContent WHERE rb_local_deleted=0 AND ID IN ({','.join('?' * len(tanda))})", tanda)}
    return [(lista, i) for lista, i in pares if i not in vivos]


def _abrir_ro():
    import sqlcipher3
    from plomo import config
    ruta = str(config.REKORDBOX_DB_PATH).replace("\\", "/")
    c = sqlcipher3.connect(f"file:{ruta}?mode=ro", uri=True)
    c.execute(f"PRAGMA key='{config.SQLCIPHER_KEY}'")
    return c


def chequear_ids(esperadas: list[tuple[str, list[str]]], arbol: dict | None) -> list[str]:
    """Los problemas de ids que impiden escribir, ya redactados. Lee la base en solo lectura."""
    problemas = [f"{lista}: {i} no esta importado (cambiarlo por el ContentID real)"
                 for lista, i in ids_sin_importar(esperadas, arbol)]
    c = _abrir_ro()
    try:
        problemas += [f"{lista}: {i} no esta en Rekordbox (borrado o reasignado)"
                      for lista, i in faltan_en_rekordbox(c, esperadas, arbol)]
    finally:
        c.close()
    return problemas


def comando_revisar(sets: list[str], arbol: str | None, pools: set[str]) -> list[str]:
    """revisar_set con los mismos sets, arbol y pool. Sin ids: este script ya los chequeo."""
    cmd = [sys.executable, str(RAIZ / "scripts" / "revisar_set.py"), *sets]
    if arbol:
        cmd += ["--arbol", arbol]
    if pools:
        cmd += ["--pool", *sorted(pools)]
    return cmd + ["--sin-ids"]


def correr_revisar(sets: list[str], arbol: str | None, pools: set[str], forzar: bool) -> None:
    """Corre el control mecanico y corta si encontro algo, salvo --forzar."""
    print("\n== revisar_set (pases sin escuchar, textos viejos, bitacora)", flush=True)
    r = subprocess.run(comando_revisar(sets, arbol, pools), cwd=RAIZ, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(r.stdout.rstrip())
    if r.returncode == 0:
        return
    if forzar:
        print("\n--forzar: sigue igual, con lo de arriba sin arreglar (lo pidio el DJ).")
        return
    errores = "\n".join(_elegir(r.stderr, 6)) if r.returncode != 1 else ""
    sys.exit(f"\nCORTA antes de escribir: revisar_set salio con {r.returncode}. Arreglar lo de arriba, "
             f"o --forzar si el DJ pide seguir igual.{chr(10) + errores if errores else ''}")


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


@dataclass(frozen=True)
class Lista:
    """Una lista esperada contra lo que hay en Rekordbox."""
    nombre: str
    esperados: list[str]
    hay: list[str] | None           # los temas en Rekordbox; None si no se encontro una sola lista
    candidatas: int                 # cuantas listas se encontraron
    otro_nombre: str | None = None  # la misma lista con el nombre viejo

    @property
    def ok(self) -> bool:
        return self.hay == self.esperados and self.otro_nombre is None

    def linea(self) -> str:
        if self.ok:
            detalle = ""
        elif self.otro_nombre and self.hay == self.esperados:
            detalle = f"  (temas iguales; en Rekordbox se llama {self.otro_nombre!r}: se renombra en la proxima pasada)"
        else:
            detalle = (f"  (listas con ese nombre: {self.candidatas}, temas en Rekordbox: {len(self.hay or [])}"
                       + (f", con el nombre {self.otro_nombre!r}" if self.otro_nombre else "") + ")")
        return f"  {'ok ' if self.ok else 'MAL'} {len(self.esperados):>3}  {self.nombre}{detalle}"


def _parecidas(nombre: str) -> str:
    """Donde buscar la misma lista con otro nombre: un set por su numero ("168.%"); una rama por su
    clave y lo que sigue, que hasta el 2026-12-18 llevaba los minutos al final ("2B · 168 · %")."""
    m = re.match(r"(\d+)\.\s", nombre)
    return f"{m.group(1)}.%" if m else nombre + " · %"


def lista_en_rekordbox(c, nombre: str, esperados: list[str]) -> Lista:
    """La lista por su nombre exacto; si no esta, la misma con otro nombre (un rename pendiente)."""
    q = "SELECT ID, Name FROM djmdPlaylist WHERE {} AND rb_local_deleted=0 AND Attribute=0"
    filas = c.execute(q.format("Name=?"), (nombre,)).fetchall()
    otro = None
    if not filas:
        filas = c.execute(q.format("Name LIKE ?"), (_parecidas(nombre),)).fetchall()
        otro = filas[0][1] if len(filas) == 1 else None
    hay = None
    if len(filas) == 1:
        hay = [str(x[0]) for x in c.execute(
            "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID=? AND rb_local_deleted=0 ORDER BY TrackNo",
            (filas[0][0],))]
    return Lista(nombre, list(esperados), hay, len(filas), otro)


def comparar(c, esperadas: list[tuple[str, list[str]]]) -> tuple[list[Lista], dict[str, object]]:
    """Cada lista esperada contra Rekordbox, y de todos sus temas: sin cues, loops e integridad."""
    listas = [lista_en_rekordbox(c, nombre, want) for nombre, want in esperadas]
    todos = sorted({i for _, want in esperadas for i in want})
    q = ",".join("?" * len(todos))
    loops = c.execute(f"SELECT COUNT(*) FROM djmdCue WHERE rb_local_deleted=0 AND OutMsec>0 AND ContentID IN ({q})",
                      todos).fetchone()[0]
    sin_cues = c.execute(f"SELECT COUNT(*) FROM djmdContent c WHERE c.ID IN ({q}) AND NOT EXISTS (SELECT 1 FROM djmdCue x "
                         "WHERE x.ContentID=c.ID AND x.rb_local_deleted=0)", todos).fetchone()[0]
    return listas, {"temas": len(todos), "sin_cues": sin_cues, "loops": loops,
                    "integridad": c.execute("PRAGMA quick_check").fetchone()[0]}


def verificar(esperadas: list[tuple[str, list[str]]]) -> int:
    """Lee Rekordbox (solo lectura) y compara. Devuelve cuantos problemas hay.

    Una lista con el nombre viejo cuenta como problema aunque tenga los temas bien: despues de
    escribir tiene que llamarse como la receta.
    """
    c = _abrir_ro()
    try:
        listas, total = comparar(c, esperadas)
    finally:
        c.close()
    for x in listas:
        print(x.linea())
    print(f"  temas: {total['temas']} | sin cues: {total['sin_cues']} | loops: {total['loops']} "
          f"| integridad: {total['integridad']}")
    return sum(not x.ok for x in listas) + (total["loops"] > 0) + (total["integridad"] != "ok")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="+", help="numeros de set, ej. 168 169")
    ap.add_argument("--arbol", help="nombre del arbol en data/arboles, ej. navidad")
    ap.add_argument("--pool", nargs="*", default=[], help="sets cuyo _pool tambien lleva cues y se verifica")
    ap.add_argument("--dry", action="store_true", help="corre todo en modo ensayo, no escribe")
    ap.add_argument("--verificar", action="store_true", help="solo lee Rekordbox contra las recetas")
    ap.add_argument("--forzar", action="store_true",
                    help="sigue aunque revisar_set encuentre algo (solo si lo pide el DJ)")
    a = ap.parse_args()
    pools = set(a.pool)
    recetas = {n: _leer(TARGETS / f"set_{n}.json") for n in a.sets}
    arbol = _leer(ARBOLES / f"{a.arbol}.json") if a.arbol else None

    esperadas = listas_esperadas(recetas, arbol, pools)
    if not a.verificar:
        problemas = chequear_ids(esperadas, arbol)
        if problemas:
            sys.exit("CORTA antes de escribir, hay ids que no sirven:\n  " + "\n  ".join(problemas))
        correr_revisar(a.sets, a.arbol, pools, a.forzar)
        if not a.dry:
            from plomo import config, rekordbox_app
            from plomo.rekordbox_db import PocoEspacioError, exigir_espacio
            if rekordbox_app.esta_abierto():
                sys.exit("Rekordbox esta abierto: cerralo antes de escribir (o usa --dry / --verificar).")
            try:
                exigir_espacio([config.REKORDBOX_DB_PATH.parent, config.BACKUP_FOLDER])
            except PocoEspacioError as err:
                sys.exit(f"CORTA: {err}")
        for cmd in pasos(a.sets, a.arbol, pools, a.dry):
            nombre = " ".join([Path(cmd[1]).name] + cmd[2:])
            print(f"\n== {nombre}", flush=True)
            r = subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
            print("\n".join("   " + l for l in resumen(r.stdout, r.stderr, fallo=r.returncode != 0)))
            if r.returncode != 0:
                hay_backup = "" if a.dry or nombre.startswith("backup.py") else " Lo anterior ya se escribio; hay backup."
                sys.exit(f"\nCORTA: '{nombre}' salio con {r.returncode}.{hay_backup}")
        if a.dry:
            print("\n(dry: no se escribio nada)")
            return

    print("\n== Rekordbox contra las recetas")
    mal = verificar(esperadas)
    print("\nTODO IGUAL A LA RECETA" if not mal else f"\n{mal} PROBLEMAS")
    sys.exit(1 if mal else 0)


if __name__ == "__main__":
    main()
