"""Backfill de cues + energia para tracks que quedaron fuera del pipeline.

`post_import.py` elige que procesar por CARPETA (`FolderPath LIKE '%Inbox%'`),
asi que todo lo que entro a la biblioteca antes de que existiera el pipeline
nunca fue candidato. Resultado: 477 tracks (29%) invisibles para `select_set.py`,
incluida una carpeta entera llamada "Peak".

Este script elige por ESTADO: procesa lo que no tiene energia, venga de donde
venga. Es idempotente y reanudable — si se corta, volves a correrlo y sigue.

Preserva el comentario original: guarda `E:5.4 | /* 2025 / Love It */` en vez de
pisarlo. Los 8 scripts que parsean energia usan `split("|")[0]` o una regex con
numero, asi que el formato es compatible con todos.

E:1.4 Y E:? (2026-12-17)
Con `--recalcular` toma los temas con E:1.4 —el numero que inventaba la formula
cuando el cue engine no veia ni el bajo ni el drop, 150 temas— y los que quedaron
en E:?. Lee sus cues de la base; si les falta el drop (o el cue de bajo), completa
eso con la estructura medida sobre la grilla de Rekordbox (`plomo.mezcla.medir`) y
conserva lo demas, para que queden en la escala del resto de la biblioteca. Si
tampoco se puede, deja `E:?`, que todos los lectores tratan como faltante. No toca
los cues: solo el comentario.

Los temas nuevos sin energia pasan por el mismo respaldo: si el cue engine no ve
el drop, se mide antes de escribir un numero.

Uso:
    python scripts/backfill_energy.py --dry                       # que haria, sin escribir
    python scripts/backfill_energy.py --recalcular --dry          # mide los E:1.4 y muestra el antes/despues
    python scripts/backfill_energy.py --recalcular --dry --salida x.json
    python scripts/backfill_energy.py --limit 10                  # probar con pocos
    python scripts/backfill_energy.py                             # todo

Para escribir: Rekordbox cerrado (System Tray -> Quit), y el script hace backup.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo.energy import (  # noqa: E402
    Momentos,
    comentario_energia,
    energia_con_respaldo,
    energy_label,
    leer_energia,
    momentos_medidos,
)
from plomo.matching import clave  # noqa: E402

PERCIBIDA = RAIZ / "data" / "energia_percibida.json"
# E:1.4 exacto (no E:1.45) o E:? al principio del comentario
A_RECALCULAR = re.compile(r"^\s*E:\s*(?:1\.4(?![\d])|\?)")
NOMBRE_CUE = {"bass in": "bass_in_ms", "breakdown": "breakdown_ms", "drop": "drop_ms", "mix-out": "outro_ms"}


# ----------------------------------------------------------------- que se procesa


def pending(con) -> list[tuple]:
    """Tracks sin energia, ordenados por carpeta para que el log sea legible.

    `E:?` cuenta como procesado: si no, cada corrida volveria a abrir el mismo audio para
    llegar a la misma conclusion. Esos se reintentan con --recalcular."""
    return con.execute(
        """
        SELECT c.ID, c.FileNameL, c.FolderPath, c.BPM, c.Commnt
        FROM djmdContent c
        WHERE c.rb_local_deleted = 0
          AND (c.Commnt IS NULL OR c.Commnt NOT LIKE 'E:%')
        ORDER BY c.FolderPath
        """
    ).fetchall()


def a_recalcular(con) -> list[tuple]:
    """Tracks con E:1.4 o E:?, con las mismas columnas que `pending`."""
    filas = con.execute(
        """
        SELECT c.ID, c.FileNameL, c.FolderPath, c.BPM, c.Commnt
        FROM djmdContent c
        WHERE c.rb_local_deleted = 0 AND c.Commnt LIKE 'E:%'
        ORDER BY c.FolderPath
        """
    ).fetchall()
    return [f for f in filas if A_RECALCULAR.match(f[4] or "")]


def momentos_de_cues(con, cid: str) -> Momentos:
    """Los cuatro cues que mira la formula, por su nombre (el layout v9 los nombra fijo)."""
    valores: dict[str, int] = {}
    for comentario, ms in con.execute(
            "SELECT Comment, InMsec FROM djmdCue WHERE ContentID = ? AND rb_local_deleted = 0 "
            "ORDER BY InMsec", (str(cid),)):
        campo = NOMBRE_CUE.get((comentario or "").strip().lower())
        if campo and campo not in valores:
            valores[campo] = int(ms)
    return Momentos(**{c: valores.get(c) for c in NOMBRE_CUE.values()})


def build_comment(score: float, previo: str | None) -> str:
    """Antepone la energia conservando lo que hubiera antes."""
    return comentario_energia(score, previo)


# ----------------------------------------------------------------- medir


def medidor(con, cid: str, motivos: dict[str, str]) -> Callable[[], Momentos | None]:
    """La medicion sobre la grilla de Rekordbox, para llamar solo si los cues no alcanzan.

    Si no se puede medir (sin ANLZ, sin archivo, ningun compas con bombo y bajo) devuelve None
    y deja el motivo en `motivos`: un tema que queda E:? tiene que decir por que."""
    def medir() -> Momentos | None:
        from plomo import mezcla  # librosa tarda en cargar: solo si hace falta medir
        try:
            tema = mezcla._tema(con, str(cid))
            e = mezcla.medir(tema)
        except (Exception, SystemExit) as err:  # noqa: BLE001 — _tema sale con SystemExit
            motivos[str(cid)] = f"{type(err).__name__}: {err}"[:160]
            return None
        if e.breakdown is None:
            motivos[str(cid)] = "medido sin breakdown de 8 compases o mas"
        return momentos_medidos(e.bass_in, e.breakdown, e.mix_out(), tema.compases)
    return medir


# ----------------------------------------------------------------- informe


def histograma(valores: list[float | None]) -> list[str]:
    """Una linea por unidad de energia (0-1 ... 9-10) y una ultima para E:?."""
    numeros = [v for v in valores if v is not None]
    cuenta = Counter(min(int(v), 9) for v in numeros)
    tope = max([*cuenta.values(), len(valores) - len(numeros), 1])

    def barra(n: int) -> str:
        return "#" * round(40 * n / tope)

    lineas = [f"  {lo}-{lo + 1:<3} {barra(cuenta[lo]):40} {cuenta[lo]}" for lo in range(10)]
    desconocidas = len(valores) - len(numeros)
    lineas.append(f"  E:?   {barra(desconocidas):40} {desconocidas}")
    return lineas


def comparar_con_dj(resultados: list[dict], percibida: dict) -> list[dict]:
    """Los resultados que tienen energia escuchada por el DJ, con su E al lado.

    Se cruza por ContentID y, si no, por artista y titulo: los ContentID cambian cuando se
    reconstruye la biblioteca."""
    con_e = {cid: v for cid, v in percibida.items() if isinstance(v, dict) and "E" in v}
    por_clave = {clave(v.get("artist", ""), v.get("title", "")): v for v in con_e.values()}
    pares = []
    for r in resultados:
        dj = con_e.get(str(r["id"])) or por_clave.get(clave(r["artista"], r["titulo"]))
        if dj:
            pares.append({**r, "dj": float(dj["E"])})
    return pares


# ----------------------------------------------------------------- base


def abrir(solo_lectura: bool):
    import sqlcipher3
    from plomo import config
    if solo_lectura:
        # mode=ro: con otra sesion escribiendo la base, leer no la molesta
        uri = "file:///" + quote(str(config.REKORDBOX_DB_PATH).replace("\\", "/")) + "?mode=ro"
        con = sqlcipher3.connect(uri, uri=True, timeout=5)
    else:
        con = sqlcipher3.connect(str(config.REKORDBOX_DB_PATH))
    con.execute("PRAGMA key = " + repr(config.SQLCIPHER_KEY))
    return con


def antes_de_escribir(motivo: str) -> None:
    """Rekordbox cerrado y backup verificado, o no se escribe nada."""
    from plomo.rekordbox_app import esta_abierto
    if esta_abierto():
        raise SystemExit("Rekordbox esta abierto: tiene la base en memoria y pisa lo que se escriba al cerrarse. "
                         "Cerralo desde System Tray -> Quit y volve a correr.")
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "backup.py"), motivo], check=True)


def escribir_comentario(con, cid: str, texto: str, ts: str) -> None:
    # commit por tema: si se corta, lo hecho queda y la corrida siguiente no lo repite
    con.execute("UPDATE djmdContent SET Commnt=?, updated_at=? WHERE ID=?", (texto, ts, str(cid)))
    con.commit()


def _nombres(con, ids: list[str]) -> dict[str, tuple[str, str]]:
    out = {}
    for cid in ids:
        fila = con.execute("SELECT a.Name, c.Title FROM djmdContent c LEFT JOIN djmdArtist a "
                           "ON a.ID = c.ArtistID WHERE c.ID = ?", (str(cid),)).fetchone()
        out[str(cid)] = ((fila[0] or "").strip(), (fila[1] or "").strip()) if fila else ("", "")
    return out


# ----------------------------------------------------------------- modos


def recalcular(con, tracks: list[tuple], dry: bool, salida: Path | None) -> None:
    """E:1.4 y E:?: cues de la base, y si no alcanzan, la estructura medida."""
    nombres = _nombres(con, [str(t[0]) for t in tracks])
    motivos: dict[str, str] = {}
    resultados = []
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    t0 = time.time()
    for i, (cid, fname, _fpath, bpm_raw, previo) in enumerate(tracks, 1):
        cid = str(cid)
        bpm = (bpm_raw or 12200) / 100
        cues = momentos_de_cues(con, cid)
        nueva = energia_con_respaldo(bpm, cues, medidor(con, cid, motivos))
        artista, titulo = nombres[cid]
        resultados.append({"id": cid, "artista": artista, "titulo": titulo, "antes": leer_energia(previo),
                           "despues": nueva, "fuente": "cues" if not cues.incompletos() else "medida",
                           "motivo": motivos.get(cid, "") if nueva is None else ""})
        texto = comentario_energia(nueva, previo)
        etiqueta = f"E:{nueva} [{energy_label(nueva):7}]" if nueva is not None else "E:?            "
        print(f"  [{i}/{len(tracks)}] {etiqueta} {resultados[-1]['fuente']:6} | {artista[:22]} - {titulo[:40]}"
              + (f"  ({resultados[-1]['motivo']})" if resultados[-1]["motivo"] else ""), flush=True)
        if not dry:
            escribir_comentario(con, cid, texto, ts)
    print(f"\n{len(tracks)} temas en {(time.time() - t0) / 60:.1f} min")
    informe_recalculo(resultados)
    if salida:
        salida.write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nresultados en {salida}")


def informe_recalculo(resultados: list[dict]) -> None:
    print("\nANTES")
    print("\n".join(histograma([r["antes"] for r in resultados])))
    print("\nDESPUES")
    print("\n".join(histograma([r["despues"] for r in resultados])))
    motivos = Counter(r["motivo"].split(":")[0] for r in resultados if r["despues"] is None)
    for m, n in motivos.most_common():
        print(f"  E:? por {m}: {n}")
    percibida = json.loads(PERCIBIDA.read_text(encoding="utf-8")) if PERCIBIDA.exists() else {}
    pares = comparar_con_dj(resultados, percibida)
    print(f"\nCONTRA LO QUE ESCUCHO EL DJ ({PERCIBIDA.name}): {len(pares)} con su E")
    for p in pares:
        nueva = "E:?" if p["despues"] is None else f"{p['despues']:.1f}"
        print(f"  DJ {p['dj']:.1f} | antes {p['antes']} | ahora {nueva} | {p['artista'][:22]} - {p['titulo'][:40]}")


def procesar_pendientes(con, tracks: list[tuple]) -> None:
    """Los que no tienen energia: cues nuevos y energia, con el respaldo por medicion."""
    from plomo.cue_engine import analyze_track, apply_cues_v8_direct
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ok = fallo = sin_archivo = desconocidas = 0
    motivos: dict[str, str] = {}
    t0 = time.time()

    for i, (cid, fname, fpath, bpm_raw, previo) in enumerate(tracks, 1):
        nombre = (fname or str(cid))[:52]
        if not fpath or not Path(fpath).exists():
            sin_archivo += 1
            print(f"  [{i}/{len(tracks)}] SIN ARCHIVO | {nombre}")
            continue

        bpm = (bpm_raw or 12200) / 100
        try:
            cues = analyze_track(fpath, known_bpm=bpm)
        except Exception as e:  # el analisis de audio falla en archivos raros
            fallo += 1
            print(f"  [{i}/{len(tracks)}] ERROR analisis | {nombre}: {e}")
            continue

        if not cues:
            fallo += 1
            print(f"  [{i}/{len(tracks)}] sin cues | {nombre}")
            continue

        # El bajo en 0.0 es un dato que el cue engine pudo no haber visto: se pasa tal cual
        # (antes `if cues.bass_in` lo convertia en None) y `incompletos()` decide si medir.
        momentos = Momentos(
            bass_in_ms=int(cues.bass_in * 1000),
            breakdown_ms=int(cues.breakdown * 1000) if cues.breakdown is not None else None,
            drop_ms=int(cues.drop * 1000) if cues.drop is not None else None,
            outro_ms=int(cues.outro * 1000) if cues.outro else None,
        )
        try:
            n_markers = apply_cues_v8_direct(con, int(cid), cues)
            score = energia_con_respaldo(bpm, momentos, medidor(con, str(cid), motivos))
            con.execute(
                "UPDATE djmdContent SET Commnt=?, updated_at=? WHERE ID=?",
                (build_comment(score, previo), ts, str(cid)),
            )
            con.commit()  # commit por track: djmdCue ya se corrompio una vez con commits grandes
        except Exception as e:
            con.rollback()
            fallo += 1
            print(f"  [{i}/{len(tracks)}] ERROR escritura | {nombre}: {e}")
            continue

        ok += 1
        desconocidas += score is None
        conservado = " +previo" if (previo or "").strip() else ""
        etiqueta = f"E:{score} [{energy_label(score):7}]" if score is not None else f"E:? ({motivos.get(str(cid), '')})"
        print(f"  [{i}/{len(tracks)}] {etiqueta} {n_markers}m{conservado} | {nombre}")
        if ok % 10 == 0:
            transcurrido = time.time() - t0
            print(f"      ... quedan ~{(len(tracks) - i) * (transcurrido / i) / 60:.0f} min")

    print(
        f"\n=== RESUMEN ===\n"
        f"  Procesados OK:      {ok} ({desconocidas} quedaron E:?)\n"
        f"  Sin archivo:        {sin_archivo}\n"
        f"  Fallaron:           {fallo}\n"
        f"  Tiempo:             {(time.time()-t0)/60:.1f} min"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="no escribe en la DB (la abre en solo lectura)")
    ap.add_argument("--limit", type=int, default=0, help="procesar solo N tracks")
    ap.add_argument("--recalcular", action="store_true",
                    help="los E:1.4 y E:? en vez de los que no tienen energia")
    ap.add_argument("--salida", type=Path, help="con --recalcular: el antes/despues en JSON")
    args = ap.parse_args()

    # Primero se elige en solo lectura: sin nada que hacer no hay backup ni chequeo de Rekordbox
    con = abrir(solo_lectura=True)
    try:
        tracks = a_recalcular(con) if args.recalcular else pending(con)
    finally:
        con.close()
    if args.limit:
        tracks = tracks[: args.limit]
    print(f"Tracks con E:1.4 o E:?: {len(tracks)}" if args.recalcular else f"Tracks sin energia: {len(tracks)}")
    if not tracks:
        return
    if args.dry and not args.recalcular:
        car = Counter(Path(fpath or "?").parent.name for _, _, fpath, _, _ in tracks)
        for c, n in car.most_common(20):
            print(f"  {n:4d}  {c}")
        return

    if not args.dry:
        antes_de_escribir("antes_backfill_energia" + ("_recalcular" if args.recalcular else ""))
    con = abrir(solo_lectura=args.dry)
    try:
        if args.recalcular:
            recalcular(con, tracks, args.dry, args.salida)
        else:
            procesar_pendientes(con, tracks)
        if not args.dry:
            print("Integridad:", con.execute("PRAGMA integrity_check").fetchone()[0])
    finally:
        con.close()


if __name__ == "__main__":
    main()
