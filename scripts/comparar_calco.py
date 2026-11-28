"""Mide un render del estudio contra su referencia, por el mismo camino, y da UNA distancia.

Por que existe. `iterar.py` compara veinte filas y deja la decision al que lee; para
un experimento con varias ramas hace falta un numero que diga cual quedo mas cerca,
y la lista de lo que mas aleja para elegir el proximo. La distancia es el promedio de
los desvios NORMALIZADOS por su tolerancia (el ruido de medicion de cada dimension):
0 es indistinguible con estos instrumentos, 1 es estar en el borde de la tolerancia
en promedio. Cada desvio se topa en 3 para que una dimension rota no tape a las demas.

Que entra, todo medido igual en los dos lados (Demucs sobre la referencia Y sobre el
render, porque lo propio y lo ajeno se miden por el mismo camino):

- las 20 filas de `iterar.py` (densidades, cobertura, sidechain, colas, ancho, cresta,
  niveles entre grupos);
- el balance tonal de la mezcla en tercios de octava, 30 Hz-16 kHz, cada lado
  relativo a su propia energia (lo que mira un Tonal Balance: no el volumen, la forma);
- el timbre por stem (`timbre.py`: cresta espectral y centroide), que es lo que separaba
  "ringtone" de "produccion" cuando las veinte filas daban bien;
- el ancho estereo de la mezcla en graves, medios y agudos;
- la variacion entre compases (`juzgar.variacion`).

Lo que NO dice: si suena a tema real. Eso lo dice la prueba ciega (`prueba_ciega.py`).
Esto dice que tan lejos esta y POR DONDE, que es lo que se puede atacar.

    python scripts/comparar_calco.py data/estudio/calco_interlocutor.json v0
    python scripts/comparar_calco.py <receta> v0 rama_a rama_b     # varias ramas, ranking
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import librosa
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from plomo.candado import candado  # noqa: E402
from iterar import DIMENSIONES, comparar, medir_cacheado  # noqa: E402
from juzgar import variacion  # noqa: E402
from separar import MARGEN_S, separar  # noqa: E402
from timbre import BUSES, medir  # noqa: E402
from traducir import COMPASES, traducir  # noqa: E402

SR = 44100
TOPE = 3.0
TOL_TONAL_DB = 1.5        # entre dos fragmentos del mismo drop, el tercio que mas se mueve
TOL_CRESTA_DB = 2.0
TOL_CENTROIDE = 0.15      # fraccion del centroide de la referencia
TOL_ANCHO = 0.10
TOL_VARIACION = 0.35
TOL_PISO_DB = 2.0         # sin calibrar: la fase 0 de la ronda 2 dice si el real la sostiene
BANDAS_PISO = {"6-12k": (6000, 12000), "12-20k": (12000, 20000)}
TERCIOS = 1000 * 2 ** (np.arange(-15, 13) / 3)          # 31 Hz .. 16 kHz
BANDAS_ANCHO = {"graves": (30, 200), "medios": (200, 2000), "agudos": (2000, 16000)}
CARPETA = RAIZ / "postproduction" / "render" / "estudio"


CANDADO = RAIZ / "postproduction" / "stems" / ".demucs.lock"
INSTRUMENTO = ("scripts/comparar_calco.py", "scripts/traducir.py", "scripts/separar.py",
               "scripts/timbre.py", "scripts/juzgar.py", "scripts/iterar.py",
               "src/plomo/estudio.py", "src/plomo/vst.py")


def version_instrumento() -> dict:
    """El sello de la vara: dos medidas con hash distinto no se comparan entre si."""
    import hashlib
    h = hashlib.sha256()
    for rel in INSTRUMENTO:
        h.update((RAIZ / rel).read_bytes())
    return {"hash": h.hexdigest()[:12], "modo": "ventana exacta + bpm de la receta + demucs sin shifts"}


def _dur(bpm: float, compases: int) -> float:
    return compases * 4 * 60.0 / bpm


def balance_tonal(y: np.ndarray, sr: int) -> np.ndarray:
    """dB por tercio de octava, relativo a la energia total (la forma, no el nivel)."""
    S = np.abs(librosa.stft(y, n_fft=8192, hop_length=2048)) ** 2
    f = librosa.fft_frequencies(sr=sr, n_fft=8192)
    e = S.mean(axis=1)
    bandas = []
    for fc in TERCIOS:
        m = (f >= fc / 2 ** (1 / 6)) & (f < fc * 2 ** (1 / 6))
        bandas.append(e[m].sum() if m.any() else 1e-20)
    b = np.array(bandas)
    return 10 * np.log10(b / b.sum() + 1e-20)


def ancho(est: np.ndarray, sr: int) -> dict[str, float]:
    """Energia del lado sobre la del medio, por banda (0 = mono)."""
    from scipy.signal import butter, sosfiltfilt
    medio, lado = (est[0] + est[1]) / 2, (est[0] - est[1]) / 2
    fuera = {}
    for nombre, (lo, hi) in BANDAS_ANCHO.items():
        sos = butter(4, [lo, min(hi, sr / 2 - 100)], "bandpass", fs=sr, output="sos")
        m, s = sosfiltfilt(sos, medio), sosfiltfilt(sos, lado)
        fuera[nombre] = float(np.sqrt((s ** 2).mean() / max((m ** 2).mean(), 1e-12)))
    return fuera


def piso_agudo(y: np.ndarray, sr: int) -> dict[str, float]:
    """p10 de la energia por cuadro sobre la media, en dB, por banda aguda.

    Por que (ronda 1, productor y aprendizaje): "aire suena" satura en 1.0 en todos los
    renders y no puede ver una cama de aire; el piso del agudo entre golpe y golpe si
    (real 7.0 / -2.9 dB contra -7.1 / -19.2 de v1_comun)."""
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512)) ** 2
    f = librosa.fft_frequencies(sr=sr, n_fft=2048)
    fuera = {}
    for nombre, (lo, hi) in BANDAS_PISO.items():
        e = S[(f >= lo) & (f < min(hi, sr / 2))].sum(axis=0) + 1e-20
        fuera[nombre] = float(10 * np.log10(np.percentile(e, 10) / e.mean()))
    return fuera


def _mezcla(archivo: Path, desde: float, dur: float) -> np.ndarray:
    y, _ = librosa.load(archivo, sr=SR, mono=False, offset=desde, duration=dur)
    return np.atleast_2d(y) if y.ndim > 1 else np.vstack([y, y])


def _stems(archivo: Path, desde: float) -> dict[str, np.ndarray]:
    dur = COMPASES * 4 * 60.0 / 121.0 + 4.0          # el mismo pedido que hace traducir()
    rutas = separar(archivo, desde, dur)
    recorte = min(desde, MARGEN_S)
    return {n: librosa.load(p, sr=22050, mono=True, offset=recorte, duration=dur - 4.0)[0]
            for n, p in rutas.items()}


def perfil(archivo: Path, desde: float, bpm: float, compases: int, es_ref: bool,
           bpm_fijo: bool = False) -> dict:
    """Todo lo que se compara, de un lado. Con `bpm_fijo`, traducir usa el bpm de la receta."""
    dur = _dur(bpm, compases)
    mezcla = _mezcla(archivo, desde, dur)
    with candado(CANDADO):          # un Demucs por vez en la GPU
        stems = _stems(archivo, desde)
        trad = (medir_cacheado(archivo, desde) if es_ref else
                traducir(archivo, desde, bpm_fijo=bpm if bpm_fijo else None))
    return {
        "traducir": trad,
        "tonal": balance_tonal(mezcla.mean(axis=0), SR).tolist(),
        "ancho": ancho(mezcla, SR),
        "piso": piso_agudo(mezcla.mean(axis=0), SR),
        "timbre": {bus: medir(stems[stem], lo, hi) for bus, (stem, lo, hi) in BUSES.items()
                   if stem in stems},
        "variacion": variacion(librosa.resample(mezcla.mean(axis=0), orig_sr=SR, target_sr=22050),
                               bpm=bpm),
    }


def _desvios(ref: dict, prop: dict) -> list[tuple[str, float, float, float]]:
    """(dimension, referencia, propio, desvio normalizado con signo)."""
    filas = []
    tol = {n: t for n, _, t, _ in DIMENSIONES}
    for nombre, a, b, _ in comparar(ref["traducir"], prop["traducir"]):
        if a is not None and b is not None:
            filas.append((nombre, a, b, (b - a) / tol[nombre]))
    dt = np.array(prop["tonal"]) - np.array(ref["tonal"])
    filas.append(("balance tonal (media |dB|)", 0.0, float(np.abs(dt).mean()),
                  float(np.abs(dt).mean()) / TOL_TONAL_DB))
    for bus in ref["timbre"]:
        r, p = ref["timbre"][bus], prop["timbre"].get(bus)
        if r and p:
            filas.append((f"cresta espectral {bus}", r["cresta"], p["cresta"],
                          (p["cresta"] - r["cresta"]) / TOL_CRESTA_DB))
            filas.append((f"centroide {bus}", r["centroide"], p["centroide"],
                          (p["centroide"] - r["centroide"]) / (TOL_CENTROIDE * r["centroide"])))
    for banda in BANDAS_ANCHO:
        filas.append((f"ancho mezcla {banda}", ref["ancho"][banda], prop["ancho"][banda],
                      (prop["ancho"][banda] - ref["ancho"][banda]) / TOL_ANCHO))
    for banda in BANDAS_PISO:
        if "piso" in ref and "piso" in prop:
            filas.append((f"piso agudo {banda}", ref["piso"][banda], prop["piso"][banda],
                          (prop["piso"][banda] - ref["piso"][banda]) / TOL_PISO_DB))
    filas.append(("variacion entre compases", ref["variacion"], prop["variacion"],
                  (prop["variacion"] - ref["variacion"]) / TOL_VARIACION))
    return filas


def tercios_peores(ref: dict, prop: dict, n: int = 4) -> list[str]:
    dt = np.array(prop["tonal"]) - np.array(ref["tonal"])
    orden = np.argsort(-np.abs(dt))[:n]
    return [f"{TERCIOS[i]:.0f} Hz {dt[i]:+.1f} dB" for i in orden]


def distancia(filas: list) -> float:
    return float(np.mean([min(abs(d), TOPE) for *_, d in filas]))


def medir_rama(receta: dict, etiqueta: str, ref: dict, bpm_fijo: bool = False,
               instrumento: dict | None = None) -> dict:
    carpeta = CARPETA / receta["nombre"]
    wav = carpeta / f"{etiqueta}.wav"
    if not wav.exists():
        sys.exit(f"no existe {wav}: renderizar primero con scripts/estudio.py")
    previa = carpeta / f"{etiqueta}_medida.json"
    if instrumento and previa.exists() and previa.stat().st_mtime > wav.stat().st_mtime:
        m = json.loads(previa.read_text(encoding="utf-8"))
        if (m.get("instrumento") or {}).get("hash") == instrumento["hash"]:
            return m            # ya medida con esta misma vara y despues del render
    prop = perfil(wav, 0.0, receta["bpm"], receta["compases"], es_ref=False, bpm_fijo=bpm_fijo)
    filas = _desvios(ref, prop)
    salida = {"etiqueta": etiqueta, "instrumento": instrumento,
              "distancia": round(distancia(filas), 3),
              "fuera": [f[0] for f in filas if abs(f[3]) > 1],
              "tercios_peores": tercios_peores(ref, prop),
              "filas": [{"dimension": f[0], "ref": f[1], "propio": f[2], "desvio": round(f[3], 2)}
                        for f in filas]}
    (carpeta / f"{etiqueta}_medida.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return salida


def control(receta_nombre: str) -> dict | None:
    """El real contra si mismo (otro tramo del mismo drop): el piso de la distancia.

    Medido el 2026-11-28: el drop de Interlocutor contra sus compases 153-168 da 0.66,
    con 7 dimensiones "fuera". Esas varian dentro del mismo tema: perseguirlas al
    numero exacto es perseguir ruido, y se marcan como ruidosas."""
    ruta = CARPETA / receta_nombre / "control_real_medida.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


def mostrar(m: dict, ctl: dict | None = None) -> None:
    ruidosas = {f["dimension"] for f in ctl["filas"] if abs(f["desvio"]) > 1} if ctl else set()
    piso = f"   piso (el real contra si mismo): {ctl['distancia']:.2f}" if ctl else ""
    print(f"\n  {m['etiqueta']}: distancia {m['distancia']:.2f}   "
          f"({len(m['fuera'])} de {len(m['filas'])} fuera de tolerancia){piso}")
    for f in sorted(m["filas"], key=lambda f: -abs(f["desvio"])):
        marca = "->" if abs(f["desvio"]) > 1 else "  "
        nota = "   (ruidosa: el real tampoco la sostiene)" if f["dimension"] in ruidosas else ""
        print(f"  {marca}{f['dimension']:<28} ref {f['ref']:9.2f}   propio {f['propio']:9.2f}   "
              f"desvio {f['desvio']:+5.1f}{nota}")
    print(f"  tercios que mas se alejan: {', '.join(m['tercios_peores'])}")


def ventana_ref(receta: dict) -> Path:
    """Un clip del real con la ventana EXACTA del render: mismo arranque, mismo largo.

    Medido el 2026-11-28 (productor): por el camino de `traducir`/`separar` la
    referencia entraba 0.448 s antes (la clave del cache es `int(desde)`) y duraba
    ~18 compases (la duracion se calcula a 121 BPM), con el arranque de la capa que
    crece en el 144-152 adentro. Con el clip, real y render se miden igual: un wav de
    16 compases que empieza en 0."""
    destino = CARPETA / receta["nombre"] / "ref_ventana.wav"
    if not destino.exists():
        import soundfile as sf
        r = receta["referencia"]
        y = _mezcla(Path(r["archivo"]), r["desde"], _dur(receta["bpm"], receta["compases"]))
        destino.parent.mkdir(parents=True, exist_ok=True)
        sf.write(destino, y.T, SR, subtype="PCM_24")
    return destino


def ruido(receta: dict, etiquetas: list[str]) -> dict:
    """Dispersion entre REPLICAS de la misma receta: el ruido contra el que se lee un efecto.

    Un patch de Surge con fases libres da otro audio en cada render, y Demucs suma lo
    suyo. Un cambio de una rama que no sale de este rango no movio nada."""
    carpeta = CARPETA / receta["nombre"]
    medidas = [json.loads((carpeta / f"{e}_medida.json").read_text(encoding="utf-8")) for e in etiquetas]
    dims: dict[str, list[float]] = {}
    for m in medidas:
        for f in m["filas"]:
            dims.setdefault(f["dimension"], []).append(float(f["propio"]))
        dims.setdefault("distancia", []).append(float(m["distancia"]))
    salida = {"replicas": etiquetas,
              "dimensiones": {d: {"valores": v, "media": float(np.mean(v)), "sd": float(np.std(v, ddof=1)),
                                  "rango": float(max(v) - min(v))} for d, v in dims.items()}}
    (carpeta / "ruido.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    return salida


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("receta", type=Path)
    ap.add_argument("etiquetas", nargs="+")
    ap.add_argument("--ventana-vieja", action="store_true",
                    help="el modo de la ronda 1 (real por medir_cacheado, tempo adivinado): solo para reproducirla")
    ap.add_argument("--replicas", action="store_true",
                    help="las etiquetas son replicas de la misma receta: escribe ruido.json")
    args = ap.parse_args()
    receta = json.loads(args.receta.read_text(encoding="utf-8"))
    r = receta["referencia"]
    if args.ventana_vieja:
        ref = perfil(Path(r["archivo"]), r["desde"], receta["bpm"], receta["compases"], es_ref=True)
        medidas = [medir_rama(receta, e, ref) for e in args.etiquetas]
    else:
        inst = version_instrumento()
        ref = perfil(ventana_ref(receta), 0.0, receta["bpm"], receta["compases"], es_ref=False,
                     bpm_fijo=True)
        medidas = [medir_rama(receta, e, ref, bpm_fijo=True, instrumento=inst) for e in args.etiquetas]
    if args.replicas:
        rd = ruido(receta, args.etiquetas)["dimensiones"]
        print("\n  ruido entre replicas (rango):")
        for d, v in sorted(rd.items(), key=lambda kv: -kv[1]["rango"])[:12]:
            print(f"    {d:<28} {v['rango']:8.3f}   ({', '.join(f'{x:.3g}' for x in v['valores'])})")
    ctl = control(receta["nombre"])
    for m in medidas:
        mostrar(m, ctl)
    if len(medidas) > 1:
        print("\n  ranking:")
        for m in sorted(medidas, key=lambda m: m["distancia"]):
            print(f"    {m['distancia']:.3f}  {m['etiqueta']}")


if __name__ == "__main__":
    main()
