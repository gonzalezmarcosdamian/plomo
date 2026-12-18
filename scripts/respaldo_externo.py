"""Respaldo a un disco externo de todo lo que NO esta en GitHub, copiado con robocopy y verificado leyendo de vuelta.

Por que existe. Desde que OneDrive dejo de subir sin avisar (2026-09-21) la biblioteca, Rekordbox y lo pesado de
plomo no tenian ninguna copia. El 2026-11-30 el DJ enchufo un disco de 3 TB (D:) y pidio "hace segun la
recomendacion de expertos". La recomendacion es la regla 3-2-1 (tres copias, dos medios, una fuera de la PC), y de
ahi salen las decisiones de este script:

- COPIA, no mueve: si se moviera, el disco externo (viejo) quedaria como unica copia. Liberar C: es otra decision.
- NUNCA borra en el destino (sin /MIR ni /PURGE): lo que se borra en la PC sigue en el respaldo.
- VERIFICA leyendo de vuelta cada archivo y comparando el hash. Un respaldo que falla callado es peor que ninguno
  (la leccion de OneDrive). Leer de vuelta es tambien la prueba practica del disco: el SMART de una caja USB no se
  lee sin administrador.
- MANIFIESTO con tamano y hash de cada archivo, en el disco: la proxima vez se puede detectar un archivo que el disco
  degrado (bit rot) sin tener la PC al lado.
- AFUERA lo regenerable (.venv, caches) y los SECRETOS (.env, claves): no van en texto plano a un disco que se lleva.
  Las Vistas tampoco: son hardlinks de la biblioteca y robocopy las copiaria como 51 GB repetidos.

    python scripts/respaldo_externo.py                       # copia y verifica todo en "D:\\Respaldo PC"
    python scripts/respaldo_externo.py --fuentes musica,rekordbox
    python scripts/respaldo_externo.py --solo-verificar      # vuelve a leer el disco contra la PC
    python scripts/respaldo_externo.py --marcar-disco        # la primera vez: deja el testigo en el Toshiba

SOLO EN EL DISCO DE RESPALDO (2026-12-18). El pen de Rekordbox tambien monta como D:, asi que con el
pen enchufado el destino por defecto "D:\\Respaldo PC" caia en el pen. Corta si el disco tiene la carpeta
PIONEER (un pen exportado) y exige en la raiz el testigo RESPALDO_PC_TESTIGO.txt, que solo tiene el
Toshiba. La primera vez se crea con --marcar-disco, y solo si el disco mide mas de 2 TB (el Toshiba es
de 3; un pen, de decenas o cientos de GB).

Rekordbox tiene que estar CERRADO al copiar su carpeta: master.db abierto con WAL pendiente se copia a medias.
Despues de respaldar, desenchufar el disco: enchufado todo el tiempo comparte los riesgos de la PC (un pico de
tension, un ransomware) y deja de ser "otro medio".
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import gzip
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
HOME = Path.home()

CARPETAS_FUERA = [".venv", "__pycache__", "node_modules", ".pytest_cache", "_cache", "Live Recordings"]
# Las Vistas van por RUTA completa: por nombre, robocopy (que no distingue mayusculas) se salteaba tambien
# .claude/skills/vistas y la verificacion la daba por faltante (2026-11-30).
RUTAS_FUERA = [HOME / "Music" / "Vistas"]
ARCHIVOS_FUERA = [".env", ".env.*", "*.pem", "*.key", "desktop.ini", "Thumbs.db"]
FUENTES = {
    "musica": HOME / "Documents" / "Music",                 # la biblioteca: lo que Rekordbox apunta
    "rekordbox": HOME / "AppData" / "Roaming" / "Pioneer",  # master.db, analisis, cues
    "music_usuario": HOME / "Music",                        # fuera de biblioteca, ParaAmiga, copias viejas
    "plomo": RAIZ,                                          # el repo con su historia + postproduction (no en git)
    "ableton": HOME / "Documents" / "Ableton",              # User Library y los Remote Scripts
    "escritorio": HOME / "Desktop",
    "imagenes": HOME / "Pictures",
    "videos": HOME / "Videos",
}
BLOQUE = 1 << 20
TESTIGO = "RESPALDO_PC_TESTIGO.txt"      # en la raiz del Toshiba: lo que lo distingue del pen
MINIMO_DISCO = 2 * 10 ** 12              # 2 TB: el Toshiba mide 3; un pen, decenas o cientos de GB
TEXTO_TESTIGO = ("Este es el disco de respaldo de la PC (Toshiba 3 TB).\n"
                 "scripts/respaldo_externo.py (plomo) busca este archivo antes de copiar: sin el no respalda aca.\n"
                 "No borrarlo. Creado el {fecha} por --marcar-disco.\n")


def raiz_de(destino: Path) -> Path:
    return Path(destino.resolve().anchor)


def problema_del_disco(raiz: Path) -> str | None:
    """Por que ese disco no es el de respaldo, o None si lo es."""
    if not raiz.exists():
        return f"no hay ningun disco en {raiz}: enchufar el Toshiba"
    if (raiz / "PIONEER").exists():
        return f"{raiz} es un pen de Rekordbox (tiene la carpeta PIONEER), no el disco de respaldo"
    if not (raiz / TESTIGO).exists():
        return (f"{raiz} no tiene el testigo {TESTIGO} en la raiz. Si es el Toshiba de 3 TB, correr una vez "
                "con --marcar-disco (lo crea solo si el disco mide mas de 2 TB)")
    return None


def marcar_disco(raiz: Path, total: int | None = None) -> str:
    """Crea el testigo en la raiz si el disco mide mas de MINIMO_DISCO y no es un pen. Devuelve que hizo."""
    if (raiz / "PIONEER").exists():
        sys.exit(f"  {raiz} es un pen de Rekordbox (tiene PIONEER): no se marca")
    if (raiz / TESTIGO).exists():
        return f"{raiz / TESTIGO} ya estaba"
    total = shutil.disk_usage(raiz).total if total is None else total
    if total <= MINIMO_DISCO:
        sys.exit(f"  {raiz} mide {total / 1e12:.2f} TB: el disco de respaldo mide mas de 2 TB. No se marca.")
    (raiz / TESTIGO).write_text(TEXTO_TESTIGO.format(fecha=dt.date.today().isoformat()), encoding="utf-8")
    if not (raiz / TESTIGO).exists():
        sys.exit(f"  no se pudo crear {raiz / TESTIGO}")
    return f"testigo creado en {raiz / TESTIGO} ({total / 1e12:.2f} TB)"


def destino_valido(destino: Path, raiz: Path | None = None, marcar: bool = False) -> None:
    """Ni en C: (no es otro medio) ni en OneDrive (dejo de subir callado), ni en el pen: solo en el
    disco que tiene el testigo. `raiz` es la del disco (por defecto, la de `destino`)."""
    texto = str(destino.resolve()).lower()
    if texto.startswith("c:") or "onedrive" in texto:
        sys.exit(f"  destino {destino} no sirve: tiene que ser un disco externo, no C: ni OneDrive")
    raiz = raiz or raiz_de(destino)
    if marcar and raiz.exists():
        print(f"  {marcar_disco(raiz)}")
    problema = problema_del_disco(raiz)
    if problema:
        sys.exit(f"  destino {destino} no sirve: {problema}")


def queda_afuera(nombre: str) -> bool:
    return any(fnmatch.fnmatch(nombre, p) for p in ARCHIVOS_FUERA)


def archivos(fuente: Path) -> list[Path]:
    """Los archivos que se respaldan, relativos a la fuente, con las mismas exclusiones que robocopy. Sin seguir
    junctions ni symlinks (AppData tiene junctions que vuelven sobre si mismas)."""
    fuera = []
    for raiz, dirs, nombres in os.walk(fuente, followlinks=False):
        fuera_nombres = {c.lower() for c in CARPETAS_FUERA}
        fuera_rutas = {str(r).lower() for r in RUTAS_FUERA}
        dirs[:] = [d for d in dirs if d.lower() not in fuera_nombres
                   and os.path.join(raiz, d).lower() not in fuera_rutas
                   and not os.path.islink(os.path.join(raiz, d)) and not _es_junction(os.path.join(raiz, d))]
        for n in nombres:
            p = Path(raiz) / n
            if not queda_afuera(n) and not p.is_symlink():
                fuera.append(p.relative_to(fuente))
    return sorted(fuera)


def _es_junction(ruta: str) -> bool:
    try:
        return bool(os.lstat(ruta).st_file_attributes & 0x400)   # FILE_ATTRIBUTE_REPARSE_POINT
    except (OSError, AttributeError):
        return False


def copiar(fuente: Path, destino: Path, log: Path) -> int:
    """robocopy sin borrar nada en el destino. Devuelve su codigo: 0-7 es exito, 8 o mas es falla."""
    cmd = ["robocopy", str(fuente), str(destino), "/E", "/COPY:DAT", "/DCOPY:T", "/XJ", "/R:1", "/W:1", "/MT:4",
           "/NP", "/NDL", "/NFL", f"/UNILOG+:{log}", "/XD", *CARPETAS_FUERA, *map(str, RUTAS_FUERA),
           "/XF", *ARCHIVOS_FUERA]
    return subprocess.run(cmd, capture_output=True).returncode


def huella(ruta: Path) -> str:
    h = hashlib.blake2b(digest_size=16)
    with open(ruta, "rb") as f:
        while bloque := f.read(BLOQUE):
            h.update(bloque)
    return h.hexdigest()


def verificar(fuente: Path, destino: Path, desde: float | None = None) -> dict:
    """Cada archivo de la fuente tiene que estar en el destino con el mismo tamano y el mismo hash. Los que la PC
    cambio despues de `desde` (el arranque de la copia) se informan aparte: no son una falla del disco."""
    faltan, distintos, cambiaron, filas, total = [], [], [], [], 0
    for rel in archivos(fuente):
        a, b = fuente / rel, destino / rel
        try:
            st = a.stat()
        except OSError:
            continue                                     # se borro mientras se verificaba
        if not b.exists():
            (cambiaron if desde and st.st_mtime > desde else faltan).append(str(rel))
            continue
        ha = huella(a)
        if b.stat().st_size != st.st_size or huella(b) != ha:
            (cambiaron if desde and st.st_mtime > desde else distintos).append(str(rel))
            continue
        filas.append(f"{rel.as_posix()}\t{st.st_size}\t{ha}")
        total += st.st_size
    return {"ok": len(filas), "bytes": total, "faltan": faltan, "distintos": distintos, "cambiaron": cambiaron,
            "filas": filas}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--destino", type=Path, default=Path(r"D:\Respaldo PC"))
    ap.add_argument("--fuentes", help="coma: " + ",".join(FUENTES))
    ap.add_argument("--solo-verificar", action="store_true")
    ap.add_argument("--marcar-disco", action="store_true",
                    help=f"crea {TESTIGO} en la raiz del destino si el disco mide mas de 2 TB (la primera vez)")
    a = ap.parse_args()
    destino_valido(a.destino, marcar=a.marcar_disco)
    elegidas = a.fuentes.split(",") if a.fuentes else list(FUENTES)
    a.destino.mkdir(parents=True, exist_ok=True)
    fecha = dt.datetime.now().strftime("%Y%m%d_%H%M")
    resumen, malo = [], False
    for nombre in elegidas:
        fuente, dst = FUENTES[nombre], a.destino / nombre
        if not fuente.exists():
            print(f"  {nombre}: no existe {fuente}, sigo")
            continue
        inicio = dt.datetime.now().timestamp()
        if not a.solo_verificar:
            codigo = copiar(fuente, dst, a.destino / f"robocopy_{fecha}.log")
            print(f"  {nombre}: robocopy {codigo}", flush=True)
            malo |= codigo >= 8
        v = verificar(fuente, dst, None if a.solo_verificar else inicio)
        with gzip.open(a.destino / f"manifiesto_{nombre}_{fecha}.tsv.gz", "wt", encoding="utf-8") as f:
            f.write("\n".join(v["filas"]))
        linea = (f"  {nombre}: {v['ok']} archivos verificados ({v['bytes'] / 1e9:.1f} GB), faltan {len(v['faltan'])}, "
                 f"distintos {len(v['distintos'])}, cambiaron durante la copia {len(v['cambiaron'])}")
        print(linea, flush=True)
        for r in (v["faltan"] + v["distintos"])[:10]:
            print(f"      ! {r}")
        resumen.append(linea)
        malo |= bool(v["faltan"] or v["distintos"])
    (a.destino / f"respaldo_{fecha}.txt").write_text("\n".join(resumen) + "\n", encoding="utf-8")
    sys.exit(1 if malo else 0)


if __name__ == "__main__":
    main()
