# -*- coding: utf-8 -*-
"""Un camino paralelo para un set: una o dos variantes por lugar, que entran y salen por los vecinos.

POR QUE EXISTE
"luego el pool de el set hace que sea un set paralelo que cada tema del set que voy a tocar en
navidad tenga un camino alternativo por el pool, mas progresive" (el DJ, 2026-12-15, sobre el 168).

Una variante que solo se parece al tema que reemplaza no sirve en la cabina: tiene que entrar desde
el tema ANTERIOR del set y salir al SIGUIENTE. Y para que sea un camino, la variante de un lugar
tiene que mezclar con la del lugar siguiente. Ver docs/APRENDIZAJES.md -> "Un camino paralelo".

QUE HACE
1. Candidatos: genero progressive, con receta (data/recetas/lib), sin veto, fuera de los sets de la
   noche y de todo lo que alguna vez estuvo en ellos (git log de las recetas: lo que el DJ saco).
2. Para cada lugar N, costo de cada candidato: key, BPM y groove contra N-1 y N+1 del set (con la
   vara del par original si el set ya la rompe), energia cerca del N, "mas progressive" (menos medios
   y aire que el N; tocado por los de progressive clasico) y castigo si ya estuvo en un set suyo.
3. Primeras variantes: el camino de costo minimo (Viterbi) sin repetir obra ni pasar el tope por
   artista. El costo por paso de rueda es armonia.costo_por_distancia (lo raro que es ese pase para
   los pros), igual que en select_set.py; la rueda no tiene tope.
4. Segundas variantes: la mejor que queda en cada lugar.
5. Los temas que ya estaban en el pool del set van al lugar donde mejor entran.

PERFILES (--perfil)
- progressive (el de arriba): solo progressive, premio a "menos medios y aire que el N".
- peak: "somos peak time de 3 a 5, asique que sea mas progresive house arriba melodic house el pool"
  (el DJ, 2026-12-15). Entran tambien Melodic House & Techno y Melodic House, y el premio pasa a lo
  bailable: mas sub y menos medios y aire, con la energia del lugar como piso. Lo bailable sale de
  sus veredictos de groove (energia_percibida groove_ok): los que si, sub ~56% y medios+aire ~13.5%;
  los que no, ~44% y ~19%. La densidad no los separa. Es una pista, no una regla: Milo y Power Pink
  tienen mucho sub y no le movieron.

--conservar: rehace el pool desde cero; del viejo quedan solo esos ids (los que el DJ pidio guardar).

Los temas del set que todavia no estan en Rekordbox (content_id "muzpa:...") no tienen receta: se
pasan con --fichas, un JSON {id: {artist, title, key, bpm, energy, dens, sub, med}}.

NO publica nada. Escribe el resultado y despues se renderiza (cadena por cruce) y se publica.

Uso:
    PYTHONPATH=src python scripts/pool_paralelo.py 168 --noche 165 166 167 169 --salida out.json
    PYTHONPATH=src python scripts/pool_paralelo.py 168 --noche 165 166 167 169 --spotify   # exige match
    PYTHONPATH=src python scripts/pool_paralelo.py 168 --perfil peak --fichas muzpa.json --salida out.json
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import math
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo.camelot import distance  # noqa: E402
from plomo.rules import R  # noqa: E402

GENEROS = {"progressive": ("Progressive House", "Prog-House"),
           "peak": ("Progressive House", "Prog-House", "Melodic House & Techno", "Melodic House")}
# DJs de progressive clasico en data/setlists (prefijo del archivo). Medido el 2026-12-15: lo que
# tocan tiene 14% de energia en medios y aire; el 168, armado hacia "color, brillo", 17%.
CORE = ("hernan-cattaneo", "guy-j", "nick-warren", "john-digweed", "sasha", "guy-mantzur", "marsh",
        "nicolas-rada", "mariano-mellino", "lee-burridge")
MAX_GROOVE, MAX_BPM = 1.25, 2.01
TOPE_ARTISTA_SET = R.get("repeticion.max_por_artista_en_set")
TOPE_ARTISTA_POOL = 2
MEDIO_PROGRESSIVE = 14.0
# Lo bailable (perfil peak): a mitad de camino entre sus groove_ok si y no (ver PERFILES arriba).
SUB_BAILABLE = 50.0
MEDIO_BAILABLE = 15.0
# Costo por distancia de rueda, el mismo para los dos perfiles y para select_set.py. Aca habia dos
# tablas a mano (COSTO_RUEDA y RUEDA_PEAK) que PREMIABAN los saltos de 3+ (-0.3 y -1.3) para pasar al
# juez viejo, que rechazaba al 58% de los sets reales; y un tope duro de 2 (MAX_KEY) que la regla ya
# no tiene desde la v1.23.0.
COSTO_CAM = {int(k): float(v) for k, v in R.get("armonia.costo_por_distancia").items()}
_REMIX = re.compile(r"\(([^()]*?)\s+(?:extended\s+)?(?:remix|rework|edit|reshape|dub)[^()]*\)", re.I)


def J(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def costo_rueda(kd: int) -> float:
    """Lo que paga un pase a distancia kd de la rueda (armonia.costo_por_distancia).

    Una distancia fuera de la tabla (99 = key ilegible) paga lo mismo que la peor."""
    return COSTO_CAM.get(kd, max(COSTO_CAM.values()))


def en_biblioteca(ids: list[str], P: dict) -> tuple[list[str], list[str]]:
    """(los que estan en la biblioteca, los que no), en el orden de ids.

    Un tema del pool viejo que ya no esta (ContentID cambiado o borrado) cortaba todo con KeyError
    en armar(): el 168 no se podia rehacer el 2026-12-18 por uno solo."""
    return [c for c in ids if c in P], [c for c in ids if c not in P]


def tope_artista(en_set: int) -> int:
    return max(0, min(TOPE_ARTISTA_POOL, TOPE_ARTISTA_SET - en_set))


def costo_bailable(lugar: dict, cand: dict, sd_sub: float) -> float:
    """Cuanto le falta a cand para ser mas bailable que el tema del lugar (perfil peak).

    lugar y cand: {"sub", "med"} en % de energia. Castiga el sub por debajo del piso bailable y del
    lugar, y los medios y aire por encima del techo bailable y del lugar."""
    x = 0.4 * max(0.0, SUB_BAILABLE - cand["sub"]) / sd_sub
    x += 0.4 * max(0.0, lugar["sub"] - cand["sub"]) / sd_sub
    x += 0.12 * max(0.0, cand["med"] - MEDIO_BAILABLE)
    return x + (0.5 if cand["med"] > lugar["med"] else 0.0)


def costo_energia(e_lugar: float | None, e_cand: float | None, perfil: str) -> float:
    """Distancia de energia al lugar. En peak, bajar cuesta mas que subir."""
    if not e_lugar or not e_cand:
        return 0.6
    if perfil == "peak":
        return 0.4 * max(0.0, e_lugar - e_cand) + 0.15 * max(0.0, e_cand - e_lugar)
    return 0.3 * abs(e_lugar - e_cand)


def vara(ref_groove: float) -> float:
    """La vara de groove de un par: la general, o la del par original del set si ya la rompe.

    La rueda ya no tiene vara: cada distancia paga costo_rueda()."""
    return max(MAX_GROOVE, ref_groove)


def viterbi(tabla: list[list[tuple[float, str]]], paso, prohibidos: set) -> list[str] | None:
    """Camino de costo minimo: un candidato por lugar.

    tabla[i] = [(costo, id), ...]; paso(i, a, b) -> costo extra de a (lugar i-1) a b (lugar i), o
    None si no mezclan. prohibidos = {(lugar, id)}."""
    mejor: list[dict] = [{} for _ in tabla]
    for x, c in tabla[0]:
        if (0, c) not in prohibidos:
            mejor[0][c] = (x, None)
    for i in range(1, len(tabla)):
        for x, c in tabla[i]:
            if (i, c) in prohibidos:
                continue
            op = None
            for p, (cp, _) in mejor[i - 1].items():
                if p == c:
                    continue
                e = paso(i, p, c)
                if e is None:
                    continue
                if op is None or cp + x + e < op[0]:
                    op = (cp + x + e, p)
            if op:
                mejor[i][c] = op
        if not mejor[i]:
            return None
    c = min(mejor[-1], key=lambda k: mejor[-1][k][0])
    camino = [c]
    for i in range(len(tabla) - 1, 0, -1):
        c = mejor[i][c][1]
        camino.append(c)
    return camino[::-1]


def primer_conflicto(camino, obra, nombres, ya_obras, ya_artistas, tope):
    """(lugar, id) del primer tema que repite obra o pasa el tope por artista, o None."""
    vistos, cuenta = set(ya_obras), collections.Counter(ya_artistas)
    for i, c in enumerate(camino):
        if obra(c) in vistos:
            return i, c
        vistos.add(obra(c))
        for a in nombres(c):
            cuenta[a] += 1
            if cuenta[a] > tope(a):
                return i, c
    return None


class Datos:
    def __init__(self, num: int, noche: list[int], perfil: str = "progressive", fichas: dict | None = None,
                 conservar: list[str] | None = None):
        from plomo.usados import _indice, artistas, buscar, titulo_base
        self.titulo_base, self.artistas, self._buscar = titulo_base, artistas, buscar
        self.perfil = perfil
        self.P = {str(t["id"]): t for t in J(RAIZ / "data/pool.json")}
        self.fichas = {str(k): v for k, v in (fichas or {}).items()}
        self.P.update(self.fichas)
        self.E = J(RAIZ / "data/energia_percibida.json")
        self.SD = J(RAIZ / "data/groove_index.json")["desvios"]
        self.M = J(RAIZ / "data/spotify_matches.json") if (RAIZ / "data/spotify_matches.json").exists() else {}
        receta = J(RAIZ / f"data/set_targets/set_{num}.json")
        self.S = [str(t["content_id"]) for t in receta["tracks"]]
        self.pool_viejo = [str(t["content_id"]) for t in receta.get("_pool", {}).get("tracks", [])]
        self.pool_viejo, fuera = en_biblioteca(self.pool_viejo, self.P)
        if fuera:
            print(f"AVISO: {len(fuera)} temas del pool viejo no estan en data/pool.json, se ignoran: {fuera}")
        if conservar is not None:      # rehacer: del pool viejo queda solo lo que el DJ pidio guardar
            self.pool_viejo = [c for c in map(str, conservar) if c in self.P]
        self.ahora = set(self.S)
        for n in noche:
            self.ahora |= {str(t["content_id"]) for t in J(RAIZ / f"data/set_targets/set_{n}.json")["tracks"]}
        self.hist_ids, self.hist_obras = self._historia([num] + noche)
        self.pro = self._pros()
        self.idx = _indice()

    def _historia(self, nums):
        ids, obras = set(), set()
        for n in nums:
            ruta = f"data/set_targets/set_{n}.json"
            hs = subprocess.run(["git", "log", "--format=%h", "--", ruta], cwd=RAIZ,
                                capture_output=True, text=True).stdout.split()
            for h in hs:
                r = subprocess.run(["git", "show", f"{h}:{ruta}"], cwd=RAIZ, capture_output=True,
                                   text=True, encoding="utf-8")
                if r.returncode:
                    continue
                d = json.loads(r.stdout)
                for t in d.get("tracks", []) + [x for x in d.get("_pool", {}).get("tracks", []) if isinstance(x, dict)]:
                    ids.add(str(t["content_id"]))
                    if t.get("title"):
                        obras.add(self.titulo_base(t["title"]))
        obras |= {self.titulo_base(self.P[i]["title"]) for i in ids if i in self.P}
        return ids, obras

    def _pros(self):
        lib = collections.defaultdict(list)
        for i, t in self.P.items():
            lib[self.titulo_base(t["title"])].append((self.artistas(t["artist"]), i))
        pro = collections.defaultdict(set)
        for f in glob.glob(str(RAIZ / "data/setlists/*.json")):
            dj = re.sub(r"_.*", "", Path(f).name)
            for tr in J(f).get("tracks", []):
                if tr.get("es_id") or not tr.get("title"):
                    continue
                for a, i in lib.get(self.titulo_base(tr["title"]), ()):
                    if a & self.artistas(tr.get("artist", "")):
                        pro[i].add(dj)
        return pro

    @lru_cache(None)
    def feats(self, i):
        if i in self.fichas:
            return {k: self.fichas[i][k] for k in ("dens", "sub", "med")}
        p = RAIZ / f"data/recetas/lib/{i}.json"
        if not p.exists():
            return None
        r = J(p)
        r = r.get("referencia", r)
        b = r["balance"]
        dens = sum(s["densidad"] for s in r["secciones"]) / len(r["secciones"])
        return {"dens": dens, "sub": b["sub"], "med": b["medio"] + b["aire"]}

    def groove(self, a, b):
        fa, fb = self.feats(a), self.feats(b)
        if not fa or not fb:
            return 9.0
        return math.hypot((fa["dens"] - fb["dens"]) / self.SD[0], (fa["sub"] - fb["sub"]) / self.SD[1])

    def es_core(self, i):
        return any(d.startswith(c) for d in self.pro.get(i, ()) for c in CORE)

    def nombres(self, i):
        t = self.P[i]
        n = set(self.artistas(t["artist"]))
        for m in _REMIX.findall(t["title"]):
            n |= set(self.artistas(m))
        return n

    def obra(self, i):
        return self.titulo_base(self.P[i]["title"])

    @lru_cache(None)
    def usado(self, i):
        r = self._buscar(self.P[i]["artist"], self.P[i]["title"], self.idx)
        return tuple(r["misma"]), tuple(r["otra_version"])

    def ficha(self, i):
        v = self.E.get(i) if isinstance(self.E.get(i), dict) else {}
        return v

    def energia(self, i):
        e = self.P[i].get("energy")
        return e if e and e >= 4 else None     # <4 en progressive = formula rota (1.4, bajo en 0 s)


def par(d: Datos, a, b, ref):
    """(mezcla, distancia de key, groove) de a hacia b, con la vara de groove del par original ref.

    Mezcla = BPM y groove dentro de la vara. La key no decide si mezcla: la cobra costo_rueda()."""
    kd, gg = distance(d.P[a]["key"], d.P[b]["key"]), d.groove(a, b)
    gm = vara(d.groove(*ref))
    return abs(d.P[a]["bpm"] - d.P[b]["bpm"]) <= MAX_BPM and gg <= gm, kd, gg


def costo(d: Datos, i, c):
    S, tot = d.S, 0.0
    pares = ([(S[i - 1], c, (S[i - 1], S[i]))] if i > 0 else []) + \
            ([(c, S[i + 1], (S[i], S[i + 1]))] if i < len(S) - 1 else [])
    for a, b, ref in pares:
        ok, kd, gg = par(d, a, b, ref)
        if not ok:
            return None
        tot += costo_rueda(kd) + gg
    tot += costo_energia(d.energia(S[i]), d.energia(c), d.perfil)
    if d.perfil == "peak":
        tot += costo_bailable(d.feats(S[i]), d.feats(c), d.SD[1])
    else:
        m = d.feats(c)["med"]
        tot += 0.15 * max(0, m - MEDIO_PROGRESSIVE) + (0.5 if m > d.feats(S[i])["med"] else 0)
    tot -= 1.0 * d.es_core(c) + 0.3 * bool(d.pro.get(c)) + 0.3 * bool(d.ficha(c).get("favorito"))
    mis, otra = d.usado(c)
    return tot + 1.2 * bool(mis) + 0.4 * bool(otra)


def candidatos(d: Datos, con_spotify: bool, excluir: set):
    excl = d.ahora | d.hist_ids | excluir
    out = []
    for i, t in d.P.items():
        if t.get("genre") not in GENEROS[d.perfil] or i in excl or not d.feats(i):
            continue
        if d.obra(i) in d.hist_obras or d.ficha(i).get("veto") or not 120.5 <= t["bpm"] <= 127.5:
            continue
        if con_spotify and not (d.M.get(i) or {}).get("uri"):
            continue
        out.append(i)
    return out


def armar(d: Datos, cands, por_lugar=30, max_b=4.5):
    tabla = [sorted((x, c) for c in cands if (x := costo(d, i, c)) is not None)[:por_lugar]
             for i in range(len(d.S))]
    en_set = collections.Counter(a for i in d.S for a in d.nombres(i))
    tope = lambda a: tope_artista(en_set[a])   # noqa: E731
    ya_obras = {d.obra(c) for c in d.pool_viejo}
    ya_art = [a for c in d.pool_viejo for a in d.nombres(c)]

    def paso(i, a, b):
        ok, kd, gg = par(d, a, b, (d.S[i - 1], d.S[i]))
        return costo_rueda(kd) + gg if ok else None

    prohibidos: set = set()
    for _ in range(500):
        camino = viterbi(tabla, paso, prohibidos)
        if camino is None:
            raise SystemExit("no hay camino: ampliar candidatos (genero, BPM) o la vara")
        malo = primer_conflicto(camino, d.obra, d.nombres, ya_obras, ya_art, tope)
        if not malo:
            break
        prohibidos.add(malo)
    obras = ya_obras | {d.obra(c) for c in camino}
    cuenta = collections.Counter(ya_art + [a for c in camino for a in d.nombres(c)])
    segundas = []
    for i, cs in enumerate(tabla):
        pick = None
        for x, c in cs:
            if x > max_b or d.obra(c) in obras or d.nombres(c) & d.nombres(camino[i]):
                continue
            if any(cuenta[a] + 1 > tope(a) for a in d.nombres(c)):
                continue
            pick = c
            break
        segundas.append(pick)
        if pick:
            obras.add(d.obra(pick))
            cuenta.update(d.nombres(pick))
    viejos = {}
    for c in d.pool_viejo:
        op = sorted((x, i) for i in range(len(d.S)) if (x := costo(d, i, c)) is not None)
        viejos[c] = op[0][1] + 1 if op else None
    return {"camino": camino, "segundas": segundas, "viejos": viejos}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set", type=int)
    ap.add_argument("--noche", type=int, nargs="*", default=[], help="los otros sets de esa noche")
    ap.add_argument("--spotify", action="store_true", help="solo candidatos con match en Spotify")
    ap.add_argument("--excluir", nargs="*", default=[], help="ids ya ofrecidos como opcion")
    ap.add_argument("--perfil", choices=sorted(GENEROS), default="progressive")
    ap.add_argument("--fichas", help="JSON con los temas del set que no estan en Rekordbox")
    ap.add_argument("--conservar", nargs="*", help="rehacer el pool: del viejo quedan solo estos ids")
    ap.add_argument("--salida")
    a = ap.parse_args()
    d = Datos(a.set, a.noche, a.perfil, J(a.fichas) if a.fichas else None, a.conservar)
    cands = candidatos(d, a.spotify, set(a.excluir))
    r = armar(d, cands)
    print(f"{len(cands)} candidatos")
    for i, c in enumerate(d.S):
        print(f"#{i + 1:2} {d.P[c]['key']:3} {d.P[c]['title'][:34]}")
        for tag, x in (("A", r["camino"][i]), ("B", r["segundas"][i])):
            if x:
                mis, otra = d.usado(x)
                t = d.P[x]
                print(f"     {tag} {t['artist'][:24]} - {t['title'][:40]} | {t['key']} {t['bpm']:.0f} "
                      f"med{d.feats(x)['med']:.0f} | {'core' if d.es_core(x) else ''} | "
                      f"sets: {', '.join(mis)[:40] or '-'}{' otra: ' + ', '.join(otra)[:30] if otra else ''}")
    for c, lugar in r["viejos"].items():
        print(f"  ya estaba: {d.P[c]['title'][:40]} -> {'#' + str(lugar) if lugar else 'sin lugar limpio'}")
    if a.salida:
        Path(a.salida).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
