"""Seleccion del lavado de entrada: cada one-shot en el compas 1, comparado contra el exceso medido
en la referencia (forma en el tiempo, forma en frecuencia) y llevado a su nivel (-24.5 dB re bateria
en 6-16 kHz, compases 1-2.5)."""
from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, r"c:\Users\gonza\Documents\plomo\src")
from plomo import estudio  # noqa: E402
from lavado_ref import TERC, espectro  # noqa: E402
from inventario import BAR, SR  # noqa: E402

V0S = Path(r"c:\Users\gonza\Documents\plomo\postproduction\render\estudio\calco_interlocutor\v0_stems")
OBJ = json.loads((AQUI / "lavado_ref.json").read_text())
ENV_REF = np.array(OBJ["env"])[0::2][:12]        # negras 1 y 3 de los compases 1-6 (2 y 4 las tapa el clap)
FORMA_REF = np.array(OBJ["forma"])
CORE = r"C:/ProgramData/Ableton/Live 12 Suite/Resources/Core Library/Samples/One Shots/"


def rasgos(y: np.ndarray):
    f, t, S = espectro(y)
    k = (f >= 6000) & (f < 16000)
    env = np.array([S[k][:, (t >= i * BAR / 4) & (t < (i + 1) * BAR / 4)].sum(axis=0).mean() for i in range(24)])
    env = 10 * np.log10(env / env.max() + 1e-9)[0::2][:12]
    sel = t < 2.5 * BAR
    forma = np.array([S[(f >= fc / 2 ** (1 / 6)) & (f < fc * 2 ** (1 / 6))][:, sel].sum() for fc in TERC])
    forma = 10 * np.log10(forma / forma.sum() + 1e-20)
    e = S[k][:, sel].sum(axis=0).mean()
    return env, forma, e


def main() -> None:
    receta = json.loads((Path(r"c:\Users\gonza\Documents\plomo\data\estudio\calco_interlocutor.json")).read_text(encoding="utf-8"))
    bat = sf.read(V0S / "bateria.wav", dtype="float32")[0].T
    _, _, e_bat = rasgos(bat)
    cands = [f"core:One Shots/FX/{n}" for n in sorted(os.listdir(CORE + "FX"))
             if not n.endswith(".asd")]
    cands += [f"core:One Shots/Drums/Cymbal/{n}" for n in sorted(os.listdir(CORE + "Drums/Cymbal"))
              if not n.endswith(".asd") and n.lower().startswith(("crash", "cymbal"))]
    filas = []
    for c in cands:
        pista = {"bus": "fx", "fuente": {"tipo": "sample", "archivo": c}, "notas": [[0, 24, 60, 127]],
                 "ganancia_db": 0.0}
        r = copy.deepcopy(receta)
        r["pistas"] = {"lavado": pista}
        r["master"] = {"omitir": True}
        try:
            y = estudio.render(r)["stems"]["fx"]
        except Exception as ex:  # noqa: BLE001
            print(f"  FALLA {c}: {ex}")
            continue
        env, forma, e = rasgos(y)
        if e <= 0:
            continue
        p_env = np.abs(env - ENV_REF).mean() / 3.0
        p_forma = np.abs(forma - FORMA_REF).mean() / 1.5
        gan = OBJ["nivel_vs_bateria_db"] - 10 * np.log10(e / e_bat)
        filas.append((p_env + p_forma, p_env, p_forma, gan, c, env))
    filas.sort()
    print(f"  referencia: envolvente {ENV_REF.round(0).tolist()}  forma {FORMA_REF.round(1).tolist()}")
    for tot, pe, pf, g, c, env in filas[:15]:
        print(f"  {tot:5.2f} (tiempo {pe:4.2f}, color {pf:4.2f})  gan {g:6.1f} dB  {c.split('/')[-1]:<34} {env.round(0).tolist()}")
    (AQUI / "elegir_lavado.json").write_text(json.dumps(
        [{"puntaje": t, "tiempo": a, "color": b, "ganancia_db": g, "archivo": c} for t, a, b, g, c, _ in filas],
        ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()
