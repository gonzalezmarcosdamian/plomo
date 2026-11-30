"""Que cada compas del tema toque el compas del loop que tiene el acorde del real en ese lugar.

Por que existe. El calco de Keep My Letters teselaba el loop de 32 compases del drop por todo el tema. El DJ sobre
kml23L (2026-11-30): "las voces primeras estan mal". qa_tema.py lo midio: la armonia coincidia con la del real en el
56% de los compases, y el 40% de los compases con voz caia sobre otro acorde: KML no usa la progresion del drop en
todas partes. Elegir un acorde de diccionario por compas da 27%; elegir, para cada compas, cual de los 32 compases
del loop suena mas parecido (croma de bajo + melodico contra bass + other del real) da 93-96%.

El catalogo es el SONIDO del loop (los stems secos de una version con el mismo loop, en la vuelta donde estan todas
las capas); elegir por las notas da 79%. Un Viterbi premia seguir la frase (compas L -> L+1) para no saltar en cada
compas. Las notas de las pistas pedidas se reemplazan compas a compas; los compases donde una pista no tenia notas
(la forma la apaga) quedan vacios.

    python scripts/resecuenciar.py data/estudio/arreglos/arreglo_kml25.json \\
        --catalogo postproduction/render/estudio/arreglo_kml24_seco/seco_stems --vuelta 5 \\
        --pistas bajo,pad,drone,rodado --mapa data/estudio/calcos/keep_my_letters/resecuencia.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

CICLO = 32
PREMIO_FRASE = 0.2          # 0.1: 96% y 86 saltos en 224 compases; 0.2: 93% y 56 saltos (kml24, 2026-11-30)
ACTIVO_STD = 0.02
ACORDE_MIN = 0.60           # abajo de esto el compas suena sobre otro acorde (qa_tema.ARMONIA_MIN)
CASTIGO_AJENO = 1.0         # resta a un compas que no llega a ACORDE_MIN: la frase no puede ganarle a un acorde que coincide
COSTO_TRANSPORTE = 0.15     # resta por transportar un compas: solo se transporta si mejora de verdad (162-171: 0.4 -> 0.9)
DO_MENOR = (0, 2, 3, 5, 7, 8, 10)   # la tonalidad de KML: un compas transportado no puede sacar notas de aca (kml27: un
                                    # Re bemol en el 77 por subir 3 semitonos un Sib-Re-Fa)


def semitonos(k: int) -> int:
    """El transporte k (0-11) como el intervalo mas chico con signo: +7 es -5, para no mover el registro."""
    return k - 12 if k > 6 else k


def _corr(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.corrcoef(x, y)[0, 1]) if x.std() > ACTIVO_STD and y.std() > ACTIVO_STD else -1.0


def viterbi(puntaje: np.ndarray, premio: float = PREMIO_FRASE, transportes: int = 1) -> list[int]:
    """puntaje (compases, CICLO*transportes), estado = L*transportes + k: el camino que mas suma, con premio por seguir
    la frase (L -> L+1 en el mismo transporte)."""
    n, c = puntaje.shape
    L_de, k_de = np.arange(c) // transportes, np.arange(c) % transportes
    acum, desde = puntaje[0].copy(), np.zeros((n, c), int)
    for b in range(1, n):
        nuevo = np.empty(c)
        for s in range(c):
            sigue = (L_de == (L_de[s] - 1) % CICLO) & (k_de == k_de[s])
            prev = acum + premio * sigue
            desde[b, s] = int(np.argmax(prev))
            nuevo[s] = prev[desde[b, s]] + puntaje[b, s]
        acum = nuevo
    camino = [int(np.argmax(acum))]
    for b in range(n - 1, 0, -1):
        camino.append(int(desde[b, camino[-1]]))
    return camino[::-1]


def en_tono(clases: set[int], k: int, escala: tuple[int, ...] = DO_MENOR) -> bool:
    return {(c + k) % 12 for c in clases} <= set(escala)


def puntajes(cat: list[np.ndarray], cr: np.ndarray, transportar: bool, cat_bajo: list[np.ndarray] | None = None,
             con_bajo: np.ndarray | None = None, clases: list[set[int]] | None = None) -> tuple[np.ndarray, np.ndarray]:
    """El parecido crudo de cada (compas del loop, transporte) con cada compas del real, y el puntaje para el Viterbi
    (con el costo de transportar y el castigo a los compases que no llegan al acorde si habia uno que si).
    Con cat_bajo, `cat` es solo el melodico y el bajo se suma en los compases donde el bajo suena (con_bajo): en kml26
    los compases 71-79 se eligieron por un Sol que ponia el bajo, y ahi el bajo esta apagado (el pad quedo en Sib)."""
    T = 12 if transportar else 1
    n = len(cr)
    def suena(L: int, b: int) -> np.ndarray:
        return cat[L] + (cat_bajo[L] if cat_bajo is not None and con_bajo is not None and con_bajo[b] else 0)
    crudo = np.array([[_corr(np.roll(suena(L, b), k), cr[b]) for L in range(CICLO) for k in range(T)] for b in range(n)])
    p = crudo - COSTO_TRANSPORTE * (np.tile(np.arange(T), CICLO) > 0)
    if clases is not None:          # transportes que sacan notas de la tonalidad: prohibidos
        fuera = np.array([not en_tono(clases[L], k) for L in range(CICLO) for k in range(T)])
        p = p - 10.0 * fuera
    hay = (crudo >= ACORDE_MIN).any(axis=1, keepdims=True)
    return crudo, p - CASTIGO_AJENO * ((crudo < ACORDE_MIN) & hay)


def compas_de(t: float) -> int:
    """El compas de una nota por su semicorchea mas cercana: el micro-tiempo puede adelantarla unos ms."""
    return int(round(t * 4)) // 16


def reordenar(notas: list[list], camino: list[int], vuelta: int, transportes: list[int] | None = None,
              solo_alturas: bool = False) -> list[list]:
    """Las notas del compas b pasan a ser las del compas `vuelta*CICLO + camino[b]`, corridas al lugar de b y
    transportadas. Con solo_alturas el compas b conserva su ritmo (el del real, en el bajo) y cada nota toma la altura
    de la nota del compas de origen que suena en el mismo lugar."""
    transportes = transportes or [0] * len(camino)
    por_compas: dict[int, list[list]] = {}
    for n in notas:
        por_compas.setdefault(compas_de(n[0]), []).append(n)
    fuera = []
    for b in range(len(camino)):
        if b not in por_compas:
            continue                                  # la forma apaga la pista en ese compas
        origen, st = vuelta * CICLO + camino[b], semitonos(transportes[b])
        if origen not in por_compas:                  # esa capa no suena en la vuelta del catalogo: queda la suya
            fuera += por_compas[b]
            continue
        if solo_alturas:
            fuente = por_compas[origen]
            for n in por_compas[b]:
                rel = n[0] - 4 * b
                cerca = min(fuente, key=lambda m: abs((m[0] - 4 * origen) - rel))
                fuera.append([n[0], n[1], cerca[2] + st, *n[3:]])
        else:
            fuera += [[round(n[0] + 4 * (b - origen), 4), n[1], n[2] + st, *n[3:]] for n in por_compas[origen]]
    return sorted(fuera, key=lambda n: n[0])


def main() -> None:
    import qa_tema as Q
    from comparar_ref import REF_KML
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arreglo", type=Path)
    ap.add_argument("--catalogo", type=Path, required=True, help="stems secos de una version con el mismo loop")
    ap.add_argument("--vuelta", type=int, default=5, help="vuelta del loop del catalogo donde suenan todas las capas")
    ap.add_argument("--pistas", required=True)
    ap.add_argument("--premio", type=float, default=PREMIO_FRASE)
    ap.add_argument("--transportar", action="store_true", help="permite transportar compases del loop (con costo)")
    ap.add_argument("--solo-alturas", default="", help="pistas (coma) que conservan su ritmo y solo cambian alturas")
    ap.add_argument("--mapa", type=Path, required=True)
    ap.add_argument("--salida", type=Path, help="por defecto pisa el arreglo")
    a = ap.parse_args()
    arreglo = json.loads(a.arreglo.read_text(encoding="utf-8"))
    n, bpm = int(arreglo["compases"]), float(arreglo["bpm"])
    r = REF_KML["referencia"]
    cb = Q.croma_por_compas(Q._stem(a.catalogo, "bajo"), 0.0, bpm, n)
    cm = Q.croma_por_compas(Q._stem(a.catalogo, "melodico"), 0.0, bpm, n)
    cr = Q.croma_por_compas(Q._stem(RAIZ / r["stems"], "bass", "other"), float(r["corrimiento"]), bpm, n)
    cat, cat_bajo = [cm[a.vuelta * CICLO + L] for L in range(CICLO)], [cb[a.vuelta * CICLO + L] for L in range(CICLO)]
    con_bajo = np.zeros(n, bool)
    for nota in arreglo["pistas"]["bajo"].get("notas", []):
        if 0 <= compas_de(nota[0]) < n:
            con_bajo[compas_de(nota[0])] = True
    clases = [set() for _ in range(CICLO)]                 # las notas de cada compas del loop en la vuelta del catalogo
    for p in a.pistas.split(","):
        for nota in arreglo["pistas"][p].get("notas", []):
            c = compas_de(nota[0]) - a.vuelta * CICLO
            if 0 <= c < CICLO:
                clases[c].add(int(nota[2]) % 12)
    T = 12 if a.transportar else 1
    crudo, puntaje = puntajes(cat, cr, a.transportar, cat_bajo, con_bajo, clases)
    estados = viterbi(puntaje, a.premio, T)
    camino, transp = [s // T for s in estados], [s % T for s in estados]
    antes = np.mean([_corr(cat[b % CICLO] + (cat_bajo[b % CICLO] if con_bajo[b] else 0), cr[b]) >= ACORDE_MIN for b in range(n)])
    despues = np.mean([crudo[b, estados[b]] >= ACORDE_MIN for b in range(n)])
    assert all(en_tono(clases[s // T], s % T) for s in estados), "un compas transportado salio de la tonalidad"
    solo = set(filter(None, a.solo_alturas.split(",")))
    for p in a.pistas.split(","):
        arreglo["pistas"][p]["notas"] = reordenar(arreglo["pistas"][p].get("notas", []), camino, a.vuelta, transp, p in solo)
    (a.salida or a.arreglo).write_text(json.dumps(arreglo, ensure_ascii=False, indent=1), encoding="utf-8")
    a.mapa.write_text(json.dumps({"que_es": "compas del tema -> compas del loop (resecuenciar.py)", "catalogo": str(a.catalogo),
                                  "vuelta": a.vuelta, "premio": a.premio, "camino": camino,
                                  "transporte_st": [semitonos(k) for k in transp], "solo_alturas": sorted(solo),
                                  "frac_acorde_antes": round(float(antes), 3), "frac_acorde_despues": round(float(despues), 3)},
                                 ensure_ascii=False), encoding="utf-8")
    saltos = sum(camino[b] != (camino[b - 1] + 1) % CICLO for b in range(1, n))
    print(f"  compases con el acorde del real (catalogo): {antes:.0%} -> {despues:.0%}; {saltos} saltos de frase; "
          f"{sum(k > 0 for k in transp)} compases transportados")
    print(f"  {a.salida or a.arreglo}  mapa {a.mapa}")


if __name__ == "__main__":
    main()
