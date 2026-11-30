"""El estudio: renderiza un tema desde una receta JSON, sin Live y sin interfaz.

Por que existe. El tema propio sonaba a demo por cosas que no eran la musica: el
puente OSC con Live no escribe automatizacion (un filtro quieto ocho minutos es la
firma de un boceto), no llega a los returns ni al master, pierde el pitch bend, y
cada render es en tiempo real con una docena de trampas documentadas en el agente
`mezclador`. Aca todo eso es una linea de la receta:

- **fuentes**: samples (los one-shots de la Core Library de Live, licenciados para
  producir) y sintes VST3 con patches de diseñadores (Surge XT, 3563 de fabrica);
- **automatizacion** de cualquier parametro de cualquier efecto o sinte, por bloques
  de `BLOQUE` muestras, y de volumen y envios muestra a muestra;
- **sidechain** como lo hace un productor con LFOTool/Kickstart: una curva de
  ganancia disparada por las notas del bombo, no un compresor que adivina;
- **envios** a returns (reverb, delay) por bus, para que cada stem lleve su cola;
- **buses** con su cadena, y **master** a LUFS objetivo con true peak verificado
  (`mezcla_motor.masterizar`, el mismo de los sets).

**No es determinista con todos los patches** (corregido el 2026-11-28, lo midio el
`productor`): los samples salen iguales bit a bit, pero un patch de Surge con fases
libres o LFOs aleatorios da otro audio en cada render — con Ghost Pad la diferencia
entre dos renders es -16.5 dB contra una senal de -18.5, y forzar el retrigger de los
osciladores no lo cambia; con Deep End queda ~33 dB abajo. Por eso un efecto se lee
contra la dispersion entre REPLICAS de la base, no contra un render solo (ver el
agente `aprendizaje`, y `ruido.json` en la carpeta de cada receta).

El modo `circular` suma la cola que pasa del final al principio, como si la seccion
viniera de repetirse: el compas 1 de un drop real ya tiene la reverb del anterior, y
medir un render que arranca en seco contra eso compara un arranque contra un regimen.

Formato de la receta: ver `docs/ESTUDIO.md`.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pedalboard
import soundfile as sf

from plomo import vst
from plomo.midi import leer

SR = 44100
BLOQUE = 1024
COLA_S = 3.0
RAIZ = Path(__file__).resolve().parents[2]
CORE = Path(r"C:\ProgramData\Ableton\Live 12 Suite\Resources\Core Library\Samples")
BUSES_STEM = ("bateria", "bajo", "melodico")
CACHE_PISTAS = RAIZ / "postproduction" / "render" / "estudio" / "_cache"
_VERSION_MOTOR = hashlib.sha256(Path(__file__).read_bytes() +
                                (Path(__file__).parent / "vst.py").read_bytes()).hexdigest()[:12]
_FUNDIDO_S = 0.004


@dataclass(frozen=True)
class Nota:
    inicio: float      # pulsos (negras) desde el compas 1
    dur: float         # pulsos
    altura: int
    vel: int


# ---------------------------------------------------------------- tiempo

def segundos(pulsos: float, bpm: float) -> float:
    return pulsos * 60.0 / bpm


def duracion_musical(valor, bpm: float) -> float:
    """'1/8' -> segundos a ese tempo; un numero se toma como segundos."""
    if isinstance(valor, str) and "/" in valor:
        num, den = valor.rstrip("d").split("/")
        s = 4 * 60.0 / bpm * float(num) / float(den)
        return s * 1.5 if valor.endswith("d") else s
    return float(valor)


def curva(puntos: list, n: int, bpm: float, sr: int) -> np.ndarray:
    """Automatizacion lineal entre [pulso, valor] -> un valor por muestra."""
    xs = np.array([segundos(p, bpm) * sr for p, _ in puntos], dtype=np.float64)
    ys = np.array([v for _, v in puntos], dtype=np.float64)
    return np.interp(np.arange(n), xs, ys)


# ---------------------------------------------------------------- notas

def _humanizar(notas: list[Nota], humano: dict | None, bpm: float) -> list[Nota]:
    if not humano:
        return notas
    rng = np.random.default_rng(humano.get("semilla", 1))
    ms, dv = humano.get("ms", 0.0), humano.get("vel", 0)
    feel = humano.get("feel_ms", 0.0)
    fuera = []
    for n in notas:
        corrimiento = (feel + rng.normal(0, ms)) / 1000.0 * bpm / 60.0 if ms or feel else 0.0
        vel = int(np.clip(n.vel + (rng.integers(-dv, dv + 1) if dv else 0), 1, 127))
        fuera.append(Nota(max(0.0, n.inicio + corrimiento), n.dur, n.altura, vel))
    return fuera


def notas_de(pista: dict) -> list[Nota]:
    """Del MIDI (filtrado por altura) y/o de la lista en linea, transpuesto y humanizado."""
    notas: list[Nota] = []
    if "midi" in pista:
        _, _, crudas = leer(RAIZ / pista["midi"])
        filtro = set(pista.get("notas_midi", []))
        notas += [Nota(i, d, a, v) for i, d, a, v in crudas if not filtro or a in filtro]
    notas += [Nota(*n) for n in pista.get("notas", [])]
    if "patron" in pista:
        notas += patron(pista["patron"])
    t = pista.get("transponer", 0)
    destino = pista.get("altura_fija")
    notas = [Nota(n.inicio, n.dur, destino if destino is not None else n.altura + t, n.vel)
             for n in notas]
    return sorted(_humanizar(notas, pista.get("humano"), pista["_bpm"]), key=lambda n: n.inicio)


def patron(p: dict) -> list[Nota]:
    """Un patron de semicorcheas repetido: {'pasos': [0,4,8,12], 'compases': 16, 'altura': 36,
    'vel': 100, 'dur': 0.25, 'acentos': {'4': 110}}."""
    fuera = []
    for c in range(p["compases"]):
        for paso in p["pasos"]:
            vel = p.get("acentos", {}).get(str(paso), p.get("vel", 100))
            fuera.append(Nota(c * 4 + paso / 4.0, p.get("dur", 0.25), p["altura"], vel))
    return fuera


# ---------------------------------------------------------------- fuentes

def ruta_sample(ruta: str) -> Path:
    if ruta.startswith("core:"):
        return CORE / ruta[5:]
    p = Path(ruta)
    return p if p.is_absolute() else RAIZ / p


def _estereo(x: np.ndarray) -> np.ndarray:
    x = np.atleast_2d(np.asarray(x, dtype=np.float32))
    if x.shape[0] > x.shape[1]:
        x = x.T
    return np.vstack([x, x]) if x.shape[0] == 1 else x[:2]


def cargar_sample(ruta: str, sr: int = SR) -> np.ndarray:
    datos, sr_archivo = sf.read(str(ruta_sample(ruta)), always_2d=True, dtype="float32")
    x = _estereo(datos.T)
    if sr_archivo != sr:
        import librosa
        x = librosa.resample(x, orig_sr=sr_archivo, target_sr=sr)
    return x


def _transponer(x: np.ndarray, semitonos: float) -> np.ndarray:
    if not semitonos:
        return x
    razon = 2 ** (semitonos / 12.0)
    idx = np.arange(0, x.shape[1] - 1, razon)
    return np.vstack([np.interp(idx, np.arange(x.shape[1]), c) for c in x]).astype(np.float32)


def _envolvente(x: np.ndarray, sr: int, ataque: dict | None, cola: dict | None) -> np.ndarray:
    """Ataque: rampa desde `desde_db` hasta 0 en `ms`. Cola: de 0 a `db` entre `desde_ms` y
    `hasta_ms` (lineal en dB), y corta ahi. Hernan (2026-11-28): el kick 'brusco' llegaba al
    pico a los 11 ms y dejaba una cola de sub de 250 ms; sus temas, 30-37 ms y 121-147 ms."""
    y = x.copy()
    if ataque:
        k = min(y.shape[1], max(1, int(ataque["ms"] / 1000 * sr)))
        y[:, :k] *= np.linspace(10 ** (ataque.get("desde_db", -12) / 20), 1.0, k, dtype=np.float32)
    if cola:
        a, b = int(cola["desde_ms"] / 1000 * sr), int(cola["hasta_ms"] / 1000 * sr)
        if a < y.shape[1]:
            b = min(b, y.shape[1])
            y[:, a:b] *= (10 ** (np.linspace(0, cola.get("db", -30), b - a) / 20)).astype(np.float32)
            y = y[:, :b]
    return y


def fuente_sample(f: dict, notas: list[Nota], n: int, bpm: float, sr: int) -> np.ndarray:
    base = cargar_sample(f["archivo"], sr)
    raiz, curva_vel = f.get("raiz"), f.get("curva_vel", 1.0)
    salida = np.zeros((2, n), dtype=np.float32)
    for nota in notas:
        golpe = _transponer(base, nota.altura - raiz if raiz is not None else 0)
        if f.get("ataque") or f.get("cola"):
            golpe = _envolvente(golpe, sr, f.get("ataque"), f.get("cola"))
        if f.get("cortar"):
            largo = int(segundos(nota.dur, bpm) * sr)
            golpe = golpe[:, :largo].copy()
            fundido = min(golpe.shape[1], int(_FUNDIDO_S * sr))
            if fundido:
                golpe[:, -fundido:] *= np.linspace(1, 0, fundido, dtype=np.float32)
        i = int(round(segundos(nota.inicio, bpm) * sr))
        j = min(n, i + golpe.shape[1])
        if i < n:
            salida[:, i:j] += golpe[:, :j - i] * (nota.vel / 127.0) ** curva_vel
    return salida


def fuente_audio(f: dict, n: int, sr: int) -> np.ndarray:
    """Un archivo entero desde el compas 0 (lo que toco un instrumento de Ableton, grabado por
    `live_instrumentos.py`): las notas ya estan adentro; la pista le pone cadena, curvas y sidechain.
    `desde_s` saltea el principio del archivo (la toma de Live arranca antes que el tema)."""
    x = cargar_sample(f["archivo"], sr)
    x = x[:, int(f.get("desde_s", 0.0) * sr):]
    return _ajustar_largo(x, n) * float(10 ** (f.get("ganancia_db", 0.0) / 20))


def fuente_ruido(f: dict, notas: list[Nota], n: int, bpm: float, sr: int) -> np.ndarray:
    """Ruido blanco estereo decorrelado mientras dura cada nota, con semilla: el riser de un
    agujero (2026-11-29) sin depender de un wav suelto. El filtro y la rampa van en la cadena."""
    rng = np.random.default_rng(f.get("semilla", 0))
    salida = np.zeros((2, n), dtype=np.float32)
    for nota in notas:
        i = int(round(segundos(nota.inicio, bpm) * sr))
        j = min(n, int(round(segundos(nota.inicio + nota.dur, bpm) * sr)))
        if i >= n or j <= i:
            continue
        x = rng.standard_normal((2, j - i)).astype(np.float32) * 0.25 * (nota.vel / 127.0)
        fundido = min(j - i, int(_FUNDIDO_S * sr))
        if fundido:
            x[:, :fundido] *= np.linspace(0, 1, fundido, dtype=np.float32)
            x[:, -fundido:] *= np.linspace(1, 0, fundido, dtype=np.float32)
        salida[:, i:j] += x
    return salida


_SURGE: dict[str, object] = {}


def _instancia(f: dict, sr: int):
    """Surge se reusa (tarda ~20 s en cargar y el patch reemplaza todo su estado);
    los demas se cargan nuevos para no heredar parametros de la pista anterior."""
    if f["tipo"] == "surge":
        if "surge" not in _SURGE:
            _SURGE["surge"] = vst.cargar("Surge XT")
        plugin = _SURGE["surge"]
        vst.poner_patch_surge(plugin, f["patch"], sr)
    else:
        plugin = vst.cargar(f["plugin"])
        plugin([], duration=0.1, sample_rate=sr, reset=True)
    vst.poner_parametros(plugin, f.get("params"), f.get("crudos"))
    return plugin


_SEPARACION_S = 0.001


def _mensajes(notas: list[Nota], bpm: float) -> list[tuple[bytes, float]]:
    """Note on/off en segundos. Si una nota termina justo cuando entra otra de la misma
    altura, el off se adelanta 1 ms: en el mismo instante el sinte mataba la nota nueva
    (ronda 1, musico: un golpe perdido cada 16 compases). Off antes que on al empatar."""
    proximo: dict[int, list[float]] = {}
    for n in notas:
        proximo.setdefault(n.altura, []).append(segundos(n.inicio, bpm))
    msgs = []
    for n in notas:
        t0 = segundos(n.inicio, bpm)
        t1 = t0 + segundos(n.dur, bpm)
        siguientes = [t for t in proximo[n.altura] if t0 < t <= t1 + 1e-9]
        if siguientes:
            t1 = max(t0, min(t1, min(siguientes) - _SEPARACION_S))
        msgs.append((bytes([0x90, n.altura, n.vel]), t0))
        msgs.append((bytes([0x80, n.altura, 0]), t1))
    return sorted(msgs, key=lambda m: (m[1], m[0][0] == 0x90))


def fuente_vst(f: dict, notas: list[Nota], n: int, bpm: float, sr: int,
               autos: list[dict]) -> np.ndarray:
    plugin = _instancia(f, sr)
    msgs = _mensajes(notas, bpm)
    if not autos:
        audio = plugin(msgs, duration=n / sr, sample_rate=sr, reset=False)
        return _ajustar_largo(_estereo(audio), n)
    curvas = {a["param"]: curva(a["puntos"], n, bpm, sr) for a in autos}
    partes, k = [], 0
    for i in range(0, n, BLOQUE):
        j = min(n, i + BLOQUE)
        for param, c in curvas.items():
            setattr(plugin, param, float(c[i]))
        t_i, t_j = i / sr, j / sr
        bloque = []
        while k < len(msgs) and msgs[k][1] < t_j:
            bloque.append((msgs[k][0], max(0.0, msgs[k][1] - t_i)))
            k += 1
        partes.append(_ajustar_largo(_estereo(plugin(bloque, duration=(j - i) / sr,
                                                     sample_rate=sr, reset=False)), j - i))
    return np.concatenate(partes, axis=1)


def _ajustar_largo(x: np.ndarray, n: int) -> np.ndarray:
    if x.shape[1] >= n:
        return x[:, :n]
    return np.pad(x, ((0, 0), (0, n - x.shape[1])))


# ---------------------------------------------------------------- efectos

def efecto(spec: dict, bpm: float):
    """{'tipo': 'Compressor', ...kwargs de pedalboard} o {'vst': 'OTT', 'params': {...}}."""
    if "vst" in spec:
        plugin = vst.cargar(spec["vst"])
        vst.poner_parametros(plugin, spec.get("params"), spec.get("crudos"))
        return plugin
    kwargs = {k: v for k, v in spec.items() if k != "tipo"}
    if "delay_seconds" in kwargs:
        kwargs["delay_seconds"] = duracion_musical(kwargs["delay_seconds"], bpm)
    clase = getattr(pedalboard, spec["tipo"])
    if isinstance(kwargs.get("mode"), str):    # LadderFilter: "HPF24", el unico pasaaltos empinado
        kwargs["mode"] = getattr(clase.Mode, kwargs["mode"])
    return clase(**kwargs)


def cadena(audio: np.ndarray, specs: list[dict], autos: list[dict], bpm: float,
           sr: int) -> np.ndarray:
    """Pasa el audio por la cadena; con automatizacion, de a bloques sin resetear."""
    if not specs:
        return audio
    efectos = [efecto(s, bpm) for s in specs]
    if not autos:
        return _ajustar_largo(_estereo(pedalboard.Pedalboard(efectos)(audio, sr)), audio.shape[1])
    n = audio.shape[1]
    curvas = [(efectos[a["efecto"]], a["param"], curva(a["puntos"], n, bpm, sr)) for a in autos]
    partes = []
    for i in range(0, n, BLOQUE):
        for fx, param, c in curvas:
            setattr(fx, param, float(c[i]))
        x = audio[:, i:i + BLOQUE]
        for k, fx in enumerate(efectos):
            x = _ajustar_largo(_estereo(fx.process(x, sr, reset=(i == 0))), x.shape[1])
        partes.append(x)
    return np.concatenate(partes, axis=1)


def sidechain(n: int, disparos_s: list[float], sc: dict, sr: int, largo_ciclo: int) -> np.ndarray:
    """Curva de ducking: cae a -profundidad en `ataque_ms` y vuelve en `release_ms`."""
    piso = 10 ** (-sc.get("profundidad_db", 8.0) / 20.0)
    ataque = max(1, int(sc.get("ataque_ms", 2.0) / 1000 * sr))
    release = max(1, int(sc.get("release_ms", 180.0) / 1000 * sr))
    forma = 1.0 - (1.0 - piso) * (1.0 - np.linspace(0, 1, release) ** sc.get("curva", 1.6))
    gan = np.ones(n, dtype=np.float32)
    disparos = [int(t * sr) for t in disparos_s]
    disparos += [d - largo_ciclo for d in disparos] if largo_ciclo else []
    rampa = np.linspace(1, piso, ataque)
    for d in disparos:
        i0, i1 = max(0, d - ataque), min(n, d)
        if i0 < i1:
            gan[i0:i1] = np.minimum(gan[i0:i1], rampa[i0 - (d - ataque):i1 - (d - ataque)])
        a, b = max(0, d), min(n, d + release)
        if a < b:
            gan[a:b] = np.minimum(gan[a:b], forma[a - d:b - d])
    return gan


def mono_grave(x: np.ndarray, hasta_hz: float, sr: int) -> np.ndarray:
    """El LADO (L-R) sin lo que esta debajo de `hasta_hz`: el grave queda mono y el resto
    conserva su ancho; el centro no se toca.

    Por que existe: Simon Vuarambon mide 0.99 de correlacion L/R en 60-250 Hz sobre 24 temas
    (2026-11-29) y el arreglo vu2 0.95, porque los sintes de Surge (Melon, Oberheim Dreams)
    traen chorus estereo hasta el grave. `ancho` no sirve: angosta todas las frecuencias."""
    from scipy.signal import butter, sosfilt
    medio, lado = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2
    lado = sosfilt(butter(4, hasta_hz, "highpass", fs=sr, output="sos"), lado)
    return np.vstack([medio + lado, medio - lado]).astype(np.float32)


def panear(x: np.ndarray, pan: float, ancho: float = 1.0) -> np.ndarray:
    medio, lado = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2 * ancho
    l, r = medio + lado, medio - lado
    ang = (pan + 1) * np.pi / 4
    return np.vstack([l * np.cos(ang) * np.sqrt(2), r * np.sin(ang) * np.sqrt(2)]).astype(np.float32)


# ---------------------------------------------------------------- receta

def aplicar_cambios(receta: dict, cambios: list[str]) -> dict:
    """Copia de la receta con 'pistas.bajo.ganancia_db=-2' aplicado (valor en JSON).

    Es como se arma la rama de un experimento sin tocar el archivo: base y rama
    difieren exactamente en lo que dice la linea, y la linea queda en el registro."""
    nueva = copy.deepcopy(receta)
    for cambio in cambios:
        camino, valor = cambio.split("=", 1)
        claves = camino.split(".")
        nodo = nueva
        for k in claves[:-1]:
            nodo = nodo[int(k)] if isinstance(nodo, list) else nodo.setdefault(k, {})
        try:
            dato = json.loads(valor)
        except json.JSONDecodeError:
            dato = valor
        if isinstance(nodo, list):
            nodo[int(claves[-1])] = dato
        else:
            nodo[claves[-1]] = dato
    return nueva


def _disparos(nombre: str, notas: dict[str, list[Nota]], receta: dict) -> list[float]:
    bpm = receta["bpm"]
    if nombre == "negras":
        return [segundos(p, bpm) for p in range(receta["compases"] * 4)]
    if nombre not in notas:
        raise KeyError(f"el sidechain pide la pista {nombre!r}, que no esta")
    return sorted({segundos(n.inicio, bpm) for n in notas[nombre]})


def _ganancia(pista: dict, autos: list[dict], n: int, bpm: float, sr: int) -> np.ndarray:
    db = np.full(n, float(pista.get("ganancia_db", 0.0)))
    for a in autos:
        db = db + curva(a["puntos"], n, bpm, sr)
    return (10 ** (db / 20.0)).astype(np.float32)


def render_pista(pista: dict, notas: list[Nota], disparos: list[float] | None,
                 receta: dict, n: int, ciclo: int, sr: int) -> np.ndarray:
    bpm = receta["bpm"]
    autos = pista.get("automatizacion", [])
    por = {k: [a for a in autos if a["objetivo"] == k] for k in ("fuente", "cadena", "volumen")}
    f = pista["fuente"]
    if f["tipo"] == "sample":
        audio = fuente_sample(f, notas, n, bpm, sr)
    elif f["tipo"] == "audio":
        audio = fuente_audio(f, n, sr)
    elif f["tipo"] == "ruido":
        audio = fuente_ruido(f, notas, n, bpm, sr)
    else:
        audio = fuente_vst(f, notas, n, bpm, sr, por["fuente"])
    audio = cadena(audio, pista.get("cadena", []), por["cadena"], bpm, sr)
    audio = audio * _ganancia(pista, por["volumen"], n, bpm, sr)
    if disparos is not None:
        sc = pista["sidechain"]
        con_siguiente = disparos + [t + ciclo / sr for t in disparos] if ciclo else disparos
        audio = audio * sidechain(n, con_siguiente, sc, sr, ciclo)
    return panear(audio, pista.get("pan", 0.0), pista.get("ancho", 1.0))


def _plegar(x: np.ndarray, ciclo: int) -> np.ndarray:
    """Lo que pasa del final de la seccion se suma al principio, como en un loop."""
    fuera = x[:, :ciclo].copy()
    resto = x[:, ciclo:]
    while resto.shape[1]:
        k = min(ciclo, resto.shape[1])
        fuera[:, :k] += resto[:, :k]
        resto = resto[:, k:]
    return fuera


def _retornos(envios: dict[str, dict[str, np.ndarray]], receta: dict, sr: int) -> dict[str, np.ndarray]:
    """Cada bus pasa por cada return por separado: asi la cola de la reverb del bajo
    queda en el stem del bajo, igual que en un tema real separado por Demucs."""
    por_bus: dict[str, np.ndarray] = {}
    for ret, buses in envios.items():
        spec = receta.get("retornos", {}).get(ret)
        if spec is None:
            raise KeyError(f"hay envios a {ret!r} y no esta en 'retornos'")
        for bus, senal in buses.items():
            salida = cadena(senal, spec.get("cadena", []), [], receta["bpm"], sr)
            salida = salida * 10 ** (spec.get("ganancia_db", 0.0) / 20.0)
            por_bus[bus] = por_bus.get(bus, 0) + salida
    return por_bus


def _clave_pista(pista: dict, disparos: list[float] | None, receta: dict, n: int,
                 ciclo: int, sr: int) -> str:
    """Todo lo que decide el audio de una pista: su spec, el MIDI que lee, el tempo, el
    largo, los disparos del sidechain y la version del motor."""
    h = hashlib.sha256(json.dumps(pista, sort_keys=True, default=str).encode())
    if "midi" in pista:
        h.update((RAIZ / pista["midi"]).read_bytes())
    if pista.get("fuente", {}).get("tipo") == "audio":     # una toma nueva con el mismo nombre no es la misma pista
        st = ruta_sample(pista["fuente"]["archivo"]).stat()
        h.update(f"{st.st_size}:{st.st_mtime_ns}".encode())
    h.update(json.dumps([receta["bpm"], receta["compases"], n, ciclo, sr, disparos]).encode())
    h.update(_VERSION_MOTOR.encode())
    return h.hexdigest()[:24]


def _pista(pista: dict, notas: list[Nota], disparos: list[float] | None, receta: dict,
           n: int, ciclo: int, sr: int, usar_cache: bool) -> np.ndarray:
    """La pista renderizada, del cache si ya se hizo igual (P3 del arquitecto, ronda 1:
    Surge no es determinista, y sin esto base y rama difieren tambien en lo que no se
    cambio)."""
    if not usar_cache or pista.get("fuente", {}).get("tipo") == "audio":   # una toma es determinista y leerla es
        return render_pista(pista, notas, disparos, receta, n, ciclo, sr)   # barato: cachearla eran 149 MB por pista
    ruta = CACHE_PISTAS / f"{_clave_pista(pista, disparos, receta, n, ciclo, sr)}.npy"
    guardado = _leer_cache(ruta)
    if guardado is not None:
        return guardado
    audio = render_pista(pista, notas, disparos, receta, n, ciclo, sr)
    _escribir_cache(ruta, audio)
    return audio


CACHE_MAX_BYTES = 3 * 1024 ** 3     # el 2026-11-28 el cache llego a 14.5 GB y lleno el disco C:; el 11-30, con 6 GB de
                                    # tope y las tomas de Live cacheadas, dejo C: en 0.2 GB y el render sin memoria


def _leer_cache(ruta: Path) -> np.ndarray | None:
    """El audio guardado, o None si no esta o quedo roto (se vuelve a renderizar). Tocarlo al
    leerlo lo deja como recien usado para la poda."""
    if not ruta.exists():
        return None
    try:
        audio = np.load(ruta)
    except (ValueError, OSError, EOFError):
        ruta.unlink(missing_ok=True)
        return None
    os.utime(ruta)
    return audio


def _escribir_cache(ruta: Path, audio: np.ndarray, limite: int = CACHE_MAX_BYTES) -> None:
    """Escritura atomica (temporal y renombre: con el disco lleno no queda un .npy a medias
    que despues se lea como bueno) y poda de lo menos usado hasta quedar bajo `limite`."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    try:
        with open(temporal, "wb") as f:
            np.save(f, audio)
        os.replace(temporal, ruta)
    except OSError:
        temporal.unlink(missing_ok=True)
        raise
    podar_cache(ruta.parent, limite)


def podar_cache(carpeta: Path, limite: int) -> list[Path]:
    """Borra los .npy menos usados hasta que el total quede bajo `limite`. Devuelve los borrados."""
    archivos = sorted(carpeta.glob("*.npy"), key=lambda p: p.stat().st_mtime)
    total = sum(p.stat().st_size for p in archivos)
    borrados = []
    for p in archivos[:-1]:                  # el recien escrito no se poda
        if total <= limite:
            break
        total -= p.stat().st_size
        p.unlink(missing_ok=True)
        borrados.append(p)
    return borrados


def render(receta: dict, solo: list[str] | None = None, sr: int = SR,
           usar_cache: bool = True, rerender: set[str] | None = None) -> dict:
    """Devuelve {'master': (2, n), 'stems': {bus: (2, n)}, 'info': {...}}."""
    bpm = receta["bpm"]
    ciclo = int(round(segundos(receta["compases"] * 4, bpm) * sr))
    circular = receta.get("circular", True)
    n = ciclo + int(COLA_S * sr)
    pistas = {k: {**v, "_bpm": bpm} for k, v in receta["pistas"].items()
              if not v.get("mute") and (not solo or k in solo)}
    notas = {k: notas_de(p) for k, p in pistas.items()}
    buses: dict[str, np.ndarray] = {}
    envios: dict[str, dict[str, np.ndarray]] = {}
    for nombre, pista in pistas.items():
        sc = pista.get("sidechain")
        disparos = _disparos(sc["desde"], notas, receta) if sc else None
        cache = usar_cache and nombre not in (rerender or set())
        audio = _pista(pista, notas[nombre], disparos, receta, n, ciclo if circular else 0, sr, cache)
        bus = pista.get("bus", "melodico")
        buses[bus] = buses.get(bus, 0) + audio
        for ret, nivel in pista.get("envios", {}).items():
            envios.setdefault(ret, {})
            envios[ret][bus] = envios[ret].get(bus, 0) + audio * float(nivel)
    for bus, cola in _retornos(envios, receta, sr).items():
        buses[bus] = buses.get(bus, 0) + cola
    stems = {}
    for bus, senal in buses.items():
        spec = receta.get("buses", {}).get(bus, {})
        senal = cadena(senal, spec.get("cadena", []), [], bpm, sr)
        if spec.get("mono_hasta_hz"):
            senal = mono_grave(senal, spec["mono_hasta_hz"], sr)
        senal = senal * 10 ** (spec.get("ganancia_db", 0.0) / 20.0)
        stems[bus] = _plegar(senal, ciclo) if circular else senal
    suma = sum(stems.values())
    return {"stems": stems, **masterizar(suma, receta, sr)}


LOOKAHEAD_S = 0.0015
RELEASE_S = 0.025          # rapido: con 80 ms un limitador transparente no llega a -9 LUFS
BLOQUE_LIM = 32


def limitar(x: np.ndarray, sr: int, techo: float, picos: np.ndarray | None = None,
            release_s: float = RELEASE_S) -> np.ndarray:
    """Brickwall con lookahead: solo baja donde un pico pasaria el techo, y en rampa.

    Por que no el `Limiter` de pedalboard (mezclador, ronda 2, medido con senoidales):
    trae una primera etapa fija, un compresor 4:1 sobre -10 dBFS con 200 ms de release, y
    como el master normaliza a -9 LUFS antes de limitar, comprimia ~4 dB TODA la mezcla
    siempre, bombeando con cada bombo.

    La primera version de este limitador bajaba la ganancia en un escalon y dejo el master
    de a3 en +0.26 dBTP (picos entre muestras): la ganancia ahora se calcula por bloques de
    `BLOQUE_LIM` muestras (minimo con lookahead, release exponencial) y se suaviza con un
    promedio movil que nunca la deja por encima de lo necesario en ninguna muestra."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    n = x.shape[1]
    pico = np.abs(x).max(axis=0) if picos is None else np.maximum(picos, np.abs(x).max(axis=0))
    necesaria = np.minimum(1.0, techo / np.maximum(pico, 1e-12))
    nb = -(-n // BLOQUE_LIM)
    relleno = np.pad(necesaria, (0, nb * BLOQUE_LIM - n), constant_values=1.0)
    por_bloque = relleno.reshape(nb, BLOQUE_LIM).min(axis=1)
    adelanto = max(2, int(LOOKAHEAD_S * sr / BLOQUE_LIM) + 1)
    g = minimum_filter1d(por_bloque, size=2 * adelanto + 1, mode="nearest")
    coef = np.exp(-BLOQUE_LIM / (release_s * sr))
    actual, suave = 1.0, np.empty_like(g)
    for i, v in enumerate(g):                   # baja al instante (ya va adelantado), sube lento
        actual = v if v < actual else v + (actual - v) * coef
        suave[i] = actual
    muestra = uniform_filter1d(np.repeat(suave, BLOQUE_LIM)[:n], size=BLOQUE_LIM, mode="nearest")
    return (x * np.minimum(muestra, necesaria)).astype(np.float32)


def picos_verdaderos(x: np.ndarray) -> np.ndarray:
    """Pico por muestra contando lo que pasa ENTRE muestras (sobremuestreo x4). Escala con la
    ganancia, asi que se calcula una vez sobre la senal original."""
    from scipy.signal import resample_poly
    n = x.shape[1]
    arriba = np.abs(resample_poly(x, 4, 1, axis=1)).max(axis=0)[:4 * n]
    return np.pad(arriba, (0, 4 * n - arriba.size)).reshape(n, 4).max(axis=1)


def _true_peak_db(x: np.ndarray) -> float:
    from scipy.signal import resample_poly
    return float(20 * np.log10(np.abs(resample_poly(x, 4, 1, axis=1)).max() + 1e-12))


def ventana_mas_fuerte(x: np.ndarray, sr: int, bpm: float, compases: int) -> tuple[int, int]:
    """(desde, hasta) en muestras de la ventana de `compases` con mas LUFS, de a medio paso."""
    from plomo.mezcla_motor import lufs_integrado
    largo = int(compases * 240.0 / bpm * sr)
    if x.shape[1] <= largo:
        return 0, x.shape[1]
    paso = max(1, largo // 2)
    inicios = range(0, x.shape[1] - largo + 1, paso)
    mejor = max(inicios, key=lambda a: lufs_integrado(x[:, a:a + largo].T, sr))
    return mejor, mejor + largo


def masterizar(suma: np.ndarray, receta: dict, sr: int) -> dict:
    """A LUFS objetivo con el true peak bajo el techo. La ganancia se ajusta sobre la senal
    ORIGINAL (no sobre la ya limitada), asi el bucle converge.

    Con `lufs_ventana_compases` el objetivo se mide en la ventana mas fuerte (el drop) y no
    en el tema entero, como se juzga un master de pista: en un arreglo con intro, breakdown y
    salida largos, pedir -9 LUFS integrado con el drop ya contra el techo hace que el master
    suba las partes suaves hasta el drop (a3: el breakdown quedo 1 dB mas fuerte que el drop)."""
    from plomo.mezcla_motor import lufs_integrado
    spec = receta.get("master", {})
    pre = cadena(suma, spec.get("cadena", []), [], receta["bpm"], sr)
    pico_pre = float(20 * np.log10(np.abs(pre).max() + 1e-12))
    if spec.get("omitir"):       # el barrido mide una pista sola: no hay master que hacer
        return {"master": pre, "info": {"lufs": None, "true_peak_dbtp": None,
                                        "pico_antes_del_master_db": round(pico_pre, 2)}}
    objetivo, techo_db = spec.get("lufs", -9.0), spec.get("techo_dbtp", -1.0)
    a, b = (ventana_mas_fuerte(pre, sr, receta["bpm"], spec["lufs_ventana_compases"])
            if spec.get("lufs_ventana_compases") else (0, pre.shape[1]))

    def medir(y: np.ndarray) -> float:
        return lufs_integrado(y[:, a:b].T, sr)

    base_db = objetivo - medir(pre)
    tp_pre = picos_verdaderos(pre)
    rel = spec.get("release_ms", RELEASE_S * 1000) / 1000
    margen = 0.15
    saturado = None
    if spec.get("saturacion_db") is not None:
        # Mas alla del codo cada dB de ganancia suma <0.2 dB de LUFS y aplasta todo (a3 estaba
        # ~15 dB pasado). El objetivo no pasa de lo saturado menos `saturacion_db`.
        g = 10 ** ((base_db + 30.0) / 20)
        saturado = medir(limitar(pre * g, sr, 10 ** ((techo_db - margen) / 20), tp_pre * g, rel))
        objetivo = min(objetivo, saturado - spec["saturacion_db"])
        base_db = objetivo - medir(pre)
    for _ in range(3):
        techo = 10 ** ((techo_db - margen) / 20)
        bajo, alto = base_db, base_db + 30.0        # el LUFS crece con la ganancia: biseccion
        for _ in range(16):
            medio = (bajo + alto) / 2
            g = 10 ** (medio / 20)
            if medir(limitar(pre * g, sr, techo, tp_pre * g, rel)) < objetivo:
                bajo = medio
            else:
                alto = medio
        ganancia = 10 ** (((bajo + alto) / 2) / 20)
        y = limitar(pre * ganancia, sr, techo, tp_pre * ganancia, rel)
        lufs, tp = lufs_integrado(y.T, sr), _true_peak_db(y)
        if tp <= techo_db:
            break
        margen += tp - techo_db + 0.1
    reduccion = float(20 * np.log10(np.abs(pre * ganancia).max() / max(np.abs(y).max(), 1e-12)))
    info = {"lufs": round(lufs, 2), "true_peak_dbtp": round(tp, 2),
            "umbral_limitador_db": round(-reduccion, 2), "limitador": "propio (lookahead)",
            "pico_antes_del_master_db": round(pico_pre, 2)}
    if spec.get("lufs_ventana_compases"):
        info.update({"lufs_ventana": round(medir(y), 2),
                     "ventana_s": [round(a / sr, 2), round(b / sr, 2)]})
    if saturado is not None:
        info.update({"lufs_saturacion": round(saturado, 2), "lufs_objetivo_efectivo": round(objetivo, 2)})
    return {"master": y, "info": info}


def guardar(resultado: dict, carpeta: Path, etiqueta: str, receta: dict,
            cambios: list[str] | None = None, sr: int = SR) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{etiqueta}.wav"
    sf.write(destino, resultado["master"].T, sr, subtype="PCM_24")
    stems = carpeta / f"{etiqueta}_stems"
    stems.mkdir(exist_ok=True)
    for bus, x in resultado["stems"].items():
        sf.write(stems / f"{bus}.wav", x.T, sr, subtype="FLOAT")
    hashes = {k: hashlib.sha256(json.dumps(v, sort_keys=True, default=str).encode()).hexdigest()[:16]
              for k, v in receta.get("pistas", {}).items()}
    info = {"etiqueta": etiqueta, "receta": receta.get("nombre"), "cambios": cambios or [],
            "pistas_hash": hashes,
            "bpm": receta["bpm"], "compases": receta["compases"], **resultado["info"]}
    (carpeta / f"{etiqueta}.json").write_text(json.dumps(info, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
    return destino
