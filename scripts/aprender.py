"""El registro de aprendizaje: hipotesis pre-registradas, su cierre contra la medicion,
la calibracion de cada agente y las creencias con su evidencia a favor y en contra.

Por que existe. El proyecto ya se engano dos veces de la misma forma: leer un numero
DESPUES de verlo como confirmacion de lo que se esperaba (el ±1.4 contra Vuarambon), y
repetir seis vueltas el mismo audit sin que nada cambiara (juicios 015-020). Las dos se
cortan con metodo:

- **pre-registro**: la prediccion se escribe antes del render; `cerrar` la contrasta
  con la medicion y no hay forma de reinterpretarla despues;
- **calibracion**: cuantas predicciones acierta cada agente. Un agente que acierta
  poco no tiene razon menos veces por mala suerte: su modelo del sonido esta mal, y
  eso es lo primero que hay que corregir en su definicion;
- **creencias bayesianas**: cada leccion lleva un conteo Beta(a, b) de experimentos a
  favor y en contra, y dice que la refutaria. Una leccion con 1 a 0 es una pista, no
  una regla;
- **estancamiento**: si las ultimas vueltas no bajan la distancia, `estado` lo dice y
  pide cambiar de metodo, no repetir.

    python scripts/aprender.py registrar --agente bajo --receta data/estudio/calco_interlocutor.json \\
        --base v0 --rama r1_bajo_a --metodo ablacion --hipotesis "..." \\
        --predice "bajo suena:+:0.85" --predice "distancia:-" --refuta-si "bajo suena no sube"
    python scripts/aprender.py cerrar E001
    python scripts/aprender.py creencia --enunciado "..." --refuta-si "..." --a-favor E001
    python scripts/aprender.py creencia --id C001 --en-contra E007
    python scripts/aprender.py estado
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo.candado import candado  # noqa: E402

CARPETA = RAIZ / "data" / "aprendizaje"
EXPERIMENTOS = CARPETA / "experimentos.json"
CREENCIAS = CARPETA / "creencias.json"
CANDADO = CARPETA / ".registro.lock"
RENDERS = RAIZ / "postproduction" / "render" / "estudio"
OBJETOS = ("musica", "algoritmo", "codigo", "agente")
METODOS = ("hipotetico-deductivo", "ablacion", "factorial", "barrido", "analisis-por-sintesis",
           "holdout", "ciega", "falsacion", "causa-raiz", "triangulacion", "control")
ESTANCADO_VUELTAS = 3
MEJORA_MINIMA = 0.02


def _leer(ruta: Path) -> list[dict]:
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else []


def _escribir(ruta: Path, datos: list[dict]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")


def _prediccion(texto: str) -> dict:
    """'bajo suena:+:0.85' -> sube y llega a 0.85; 'distancia:-' -> baja."""
    partes = texto.split(":")
    if len(partes) < 2 or partes[1] not in ("+", "-", "=", "~"):
        raise SystemExit(f"prediccion invalida {texto!r}: 'dimension:+|-|=|~[:umbral]' "
                         "(~ = no se mueve mas que el ruido)")
    p = {"dimension": partes[0].strip(), "direccion": partes[1]}
    if len(partes) > 2:
        p["umbral"] = float(partes[2])
    return p


def _nombre_receta(texto: str) -> str:
    """Acepta la ruta de la receta o su nombre (como lo usan cerrar y estado)."""
    ruta = Path(texto)
    if ruta.suffix == ".json":
        if not ruta.exists():
            raise SystemExit(f"no existe la receta {ruta}")
        return json.loads(ruta.read_text(encoding="utf-8"))["nombre"]
    return texto


def registrar(a: argparse.Namespace) -> None:
    exps = _leer(EXPERIMENTOS)
    if a.metodo not in METODOS:
        raise SystemExit(f"metodo {a.metodo!r}: uno de {', '.join(METODOS)}")
    if a.objeto == "musica" and not a.receta:
        raise SystemExit("un experimento sobre musica necesita --receta")
    receta = _nombre_receta(a.receta) if a.receta else None
    nuevo = {"id": f"E{len(exps) + 1:03d}", "fecha": date.today().isoformat(),
             "hora": datetime.now().isoformat(timespec="seconds"),
             "agente": a.agente, "objeto": a.objeto, "sobre": a.sobre or receta,
             "receta": receta, "base": a.base, "rama": a.rama,
             "metodo": a.metodo, "hipotesis": a.hipotesis, "cambio": a.cambio or "",
             "prediccion": [_prediccion(p) for p in a.predice], "refuta_si": a.refuta_si,
             "estado": "abierto"}
    _escribir(EXPERIMENTOS, exps + [nuevo])
    print(f"  {nuevo['id']} [{a.objeto}] registrado ANTES de medir: {a.hipotesis[:90]}")


def _medida(receta: str, etiqueta: str) -> dict:
    ruta = RENDERS / receta / f"{etiqueta}_medida.json"
    if not ruta.exists():
        raise SystemExit(f"falta {ruta.relative_to(RAIZ)}: correr comparar_calco.py con {etiqueta}")
    m = json.loads(ruta.read_text(encoding="utf-8"))
    valores = {f["dimension"]: f for f in m["filas"]}
    valores["distancia"] = {"propio": m["distancia"], "desvio": m["distancia"]}
    return valores


def _ruido_por_pista(receta: str) -> dict:
    ruta = RENDERS / receta / "ruido_por_pista.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def _ruido(receta: str) -> dict:
    """Rango entre replicas de la base, por dimension (`comparar_calco --replicas`)."""
    ruta = RENDERS / receta / "ruido.json"
    return json.loads(ruta.read_text(encoding="utf-8"))["dimensiones"] if ruta.exists() else {}


def _ruido_de_rama(por_pista: dict, cambiadas: set[str]) -> dict:
    """El ruido con que se juzga una rama: el peor de las pistas que re-renderizo. Una rama
    que no cambio ninguna pista (buses, returns, master) sale del cache y no tiene ruido de
    render (Demucs es determinista desde --shifts 0)."""
    fuera: dict[str, dict] = {}
    for pista in cambiadas & set(por_pista):
        for dim, v in por_pista[pista].items():
            if v["rango"] > fuera.get(dim, {}).get("rango", -1):
                fuera[dim] = {"rango": v["rango"]}
    return fuera


def _hashes(receta: str, etiqueta: str) -> dict:
    ruta = RENDERS / receta / f"{etiqueta}.json"
    return json.loads(ruta.read_text(encoding="utf-8")).get("pistas_hash", {}) if ruta.exists() else {}


def _instrumento_de(receta: str, etiqueta: str) -> str | None:
    ruta = RENDERS / receta / f"{etiqueta}_medida.json"
    inst = json.loads(ruta.read_text(encoding="utf-8")).get("instrumento") if ruta.exists() else None
    return inst.get("hash") if isinstance(inst, dict) else None


def _juzgar(p: dict, base: dict, rama: dict, ruido: dict | None = None) -> tuple[bool, str]:
    dim = p["dimension"]
    if dim not in rama or dim not in base:
        return False, f"{dim}: no se midio"
    b, r = base[dim]["propio"], rama[dim]["propio"]
    piso = (ruido or {}).get(dim, {}).get("rango", 0.0)
    if p["direccion"] == "~":
        ok = abs(r - b) <= piso
        return ok, f"{dim}: {b:.3g} -> {r:.3g} ({'nulo, como se predijo' if ok else 'se movio'}; ruido {piso:.3g})"
    if p["direccion"] != "=" and abs(r - b) <= piso:
        return False, f"{dim}: {b:.3g} -> {r:.3g} (dentro del ruido, rango entre replicas {piso:.3g})"
    if p["direccion"] == "=":
        ok = abs(rama[dim]["desvio"]) <= 1.0
    else:
        signo = 1 if p["direccion"] == "+" else -1
        ok = (r - b) * signo > 0
        if ok and "umbral" in p:
            ok = r >= p["umbral"] if signo > 0 else r <= p["umbral"]
    return ok, f"{dim}: {b:.3g} -> {r:.3g} ({'acierta' if ok else 'falla'})"


def _laterales(base: dict, rama: dict) -> list[str]:
    """Dimensiones que entraban en tolerancia y la rama saco (lo que se rompio de paso)."""
    return [f"{d} {base[d]['desvio']:+.1f} -> {rama[d]['desvio']:+.1f}"
            for d in rama if d != "distancia" and d in base
            and abs(base[d]["desvio"]) <= 1 < abs(rama[d]["desvio"])]


def _observados(textos: list[str]) -> tuple[dict, dict]:
    """'tokens=1450000:780000' -> base y rama en el formato de una medida."""
    base, rama = {}, {}
    for texto in textos:
        dim, valores = texto.rsplit("=", 1)
        b, r = (float(x) for x in valores.split(":"))
        base[dim.strip()] = {"propio": b, "desvio": 0.0}
        rama[dim.strip()] = {"propio": r, "desvio": 0.0}
    return base, rama


def cerrar(a: argparse.Namespace) -> None:
    """Musica: contra las medidas de los renders. Algoritmo, codigo y agente: contra lo
    OBSERVADO (`--observado dim=base:rama`), que sale de un registro (corridas.json, los
    tests, la salida de calibrar.py), nunca de una impresion."""
    exps = _leer(EXPERIMENTOS)
    e = next((x for x in exps if x["id"] == a.id), None)
    if e is None:
        raise SystemExit(f"no hay experimento {a.id}")
    if e.get("objeto", "musica") == "musica" and not a.observado:
        base, rama = _medida(e["receta"], e["base"]), _medida(e["receta"], e["rama"])
        ruido = _ruido(e["receta"])
        por_pista = _ruido_por_pista(e["receta"])
        hb, hr = _hashes(e["receta"], e["base"]), _hashes(e["receta"], e["rama"])
        if por_pista and hb and hr:
            cambiadas = {k for k in hb.keys() | hr.keys() if hb.get(k) != hr.get(k)}
            ruido = _ruido_de_rama(por_pista, cambiadas)
            e["ruido_de"] = sorted(cambiadas & set(por_pista)) or "ninguna pista re-renderizada"
        elif not ruido and not a.sin_ruido:
            raise SystemExit("falta ruido.json: correr scripts/calibrar.py antes de cerrar (fase 0). "
                             "Con --sin-ruido se cierra igual, y el cierre queda marcado.")
        vb, vr = _instrumento_de(e["receta"], e["base"]), _instrumento_de(e["receta"], e["rama"])
        if vb != vr:
            raise SystemExit(f"base y rama medidas con instrumentos distintos ({vb} contra {vr}): "
                             "volver a medir las dos con comparar_calco")
        e["instrumento"] = vr
        distancia = [base["distancia"]["propio"], rama["distancia"]["propio"]]
        laterales = _laterales(base, rama)
    else:
        if not a.observado:
            raise SystemExit("un experimento sobre algoritmo, codigo o agente se cierra con "
                             "--observado dim=base:rama (de un registro, no de memoria)")
        base, rama = _observados(a.observado)
        ruido = {d.split("=")[0]: {"rango": float(d.split("=")[1])} for d in a.ruido}
        distancia, laterales = None, []
    if a.sin_ruido:
        e["sin_ruido"] = True
    juicios = [_juzgar(p, base, rama, ruido) for p in e["prediccion"]]
    aciertos = sum(ok for ok, _ in juicios)
    e["resultado"] = {"predicciones": [t for _, t in juicios], "distancia": distancia,
                      "laterales": laterales, "fuente": a.fuente or ""}
    e["estado"] = ("confirmada" if aciertos == len(juicios) else
                   "refutada" if aciertos == 0 else "mixta")
    e["cerrado"] = date.today().isoformat()
    _escribir(EXPERIMENTOS, exps)
    d = e["resultado"]["distancia"]
    print(f"  {e['id']} {e['estado'].upper()}" + (f"  distancia {d[0]:.3f} -> {d[1]:.3f}" if d else ""))
    for t in e["resultado"]["predicciones"]:
        print(f"    {t}")
    for t in e["resultado"]["laterales"]:
        print(f"    se rompio de paso: {t}")


def creencia(a: argparse.Namespace) -> None:
    cs = _leer(CREENCIAS)
    if a.id:
        c = next((x for x in cs if x["id"] == a.id), None)
        if c is None:
            raise SystemExit(f"no hay creencia {a.id}")
    else:
        if not a.enunciado or not a.refuta_si:
            raise SystemExit("una creencia nueva necesita --enunciado y --refuta-si")
        c = {"id": f"C{len(cs) + 1:03d}", "fecha": date.today().isoformat(),
             "enunciado": a.enunciado, "refuta_si": a.refuta_si, "alcance": a.alcance,
             "a_favor": [], "en_contra": []}
        cs.append(c)
    c["a_favor"] += a.a_favor
    c["en_contra"] += a.en_contra
    _escribir(CREENCIAS, cs)
    alfa, beta = len(c["a_favor"]) + 1, len(c["en_contra"]) + 1
    print(f"  {c['id']} Beta({alfa},{beta}) = {alfa / (alfa + beta):.2f}: {c['enunciado'][:80]}")


def _calibracion(exps: list[dict]) -> dict[str, list[int]]:
    """[aciertos con umbral, total con umbral, aciertos de direccion, total de direccion].

    P9 del arquitecto (ronda 1): "distancia" no calibra a nadie (la mueven todos), una
    prediccion de direccion acierta la mitad de las veces por azar, y la misma dimension
    predicha dos veces en un experimento no cuenta doble."""
    por: dict[str, list[int]] = {}
    for e in exps:
        if e["estado"] == "abierto" or "resultado" not in e:
            continue
        vistas: set[str] = set()
        for p, texto in zip(e["prediccion"], e["resultado"]["predicciones"]):
            if p["dimension"] == "distancia" or p["dimension"] in vistas:
                continue
            vistas.add(p["dimension"])
            fila = por.setdefault(e["agente"], [0, 0, 0, 0])
            k = 0 if "umbral" in p else 2
            fila[k] += texto.endswith("(acierta)")
            fila[k + 1] += 1
    return por


def estado(_: argparse.Namespace) -> None:
    exps, cs = _leer(EXPERIMENTOS), _leer(CREENCIAS)
    abiertos = [e for e in exps if e["estado"] == "abierto"]
    print(f"\n  {len(exps)} experimentos, {len(abiertos)} abiertos")
    for e in abiertos:
        print(f"    {e['id']} {e['agente']:<10} {e['rama']:<22} {e['hipotesis'][:60]}")
    print("\n  calibracion (predicciones que acertaron):")
    for agente, (ok_u, n_u, ok_d, n_d) in sorted(_calibracion(exps).items()):
        u = f"{ok_u}/{n_u} {ok_u / n_u:.0%}" if n_u else "-"
        d = f"{ok_d}/{n_d} {ok_d / n_d:.0%}" if n_d else "-"
        print(f"    {agente:<12} con umbral {u:<12} solo direccion {d:<12} (azar: 50%)")
    cerrados = [e for e in exps if "resultado" in e and e["resultado"].get("distancia")]
    vigente = next((e.get("instrumento") for e in reversed(cerrados) if e.get("instrumento")), None)
    if vigente:
        cerrados = [e for e in cerrados if e.get("instrumento") == vigente]
    mejor = min(cerrados, key=lambda e: e["resultado"]["distancia"][1], default=None)
    if mejor:
        print(f"\n  mejor rama: {mejor['rama']} ({mejor['resultado']['distancia'][1]:.3f})")
    ultimas = [e["resultado"]["distancia"] for e in cerrados[-ESTANCADO_VUELTAS:]]
    if len(ultimas) == ESTANCADO_VUELTAS and all(b - r < MEJORA_MINIMA for b, r in ultimas):
        print(f"\n  ESTANCADO: las ultimas {ESTANCADO_VUELTAS} no bajaron la distancia "
              f"{MEJORA_MINIMA}. Cambiar de metodo (ver el agente aprendizaje), no repetir.")
    print("\n  creencias:")
    for c in cs:
        alfa, beta = len(c["a_favor"]) + 1, len(c["en_contra"]) + 1
        print(f"    {c['id']} {alfa / (alfa + beta):.2f} ({alfa - 1} a favor, {beta - 1} en contra) "
              f"[{c['alcance']}] {c['enunciado'][:70]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("registrar")
    r.add_argument("--agente", required=True)
    r.add_argument("--receta", help="obligatoria si --objeto musica")
    r.add_argument("--objeto", default="musica", choices=OBJETOS)
    r.add_argument("--sobre", help="que se cambia si no es musica: 'workflow v2', 'traducir.py'")
    r.add_argument("--base", required=True)
    r.add_argument("--rama", required=True)
    r.add_argument("--metodo", required=True)
    r.add_argument("--hipotesis", required=True)
    r.add_argument("--cambio")
    r.add_argument("--predice", action="append", required=True)
    r.add_argument("--refuta-si", dest="refuta_si", required=True)
    r.set_defaults(f=registrar)
    c = sub.add_parser("cerrar")
    c.add_argument("id")
    c.add_argument("--observado", action="append", default=[], help="dim=base:rama")
    c.add_argument("--ruido", action="append", default=[], help="dim=rango")
    c.add_argument("--fuente", help="de donde salen los observados")
    c.add_argument("--sin-ruido", dest="sin_ruido", action="store_true",
                   help="cerrar sin ruido.json (queda marcado)")
    c.set_defaults(f=cerrar)
    b = sub.add_parser("creencia")
    b.add_argument("--id")
    b.add_argument("--enunciado")
    b.add_argument("--refuta-si", dest="refuta_si")
    b.add_argument("--alcance", default="este tema", choices=("este tema", "genero", "oficio"))
    b.add_argument("--a-favor", dest="a_favor", action="append", default=[])
    b.add_argument("--en-contra", dest="en_contra", action="append", default=[])
    b.set_defaults(f=creencia)
    s = sub.add_parser("estado")
    s.set_defaults(f=estado)
    args = ap.parse_args()
    with candado(CANDADO):
        args.f(args)


if __name__ == "__main__":
    main()
