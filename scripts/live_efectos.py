"""Los stems del estudio por los efectos de Ableton Live, grabados por Resampling y masterizados igual que el estudio.

Por que existe. El DJ sobre kml11 (2026-11-29): "usa otros efectos, usa ableton, mejora, itera". El estudio tiene
los efectos de pedalboard (Freeverb, un delay digital, compresores basicos); Live tiene Drum Buss, Glue, Saturator,
Echo, Hybrid Reverb, Chorus-Ensemble. Live corre en Trial: no guarda ni exporta, y el puente OSC no escribe
automatizacion ni llega al master. Asi que el reparto es:
- el ESTUDIO hace la musica y el movimiento (notas, curvas por compas, filtros que se mueven) y exporta los stems
  SECOS (sin sus reverbs ni delays);
- LIVE pone el color: una cadena fija de dispositivos por stem (`data/estudio/live/<cadena>.json`), cada parametro
  ajustado al valor que muestra la pantalla (`Live.ajustar_a`);
- se graba el master por Resampling (como `render.py`), y en Python se alinea la toma contra la suma de los stems
  por correlacion y se le pone el MISMO master del estudio, para que la comparacion sea de efectos y no de volumen.

Necesita Live abierto con AbletonOSC y el handler `/live/clip_slot/create_audio_clip` (remote_scripts/abletonosc).
Graba en tiempo real: un tema de 7:21 tarda eso.

    python scripts/live_efectos.py postproduction/render/estudio/arreglo_kml11_seco/seco_stems data/estudio/live/cadena_v1.json \\
        --receta data/estudio/arreglos/arreglo_kml11.json --salida postproduction/render/estudio/arreglo_kml11_live --etiqueta kml11L1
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
import render as R  # noqa: E402  (_wavs, _wav_nuevo, _vaciar_region, copiar_liberado, PISTA_RENDER)

PRIMERA = 4               # las pistas 0-3 son las del set vacio; la 2 graba (Resampling)


def preparar(live: Live, stems: Path, cadena: dict) -> list[int]:
    """Una pista de audio por stem, con su WAV en el slot 0, sin warping, y su cadena de efectos."""
    for t in reversed(range(PRIMERA, live.n_pistas())):     # pueden ser las MIDI de live_instrumentos.py: se
        live.enviar("/live/song/delete_track", t)            # rehacen todas, un clip de audio no entra en una MIDI
        time.sleep(0.4)
    pistas = []
    for k, p in enumerate(cadena["pistas"]):
        t = PRIMERA + k
        while live.n_pistas() <= t:
            live.enviar("/live/song/create_audio_track", -1)
            time.sleep(1.2)
        for i in reversed(range(live.n_dispositivos(t))):
            live.enviar("/live/track/delete_device", t, i)
        live.enviar("/live/clip_slot/delete_clip", t, 0)
        time.sleep(0.3)
        live.enviar("/live/track/set/name", t, p["nombre"])
        ruta = str((stems / f"{p['stem']}.wav").resolve())
        r = live.preguntar("/live/clip_slot/create_audio_clip", t, 0, ruta)
        if "ok" not in str(r[-1]):
            sys.exit(f"  no pude cargar {ruta}: {r}")
        time.sleep(1.0)
        live.enviar("/live/clip/set/warping", t, 0, 0)
        live.volumen(t, 0.85)                                   # 0 dB
        for efecto in p.get("efectos", []):
            cargado = live.cargar_instrumento(t, [efecto["nombre"]], "audio_effects")
            time.sleep(0.8)
            if not cargado:
                print(f"    ! {p['nombre']}: no encontre {efecto['nombre']}")
                continue
            d = live.n_dispositivos(t) - 1
            nombres = [n.lower() for n in live.parametros(t, d)]
            for clave, valor in efecto.get("parametros", {}).items():
                idx = nombres.index(clave.lower()) if clave.lower() in nombres else None
                if idx is None:
                    print(f"    ! {efecto['nombre']}: no tiene '{clave}' ({', '.join(nombres[:40])})")
                    continue
                if isinstance(valor, str) and valor.startswith("raw:"):
                    live.set_parametro(t, d, idx, float(valor[4:]))
                elif "freq" in clave.lower():          # muestra Hz o kHz segun el valor: por Hz, como el Decay
                    live.ajustar_a_hz(t, d, idx, float(valor))
                else:
                    live.ajustar_a(t, d, idx, float(valor))
                time.sleep(0.05)
            ajustes = {c: live.valor_mostrado(t, d, nombres.index(c.lower()))
                       for c in efecto.get("parametros", {}) if c.lower() in nombres}
            print(f"  {t} {p['nombre']:<9} {cargado:<18} {ajustes}", flush=True)
        pistas.append(t)
    return pistas


def grabar_sesion(live: Live, segundos: float) -> Path:
    """Graba el master por Resampling mientras suena la escena 0 (los stems), y devuelve el WAV liberado."""
    t = R.PISTA_RENDER
    antes = R._wavs()
    live.enviar("/live/track/set/input_routing_type", t, "Resampling")
    live.enviar("/live/track/set/name", t, "Render")
    for i in range(live.n_pistas()):
        if i != t and live.preguntar("/live/track/get/can_be_armed", i)[-1]:
            live.enviar("/live/track/set/arm", i, 0)
    live.enviar("/live/song/stop_playing"); time.sleep(0.5)
    live.enviar("/live/song/stop_all_clips"); time.sleep(0.3)
    live.enviar("/live/song/set/record_mode", 0)
    live.enviar("/live/song/set/loop", 0)
    R._vaciar_region(live, 0.0, 10_000.0)
    live.enviar("/live/track/set/arm", t, 1); time.sleep(0.3)
    live.enviar("/live/song/set/current_song_time", 0.0); time.sleep(0.3)
    live.enviar("/live/song/start_playing"); time.sleep(0.6)
    live.enviar("/live/song/set/record_mode", 1); time.sleep(0.3)
    live.enviar("/live/scene/fire", 0)
    print(f"  grabando {segundos / 60:.1f} min en tiempo real...", flush=True)
    time.sleep(segundos)
    for _ in range(20):
        live.enviar("/live/song/set/record_mode", 0)
        live.enviar("/live/song/stop_playing")
        time.sleep(0.5)
        if not live.preguntar("/live/song/get/is_playing")[-1]:
            break
    live.enviar("/live/song/stop_all_clips")
    live.enviar("/live/track/set/arm", t, 0)
    R._vaciar_region(live, 0.0, 10_000.0, recien_grabado=True)
    wav = R._wav_nuevo(antes)
    if wav is None:
        sys.exit("  Live no escribio ningun WAV")
    return wav


def alinear(toma: np.ndarray, ref: np.ndarray, sr: int, max_s: float = 6.0) -> np.ndarray:
    """La toma empieza donde la suma de los stems, por correlacion de los primeros 20 s (la escena arranca hasta un
    compas tarde por la cuantizacion)."""
    from scipy.signal import correlate
    n, m = int(20 * sr), int(max_s * sr)
    a, b = toma.mean(0)[: n + m], ref.mean(0)[:n]
    c = correlate(a, b, mode="valid", method="fft")
    d = int(np.argmax(np.abs(c[: m + 1])))
    fuera = toma[:, d: d + ref.shape[1]]
    return np.pad(fuera, ((0, 0), (0, ref.shape[1] - fuera.shape[1])))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stems", type=Path)
    ap.add_argument("cadena", type=Path)
    ap.add_argument("--receta", type=Path, required=True, help="de donde sale el master (el mismo del estudio)")
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--etiqueta", required=True)
    ap.add_argument("--solo-preparar", action="store_true")
    a = ap.parse_args()
    cadena = json.loads(a.cadena.read_text(encoding="utf-8"))
    receta = json.loads(a.receta.read_text(encoding="utf-8"))
    live = Live(timeout=8.0)
    live.tempo(float(receta["bpm"]))
    preparar(live, a.stems, cadena)
    if a.solo_preparar:
        return
    ref, sr = sf.read(a.stems / f"{cadena['pistas'][0]['stem']}.wav", always_2d=True)
    suma = sum(sf.read(a.stems / f"{p['stem']}.wav", always_2d=True)[0] for p in cadena["pistas"]).T
    wav = grabar_sesion(live, suma.shape[1] / sr + 2 * 240 / receta["bpm"] + 2)
    a.salida.mkdir(parents=True, exist_ok=True)
    cruda = a.salida / f"{a.etiqueta}_toma.wav"
    R.copiar_liberado(wav, cruda)
    toma, sr_t = sf.read(cruda, always_2d=True)
    toma = toma.T
    if toma.shape[1] / sr_t < suma.shape[1] / sr - 1:   # Live freno solo a los 319 s de 444 (kml24L, 2026-11-30)
        sys.exit(f"  la toma de Live dura {toma.shape[1] / sr_t:.0f} s y el tema {suma.shape[1] / sr:.0f} s: grabar de nuevo")
    if sr_t != sr:
        from scipy.signal import resample_poly
        from math import gcd
        g = gcd(sr, sr_t)
        toma = resample_poly(toma, sr // g, sr_t // g, axis=1)
    toma = alinear(toma, suma, sr)
    out = estudio.masterizar(toma.astype(np.float32), receta, sr)
    destino = a.salida / f"{a.etiqueta}.wav"
    sf.write(destino, out["master"].T, sr, subtype="PCM_24")
    (a.salida / f"{a.etiqueta}.json").write_text(json.dumps({"cadena": cadena, "receta": str(a.receta),
                                                             **out["info"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  {destino}  LUFS {out['info']['lufs']}  limitador {out['info'].get('umbral_limitador_db')} dB")


if __name__ == "__main__":
    main()
