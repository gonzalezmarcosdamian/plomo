"""
Energy score calculation for DJ tracks.

Score 0-10 based on cue timing analysis (el BPM ya no pesa: ver calculate_energy):
- Intro tightness (how fast the bass kicks in)
- Breakdown tension (duration of breakdown before drop)
- Peak section length (post-drop energy)
- Drop presence bonus

Scale:
  0-2  → Warmup / ambient / cena
  3-4  → Build / early set
  5-6  → Mid set / progressive groove
  7-8  → Peak zone
  9-10 → Peak+ / peak hour

Cuando el cue engine no vio el drop, la formula sola inventaba un numero: el bajo en
0 s contaba como "desconocido" (1.0), sin drop no sumaba nada mas, y daba
1.0 x 10/7 = 1.4. Asi llegaron a haber 150 temas con E:1.4, escondidos como ambient
para el selector. `energia_con_respaldo` completa lo que falta con la estructura medida
sobre la grilla de Rekordbox, y si no puede, devuelve None: el comentario dice `E:?` y
cada lector lo trata como faltante (ninguna de sus regex lee un numero ahi).
"""
from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

# El cue engine deja el Bass IN en 0 s cuando no encuentra cuatro compases seguidos con
# bombo, y un Bass IN real en el primer compas cae en el mismo lugar: de los cues no se
# puede saber cual de las dos es. Por eso hasta 100 ms el bajo de un cue vale "neutral".
# Es la escala de la biblioteca: 1976 de 3305 temas (2026-12-17) tienen el bajo ahi y
# drop, y sus energias y los rangos de los configs estan hechos con esa intro neutral.
BAJO_DUDOSO_MS = 100

# La energia al principio del comentario: "E:6.1", "E:7.9 [peak]" o "E:?".
_ENERGIA_AL_PRINCIPIO = re.compile(r"^\s*E:\s*(?:\d+(?:\.\d+)?|\?)(?:\s*\[[^\]]*\])?\s*(?:\|\s*)?")
_NUMERO = re.compile(r"^\s*E:\s*(\d+(?:\.\d+)?)")
DESCONOCIDA = "E:?"


@dataclass(frozen=True)
class Momentos:
    """Los cuatro momentos que mira la formula, en milisegundos desde el principio del tema."""
    bass_in_ms: int | None
    breakdown_ms: int | None
    drop_ms: int | None
    outro_ms: int | None

    def incompletos(self) -> bool:
        """Si falta algo que la medicion puede completar: el cue de bajo o el drop.

        El bajo en 0 con drop NO cuenta: medirlo cambiaria la intro de neutral a medida y
        subiria al tema de escala respecto del resto de la biblioteca (ver BAJO_DUDOSO_MS)."""
        return self.bass_in_ms is None or self.drop_ms is None


def calculate_energy(
    bpm: float,
    bass_in_ms: int | None,
    breakdown_ms: int | None,
    drop_ms: int | None,
    outro_ms: int | None,
    track_length_ms: int | None,
    *,
    bajo_medido: bool = False,
) -> float:
    """Energia v2: SIN componente de BPM.

    La v1 sumaba `(bpm - 118) / 8 * 3` sobre un total de 10, o sea el 30% de la
    "energia" era literalmente el tempo. Consecuencia medida sobre la biblioteca:
    un tema de 118 BPM tenia un techo de E7.0 por construccion, y de los 180
    tracks con E>=7.0 solo 16 estaban en 122 BPM o menos. Pedirle al selector
    "un set de mucha energia" era pedirle "un set de BPM alto", y no habia forma
    de armar lo que el DJ pedia: energia arriba con el tempo quieto.

    Ahora la energia mide SOLO estructura —cuando entra el bajo, cuanto dura el
    breakdown, si hay drop, cuanto dura el peak— y el BPM queda donde siempre
    estuvo: en su propio campo, que el selector ya usa aparte.

    Los cuatro componentes que quedan suman 7.0, asi que se reescalan a 10 para
    que los rangos de los configs sigan queriendo decir lo mismo.

    `bpm` se mantiene en la firma a proposito: los ocho llamadores lo pasan y
    sacarlo obligaria a tocarlos todos para no ganar nada.

    `bajo_medido`: el bajo viene de `plomo.mezcla.medir` y no de un cue, asi que un
    0 es "el bajo entra en el primer compas" (intro de 2 puntos) y no "no lo vi".
    Sin el flag se conserva el trato viejo, que es lo que esperan post_import y
    recalcular_energia. Para no inventar el 1.4, usar `energia_con_respaldo`.
    """
    score = 0.0

    # Intro tightness (0-2): bass kicks in fast = energetic
    if bass_in_ms is not None and (bass_in_ms > BAJO_DUDOSO_MS or bajo_medido):
        intro_s = bass_in_ms / 1000
        # 0s→2pts, 30s→1.5pts, 60s→1pt, 120s→0pts
        intro_score = max(0.0, 2.0 - intro_s / 60)
        score += intro_score
    else:
        score += 1.0  # unknown = neutral

    # Breakdown tension (0-2.5): longer breakdown = more tension/release
    if breakdown_ms is not None and drop_ms is not None and drop_ms > breakdown_ms:
        breakdown_dur_s = (drop_ms - breakdown_ms) / 1000
        # 30s→0.8, 60s→1.5, 90s→2.0, 120s→2.5
        breakdown_score = min(2.5, breakdown_dur_s / 48)
        score += breakdown_score
    elif breakdown_ms is None and drop_ms is None:
        pass  # no breakdown/drop = ambient, no bonus

    # Drop presence bonus (0-1)
    if drop_ms is not None:
        score += 1.0

    # Peak section length (0-1.5): long post-drop section = high energy
    if drop_ms is not None and outro_ms is not None and outro_ms > drop_ms:
        peak_dur_s = (outro_ms - drop_ms) / 1000
        # 60s→0.5, 120s→1.0, 180s→1.5
        peak_score = min(1.5, peak_dur_s / 120)
        score += peak_score

    # Los cuatro componentes suman como maximo 7.0 (2 + 2.5 + 1 + 1.5). Se
    # reescala a 10 para no tener que reescribir los e_lo/e_hi de cada config.
    score *= 10.0 / 7.0

    return round(min(10.0, max(0.0, score)), 1)


def _de_momentos(bpm: float, m: Momentos, bajo_medido: bool = False) -> float:
    return calculate_energy(bpm, m.bass_in_ms, m.breakdown_ms, m.drop_ms, m.outro_ms, None,
                            bajo_medido=bajo_medido)


def energia_con_respaldo(
    bpm: float,
    cues: Momentos,
    medir: Callable[[], Momentos | None] | None = None,
) -> float | None:
    """La energia, o None si no hay con que calcularla (el comentario queda `E:?`).

    Con los cues completos es la formula de siempre y no se mide nada. Si falta el cue de
    bajo o el drop, se llama a `medir` —que devuelve la estructura medida sobre la grilla de
    Rekordbox (`plomo.mezcla.medir`), o None si no se pudo— y se completa SOLO lo que falta:
    sin drop, el tramo (breakdown, drop, mix-out) sale entero de lo medido; sin cue de
    bajo, el bajo medido. Lo que los cues tienen se conserva.

    Por que no todo medido: medido de punta a punta, el grupo "bajo en 0 con drop" da +1.31
    sobre su energia guardada (muestra de 50, 2026-12-17), porque la intro medida no esta en
    la escala neutral del 60% de la biblioteca. Con la intro de los cues y el tramo medido,
    +0.48; en temas con cues completos, medida contra cues da -0.04 (60 temas, rho 0.71).

    Sin drop en los cues ni en lo medido, None. Un tema sin breakdown medible no es ambient:
    la formula solo sabe puntuar la intro y a uno de groove constante le pondria 2.9, otro
    numero inventado. `medir` es una funcion y no un valor porque medir cuesta abrir el
    audio entero: solo se paga cuando los cues no alcanzan.
    """
    if not cues.incompletos():
        return _de_momentos(bpm, cues)
    medido = medir() if medir is not None else None

    bajo, bajo_medido = cues.bass_in_ms, False
    if bajo is None and medido is not None and medido.bass_in_ms is not None:
        bajo, bajo_medido = medido.bass_in_ms, True

    if cues.drop_ms is not None:
        tramo = cues
    elif medido is not None and medido.drop_ms is not None:
        tramo = medido
    else:
        return None
    return calculate_energy(bpm, bajo, tramo.breakdown_ms, tramo.drop_ms, tramo.outro_ms, None,
                            bajo_medido=bajo_medido)


def _segundos_del_compas(compases: Sequence[float], compas: int) -> float:
    """Inicio del compas segun la grilla; pasado el ultimo, se sigue al paso de la grilla."""
    if compas < len(compases):
        return float(compases[compas])
    paso = (compases[-1] - compases[0]) / (len(compases) - 1) if len(compases) > 1 else 0.0
    return float(compases[-1]) + (compas - len(compases) + 1) * paso


def momentos_medidos(
    bass_in: int,
    breakdown: tuple[int, int] | None,
    mix_out: int,
    compases: Sequence[float],
) -> Momentos:
    """La estructura de `plomo.mezcla.medir` (en compases) a milisegundos sobre la grilla.

    `compases` es el tiempo de cada primer tiempo de compas (`Tema.compases`). Se usa la
    grilla de Rekordbox y no 60/BPM*4 porque el primer compas casi nunca cae en 0 s y un
    tema largo acumula la diferencia.
    """
    def ms(compas: int) -> int:
        return int(round(_segundos_del_compas(compases, compas) * 1000))

    return Momentos(
        bass_in_ms=ms(bass_in),
        breakdown_ms=ms(breakdown[0]) if breakdown else None,
        drop_ms=ms(breakdown[1]) if breakdown else None,
        outro_ms=ms(mix_out),
    )


def comentario_energia(score: float | None, previo: str | None = None) -> str:
    """El comentario de Rekordbox con la energia nueva adelante y el resto como estaba.

    Si el comentario ya empezaba con una energia ("E:1.4 [ambient] | v1:2.6 | ..."), se
    reemplaza esa con su etiqueta; lo demas (el v1:, el comentario del sello) se conserva.
    """
    resto = _ENERGIA_AL_PRINCIPIO.sub("", (previo or "").strip(), count=1).strip()
    energia = DESCONOCIDA if score is None else f"E:{score}"
    return f"{energia} | {resto}" if resto else energia


def leer_energia(comentario: str | None) -> float | None:
    """El numero de energia del comentario, o None si no tiene o si es `E:?`."""
    m = _NUMERO.match(comentario or "")
    return float(m.group(1)) if m else None


def energy_label(score: float) -> str:
    if score < 2.5:
        return "ambient"
    elif score < 4.0:
        return "warmup"
    elif score < 5.5:
        return "build"
    elif score < 7.0:
        return "mid"
    elif score < 8.5:
        return "peak"
    else:
        return "peak+"


def reorder_by_energy_and_camelot(
    tracks: list[dict],
    key_field: str = "key",
    energy_field: str = "energy",
    bpm_field: str = "bpm",
) -> list[dict]:
    """
    Reorder tracks optimizing both Camelot flow and energy progression.

    Energy target curve: ramp up to 75% of set, slight cool-down at end.
    Each step penalizes:
    - Camelot distance > 1 hop
    - Deviation from target energy at that position
    - BPM jumps > 3 BPM
    """
    from .camelot import distance as camelot_distance

    if not tracks:
        return tracks

    n = len(tracks)
    remaining = list(tracks)
    ordered = []

    # Energy target at position i (0-indexed): ramp to 75%, cool to end
    def target_energy(i: int) -> float:
        t = i / max(n - 1, 1)
        peak_t = 0.75
        if t <= peak_t:
            return 2.0 + (t / peak_t) * 6.0   # 2→8
        else:
            decay = (t - peak_t) / (1 - peak_t)
            return 8.0 - decay * 3.0            # 8→5

    # Start with lowest energy track
    remaining.sort(key=lambda t: t.get(energy_field, 5))
    current = remaining.pop(0)
    ordered.append(current)

    while remaining:
        pos = len(ordered)
        te = target_energy(pos)

        def score(candidate: dict) -> float:
            cam = camelot_distance(
                current.get(key_field, "?"),
                candidate.get(key_field, "?")
            )
            energy_dev = abs(candidate.get(energy_field, 5) - te)
            bpm_dev = abs(candidate.get(bpm_field, 122) - current.get(bpm_field, 122)) / 2
            # weights: camelot most important, then energy, then bpm
            return cam * 3.0 + energy_dev * 1.5 + bpm_dev

        remaining.sort(key=score)
        current = remaining.pop(0)
        ordered.append(current)

    return ordered
