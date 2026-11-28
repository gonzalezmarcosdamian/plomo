"""Plugins VST3 desde Python, sin Live: cargar, y ponerle un patch de fabrica a Surge XT.

Por que existe. El puente OSC con Live no llega a la automatizacion, ni a los returns,
ni al master, ni al pitch bend, y la licencia no guarda ni exporta (ver el agente
`productor`). Los diez plugins gratis de `docs/PLUGINS.md` cargan en `pedalboard` y
suenan desde un script: medido el 2026-11-28, Surge XT carga con sus 599 parametros y
renderiza audio, y lo mismo TAL-NoiseMaker, OTT, TAL-Reverb-4, TDR Nova, TAL-Filter-2
y TAL-Chorus-LX.

Lo que costo:

- **Los .vst3 de Surge y de Surge Effects son carpetas** (bundle). `pedalboard` falla
  con "scan failure" si se le pasa la carpeta; hay que pasarle el binario de adentro,
  `Contents/x86_64-win/<nombre>.vst3`. Los de TAL y OTT son un archivo suelto.
- **El estado de un VST3 en pedalboard es el de JUCE**: `b"VC2!"` + int32 + un XML
  `<VST3PluginState><IComponent>N.datos</IComponent>`, donde `datos` va en el base64
  PROPIO de JUCE (otro alfabeto, bits en little endian), no en el estandar.
- **El IComponent de Surge es su patch crudo** (empieza con `sub3`), y un `.fxp` de
  fabrica es ese mismo patch con 60 bytes de cabecera. Asi se cargan los 3563
  patches sin abrir la interfaz.
- **Surge aplica el patch en el primer bloque de audio** y se come las notas de ese
  bloque: renderizado sin precalentar, el patch sono en silencio (pico 0.0). Con medio
  segundo de bloque vacio antes, suena (Ghost Pad: centroide 1567 Hz contra 3861 del
  sonido inicial).
- **pedalboard no le pasa el tempo al plugin** (no hay playhead): todo lo sincronizado
  adentro de un plugin corre a 120 BPM. El movimiento ritmico va por automatizacion
  propia, no por el sync del plugin.

Los patches de fabrica se bajan del repo oficial de Surge (GPL) a
`postproduction/herramientas/surge_data/` (ver `docs/ESTUDIO.md`).
"""
from __future__ import annotations

import re
import struct
from functools import lru_cache
from pathlib import Path

import pedalboard

CARPETA_VST3 = Path(r"C:\Program Files\Common Files\VST3")
RAIZ = Path(__file__).resolve().parents[2]
PATCHES_SURGE = RAIZ / "postproduction/herramientas/surge_data/repo/resources/data"
CARPETAS_PATCHES = ("patches_factory", "patches_3rdparty")

_TABLA_JUCE = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
_INDICE_JUCE = {c: i for i, c in enumerate(_TABLA_JUCE)}
_CABECERA_FXP = 60
_PRECALENTAR_S = 0.5


def ruta_plugin(nombre: str) -> Path:
    """El binario que pedalboard puede abrir, sea bundle o archivo suelto."""
    interno = CARPETA_VST3 / f"{nombre}.vst3" / "Contents" / "x86_64-win" / f"{nombre}.vst3"
    if interno.is_file():
        return interno
    suelto = CARPETA_VST3 / f"{nombre}.vst3"
    if suelto.is_file():
        return suelto
    raise FileNotFoundError(f"no esta el plugin {nombre!r} en {CARPETA_VST3}")


def cargar(nombre: str):
    """Una instancia nueva del plugin. Surge tarda ~20 s la primera vez por proceso."""
    return pedalboard.load_plugin(str(ruta_plugin(nombre)))


def juce_a_bytes(texto: str) -> bytes:
    largo, datos = texto.split(".", 1)
    valor = 0
    for i, c in enumerate(datos):
        valor |= _INDICE_JUCE[c] << (6 * i)
    return valor.to_bytes(int(largo), "little")


def bytes_a_juce(datos: bytes) -> str:
    valor = int.from_bytes(datos, "little")
    caracteres = (len(datos) * 8 + 5) // 6
    return f"{len(datos)}." + "".join(_TABLA_JUCE[(valor >> (6 * i)) & 63]
                                      for i in range(caracteres))


def _partir_estado(crudo: bytes) -> tuple[str, re.Match]:
    if crudo[:4] != b"VC2!":
        raise ValueError("el estado no tiene la cabecera VC2! de JUCE")
    largo = struct.unpack("<i", crudo[4:8])[0]
    xml = crudo[8:8 + largo].rstrip(b"\x00").decode("utf-8")
    m = re.search(r"<IComponent>(.*?)</IComponent>", xml, re.S)
    if m is None:
        raise ValueError("el estado no tiene IComponent")
    return xml, m


def estado_con_componente(crudo: bytes, componente: bytes) -> bytes:
    """El mismo estado JUCE con otro IComponent adentro."""
    xml, m = _partir_estado(crudo)
    nuevo = xml[:m.start(1)] + bytes_a_juce(componente) + xml[m.end(1):]
    cuerpo = nuevo.encode("utf-8") + b"\x00"
    return b"VC2!" + struct.pack("<i", len(cuerpo)) + cuerpo


@lru_cache(maxsize=1)
def indice_patches() -> dict[str, Path]:
    """'Pads/Ghost Pad' -> ruta, para los patches de fabrica y de terceros."""
    indice: dict[str, Path] = {}
    for carpeta in CARPETAS_PATCHES:
        base = PATCHES_SURGE / carpeta
        for fxp in sorted(base.rglob("*.fxp")):
            clave = fxp.relative_to(base).with_suffix("").as_posix()
            indice.setdefault(clave, fxp)
    return indice


def buscar_patch(nombre: str) -> Path:
    """Por clave exacta ('Pads/Ghost Pad') o, si es unica, por el final ('Ghost Pad')."""
    indice = indice_patches()
    if not indice:
        raise FileNotFoundError(f"no hay patches de Surge en {PATCHES_SURGE} (ver docs/ESTUDIO.md)")
    if nombre in indice:
        return indice[nombre]
    candidatos = [k for k in indice if k.lower().endswith("/" + nombre.lower())]
    if len(candidatos) != 1:
        raise KeyError(f"patch {nombre!r}: {len(candidatos)} candidatos {candidatos[:5]}")
    return indice[candidatos[0]]


def poner_patch_surge(surge, nombre: str, sr: int) -> Path:
    """Carga un patch de fabrica en una instancia de Surge XT y lo deja listo para sonar."""
    fxp = buscar_patch(nombre)
    datos = fxp.read_bytes()
    if datos[:4] != b"CcnK" or datos[_CABECERA_FXP:_CABECERA_FXP + 4] != b"sub3":
        raise ValueError(f"{fxp.name}: no es un patch fxp de Surge")
    surge.raw_state = estado_con_componente(surge.raw_state, datos[_CABECERA_FXP:])
    surge([], duration=_PRECALENTAR_S, sample_rate=sr, reset=True)
    return fxp


def poner_parametros(plugin, valores: dict | None, crudos: dict | None = None) -> None:
    """`valores` en las unidades del plugin; `crudos` en 0..1 (lo que guarda el host)."""
    for nombre, valor in (valores or {}).items():
        if nombre not in plugin.parameters:
            raise KeyError(f"el plugin no tiene el parametro {nombre!r}")
        setattr(plugin, nombre, valor)
    for nombre, valor in (crudos or {}).items():
        if nombre not in plugin.parameters:
            raise KeyError(f"el plugin no tiene el parametro {nombre!r}")
        plugin.parameters[nombre].raw_value = float(valor)
