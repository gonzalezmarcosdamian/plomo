"""sim.py <pistas.json> [g_db ...]: predice (antes de renderizar la rama) que le pasa a las
dimensiones melodicas y de mezcla si se suma la capa al v0, sin correr Demucs.

Modelo: other' = other_demucs(v0) + capa * k ; mezcla' = master(v0) + capa * k, con
k = escala bus->stem medida en v0 (3.8 dB). Lo que no se simula queda como en v0_medida.
Es un modelo: Demucs puede repartir la capa distinto. Para eso esta la rama.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np, librosa, soundfile as sf

sys.path.insert(0, r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad")
import solo
from solo import RAIZ, render_solo, db
sys.path.insert(0, str(RAIZ / "scripts"))
from comparar_calco import balance_tonal, ancho, TOL_TONAL_DB, TOL_CRESTA_DB, TOL_CENTROIDE, TOL_ANCHO, TOPE  # noqa
from timbre import medir  # noqa
from traducir import _cobertura  # noqa

SR = 44100
BAR = 4 * 60 / 122
DUR = 16 * BAR
K_DB = 3.8
V0 = RAIZ / "postproduction/render/estudio/calco_interlocutor"
DEM = RAIZ / "postproduction/stems/htdemucs/v0_0_35_1795876959"


def carga(p, mono=False):
    y, _ = librosa.load(p, sr=SR, mono=mono, duration=DUR)
    return y


def main():
    pistas = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    gs = [float(g) for g in sys.argv[2:]] or [0.0]
    medida = json.loads((V0 / "v0_medida.json").read_text(encoding="utf-8"))
    filas = {f["dimension"]: f for f in medida["filas"]}
    receta = json.loads((RAIZ / "data/estudio/calco_interlocutor.json").read_text(encoding="utf-8"))
    r = receta["referencia"]
    ref_mezcla, _ = librosa.load(r["archivo"], sr=SR, mono=False, offset=r["desde"], duration=DUR)
    ref_tonal = np.array(balance_tonal(ref_mezcla.mean(axis=0), SR))
    master = carga(V0 / "v0.wav")
    other = carga(DEM / "other.wav", mono=True)
    drums = carga(DEM / "drums.wav", mono=True)
    # la capa, estereo, a 44.1k
    import copy
    from plomo import estudio
    rec = copy.deepcopy(receta); rec["pistas"].update(pistas)
    fuentes = {p["sidechain"]["desde"] for p in pistas.values() if p.get("sidechain")}
    rec["pistas"] = {k: v for k, v in rec["pistas"].items() if k in set(pistas) | fuentes}
    for f in fuentes:
        rec["pistas"][f]["ganancia_db"] = -120.0; rec["pistas"][f].pop("envios", None)
    rec["master"] = {"omitir": True}
    capa = estudio.render(rec)["stems"]["melodico"][:, :master.shape[1]]
    sf.write(str(Path(sys.argv[1]).with_suffix(".sim.wav")), capa.T, SR)
    base = sum(min(abs(f["desvio"]), TOPE) for f in medida["filas"])
    n = len(medida["filas"])
    for g in gs:
        k = 10 ** ((K_DB + g) / 20)
        o2 = other + capa.mean(axis=0) * k
        m2 = master + capa * k
        nuevos = {}
        t = medir(librosa.resample(o2, orig_sr=SR, target_sr=22050), 150, 8000)
        rf = filas["cresta espectral melodico"]["ref"]; nuevos["cresta espectral melodico"] = (t["cresta"], (t["cresta"] - rf) / TOL_CRESTA_DB)
        rf = filas["centroide melodico"]["ref"]; nuevos["centroide melodico"] = (t["centroide"], (t["centroide"] - rf) / (TOL_CENTROIDE * rf))
        lvl = db(o2) - db(drums); rf = filas["nivel melod vs bat"]["ref"]; nuevos["nivel melod vs bat"] = (lvl, (lvl - rf) / 2.0)
        cob = _cobertura(librosa.resample(o2, orig_sr=SR, target_sr=22050), 22050, 1200, 5000)
        rf = filas["melodia suena"]["ref"]; nuevos["melodia suena"] = (cob, (cob - rf) / 0.10)
        dt = np.abs(np.array(balance_tonal(m2.mean(axis=0), SR)) - ref_tonal).mean()
        nuevos["balance tonal (media |dB|)"] = (dt, dt / TOL_TONAL_DB)
        an = ancho(m2, SR)
        for b in ("graves", "medios", "agudos"):
            rf = filas[f"ancho mezcla {b}"]["ref"]; nuevos[f"ancho mezcla {b}"] = (an[b], (an[b] - rf) / TOL_ANCHO)
        total = base
        for d, (v, dv) in nuevos.items():
            total += min(abs(dv), TOPE) - min(abs(filas[d]["desvio"]), TOPE)
        print(f"\n  capa a {g:+.0f} dB: distancia simulada {total / n:.3f} (v0 {base / n:.3f}); "
              f"capa sola {db(capa.mean(axis=0) * k) - db(drums):.1f} dB vs bat")
        for d, (v, dv) in nuevos.items():
            print(f"    {d:<28} v0 {filas[d]['propio']:8.2f} ({filas[d]['desvio']:+.2f}) -> {v:8.2f} ({dv:+.2f})   ref {filas[d]['ref']:.2f}")


if __name__ == "__main__":
    main()
