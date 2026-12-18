---
name: set
description: Arma un set nuevo de punta a punta - concepto, seleccion con key y energia, iteracion en Spotify con el DJ, y recien al cerrar Rekordbox y el pen. Usar cuando se pida un set, una tanda o una playlist para tocar.
---

# Armar un set

Lo ejecuta el agente `curador`. Rekordbox tiene que estar CERRADO al leer la base
(`dump_pool`) y al escribirla (System Tray, Quit — no la X).

**Spotify manda.** "spotify manda siempre, hay que actualizar hacia abajo" (el DJ,
2026-10-27). El DJ escucha y decide en Spotify; Rekordbox y el pen se tocan recien
cuando el set se cierra.

## 0. El concepto, antes que cualquier track

Sin esto no se arranca:

- **Donde y a que hora** — una peluqueria a las 3 de la tarde y un cierre a las
  6 de la manana no comparten una sola decision.
- **Cuanto dura** — va en `duration_h`, y de ahi sale cuantos temas entran: ver
  el paso 2.
- **La identidad en dos frases** — que pregunta contesta este set. Va al campo
  `_identidad` del config. Si no se puede escribir, el set todavia no existe.

- **Los momentos** — la cadena de dos o tres temas que van juntos, antes que los temas sueltos (`docs/REGLAS.md`,
  "Momentos: de a dos o tres"). Lo mismo al reemplazar: se cambia el par, y tambien en los sets armados con este.

## 1. Preparar el pool

```bash
./.venv/Scripts/python.exe scripts/backfill_energy.py   # solo si hay tracks sin E:
./.venv/Scripts/python.exe scripts/dump_pool.py
```

Si `dump_pool` reporta menos tracks de los esperados, hay material invisible
para el selector: correr el backfill antes de seguir. Los `E:?` (energia que no
se pudo medir) quedan en `data/pool_sin_energia.json`: no son candidatos, pero
`cambiar_tema` y `opciones_spotify` los encuentran (`plomo.pool.por_id`).

## 2. Escribir el config

En `data/set_configs/<nombre>.json`. Campos que importan:

| Campo | Que define |
|---|---|
| `num` | numero unico del set — `build_set.py` falla si hay ambiguedad |
| `duration_h` | con esto `select_set` calcula cuantos temas entran, desde la duracion mediana del pool (`densidad.tracks_por_hora` es la referencia) |
| `n` | cantidad de tracks si no hay `duration_h` |
| `bpm` | rango duro del pool |
| `e_pool` | banda de energia del pool, mas ancha que `e_lo`/`e_hi` |
| `e_lo` / `e_hi` | piso y techo del arco |
| `genres` | filtro obligatorio: sin esto entran bootlegs y techno de fiesta |
| `max_per_artist` | tope por productor, contando remixers; sin el campo vale `repeticion.max_por_artista_en_set` |
| `prefer_ids` + `prefer_bonus` | forzar un track ancla |
| `beam` | ponerlo explicito: el default (`solver.beam`) trunca a rampas; ver `curador.md` |

Tomar `data/set_configs/puerta_y_ultima_hora.json` como modelo.

## 3. Seleccionar y publicar en Spotify

```bash
./.venv/Scripts/python.exe scripts/select_set.py data/set_configs/<nombre>.json   # escribe la receta
./.venv/Scripts/python.exe scripts/spotify_sync.py <num>                          # la lista, en orden
```

Leer la salida del selector antes de publicar: marca los saltos de Camelot >=2 y
los de BPM. La v1 tiene que salir rapido: el DJ la escucha y decide.

## 4. Iterar con el DJ

Cada cambio es un comando, no un script nuevo (`curador.md`, "El ciclo de cambiar un tema"):

```bash
./.venv/Scripts/python.exe scripts/cambiar_tema.py <num> --sale A --entra B    # chequeos, no escribe
./.venv/Scripts/python.exe scripts/cambiar_tema.py <num> --agrega B --en P     # agregar sin sacar
./.venv/Scripts/python.exe scripts/cambiar_tema.py ... --escribir              # renderiza los pases nuevos en segundo plano
./.venv/Scripts/python.exe scripts/spotify_sync.py <num>
./.venv/Scripts/python.exe scripts/opciones_spotify.py <num>                   # la lista de Opciones
```

Si el DJ toco la lista desde el telefono, `spotify_sync` frena: manda la de el, y
se baja a la receta antes de seguir. Para buscar en todo el catalogo de Spotify,
`spotify_borrador.py`.

## 5. Al cerrar: Rekordbox y el pen

```bash
./.venv/Scripts/python.exe scripts/importar.py                          # lo que falte; los muzpa: a su ContentID
./.venv/Scripts/python.exe scripts/duracion_set.py <num> --escribir     # el nombre, al cuarto de hora
./.venv/Scripts/python.exe scripts/pasar_a_rekordbox.py <num> --dry     # corre revisar_set y corta si hay algo
./.venv/Scripts/python.exe scripts/pasar_a_rekordbox.py <num>           # backup, set, cues y verificacion
./.venv/Scripts/python.exe scripts/sync_pen.py --dry                    # despues, con el OK del DJ, sin --dry
./.venv/Scripts/python.exe scripts/estado_sets.py <num>                 # receta, Spotify, Rekordbox, pases y pen
```

Con un arbol o un pool, los mismos comandos llevan `--arbol X --pool <num>`.
Antes de mostrarle algo al DJ, el `revisor`.

## Si dice SIN SOLUCION

En este orden, y no otro: ampliar el pool (aflojar genero o BPM), subir el beam,
bajar `n`. Tocar una regla dura es el ultimo recurso y se declara cual y por que.

## Al terminar

Anotarlo en `docs/sets_log.md`. Despues de tocarlo, el feedback de que transicion
funciono va a `data/transition_feedback.json`: es lo unico que despues le permite
al `analista` discutir las reglas con datos propios.
