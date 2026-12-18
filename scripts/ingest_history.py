"""Convierte el historial de Rekordbox en un corpus de sets REALMENTE tocados.

Es el corpus que le faltaba al proyecto y estaba adentro de la casa.
`djmdHistory` / `djmdSongHistory` guardan que se puso y en que orden, con la key y
el BPM que Rekordbox ya calculo. Nada de eso hay que matchear contra nada: sale de
la misma tabla que el resto de la biblioteca.

Por que importa mas que los `set_targets`: los sets armados los produjo
`select_set.py`, que impone las reglas como restriccion dura. Medir las reglas
contra ellos es circular — siempre dan 100% de cumplimiento. Lo tocado, en
cambio, es donde Gonzalo se desvio del plan arriba del escenario. Ahi si hay
informacion.

Dos clases de historia, y se juzgan distinto:

- REKORDBOX: la grabo Rekordbox mientras se tocaba, con la hora de cada tema. El
  filtro separa una sesion de un browsing por el hueco entre temas (cargar decks
  en casa deja segundos; tocar, de cuatro a ocho minutos) y parte la sesion donde
  hay una pausa larga.
- CDJ: Rekordbox la importa del pen al abrirse ("HISTORY AAAA-MM-DD (n)") y le pone
  a todas las filas la hora de la importacion: en las 70 que habia el 2026-12-18,
  todas sus filas caian dentro de 0.3 s (la historia real mas corta dura 283 s). El
  orden (TrackNo) es el del CDJ; las horas no existen. Hasta el 2026-12-18 el filtro
  las descartaba como "dura 0 min", y por eso data/tocados se quedo en el
  2026-09-04 con 25 tandas mientras djmdHistory tenia 71 de 5+ temas.

Solo lectura de master.db (mode=ro).

Uso:
    python scripts/ingest_history.py --dry
    python scripts/ingest_history.py
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

RAIZ = Path(__file__).resolve().parent.parent
DEST = RAIZ / "data" / "tocados"

# Una tanda es 4 transiciones o mas: el mismo piso que plomo.juez_pros y que la
# evidencia de las reglas ("71 tandas de 5+ temas"). Antes eran 8 para una sesion
# entera y 5 para un tramo de una sesion partida; con 8 se perdian tandas reales.
MIN_TRACKS = 5
MIN_DURACION_MIN = 25          # 5 temas a 6-7 min cada uno; solo si hay horas reales
MIN_HUECO_MEDIANO_MIN = 2.0    # debajo de esto nadie escucho nada: es carga de decks
MAX_HUECO_MEDIANO_MIN = 20.0   # una pausa mas larga parte la sesion en dos tandas
EN_BLOQUE_MAX_SEG = 5.0        # todas las filas en menos de esto: importada del CDJ
FECHA_EN_NOMBRE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _cargar() -> dict[int, dict]:
    import sqlcipher3
    from plomo import config
    ruta = str(config.REKORDBOX_DB_PATH).replace("\\", "/")
    con = sqlcipher3.connect(f"file:{ruta}?mode=ro", uri=True)
    try:
        con.execute("PRAGMA key = " + repr(config.SQLCIPHER_KEY))
        con.execute("PRAGMA cipher_compatibility=4")
        sesiones: dict[int, dict] = {}
        for hid, nombre in con.execute(
                "SELECT ID, Name FROM djmdHistory WHERE rb_local_deleted=0"):
            filas = con.execute(
                """SELECT s.TrackNo, s.created_at, a.Name, c.Title, k.ScaleName,
                          c.BPM/100.0, c.Commnt, l.Name
                   FROM djmdSongHistory s
                   LEFT JOIN djmdContent c ON c.ID = s.ContentID
                   LEFT JOIN djmdArtist  a ON a.ID = c.ArtistID
                   LEFT JOIN djmdKey     k ON k.ID = c.KeyID
                   LEFT JOIN djmdLabel   l ON l.ID = c.LabelID
                   WHERE s.HistoryID = ? AND s.rb_local_deleted = 0
                   ORDER BY s.TrackNo""", (hid,)).fetchall()
            if filas:
                sesiones[hid] = {"nombre": nombre, "filas": filas}
    finally:
        con.close()
    return sesiones


def energia(comentario: str | None) -> float | None:
    """El numero de `E:x.x`. `E:?` (no se pudo medir) es faltante, no cero."""
    txt = comentario or ""
    if not txt.startswith("E:"):
        return None
    try:
        return float(txt[2:].split()[0].split("|")[0])
    except (ValueError, IndexError):
        return None


def _horas(filas: list) -> list[datetime]:
    out = []
    for f in filas:
        try:
            out.append(datetime.fromisoformat(str(f[1])[:19]))
        except ValueError:
            pass
    return out


def en_bloque(filas: list) -> bool:
    """Si la historia la importo Rekordbox del CDJ: todas las filas a la misma hora."""
    horas = _horas(filas)
    return len(horas) > 1 and (max(horas) - min(horas)).total_seconds() < EN_BLOQUE_MAX_SEG


def partir(filas: list) -> list[list]:
    """Corta la sesion donde hay un hueco largo.

    Rekordbox deja una sola entrada de historial por dia, asi que una "sesion"
    de 23 horas es en realidad dos tandas con una vida en el medio. El track que
    sigue a una pausa de tres horas no es una transicion: es un arranque.
    """
    tandas, actual, previa = [], [], None
    for f in filas:
        try:
            hora = datetime.fromisoformat(str(f[1])[:19])
        except ValueError:
            hora = previa
        if previa and hora and (hora - previa).total_seconds() / 60 > MAX_HUECO_MEDIANO_MIN:
            tandas.append(actual)
            actual = []
        actual.append(f)
        previa = hora or previa
    if actual:
        tandas.append(actual)
    return tandas


def evaluar(filas: list, min_tracks: int = MIN_TRACKS) -> tuple[bool, str, dict]:
    """Decide si la tanda es un set tocado, y devuelve por que."""
    if len(filas) < min_tracks:
        return False, f"solo {len(filas)} tracks", {}
    if en_bloque(filas):
        # Del CDJ: el orden vale, las horas no. El CDJ registra lo que sono, no lo
        # que se cargo, asi que no hay carga de decks que filtrar.
        return True, "ok", {"duracion_min": None, "hueco_mediano_min": None}
    horas = _horas(filas)
    if len(horas) < 2:
        return False, "sin timestamps", {}
    duracion = (max(horas) - min(horas)).total_seconds() / 60
    huecos = [(b - a).total_seconds() / 60 for a, b in zip(sorted(horas), sorted(horas)[1:])]
    mediano = st.median(huecos) if huecos else 0.0
    stats = {"duracion_min": round(duracion, 1), "hueco_mediano_min": round(mediano, 1)}
    if duracion < MIN_DURACION_MIN:
        return False, f"dura {duracion:.0f} min", stats
    if mediano < MIN_HUECO_MEDIANO_MIN:
        return False, f"huecos de {mediano:.1f} min — es carga de decks", stats
    return True, "ok", stats


def _doc(nombre: str, etiqueta: str, filas: list, stats: dict, cdj: bool) -> dict:
    tracks = [{
        "pos": i,
        "artist": artista or "?",
        "title": titulo or "?",
        "key": key or None,      # ya viene en Camelot desde Rekordbox
        "bpm": bpm or None,
        "energy": energia(comentario),
        "label": sello or "",
        "hora": None if cdj else str(creado)[:19],
        "fuente_datos": "rekordbox",
    } for i, (_, creado, artista, titulo, key, bpm, comentario, sello) in enumerate(filas, 1)]
    en_nombre = FECHA_EN_NOMBRE.search(nombre or "")
    fecha = (en_nombre.group(1) if cdj and en_nombre else str(filas[0][1])[:10])
    con_key = sum(1 for t in tracks if t["key"])
    return {
        "dj": "Gonzalo",
        "evento": etiqueta,
        "fecha": fecha,
        "fuente": "djmdHistory",
        "tipo": "tocado",
        "registro": "cdj" if cdj else "rekordbox",
        "orden_confiable": True,
        "hora_confiable": not cdj,
        "n": len(tracks),
        "cobertura_datos": round(con_key / len(tracks), 3),
        **stats,
        "tracks": tracks,
    }


def tandas(sesiones: dict[int, dict], min_tracks: int = MIN_TRACKS) -> list[tuple[str, dict | None, str]]:
    """[(archivo, doc o None si se descarta, etiqueta)] de cada tanda de cada sesion."""
    out = []
    for hid, s in sorted(sesiones.items()):
        cdj = en_bloque(s["filas"])
        partes = [s["filas"]] if cdj else partir(s["filas"])
        for t_i, filas in enumerate(partes, 1):
            etiqueta = f"{s['nombre']} [{t_i}/{len(partes)}]" if len(partes) > 1 else s["nombre"]
            ok, motivo, stats = evaluar(filas, min_tracks)
            if not ok:
                out.append((motivo, None, etiqueta))
                continue
            doc = _doc(s["nombre"], etiqueta, filas, stats, cdj)
            out.append((f"{doc['fecha']}_{hid}_{t_i}.json", doc, etiqueta))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--min-tracks", type=int, default=MIN_TRACKS)
    args = ap.parse_args()

    sesiones = _cargar()
    print(f"{len(sesiones)} sesiones en el historial de Rekordbox\n")
    resultado = tandas(sesiones, args.min_tracks)
    escritos = set()
    for archivo, doc, etiqueta in resultado:
        if doc is None:
            print(f"  [-] {etiqueta[:38]:<38} {archivo}")   # archivo = el motivo del descarte
            continue
        con_key = sum(1 for t in doc["tracks"] if t["key"])
        dur = (f"{doc['duracion_min']:5.0f} min  hueco {doc['hueco_mediano_min']:4.1f} min"
               if doc["hora_confiable"] else "  del CDJ, sin horas         ")
        print(f"  [+] {etiqueta[:38]:<38} {doc['n']:3d} tracks  {dur}  key {con_key}/{doc['n']}")
        escritos.add(archivo)
        if not args.dry:
            DEST.mkdir(parents=True, exist_ok=True)
            (DEST / archivo).write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    aceptadas = [d for _, d, _ in resultado if d]
    total = sum(d["n"] for d in aceptadas)
    cdj = sum(1 for d in aceptadas if d["registro"] == "cdj")
    print(f"\n  {len(aceptadas)} tandas aceptadas ({cdj} del CDJ), {total} tracks, "
          f"{total - len(aceptadas)} transiciones; {len(resultado) - len(aceptadas)} descartadas")
    viejos = sorted(p.name for p in DEST.glob("*.json") if p.name not in escritos) if DEST.exists() else []
    if viejos:
        print(f"  {len(viejos)} archivos de data/tocados que esta corrida no genera: {', '.join(viejos)}")
    if args.dry:
        print("  Dry-run: no se escribio nada. Sacar --dry para generar el corpus.")
    else:
        print(f"  -> {DEST}")
        print("  Ahora: scripts/backtest_rules.py lo mide como corpus TOCADO.")


if __name__ == "__main__":
    main()
