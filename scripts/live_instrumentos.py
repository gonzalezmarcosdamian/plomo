"""Los instrumentos los toca Ableton: una pista MIDI por instrumento con un preset de Live, todas grabadas en UNA pasada.

Por que existe. El DJ sobre el calco con patches de Surge y one-shots de la Core Library (2026-11-30): "sigue siendo
choto" y "cambia enfoque con los instrumentos por que suena mal". Live 12 Suite trae cientos de presets armados por
sus disenadores (Analog, Drift, Wavetable: 348 de bajo, 329 de pad) y 159 kits de bateria, mas cerca de los
analogicos de Simon (Minitaur, Virus) que los patches de fabrica de Surge. Live no exporta (Trial), pero puede
GRABAR varias pistas a la vez: cada pista MIDI suena en una pista de audio que la toma de entrada ("Post FX"), y una
sola pasada en tiempo real deja un stem seco por instrumento.

Dos modos:
- `barrido`: N presets tocan la misma frase (los compases que se pidan de una pista del arreglo); una pasada corta
  graba todos y se rankean contra el stem de Demucs del real con los rasgos de `barrido.py`.
- `tocar`: cada pista elegida toca el tema entero; la toma entra al estudio como fuente "audio" (`estudio.py`), y el
  estudio le pone la forma compas a compas, la cadena, el sidechain y el master. Escribe un arreglo nuevo.

Una pista "Marca" toca un rim en el pulso 0: su ataque da el inicio exacto de todas las tomas (graban juntas, misma
latencia). Necesita Live abierto con AbletonOSC (y el handler de remote_scripts/abletonosc).

    python scripts/live_instrumentos.py barrido data/estudio/arreglos/arreglo_kml19.json --pista bajo --stem bass \\
        --banda 30 2000 --desde 164 --compases 8 --presets "Analog Bass.adg" "Deep Bass.adv" "Thick Bass.adg"
    python scripts/live_instrumentos.py tocar data/estudio/arreglos/arreglo_kml19.json data/estudio/live/instrumentos_v1.json \\
        --salida postproduction/render/estudio/kml20_tomas --arreglo-nuevo data/estudio/arreglos/arreglo_kml20.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
from plomo import estudio  # noqa: E402
from plomo.live import Live  # noqa: E402
import render as R  # noqa: E402  (_wavs, copiar_liberado)

PRIMERA = 4                     # las pistas 0-3 son las del set vacio
MARCA = {"nombre": "Marca", "preset": "909 Core Kit.adg", "categoria": "drums", "notas": [(0.0, 0.25, 37, 127)]}
MARGEN_DB = -12.0              # Utility despues de cada instrumento: la toma no llega a 0 dBFS (con -6 el Saw Filter
                               # Bass seguia dejando 200-1100 muestras en 0 dBFS, kml24-kml26)
UMBRAL_MARCA_DB = -30.0        # contra el pico de la propia Marca: antes del rim no suena nada


def limpiar(live: Live) -> None:
    for t in reversed(range(PRIMERA, live.n_pistas())):
        live.enviar("/live/song/delete_track", t)
        time.sleep(0.4)


def cargar_notas(live: Live, pista: int, notas: list[tuple], largo_pulsos: float, tanda: int = 64) -> None:
    """Un clip con todas las notas, de a `tanda` por mensaje, esperando a Live entre tandas. Una nota por mensaje
    (Live.cargar_midi) con el tema entero son ~8000 mensajes: Live se atraganta y deja de contestar."""
    live.enviar("/live/clip_slot/delete_clip", pista, 0)
    time.sleep(0.2)
    live.enviar("/live/clip_slot/create_clip", pista, 0, float(largo_pulsos))
    time.sleep(0.3)
    for i in range(0, len(notas), tanda):
        args = []
        for inicio, dur, altura, vel in notas[i:i + tanda]:
            args += [int(altura), float(inicio), float(dur), int(vel), 0]
        live.enviar("/live/clip/add/notes", pista, 0, *args)
        live.preguntar("/live/song/get/tempo")      # vuelve cuando Live ya proceso la tanda


def armar(live: Live, partes: list[dict], largo_pulsos: float) -> list[tuple[str, int]]:
    """Por parte: pista MIDI con su preset y su clip en el slot 0, y una pista de audio 'R-<nombre>' que la graba."""
    tomas = []
    for p in partes:
        t = live.crear_pista_midi(p["nombre"])
        cargado = live.cargar_instrumento(t, [p["preset"]], p.get("categoria", "instruments"))
        if not cargado:
            sys.exit(f"  no encontre el preset {p['preset']!r} en {p.get('categoria', 'instruments')}")
        time.sleep(1.5)
        if live.cargar_instrumento(t, ["Utility"], "audio_effects"):     # margen: el Saw Filter Bass toco 0 dBFS
            time.sleep(0.6)                                              # en 1028 muestras de la toma del kml20
            d = live.n_dispositivos(t) - 1
            nombres = [n.lower() for n in live.parametros(t, d)]
            if "gain" in nombres:
                live.ajustar_a(t, d, nombres.index("gain"), MARGEN_DB)
        cargar_notas(live, t, p["notas"], largo_pulsos)
        live.volumen(t, 0.85)
        live.enviar("/live/song/create_audio_track", -1)
        time.sleep(1.0)
        a = live.n_pistas() - 1
        live.enviar("/live/track/set/name", a, f"R-{p['nombre']}")
        live.enviar("/live/track/set/input_routing_type", a, p["nombre"])
        time.sleep(0.4)
        live.enviar("/live/track/set/input_routing_channel", a, "Post FX")
        live.enviar("/live/track/set/mute", t, 1)          # que no sume en el master: se graba por la entrada
        print(f"  {t:>2} {p['nombre']:<12} {cargado}", flush=True)
        tomas.append((p["nombre"], a, t))
    # Se arma AL FINAL: cargar un preset selecciona su pista MIDI y Live la auto-arma, y eso desarma las de grabacion
    # que ya estaban armadas (2026-11-30: de 13 tomas grabo solo la ultima).
    for _, a, t in tomas:
        live.enviar("/live/track/set/arm", t, 0)
        live.enviar("/live/track/set/arm", a, 1)
        time.sleep(0.1)
    sin_armar = [n for n, a, _ in tomas if not live.preguntar("/live/track/get/arm", a)[-1]]
    if sin_armar:
        sys.exit(f"  no quedaron armadas: {sin_armar}")
    return [(n, a) for n, a, _ in tomas]


def _clips(live: Live, pista: int) -> int:
    return len(live.preguntar("/live/track/get/arrangement_clips/start_time", pista)[1:])


def _toma_de(nombre: str, desde: float) -> Path | None:
    """La toma mas nueva de la pista R-<nombre> escrita desde `desde`. Por nombre y fecha, no por diferencia de
    conjuntos: con 13 pistas Live renombra los archivos mientras los cierra y la diferencia los pierde."""
    hay = [w for w in R._wavs() if w.name.startswith(f"R-{nombre} ") and w.stat().st_mtime >= desde - 2]
    return max(hay, key=lambda w: w.stat().st_mtime) if hay else None


def grabar(live: Live, tomas: list[tuple[str, int]], segundos: float, salida: Path) -> dict[str, Path]:
    inicio = time.time()
    live.enviar("/live/song/stop_playing"); time.sleep(0.5)
    live.enviar("/live/song/stop_all_clips"); time.sleep(0.3)
    live.enviar("/live/song/set/record_mode", 0)
    live.enviar("/live/song/set/loop", 0)
    live.enviar("/live/song/set/current_song_time", 0.0); time.sleep(0.3)
    live.enviar("/live/song/start_playing"); time.sleep(0.6)
    live.enviar("/live/song/set/record_mode", 1); time.sleep(0.3)
    live.enviar("/live/scene/fire", 0)
    print(f"  grabando {len(tomas)} pistas, {segundos / 60:.1f} min en tiempo real...", flush=True)
    time.sleep(segundos)
    for _ in range(20):
        live.enviar("/live/song/set/record_mode", 0)
        live.enviar("/live/song/stop_playing")
        time.sleep(0.5)
        if not live.preguntar("/live/song/get/is_playing")[-1]:
            break
    live.enviar("/live/song/stop_all_clips")
    for _, a in tomas:
        live.enviar("/live/track/set/arm", a, 0)
    for _ in range(8):                 # deshacer la toma: borrarla deja el WAV abierto (render.py)
        if not any(_clips(live, a) for _, a in tomas):
            break
        live.enviar("/live/song/undo")
        time.sleep(0.8)
    encontradas: dict[str, Path] = {}
    for _ in range(90):                # se espera a que esten todas y no cambien de nombre ni de tamano por 3 s
        ahora = {n: _toma_de(n, inicio) for n, _ in tomas}
        firma = {n: (w.name, w.stat().st_size) if w else None for n, w in ahora.items()}
        if all(firma.values()) and firma == encontradas.get("_firma"):
            encontradas["_quietas"] = encontradas.get("_quietas", 0) + 1
            if encontradas["_quietas"] >= 3:
                break
        else:
            encontradas["_quietas"] = 0
        encontradas["_firma"] = firma
        time.sleep(1.0)
    salida.mkdir(parents=True, exist_ok=True)
    fuera = {}
    for nombre, _ in tomas:
        wav = None
        for _ in range(60):                    # con muchas pistas Live suelta las tomas de a tandas
            wav = _toma_de(nombre, inicio)
            if wav is not None:
                break
            time.sleep(1.0)
        if wav is None:
            print(f"  ! no aparecio la toma de {nombre}")
            continue
        destino = salida / f"{nombre}.wav"
        R.copiar_liberado(wav, destino)
        fuera[nombre] = destino
    return fuera


def inicio_marca(ruta: Path) -> float:
    """Segundo del ataque del rim de la Marca: el pulso 0 de todas las tomas."""
    x, sr = sf.read(ruta, always_2d=True)
    env = np.abs(x).max(axis=1)
    return int(np.argmax(env > env.max() * 10 ** (UMBRAL_MARCA_DB / 20))) / sr


def notas_pista(arreglo: dict, pista: str, desde_c: int = 0, compases: int | None = None) -> list[tuple]:
    p = {**arreglo["pistas"][pista], "_bpm": arreglo["bpm"]}
    a, b = 4 * desde_c, 4 * (desde_c + compases) if compases else float("inf")
    return [(n.inicio - a, n.dur, n.altura, int(min(127, max(1, n.vel)))) for n in estudio.notas_de(p) if a <= n.inicio < b]


def modo_barrido(a: argparse.Namespace, live: Live | None) -> None:
    from barrido import rasgos, puntaje, SR as SR_B
    import librosa
    arreglo = json.loads(a.arreglo.read_text(encoding="utf-8"))
    alturas = dict(x.split("=") for x in (a.alturas or []))
    notas = sorted(n if pista not in alturas else (n[0], n[1], int(alturas[pista]), n[3])
                   for pista in a.pista.split(",") for n in notas_pista(arreglo, pista, a.desde, a.compases))
    partes = [{"nombre": f"C{i:02d}", "preset": p, "categoria": a.categoria, "notas": notas} for i, p in enumerate(a.presets)]
    largo = 4 * a.compases
    if a.analizar:                     # las tomas ya estan en --salida (C00.wav ... Marca.wav)
        archivos = {p.stem: p for p in a.salida.glob("*.wav")}
    else:
        limpiar(live)
        tomas = armar(live, partes + [MARCA], largo)
        archivos = grabar(live, tomas, (largo + 8) * 60 / arreglo["bpm"], a.salida)
    t0 = inicio_marca(archivos["Marca"])
    ref = librosa.load(RAIZ / a.ref_stems / f"{a.stem}.wav", sr=SR_B, mono=True,
                       offset=a.ref_corrimiento + a.desde * 240 / arreglo["bpm"], duration=largo * 60 / arreglo["bpm"])[0]
    refs = [rasgos(ref, lo, hi) for lo, hi in a.banda]
    filas = []
    for p in partes:
        y = librosa.load(archivos[p["nombre"]], sr=SR_B, mono=True, offset=t0, duration=largo * 60 / arreglo["bpm"])[0]
        cs = [rasgos(y, lo, hi) for lo, hi in a.banda]
        filas.append((sum(puntaje(r, c) for r, c in zip(refs, cs)), p["preset"], cs))
    filas.sort(key=lambda f: f[0])
    print(f"\n  referencia {a.stem}, bandas {a.banda}: centroides {[round(r['centroide']) for r in refs]}")
    for s_, preset, cs in filas:
        print(f"  {s_:6.2f}  {preset:<34} centroides {[round(c['centroide']) for c in cs]}  "
              f"cobertura {[round(100 * c['cobertura']) for c in cs]}")
    (a.salida / "ranking.json").write_text(json.dumps([{"puntaje": s, "preset": p} for s, p, _ in filas], ensure_ascii=False,
                                                      indent=1), encoding="utf-8")


def modo_tocar(a: argparse.Namespace, live: Live) -> None:
    arreglo = json.loads(a.arreglo.read_text(encoding="utf-8"))
    elegidos = json.loads(a.instrumentos.read_text(encoding="utf-8"))
    partes = []
    for pista, cfg in elegidos["pistas"].items():
        notas = notas_pista(arreglo, pista)
        if "altura" in cfg:                       # el pad del Drum Rack donde vive ese golpe
            notas = [(i, d, cfg["altura"], v) for i, d, _, v in notas]
        partes.append({"nombre": pista, "preset": cfg["preset"], "categoria": cfg.get("categoria", "instruments"),
                       "notas": notas})
    largo = 4 * arreglo["compases"]
    a.salida = a.salida.resolve()
    if a.usar_tomas:                   # las tomas ya estan en --salida: solo se arma el arreglo
        archivos = {p.stem: p for p in a.salida.glob("*.wav")}
    else:
        limpiar(live)
        tomas = armar(live, partes + [MARCA], largo)
        archivos = grabar(live, tomas, (largo + 8) * 60 / arreglo["bpm"], a.salida)
    t0 = inicio_marca(archivos["Marca"])
    nuevo = json.loads(json.dumps(arreglo))
    for pista, cfg in elegidos["pistas"].items():
        if pista not in archivos:
            continue
        p = nuevo["pistas"][pista]
        p["fuente"] = {"tipo": "audio", "archivo": str(archivos[pista].relative_to(RAIZ)).replace("\\", "/"),
                       "desde_s": round(t0, 5), "preset_live": cfg["preset"]}
        p.pop("humano", None)                    # ya esta adentro de la toma
        if "cadena" in cfg:
            p["cadena"] = cfg["cadena"]
        if "ganancia_db" in cfg:
            p["ganancia_db"] = cfg["ganancia_db"]
    nuevo["nombre"] = a.arreglo_nuevo.stem
    a.arreglo_nuevo.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  tomas en {a.salida} (pulso 0 en {t0:.3f} s); arreglo {a.arreglo_nuevo}")


def rms_pista(receta: dict, pista: str, c0: int, c1: int) -> float:
    """dB RMS de una pista sola (con su cadena, curvas y sidechain) entre los compases c0 y c1."""
    r = json.loads(json.dumps(receta))
    p = r["pistas"][pista]
    sc = p.get("sidechain", {}).get("desde")
    r["pistas"] = {k: v for k, v in r["pistas"].items() if k in (pista, sc)}
    if sc and sc != pista:
        r["pistas"][sc]["ganancia_db"] = -120.0
    r["master"] = {"omitir": True}
    st = estudio.render(r, usar_cache=False)["stems"][p.get("bus", "melodico")]
    a, b = (int(c * 240 / receta["bpm"] * estudio.SR) for c in (c0, c1))
    return float(10 * np.log10((st[:, a:b] ** 2).mean() + 1e-20))


def modo_igualar(a: argparse.Namespace) -> None:
    """Ganancia de cada pista nueva para que suene igual de fuerte que la vieja en el drop: el balance por seccion
    del calco no se mueve por cambiar el instrumento."""
    viejo = json.loads(a.viejo.read_text(encoding="utf-8"))
    nuevo = json.loads(a.nuevo.read_text(encoding="utf-8"))
    for pista in a.pistas:
        v, n = rms_pista(viejo, pista, *a.compases), rms_pista(nuevo, pista, *a.compases)
        nuevo["pistas"][pista]["ganancia_db"] = round(nuevo["pistas"][pista].get("ganancia_db", 0) + v - n, 1)
        print(f"  {pista:<12} viejo {v:6.1f} dB  nuevo {n:6.1f} dB  -> ganancia {nuevo['pistas'][pista]['ganancia_db']:+.1f}",
              flush=True)
    a.nuevo.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="modo", required=True)
    b = sub.add_parser("barrido")
    b.add_argument("arreglo", type=Path)
    b.add_argument("--pista", required=True)
    b.add_argument("--presets", nargs="+", required=True)
    b.add_argument("--categoria", default="instruments")
    b.add_argument("--stem", required=True, choices=("drums", "bass", "other", "vocals"))
    b.add_argument("--banda", type=float, nargs=2, action="append", required=True,
                   help="se puede repetir: el puntaje es la suma de las bandas (un kit: kick, clap y hats)")
    b.add_argument("--alturas", nargs="*", help="pista=nota del Drum Rack, p.ej. shaker=44")
    b.add_argument("--desde", type=int, default=164)
    b.add_argument("--compases", type=int, default=8)
    b.add_argument("--ref-stems", type=Path,
                   default=Path("postproduction/stems/htdemucs/Tantum__Hyunji-A_-_Keep_My_Letters__Simo_0_446_1792419586_s0"))
    b.add_argument("--ref-corrimiento", type=float, default=0.21)   # el bombo de KML; 0.32 era 110 ms tarde
    b.add_argument("--salida", type=Path, default=RAIZ / "postproduction/render/estudio/barrido_live")
    b.add_argument("--analizar", action="store_true", help="no graba: rankea las tomas que ya estan en --salida")
    t = sub.add_parser("tocar")
    t.add_argument("arreglo", type=Path)
    t.add_argument("instrumentos", type=Path)
    t.add_argument("--salida", type=Path, required=True)
    t.add_argument("--arreglo-nuevo", type=Path, required=True)
    t.add_argument("--usar-tomas", action="store_true", help="no graba: arma el arreglo con las tomas de --salida")
    g = sub.add_parser("igualar")
    g.add_argument("viejo", type=Path)
    g.add_argument("nuevo", type=Path)
    g.add_argument("--pistas", nargs="+", required=True)
    g.add_argument("--compases", type=int, nargs=2, default=(164, 196))
    a = ap.parse_args()
    if a.modo == "igualar":
        return modo_igualar(a)
    live = None if getattr(a, "analizar", False) or getattr(a, "usar_tomas", False) else Live(timeout=10.0)
    (modo_barrido if a.modo == "barrido" else modo_tocar)(a, live)


if __name__ == "__main__":
    main()
