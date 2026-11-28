# El estudio: producir sin Live, medir contra un tema real, aprender

*2026-11-28. Pedido del DJ: "necesito hacer musica y que suene como un tema real",
con un agente de aprendizaje que itere con todos los agentes y use metodos
cientificos distintos.*

## Por que sin Live

El tema propio sonaba a demo por cosas que no eran la musica. El puente OSC no
escribe automatizacion, no llega a returns ni master, pierde el pitch bend, la
licencia no guarda ni exporta, y cada render es en tiempo real. El loop remoto de
septiembre (juicios 004-020) se clavo seis vueltas seguidas por eso: sin Live no
habia audio.

Los diez plugins gratis de `docs/PLUGINS.md` cargan en `pedalboard` y suenan desde
un script. Con eso, un tema es una **receta JSON** que se renderiza en 30-40 s sin abrir
nada (igual todas las veces con samples; con algunos patches de Surge no, ver Trampas). Live sigue siendo donde el DJ toca y prueba; el
aprendizaje corre aca.

## Las piezas

| que | donde | para que |
|---|---|---|
| motor | `src/plomo/estudio.py` | receta -> master a -9 LUFS + un stem por bus |
| plugins y patches | `src/plomo/vst.py` | cargar VST3, poner patches de fabrica de Surge |
| render | `scripts/estudio.py` | `<receta> --etiqueta X [--set a.b=valor] [--solo p1,p2]` |
| medir | `scripts/comparar_calco.py` | `<receta> X [Y Z]`: distancia unica + dimensiones, ranking de ramas |
| registro | `scripts/aprender.py` | hipotesis pre-registradas, cierre, calibracion, creencias |
| oido | `scripts/prueba_ciega.py` | pares real/propio a ciegas para el DJ |
| recetas | `data/estudio/*.json` | la base de cada tema; `data/estudio/ramas/` las ramas |
| renders | `postproduction/render/estudio/<receta>/` | `<etiqueta>.wav`, `_stems/`, `.json`, `_medida.json` |

Los patches de Surge (3563, GPL) se bajan una vez:

```
git clone --depth 1 --filter=blob:none --sparse https://github.com/surge-synthesizer/surge.git postproduction/herramientas/surge_data/repo
cd postproduction/herramientas/surge_data/repo
git sparse-checkout set resources/data/patches_factory resources/data/patches_3rdparty resources/data/wavetables resources/data/wavetables_3rdparty
```

Los samples son los one-shots de la Core Library de Live (`core:One Shots/Drums/Kick/...`),
que vienen con la licencia para producir. Los golpes de `data/samples/` son recortes de
temas comerciales: sirven para comparar timbre, nunca para un tema que se publique.

## La receta

```json
{
 "nombre": "calco_interlocutor", "bpm": 122, "compases": 16, "circular": true,
 "referencia": {"archivo": "<mp3>", "desde": 268.548, "stems": "<carpeta demucs>"},
 "pistas": {
  "kick": {"bus": "bateria",
           "fuente": {"tipo": "sample", "archivo": "core:One Shots/Drums/Kick/Kick 909 Prommer.wav"},
           "patron": {"pasos": [0, 4, 8, 12], "compases": 16, "altura": 36, "vel": 120}},
  "bajo": {"bus": "bajo",
           "fuente": {"tipo": "surge", "patch": "Basses/Deep End", "params": {"a_osc_1_pitch": 0.0}},
           "midi": "postproduction/bocetos/calco_interlocutor/02_bajo.mid", "transponer": 12,
           "sidechain": {"desde": "kick", "profundidad_db": 14, "release_ms": 220, "curva": 1.6},
           "cadena": [{"tipo": "LowpassFilter", "cutoff_frequency_hz": 800}],
           "automatizacion": [{"objetivo": "cadena", "efecto": 0, "param": "cutoff_frequency_hz",
                               "puntos": [[0, 400], [64, 2000]]}],
           "ganancia_db": -4, "pan": 0, "ancho": 1.0, "envios": {"reverb": 0.1}}
 },
 "retornos": {"reverb": {"cadena": [{"tipo": "Reverb", "room_size": 0.8, "wet_level": 1, "dry_level": 0}]}},
 "buses": {"bateria": {"cadena": [{"tipo": "Compressor", "threshold_db": -12, "ratio": 2.5}]}},
 "master": {"cadena": [], "lufs": -9.0, "techo_dbtp": -1.0}
}
```

- **Notas**: `midi` (con `notas_midi` para filtrar alturas de un MIDI de bateria),
  `notas` en linea `[inicio_pulsos, dur_pulsos, altura, vel]`, o `patron` de
  semicorcheas (`pasos` 0-15, `acentos` por paso). `transponer`, `altura_fija`,
  `humano` (`ms` de jitter, `vel`, `feel_ms` corrimiento fijo, `semilla`).
- **Fuentes**: `sample` (con `raiz` para afinarlo por nota, `cortar` para cortarlo
  al largo de la nota, `curva_vel`), `surge` (`patch` por clave `Carpeta/Nombre`;
  `params` en unidades del plugin y `crudos` en 0..1), o `vst` con `plugin` (p.ej.
  `TAL-NoiseMaker`) y sus `params`.
- **Efectos**: cualquier clase de `pedalboard` por `tipo` con sus argumentos
  (`Compressor`, `LadderFilter`, `Reverb`, `Delay` con `delay_seconds` en notacion
  `"3/16"`, `Chorus`, `Distortion`, `PeakFilter`, `HighShelfFilter`...), o
  `{"vst": "OTT", "params": {...}}`. Los nombres de parametros de un VST:
  `python -c "from plomo import vst; print(list(vst.cargar('OTT').parameters))"`.
- **Automatizacion**: `objetivo` `cadena` (con `efecto` = indice en la cadena),
  `fuente` (un parametro del sinte) o `volumen` (dB sumados a `ganancia_db`), con
  `puntos` `[pulso, valor]` interpolados lineal.
- **Sidechain**: curva de ganancia disparada por las notas de otra pista (`desde`)
  o por `"negras"`.
- `circular: true` suma la cola del final al principio (la seccion como loop).

## Fase 0: calibrar antes de repartir

```
python scripts/calibrar.py data/estudio/calco_interlocutor.json --base v0 --replicas 5
```

Sella la version del instrumento, corta el real con la ventana exacta del render y el
control (los 16 compases siguientes del mismo tema), renderiza la base (con cache) y
cuatro replicas SIN cache, y deja `ruido.json` y `calibracion.json` en la carpeta de
la receta. Sin `ruido.json`, `aprender.py cerrar` no cierra una rama musical. Si el
ruido de la distancia pasa de 0.03, no se reparte: un efecto menor no se puede leer.

Por que existe: la ronda 1 se lanzo sin esto y cuatro defectos de la vara aparecieron
a mitad de ronda (ver `data/aprendizaje/rondas/r1_reportes.md`). Hubo que re-renderizar
y volver a medir las 14 ramas.

## El ciclo de una vuelta

```
python scripts/aprender.py registrar --agente bajo --base v0 --rama r1_bajo_a \
    --hipotesis "..." --predice "bajo suena:+:0.85" --refuta-si "bajo suena < 0.70" --metodo ablacion
python scripts/estudio.py data/estudio/ramas/r1_bajo_a.json --etiqueta r1_bajo_a
python scripts/comparar_calco.py data/estudio/calco_interlocutor.json r1_bajo_a
python scripts/aprender.py cerrar E001
```

La rama se renderiza desde su propio archivo pero se guarda en la carpeta de la
receta base (el `nombre` de la rama es el mismo), asi la compara `comparar_calco`.

**La prediccion se escribe ANTES de renderizar.** Escrita despues, cualquier
resultado se puede contar como acierto: es lo que paso con el ±1.4 contra
Vuarambon (`docs/APRENDIZAJES.md`).

## Trampas

**Estado de cada trampa (2026-11-28, despues de la ronda 1):** RESUELTA la ventana
(`comparar_calco` corta el real igual que el render, por defecto), RESUELTO el tempo
(`traducir` usa el bpm de la receta y avisa si el tracker se va mas de 3%), RESUELTO
Demucs aleatorio (`separar.py` con `--shifts 0`, en la clave del cache), RESUELTA la
nota que se comia a la siguiente (`_mensajes` adelanta el off 1 ms), MITIGADO Surge
(cache por pista: lo que no cambio sale identico; el ruido de lo que si cambio se mide
con replicas). ABIERTOS: pitch bend, pre-roll, barrido aditivo, y la pregunta de donde
cae el 1 del drop (bajo y bateria entran dos tiempos antes de 268.548).

- **El render no es determinista con todos los patches de Surge** (2026-11-28): un
  patch con fases libres o LFOs aleatorios da otro audio cada vez (Ghost Pad: la
  diferencia entre dos renders esta solo 2 dB abajo de la senal). "melodia ataques"
  dio 2.80, 5.07, 5.13 y 1.80 en cuatro renders de la misma receta. Antes de leer una
  rama: replicas de la base, y un efecto cuenta solo si sale del rango de las replicas.
- **La referencia se media con otra ventana que el render** (2026-11-28): `traducir`
  y `separar` cortan con `int(desde)` y una duracion a 121 BPM, asi que el real entraba
  0.448 s antes y ~18 compases en vez de 16, con el arranque de la capa que crece en
  el 144-152 adentro. La comparacion justa es un clip del real con la misma ventana
  exacta que el render, medido por el mismo camino que un render.
- **Demucs manda camas y lavados de ruido ~97-99% a drums**, y el stem `vocals` de un
  drop sin voz es fuga (el pad de v0 cayo ahi a -40.7 dBFS). Una capa de fondo se
  verifica con su propia medida (piso p10 por banda), no con la distancia.
- **`barrido.py` sirve para reemplazar un sonido, no para elegir una capa que se
  suma**: la cobertura contra el stem entero castiga a una cama. Y trabaja a 22050 Hz:
  una banda arriba de 11 kHz se corta sola.
- **El pitch bend no cruza todavia**: `_mensajes` manda solo note on/off. No es un
  limite del camino; se arregla ahi.

- Surge tarda ~20 s en cargar la primera vez por proceso; despues, cambiar de
  patch es instantaneo.
- pedalboard no le pasa el tempo al plugin: el sync interno corre a 120 BPM. El
  movimiento ritmico va por `automatizacion`, no por el LFO sincronizado del patch.
- Un patch de Surge trae su propia reverb/delay a veces (FX A/B del patch). Si la
  cola melodica sale larga, mirar los FX del patch antes de culpar al return.
- Demucs corre en la GPU: `comparar_calco` lo serializa con un candado, asi dos
  agentes midiendo a la vez no se pisan (la RTX 4050 ya colgo la PC, ver memoria).
