"""Detalle: piso entre golpes, lado vs medio por posicion, que hay en vocals, el arranque del drop."""
from __future__ import annotations

import sys
from pathlib import Path

import librosa
import numpy as np
from scipy.signal import butter, sosfiltfilt

sys.path.insert(0, str(Path(__file__).parent))
from inventario import BAR, DUR, REF, SR, V0, cargar, db  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BIN = 12  # por semicorchea


def banda(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    sos = butter(4, [lo, min(hi, SR / 2 - 200)], "bandpass", fs=SR, output="sos")
    return sosfiltfilt(sos, x)


def perfil_compas(x: np.ndarray, dur_bar: float = BAR) -> np.ndarray:
    """Energia promedio en 16*BIN posiciones de un compas, plegando los 16 compases."""
    n_bins = 16 * BIN
    largo = int(dur_bar * SR / n_bins)
    total = int(16 * dur_bar * SR)
    x = x[:total] ** 2
    idx = (np.arange(len(x)) / (dur_bar * SR / n_bins)).astype(int) % n_bins
    return np.bincount(idx, weights=x, minlength=n_bins) / np.bincount(idx, minlength=n_bins)


def piso_y_lado(nombre: str, y: np.ndarray):
    M, S = (y[0] + y[1]) / 2, (y[0] - y[1]) / 2
    print(f"\n  {nombre}: perfil del compas plegado (16 compases), medio y lado")
    for lo, hi in ((150, 1000), (1000, 3000), (3000, 6000), (6000, 12000), (12000, 18000)):
        pm, ps = perfil_compas(banda(M, lo, hi)), perfil_compas(banda(S, lo, hi))
        pico = pm.max()
        piso_m = db(np.percentile(pm, 10) / pico)
        piso_s = db(np.percentile(ps, 10) / pico)
        lado_med = db(ps.mean() / pm.mean())
        # lado en golpe vs entre golpes
        orden = np.argsort(pm)
        bajos, altos = orden[: len(orden) // 4], orden[-len(orden) // 4:]
        lado_golpe = db(ps[altos].mean() / pm[altos].mean())
        lado_hueco = db(ps[bajos].mean() / pm[bajos].mean())
        # por semicorchea: energia media del medio
        semis = pm.reshape(16, BIN).mean(axis=1)
        print(f"   {lo:>5}-{hi:<5} piso medio {piso_m:6.1f} dB  piso lado {piso_s:6.1f}  "
              f"lado/medio {lado_med:5.1f} dB (golpe {lado_golpe:5.1f}, hueco {lado_hueco:5.1f})   "
              f"semis: " + " ".join(f"{db(s / semis.max()):4.0f}" for s in semis))


def vocals(nombre: str, v: np.ndarray, otros: dict):
    m = v.mean(axis=0)
    pico = db(np.abs(m).max() ** 2)
    rms = db((m ** 2).mean())
    # envolvente en ventanas de 1/16
    hop = int(BAR / 16 * SR)
    env = np.array([(m[i:i + hop] ** 2).mean() for i in range(0, len(m) - hop, hop)])
    p = np.percentile(db(env), [5, 50, 95, 99.5])
    print(f"\n  {nombre} vocals: rms {rms:.1f} dBFS, pico {pico:.1f} dBFS, "
          f"semicorcheas p5/p50/p95/p99.5 = {p.round(1)}")
    for k, o in otros.items():
        om = o.mean(axis=0)
        eo = np.array([(om[i:i + hop] ** 2).mean() for i in range(0, len(om) - hop, hop)])
        c = np.corrcoef(db(env[:len(eo)]), db(eo[:len(env)]))[0, 1]
        # espectros: forma parecida?
        Sv = np.abs(librosa.stft(m, n_fft=4096)).mean(axis=1)
        So = np.abs(librosa.stft(om, n_fft=4096)).mean(axis=1)
        cs = np.corrcoef(db(Sv[20:900] ** 2), db(So[20:900] ** 2))[0, 1]
        print(f"     correlacion de envolvente con {k:<6} {c:5.2f}   forma espectral {cs:5.2f}   "
              f"nivel vs {k}: {rms - db((om ** 2).mean()):6.1f} dB")
    f0, vf, _ = librosa.pyin(librosa.resample(m, orig_sr=SR, target_sr=22050), fmin=80, fmax=1000,
                             sr=22050, frame_length=2048)
    vf = np.nan_to_num(vf)
    print(f"     pyin: {np.mean(vf):.0%} de cuadros con altura")
    if vf.any():
        notas = librosa.hz_to_note(np.nanmedian(f0[vf])) if np.any(vf) else "-"
        print(f"     altura mediana {notas}")
    flat = librosa.feature.spectral_flatness(y=m)[0]
    print(f"     planitud espectral mediana {np.median(flat):.3f} (1 = ruido blanco)")


def arranque(y_other: np.ndarray, y_drums: np.ndarray):
    """Espectro de los compases 1-2 contra 5-8 del 'other' (impacto/bajada?)."""
    for nombre, y in (("other", y_other), ("drums", y_drums)):
        m = y.mean(axis=0)
        f = librosa.fft_frequencies(sr=SR, n_fft=4096)
        S = np.abs(librosa.stft(m, n_fft=4096, hop_length=1024)) ** 2
        t = librosa.frames_to_time(np.arange(S.shape[1]), sr=SR, hop_length=1024)
        a = S[:, (t < 2 * BAR)].mean(axis=1)
        b = S[:, (t >= 4 * BAR) & (t < 8 * BAR)].mean(axis=1)
        print(f"\n  {nombre}: compases 1-2 menos 5-8, por octava")
        for lo in (125, 250, 500, 1000, 2000, 4000, 8000, 16000):
            k = (f >= lo / np.sqrt(2)) & (f < lo * np.sqrt(2))
            print(f"    {lo:>6} Hz {db(a[k].sum() / b[k].sum()):+6.1f} dB")
        # envolvente en 6-16k cada medio pulso los primeros 4 compases
        h = banda(m, 6000, 16000)
        paso = int(BAR / 8 * SR)
        env = [db((h[i:i + paso] ** 2).mean()) for i in range(0, int(4 * BAR * SR), paso)]
        print("    6-16k, corcheas compases 1-4: " + " ".join(f"{e:4.0f}" for e in env))


def antes(y_stems: dict):
    print("\n  ANTES del drop (stem 0..10.448 s = compases 132-136), 6-16k y 150-1k por medio compas:")
    for s, y in y_stems.items():
        m = y.mean(axis=0)
        paso = int(BAR / 2 * SR)
        for lo, hi in ((150, 1000), (6000, 16000)):
            h = banda(m, lo, hi)
            env = [db((h[i:i + paso] ** 2).mean()) for i in range(0, len(h) - paso + 1, paso)]
            print(f"    {s:<7}{lo:>5}-{hi:<5} " + " ".join(f"{e:4.0f}" for e in env))


def main():
    ref = {s: cargar(REF / f"{s}.wav", 10.448) for s in ("drums", "bass", "other", "vocals")}
    v0 = {s: cargar(V0 / f"{s}.wav", 0.0) for s in ("drums", "bass", "other", "vocals")}
    piso_y_lado("REF drums", ref["drums"])
    piso_y_lado("V0  drums", v0["drums"])
    piso_y_lado("REF other", ref["other"])
    piso_y_lado("V0  other", v0["other"])
    vocals("REF", ref["vocals"], {k: ref[k] for k in ("drums", "bass", "other")})
    vocals("V0", v0["vocals"], {k: v0[k] for k in ("drums", "bass", "other")})
    arranque(ref["other"], ref["drums"])
    pre = {s: cargar(REF / f"{s}.wav", 10.448 - 4 * BAR, 4 * BAR + 2 * BAR) for s in ("drums", "other", "vocals", "bass")}
    antes(pre)


if __name__ == "__main__":
    main()
