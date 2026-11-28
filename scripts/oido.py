"""El oido: puntua audio contra descripciones en palabras, con CLAP entrenado en musica.

Por que existe. El DJ (2026-11-28): "como podemos hacer para que puedas escuchar?",
"agota la instancia para que vos puedas escuchar", "tenes mi ok para todo". La vara de
`comparar_calco` mide distancia a UN tema y no ve breakdowns (C014) ni lo que sobra
(C005). CLAP (`laion/larger_clap_music`) mapea audio y texto al mismo espacio: puntua
cuanto se parece un fragmento a "un kick suave y redondo" contra "un kick brusco". Es lo
mas parecido a un oido que corre en esta maquina.

**No se le cree hasta calibrarlo** contra los juicios del DJ (`data/aprendizaje/escuchas.json`):
si no ordena sus casos como el, no sirve, igual que la vara del drop para el breakdown.
Cada eje es un par de frases (positiva, negativa) y el puntaje es la diferencia de
similitud coseno, promediada sobre ventanas de 10 s.

Corre con el Python de `.venv-demucs` (tiene torch con CUDA) y toma el candado de la GPU.

    .venv-demucs/Scripts/python.exe scripts/oido.py a.wav b.wav --json salida.json
    .venv-demucs/Scripts/python.exe scripts/oido.py --casos data/aprendizaje/oido_casos.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from plomo.candado import candado  # noqa: E402

# laion/larger_clap_music esta degenerado con transformers 4.57: las 8 frases dan el mismo
# vector (similitud 1.0 entre "kick suave" y "un perro ladrando"). El general fused separa.
MODELO = "laion/clap-htsat-fused"
SR = 48000
VENTANA_S = 10.0
CANDADO = RAIZ / "postproduction" / "stems" / ".demucs.lock"
EJES = {
    "humano": ("a professional, polished progressive house track produced in a real studio",
               "an amateur demo made with cheap synthesizers that sounds like a ringtone"),
    "volador": ("a dreamy, floating, spacious, hypnotic progressive house atmosphere",
                "a dry, flat, static, mechanical electronic loop"),
    "kick_suave": ("a soft, round, warm, deep kick drum",
                   "a harsh, punchy, abrupt, clicky, aggressive kick drum"),
    "breakdown": ("an emotional, evolving, melodic breakdown with lush wide pads and vocals",
                  "an empty, boring, thin, static breakdown"),
}


def cargar(ruta: Path, desde: float = 0.0, dur: float | None = None) -> np.ndarray:
    """Sin librosa: en `.venv-demucs` no se instala (arrastra un numpy que rompe Demucs)."""
    import torch
    import torchaudio.functional as F
    info = sf.info(str(ruta))
    inicio = int(desde * info.samplerate)
    frames = int(dur * info.samplerate) if dur else -1
    y, sr = sf.read(str(ruta), start=inicio, frames=frames, always_2d=True, dtype="float32")
    mono = torch.from_numpy(y.mean(axis=1))
    return F.resample(mono, sr, SR).numpy() if sr != SR else mono.numpy()


def ventanas(y: np.ndarray) -> list[np.ndarray]:
    n = int(VENTANA_S * SR)
    if len(y) <= n:
        return [y]
    return [y[i:i + n] for i in range(0, len(y) - n // 2, n)]


class Oido:
    def __init__(self) -> None:
        import torch
        from transformers import ClapModel, ClapProcessor
        self.torch = torch
        self.dispositivo = "cuda" if torch.cuda.is_available() else "cpu"
        self.modelo = ClapModel.from_pretrained(MODELO).to(self.dispositivo).eval()
        self.proc = ClapProcessor.from_pretrained(MODELO)
        frases = [f for par in EJES.values() for f in par]
        with torch.no_grad():
            t = self.proc(text=frases, return_tensors="pt", padding=True).to(self.dispositivo)
            e = self.modelo.get_text_features(**t)
        self.texto = (e / e.norm(dim=-1, keepdim=True)).cpu().numpy()

    def audio(self, y: np.ndarray) -> np.ndarray:
        with self.torch.no_grad():
            a = self.proc(audio=ventanas(y), sampling_rate=SR, return_tensors="pt").to(self.dispositivo)
            e = self.modelo.get_audio_features(**a)
        e = (e / e.norm(dim=-1, keepdim=True)).cpu().numpy()
        return e

    def puntuar(self, y: np.ndarray) -> dict[str, float]:
        sim = self.audio(y) @ self.texto.T                      # ventanas x frases
        fuera = {}
        for k, eje in enumerate(EJES):
            fuera[eje] = round(float((sim[:, 2 * k] - sim[:, 2 * k + 1]).mean()), 4)
        return fuera


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("archivos", nargs="*", type=Path)
    ap.add_argument("--casos", type=Path, help="json: [{nombre, archivo, desde, dur, etiqueta}]")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    casos = (json.loads(a.casos.read_text(encoding="utf-8")) if a.casos else
             [{"nombre": p.stem, "archivo": str(p)} for p in a.archivos])
    with candado(CANDADO):
        oido = Oido()
        for c in casos:
            y = cargar(RAIZ / c["archivo"] if not Path(c["archivo"]).is_absolute() else Path(c["archivo"]),
                       c.get("desde", 0.0), c.get("dur"))
            c["puntaje"] = oido.puntuar(y)
    print(f"  {'caso':<34}" + "".join(f"{e:>12}" for e in EJES))
    for c in casos:
        print(f"  {c['nombre']:<34}" + "".join(f"{c['puntaje'][e]:12.4f}" for e in EJES))
    if a.json:
        a.json.write_text(json.dumps(casos, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
