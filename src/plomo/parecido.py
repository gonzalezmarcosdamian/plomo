"""
Parecido por stems entre dos tramos de tema: la vara de "el que entra se mide contra
como TERMINA el que sale" (docs/APRENDIZAJES.md, 2026-12-15).

Siete rasgos de los stems (melodia, acordes, sincopa, brillo, hats, bajo), cada uno
dividido por su desvio en toda la coleccion medida y pesado. Referencias del DJ:
In The Ocean entraba a 0.51 del final de Empathy ("muy bien"); Sirio a 1.18 ("nada que
ver"). Por encima de ~1.1 es la zona de Sirio.

Las mediciones viven en data/medidas (las escribe scripts/stems_desc.py):
  stems_cuerpo.json  content_id -> rasgos de los 45 s mas fuertes entre el 45% y el 85%
  stems_final.json   content_id -> {"antes": rasgos de los 45 s antes del mix-out, "salida": ...}
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
MEDIDAS = RAIZ / "data" / "medidas"
PESOS = np.array([1.5, .7, .4, 1.2, 1, .5, .4])
# Sirio midio 1.18 y el DJ lo escucho como "nada que ver" (2026-12-15). Es UN caso: el 168 v23, que
# "al oido me gusta", tiene 10 de sus 24 pases arriba de 1.1 (2026-12-17). Sirve para ordenar
# candidatos para un lugar, no para vetar ni para sacar temas que ya le gustan.
ZONA_SIRIO = 1.1


def vector(d: dict) -> np.ndarray:
    return np.array([d["mel_nivel"], d["acordes_cambio"] ** .5, np.log(d["mel_sincopa"]), np.log(d["mel_centroide"]),
                     d["mel_1_4k"], d["hat_contra"], d["bajo_mov"]])


def _leer(nombre: str, carpeta: Path) -> dict:
    p = carpeta / nombre
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@dataclass(frozen=True)
class Vara:
    cuerpo: dict
    final: dict
    sd: np.ndarray

    @classmethod
    def cargar(cls, carpeta: Path = MEDIDAS) -> "Vara":
        cuerpo, final = _leer("stems_cuerpo.json", carpeta), _leer("stems_final.json", carpeta)
        sd = np.array([vector(d) for d in cuerpo.values()]).std(0)
        return cls(cuerpo, final, sd)

    def distancia(self, a: dict, b: dict) -> float:
        x, y = vector(a) / self.sd, vector(b) / self.sd
        return float(np.sqrt((PESOS * (x - y) ** 2).sum() / PESOS.sum()))

    def entra(self, sale: str, entra: str) -> float | None:
        """Del final del que sale (antes del mix-out) al cuerpo del que entra."""
        if sale not in self.final or entra not in self.cuerpo:
            return None
        return self.distancia(self.final[sale]["antes"], self.cuerpo[entra])

    def cuerpos(self, a: str, b: str) -> float | None:
        if a not in self.cuerpo or b not in self.cuerpo:
            return None
        return self.distancia(self.cuerpo[a], self.cuerpo[b])

    def faltan(self, ids: list[str], que: str = "cuerpo") -> list[str]:
        tabla = self.cuerpo if que == "cuerpo" else self.final
        return [i for i in ids if i not in tabla]
