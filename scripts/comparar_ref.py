"""Un render propio contra la referencia (un tema real), en las mismas ventanas de compases.

Por que existe. El 2026-11-29 el calco de Keep My Letters se itero cinco vueltas con tres scripts del scratchpad
(vs_kml, timbre_vs_kml, forma_stem) que tenian KML adentro y se borraban con el scratch. Este los junta y los hace
genericos, con las tres mediciones, cada una apagable:

- **mezcla** (--sin-mezcla): dB por octava de la mezcla, normalizada a 1-2 kHz, LUFS y correlacion L/R (250-2000
  Hz) en cada ventana, y cuantas octavas quedan a mas de 2 dB de la referencia;
- **timbre** (--sin-timbre): cada stem de Demucs contra el de la referencia con `rasgos`/`puntaje` de barrido.py,
  en la banda de cada instrumento (kick 30-150, clap 700-5000, hat 5000-11000 del stem drums);
- **forma** (--sin-forma): dB por octava de cada stem, normalizada a SU octava mas fuerte, contra la del real.

Timbre y forma miran una sola ventana (--seccion, por defecto drop) y piden la carpeta de stems ya separada
(`traducir.py` o `separar.py`): aca no se separa.

    python scripts/comparar_ref.py postproduction/render/estudio/arreglo_kml17_live/kml17L.wav \\
        --stems postproduction/stems/htdemucs/kml17L_322_35_1795988557_s0 --json kml17L_ref.json
    python scripts/comparar_ref.py <wav> --sin-timbre --sin-forma                 # solo la mezcla, sin stems
    python scripts/comparar_ref.py <wav nuevo> --stems <carpeta> --base kml17L_ref.json   # --observado listo
    python scripts/comparar_ref.py <wav> --config <json> --ventana drop 96 112   # otra referencia u otra ventana

La referencia por defecto es Keep My Letters (`REF_KML`): el mp3 con la grilla en 0.21 s (el bombo; hasta 2026-11-30 decia
0.32, 110 ms tarde), 122 BPM, ventanas
groove 40-56, breakdown 132-150 y drop 164-180, y los stems de Demucs del tema entero (empiezan en 0). Otra va en un
JSON con la misma forma que `REF_KML` (o bajo la clave "comparar_ref" de unos ajustes); los argumentos pisan al JSON.

**El inicio de los stems.** `separar.py` nombra la carpeta `<tema>_<desde>_<dur>_...` pero el audio empieza en
desde - 10 s (el margen de Demucs). Los numeros de kml17L del 2026-11-29 (timbre 9.77, forma drums 125 +3.0) se
midieron con 322.35, el `desde` de traducir, cuando la carpeta empieza en 312.35: miraban 5 compases antes del drop.
Bien alineado da 10.24 y +3.9. Por eso el inicio se DETECTA correlacionando la suma de los stems contra el audio; si
--stems-desde no coincide, corta (con --forzar-desde se usa igual, para reproducir un numero viejo).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, sosfilt

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from plomo.config import MUSIC_LIBRARY_ROOT  # noqa: E402
from plomo.mezcla_motor import lufs_integrado  # noqa: E402

SR = 44100
BANDAS_MEZCLA = (20, 40, 63, 125, 250, 400, 630, 1000, 2000, 4000, 8000, 16000)
BANDAS_FORMA = (20, 40, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
NORMA_HZ = 1000                     # la mezcla se normaliza a la octava 1-2 kHz
FUERA_DB = 2.0
CORR_BANDA = (250, 2000)
BANDAS_TIMBRE = {"bass": (30, 2000), "other": (150, 8000), "vocals": (150, 8000),
                 "drums_kick": (30, 150), "drums_clap": (700, 5000), "drums_hat": (5000, 11000)}
STEMS_FORMA = ("bass", "drums", "other")
STEMS = ("drums", "bass", "other", "vocals")
MARGEN_DEMUCS_S = 10.0              # separar.MARGEN_S: la carpeta empieza en desde - 10
SR_INICIO = 11025
PLANTILLA_S = 4.0
BUSQUEDA_S = 12.0                   # cubre el error de los 10 s del margen
TOL_INICIO_S = 0.05
CORR_MINIMA = 0.9
# El segundo lugar tiene que errar (1 - correlacion) al menos 3 veces mas que el primero. Una diferencia fija no
# sirve: en Keep My Letters la suma de stems da 0.9994 en su lugar y 0.994 seis compases antes (loops pegados).
DISTINCION = 3.0

REF_KML = {
    "nombre": "KML",
    "referencia": {
        "archivo": str(MUSIC_LIBRARY_ROOT / "Biblioteca" / "2026" /
                       "Tantum, Hyunji-A - Keep My Letters (Simon Vuarambon Remix) [keep my letters].mp3"),
        "corrimiento": 0.21,
        "stems": "postproduction/stems/htdemucs/Tantum__Hyunji-A_-_Keep_My_Letters__Simo_0_446_1792419586_s0",
        "stems_desde": 0.0,
    },
    "bpm": 122,
    "ventanas": {"groove": [40, 56], "breakdown": [132, 150], "drop": [164, 180]},
    "seccion_stems": "drop",
}


@dataclass(frozen=True)
class Referencia:
    nombre: str
    archivo: Path
    corrimiento: float
    bpm: float
    ventanas: dict[str, tuple[int, int]]
    seccion: str
    stems: Path | None = None
    stems_desde: float | None = None

    @property
    def compas_s(self) -> float:
        return 240.0 / self.bpm


def _ruta(texto: str | None) -> Path | None:
    if not texto:
        return None
    p = Path(texto)
    return p if p.is_absolute() else RAIZ / p


def leer_config(ruta: Path | None) -> dict:
    """REF_KML, o el JSON (entero o su clave "comparar_ref")."""
    if ruta is None:
        return REF_KML
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return datos.get("comparar_ref", datos)


def referencia_de(cfg: dict, a: argparse.Namespace) -> Referencia:
    r = cfg.get("referencia", {})
    ventanas = {k: (int(v[0]), int(v[1])) for k, v in cfg.get("ventanas", {}).items()}
    for nombre, c0, c1 in a.ventana or []:
        ventanas[nombre] = (int(c0), int(c1))
    if not ventanas:
        raise SystemExit("sin ventanas: van en el JSON (\"ventanas\") o con --ventana NOMBRE C0 C1")
    seccion = a.seccion or cfg.get("seccion_stems") or list(ventanas)[-1]
    if seccion not in ventanas:
        raise SystemExit(f"la seccion {seccion!r} no esta entre las ventanas {list(ventanas)}")
    archivo = _ruta(a.ref or r.get("archivo"))
    if archivo is None or not archivo.exists():
        raise SystemExit(f"no esta el audio de la referencia: {archivo}")
    bpm = a.bpm or cfg.get("bpm")
    if not bpm:
        raise SystemExit("falta el bpm: --bpm o \"bpm\" en el JSON")
    return Referencia(
        nombre=a.nombre_ref or cfg.get("nombre", archivo.stem[:20]), archivo=archivo,
        corrimiento=float(a.ref_corrimiento if a.ref_corrimiento is not None else r.get("corrimiento", 0.0)),
        bpm=float(bpm), ventanas=ventanas, seccion=seccion, stems=_ruta(a.ref_stems or r.get("stems")),
        stems_desde=a.ref_stems_desde if a.ref_stems_desde is not None else r.get("stems_desde"))


# ------------------------------------------------------------------ mezcla
def bandas_db(y: np.ndarray, sr: int, bordes: tuple[int, ...]) -> np.ndarray:
    """Energia por banda (dB) del espectro de todo el tramo, con ventana de Hann."""
    S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    f = np.fft.rfftfreq(len(y), 1 / sr)
    return 10 * np.log10(np.array([S[(f >= a) & (f < b)].sum()
                                   for a, b in zip(bordes[:-1], bordes[1:])]) + 1e-20)


def espectro_mezcla(est: np.ndarray, sr: int = SR) -> dict:
    """est (2, n): bandas normalizadas a 1-2 kHz, LUFS integrado y correlacion L/R en 250-2000 Hz."""
    e = bandas_db(est.mean(axis=0), sr, BANDAS_MEZCLA)
    sos = butter(4, CORR_BANDA, "bandpass", fs=sr, output="sos")
    corr = float(np.corrcoef(sosfilt(sos, est[0]), sosfilt(sos, est[1]))[0, 1])
    return {"bandas": e - e[BANDAS_MEZCLA.index(NORMA_HZ)], "lufs": lufs_integrado(est.T, sr), "corr": corr}


def comparar_ventana(yo: dict, ref: dict) -> dict:
    dif = yo["bandas"] - ref["bandas"]
    return {"dif_db": dif, "lufs_dif": yo["lufs"] - ref["lufs"], "corr": yo["corr"], "corr_ref": ref["corr"],
            "fuera": int((np.abs(dif) > FUERA_DB).sum())}


def _estereo(archivo: Path, desde: float, dur: float) -> np.ndarray:
    st = librosa.load(archivo, sr=SR, mono=False, offset=desde, duration=dur)[0]
    st = np.vstack([st, st]) if st.ndim == 1 else st
    if st.shape[1] < 0.99 * dur * SR:
        raise SystemExit(f"{archivo.name}: no llega a {desde + dur:.1f} s (tiene menos audio que la ventana)")
    return st


def medir_mezcla(audio: Path, corrimiento: float, ref: Referencia) -> dict:
    fuera = {}
    for nombre, (c0, c1) in ref.ventanas.items():
        dur = (c1 - c0) * ref.compas_s
        yo = espectro_mezcla(_estereo(audio, corrimiento + c0 * ref.compas_s, dur))
        real = espectro_mezcla(_estereo(ref.archivo, ref.corrimiento + c0 * ref.compas_s, dur))
        fuera[nombre] = comparar_ventana(yo, real)
    return fuera


# ------------------------------------------------------------------ inicio de los stems
def inicio_por_nombre(carpeta: Path) -> float | None:
    """Lo que dice el nombre que puso separar.py: <tema>_<desde>_<dur>[_<mtime>][_s0] -> desde - 10."""
    m = re.search(r"_(\d+)_(\d+)(?:_\d{6,})?(?:_s\d+)?$", carpeta.name)
    return max(0.0, int(m.group(1)) - MARGEN_DEMUCS_S) if m else None


def _correlacion_normalizada(plantilla: np.ndarray, y: np.ndarray) -> np.ndarray:
    n = len(plantilla)
    if len(y) < n:
        return np.zeros(0)
    num = fftconvolve(y, plantilla[::-1], mode="valid")
    acum = np.concatenate([[0.0], np.cumsum(y.astype(np.float64) ** 2)])
    energia = np.maximum(acum[n:] - acum[:-n], 0.0)
    return num / (np.sqrt(energia * float((plantilla ** 2).sum())) + 1e-12)


def _pico(plantilla: np.ndarray, y: np.ndarray, sr: int) -> tuple[int, float, float]:
    """(muestra del mejor lugar, su correlacion, la mejor correlacion lejos de ahi)."""
    ncc = _correlacion_normalizada(plantilla, y)
    if not ncc.size:
        return -1, 0.0, 1.0
    i = int(np.argmax(ncc))
    lejos = np.abs(np.arange(ncc.size) - i) > TOL_INICIO_S * sr
    return i, float(ncc[i]), float(ncc[lejos].max()) if lejos.any() else -1.0


def _plantilla(carpeta: Path, t_p: float, sr: int) -> np.ndarray:
    return sum(librosa.load(carpeta / f"{s}.wav", sr=sr, mono=True, offset=t_p, duration=PLANTILLA_S)[0]
               for s in STEMS if (carpeta / f"{s}.wav").exists())


def detectar_inicio(carpeta: Path, audio: Path, cerca: float | None = None) -> float | None:
    """Segundo del audio donde empieza la carpeta de stems: la suma de los stems ES la mezcla. None si no hay un
    pico claro (correlacion baja, o dos lugares que se parecen igual: un loop que se repite identico).

    Sin `cerca`, primero una pasada gruesa a 11 kHz por todo el audio. La decision va siempre a 44.1 kHz y cerca:
    a 11 kHz la plantilla cae entre dos muestras y el pico verdadero baja (en la prueba, 0.994 contra 0.991 de un
    pulso corrido)."""
    largo = sf.info(str(carpeta / "drums.wav")).duration
    t_p = int(max(0.0, min(largo / 2, largo - PLANTILLA_S)) * SR) / SR   # del medio: el arranque puede ser silencio
    if cerca is None:
        i, _, _ = _pico(_plantilla(carpeta, t_p, SR_INICIO), librosa.load(audio, sr=SR_INICIO, mono=True)[0],
                        SR_INICIO)
        if i < 0:
            return None
        cerca = i / SR_INICIO - t_p
    desde = int(max(0.0, cerca + t_p - BUSQUEDA_S) * SR) / SR
    y = librosa.load(audio, sr=SR, mono=True, offset=desde, duration=2 * BUSQUEDA_S + PLANTILLA_S)[0]
    i, mejor, segundo = _pico(_plantilla(carpeta, t_p, SR), y, SR)
    if i < 0 or mejor < CORR_MINIMA or (1 - segundo) < DISTINCION * max(1 - mejor, 1e-9):
        return None
    return round(desde + i / SR - t_p, 3)


def resolver_inicio(carpeta: Path, audio: Path, dado: float | None, forzar: bool = False) -> tuple[float, float | None]:
    """(inicio que se usa, inicio detectado). Corta si el dado no coincide con el audio."""
    detectado = detectar_inicio(carpeta, audio, dado if dado is not None else inicio_por_nombre(carpeta))
    if dado is None:
        if detectado is None:
            raise SystemExit(f"no se pudo detectar donde empiezan los stems de {carpeta.name}: pasar --stems-desde")
        return detectado, detectado
    if detectado is None:
        print(f"  AVISO: no se pudo verificar el inicio de {carpeta.name}; se usa {dado}")
    elif abs(detectado - dado) > TOL_INICIO_S:
        msg = (f"los stems de {carpeta.name} empiezan en {detectado:.2f} s del audio, no en {dado:.2f} "
               f"(la carpeta de separar.py empieza {MARGEN_DEMUCS_S:.0f} s antes de su 'desde')")
        if not forzar:
            raise SystemExit(f"  {msg}. Con --forzar-desde se usa {dado} igual.")
        print(f"  AVISO: {msg}; se usa {dado} por --forzar-desde")
    return dado, detectado


# ------------------------------------------------------------------ timbre y forma por stem
def _stem(carpeta: Path, stem: str, offset: float, dur: float, sr: int) -> np.ndarray:
    if offset < 0:
        raise SystemExit(f"{carpeta.name}: la ventana empieza {-offset:.1f} s antes que los stems")
    y = librosa.load(carpeta / f"{stem}.wav", sr=sr, mono=True, offset=offset, duration=dur)[0]
    if len(y) < 0.99 * dur * sr:
        raise SystemExit(f"{carpeta.name}/{stem}.wav no cubre la ventana ({offset:.1f}+{dur:.1f} s)")
    return y


def _offsets(ref: Referencia, corrimiento: float, stems_desde: float, ref_desde: float) -> tuple[float, float, float]:
    c0, c1 = ref.ventanas[ref.seccion]
    dur = (c1 - c0) * ref.compas_s
    return corrimiento + c0 * ref.compas_s - stems_desde, ref.corrimiento + c0 * ref.compas_s - ref_desde, dur


def forma(y: np.ndarray, sr: int = SR) -> np.ndarray:
    """dB por octava normalizada a la octava mas fuerte: la forma, sin el nivel."""
    e = bandas_db(y, sr, BANDAS_FORMA)
    return e - e.max()


def medir_forma(carpeta: Path, ref_carpeta: Path, offs: tuple[float, float, float]) -> dict:
    yo_off, ref_off, dur = offs
    fuera = {}
    for stem in STEMS_FORMA:
        r = forma(_stem(ref_carpeta, stem, ref_off, dur, SR))
        p = forma(_stem(carpeta, stem, yo_off, dur, SR))
        fuera[stem] = {"ref": r, "dif": p - r}
    return fuera


def medir_timbre(carpeta: Path, ref_carpeta: Path, offs: tuple[float, float, float]) -> dict:
    from barrido import SR as SR_B, puntaje, rasgos     # pesado (pedalboard): solo si se mide el timbre
    yo_off, ref_off, dur = offs
    fuera = {}
    for clave, (lo, hi) in BANDAS_TIMBRE.items():
        stem = clave.split("_")[0]
        r = rasgos(_stem(ref_carpeta, stem, ref_off, dur, SR_B), lo, hi)
        c = rasgos(_stem(carpeta, stem, yo_off, dur, SR_B), lo, hi)
        fuera[clave] = {"puntaje": puntaje(r, c), **{k: [c[k], r[k]] for k in ("cresta", "centroide", "cobertura")}}
    return fuera


# ------------------------------------------------------------------ salida
def dimensiones(res: dict, nombre: str) -> dict[str, float]:
    """Los numeros con nombre fijo, para `aprender.py cerrar --observado dim=base:rama`."""
    d: dict[str, float] = {}
    for sec, v in res.get("mezcla", {}).items():
        for hz, x in zip(BANDAS_MEZCLA, v["dif_db"]):
            d[f"{sec} {hz} vs {nombre}"] = round(float(x), 2)
        d[f"{sec} LUFS vs {nombre}"] = round(float(v["lufs_dif"]), 2)
        d[f"{sec} corr"] = round(v["corr"], 3)
        d[f"{sec} >2dB vs {nombre}"] = v["fuera"]
    if "timbre" in res:
        for clave, v in res["timbre"]["stems"].items():
            d[f"timbre {clave} vs {nombre}"] = round(v["puntaje"], 2)
        d[f"timbre total vs {nombre}"] = round(res["timbre"]["total"], 2)
    for stem, v in res.get("forma", {}).get("stems", {}).items():
        for hz, x in zip(BANDAS_FORMA, v["dif"]):
            d[f"forma {stem} {hz} vs {nombre}"] = round(float(x), 2)
    return d


def observados(base: dict[str, float], rama: dict[str, float]) -> list[str]:
    return [f"{k}={base[k]:g}:{rama[k]:g}" for k in rama if k in base]


def _mostrar(res: dict, ref: Referencia) -> None:
    print(f"\n  {Path(res['audio']).name} contra {ref.nombre} ({ref.bpm:g} BPM, "
          f"grilla del real en {ref.corrimiento} s)")
    if "mezcla" in res:
        print(f"  mezcla por octava, normalizada a 1-2 kHz (dB contra {ref.nombre})")
        for sec, v in res["mezcla"].items():
            bandas = " ".join(f"{hz}:{x:+.1f}" for hz, x in zip(BANDAS_MEZCLA, v["dif_db"]))
            print(f"    {sec:<9} {bandas} | LUFS {v['lufs_dif']:+.1f} corr {v['corr']:.2f}/{v['corr_ref']:.2f}"
                  f" | >2dB: {v['fuera']}")
    c0, c1 = ref.ventanas[ref.seccion]
    if "timbre" in res:
        print(f"  timbre por stem en {ref.seccion} ({c0}-{c1}), stems desde {res['stems_desde']} s (propio/real)")
        for clave, v in res["timbre"]["stems"].items():
            print(f"    {clave:<11} {v['puntaje']:5.2f}   cresta {v['cresta'][0]:5.1f}/{v['cresta'][1]:5.1f}  "
                  f"centroide {v['centroide'][0]:6.0f}/{v['centroide'][1]:6.0f}  "
                  f"cobertura {v['cobertura'][0]:.0%}/{v['cobertura'][1]:.0%}")
        print(f"    total       {res['timbre']['total']:5.2f}")
    if "forma" in res:
        print(f"  forma por octava en {ref.seccion}, normalizada a la octava mas fuerte de cada stem")
        print("              " + " ".join(f"{hz:>6}" for hz in BANDAS_FORMA[:-1]))
        for stem, v in res["forma"]["stems"].items():
            print(f"    {stem:<6} {ref.nombre[:4]:<4} " + " ".join(f"{x:6.1f}" for x in v["ref"]))
            print(f"    {stem:<6} dif  " + " ".join(f"{x:+6.1f}" for x in v["dif"]))


def _serializable(x):
    if isinstance(x, np.ndarray):
        return [round(float(v), 3) for v in x]
    if isinstance(x, dict):
        return {k: _serializable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_serializable(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), 4)
    return x


# ------------------------------------------------------------------ todo junto
def comparar(audio: Path, ref: Referencia, corrimiento: float = 0.0, stems: Path | None = None,
             stems_desde: float | None = None, mezcla: bool = True, timbre: bool = True, form: bool = True,
             forzar_desde: bool = False) -> dict:
    res: dict = {"audio": str(audio), "referencia": ref.nombre, "archivo_ref": str(ref.archivo), "bpm": ref.bpm,
                 "corrimiento": corrimiento, "corrimiento_ref": ref.corrimiento,
                 "ventanas": {k: list(v) for k, v in ref.ventanas.items()}, "seccion": ref.seccion}
    if mezcla:
        res["mezcla"] = medir_mezcla(audio, corrimiento, ref)
    if timbre or form:
        if stems is None or ref.stems is None:
            raise SystemExit("timbre y forma piden --stems (la carpeta propia) y los stems de la referencia; "
                             "si no, --sin-timbre --sin-forma")
        desde, detectado = resolver_inicio(stems, audio, stems_desde, forzar_desde)
        ref_desde, _ = resolver_inicio(ref.stems, ref.archivo, ref.stems_desde)
        res.update(stems=str(stems), stems_desde=desde, stems_desde_detectado=detectado, ref_stems_desde=ref_desde)
        offs = _offsets(ref, corrimiento, desde, ref_desde)
        if timbre:
            st = medir_timbre(stems, ref.stems, offs)
            res["timbre"] = {"stems": st, "total": sum(v["puntaje"] for v in st.values())}
        if form:
            res["forma"] = {"bandas_hz": list(BANDAS_FORMA[:-1]), "stems": medir_forma(stems, ref.stems, offs)}
    if mezcla:
        res["bandas_mezcla_hz"] = list(BANDAS_MEZCLA[:-1])
    res["dimensiones"] = dimensiones(res, ref.nombre)
    return res


def _argumentos() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio", type=Path, help="el render propio (wav), con la grilla en --corrimiento")
    ap.add_argument("--config", type=Path, help="JSON con la referencia (por defecto REF_KML)")
    ap.add_argument("--ref", help="audio de la referencia")
    ap.add_argument("--nombre-ref", dest="nombre_ref")
    ap.add_argument("--ref-corrimiento", dest="ref_corrimiento", type=float, help="segundo del compas 0 del real")
    ap.add_argument("--corrimiento", type=float, default=0.0, help="segundo del compas 0 del propio")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--ventana", nargs=3, action="append", metavar=("NOMBRE", "C0", "C1"),
                    help="compases [C0, C1); se repite; pisa la del JSON con el mismo nombre")
    ap.add_argument("--seccion", help="la ventana de timbre y forma (por defecto drop)")
    ap.add_argument("--stems", type=Path, help="carpeta de Demucs del propio (traducir.py / separar.py)")
    ap.add_argument("--stems-desde", dest="stems_desde", type=float,
                    help="segundo del audio donde empieza esa carpeta; si falta, se detecta")
    ap.add_argument("--forzar-desde", dest="forzar_desde", action="store_true",
                    help="usa --stems-desde aunque no coincida con el audio (reproducir un numero viejo)")
    ap.add_argument("--ref-stems", dest="ref_stems")
    ap.add_argument("--ref-stems-desde", dest="ref_stems_desde", type=float)
    ap.add_argument("--sin-mezcla", dest="mezcla", action="store_false")
    ap.add_argument("--sin-timbre", dest="timbre", action="store_false")
    ap.add_argument("--sin-forma", dest="forma", action="store_false")
    ap.add_argument("--json", type=Path, help="guarda todo, con 'dimensiones' para aprender.py")
    ap.add_argument("--base", type=Path, help="un --json anterior: imprime los --observado base:rama")
    return ap


def main() -> None:
    a = _argumentos().parse_args()
    if not a.audio.exists():
        raise SystemExit(f"no existe {a.audio}")
    ref = referencia_de(leer_config(a.config), a)
    res = comparar(a.audio, ref, a.corrimiento, a.stems, a.stems_desde, a.mezcla, a.timbre, a.forma,
                   a.forzar_desde)
    _mostrar(res, ref)
    if a.json:
        a.json.write_text(json.dumps(_serializable(res), ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n  {a.json}")
    if a.base:
        base = json.loads(a.base.read_text(encoding="utf-8"))["dimensiones"]
        print("\n  para aprender.py cerrar:")
        print("   " + " ".join(f'--observado "{o}"' for o in observados(base, res["dimensiones"])))


if __name__ == "__main__":
    main()
