# Reglas del proyecto plomo — para Claude

## Loops — NO SE USAN (2026-08-06)

**REGLA:** El proyecto no genera loops. Ningún cue lleva `OutMsec` ni `BeatLoopSize`.

- `apply_cues_v8()` → escribe 10 markers (layout v9), ninguno es loop
- El cue **Medio** (hot E) aparece solo cuando el tramo final supera 32 compases;
  el Mix-OUT pasó a hot F para que las letras sigan el orden del tiempo
- `post_import.py` → no crea loops
- Nunca agregar loops "porque sí" al tocar cues

Se eliminaron los 2204 loops que existían (`Loop Intro 16b` / `Loop Outro 4b`)
con `scripts/remove_loops.py`. Ese script sigue disponible por si vuelven a
aparecer desde Rekordbox.

**Por qué:** el loop interfiere con el automix y ensucia la waveform. El loop se
arma a mano en el CDJ en el momento, que es donde se decide.

---

## Antes de decir que algo no se puede (2026-09-23)

**REGLA:** "No se puede" es una conclusión, no una observación, y es la más
cara del proyecto. Antes de escribirla —y mucho antes de documentarla como si
fuera un hecho— hay que agotar esta lista:

1. **Probar la versión nueva del endpoint / la API / el flag.** Un error puede
   estar mal etiquetado. Spotify devuelve `403 Forbidden` con el cuerpo vacío
   para endpoints DEPRECADOS: `/playlists/{id}/tracks` da 403 y
   `/playlists/{id}/items` da 201. Cuesta una llamada descartarlo.
2. **Separar el síntoma de la explicación.** "403" es el síntoma. "Spotify
   bloquea las apps en modo desarrollo" es una historia, y que sea coherente y
   tenga documentación que la respalde no la hace cierta.
3. **Probar la operación mínima aislada.** Si falla crear una lista, probar
   agregar un tema a una que ya existe; si falla eso, seguir a un artista. Cada
   prueba que falla o pasa recorta el espacio.
4. **Buscar el mismo objetivo por otro camino.** El conector, el script, otra
   ruta de la misma API.
5. Recién ahí decirlo, **con qué se probó y qué devolvió cada cosa**.

**Qué pasó:** el 2026-09-23 cerré el tema de las listas de Spotify diciendo que
era imposible sin Extended Quota Mode, después de revisar scopes, cuenta,
usuario del dashboard, redirect y consentimiento. Lo escribí en el repo. El DJ
dijo "esto anduvo así que en loop busca caminos", seguí probando, y eran
endpoints deprecados. Las siete listas salieron completas y en orden diez
minutos después.

**Por qué:** una conclusión negativa mal sacada no se revisa sola. Queda
escrita, se cita a sí misma más adelante y cierra el camino para siempre. Si
el DJ no hubiera insistido, hoy el proyecto "sabría" que Spotify no se puede.

Ver `docs/APRENDIZAJES.md` → "Un 403 sin cuerpo puede ser un endpoint viejo",
y `docs/SPOTIFY.md` para el procedimiento que quedó.

---

## OneDrive — NO SE USA (2026-10-19)

**REGLA:** Nada del proyecto ni de la PC vive en OneDrive, y no se escribe ahí.
Ni música, ni proyectos, ni renders, ni el escritorio.

- La biblioteca está en `C:\Users\gonza\Documents\Music`. Rekordbox apunta ahí.
- Documentos, Escritorio e Imágenes de Windows son las carpetas locales
  (`C:\Users\gonza\Documents`, `Desktop`, `Pictures`), no las de OneDrive.
- Los renders y videos van a `C:\Users\gonza\Videos` o a `postproduction/`.
- OneDrive no arranca con Windows. No volver a activarlo ni a hacer "copia de
  seguridad de carpetas", aunque Windows lo ofrezca.
- Lo frena el código: `config.py` corta si una ruta de música o de backup dice
  OneDrive, y `scripts/hooks/guard_onedrive.py` bloquea cualquier escritura ahí.
- Si un track roto apunta a la ruta vieja, `fix_missing_paths.py
  --solo-mudanza` lo reenlaza por la misma ruta relativa.

**Por qué:** la cuota se llenó el 2026-09-21 y desde ahí OneDrive no subió
nada más, pero los archivos seguían viéndose como sincronizados. 62 GB, con
la biblioteca entera, parecían respaldados y no lo estaban. Un respaldo que
falla callado es peor que no tener respaldo. El código se respalda en GitHub;
la música, en un disco externo.

---

## Numeración de sets

- Sets activos: `XX. Nombre — Duración — Fecha` (ej: `09. Progressive Dark — 3h — 2026-05-21`)
- La duración del nombre va al cuarto de hora más cercano (2h11 → `2h15`): la pone
  `duracion_set.py --escribir`. Las ramas de un árbol no llevan minutos.
- El número más alto = más nuevo
- **El número tiene que ser único** — `build_set.py` resuelve la playlist por
  `LIKE 'NN.%'` y ahora falla si hay ambigüedad en vez de agarrar cualquiera.
  Los `NN. Artista Style` viejos se movieron a la serie 90+ por esto.
- [POOL] playlists: sin número, son material de referencia
- `Cumple del 20` (pool de 70 tracks): sin número, es un pool especial

## Armar sets

Ver `docs/REGLAS.md` → "Reglas de curaduría de sets" para el criterio, y
`docs/ARCHITECTURE.md` → "Flujo para armar un set" para los comandos.

Lo esencial:
- Se **selecciona** con key y energía a la vez (`select_set.py`), no se elige
  por vibe y se ordena después — una selección incoherente no se arregla
  reordenando.
- Tope por artista: el de `repeticion.max_por_artista_en_set` en
  `rules/curaduria.json`. Los scripts que arman sets lo leen de ahi desde las reglas
  1.23.0 (menos `ordenar_como_150.py`, que es el modelo del 150), y un config puede
  bajarlo. Dos del mismo productor pueden ir pegados. El numero no se repite aca
  porque se queda viejo.
- Repetir un tema entre sets no es problema ("puedo tocar cualquier cosa", el DJ,
  2026-12-17): se informa, no se filtra.
- **Spotify manda** ("spotify manda siempre, hay que actualizar hacia abajo", el DJ,
  2026-10-27): el set se itera en Spotify (`cambiar_tema.py`, `spotify_sync.py`) y
  recien al cerrarlo baja a Rekordbox (`pasar_a_rekordbox.py`) y al pen
  (`sync_pen.py`). `estado_sets.py N` dice en que paso esta cada uno.
- Cuantos temas entran: `densidad.tracks_por_hora` = **8.8**, o sea 13 para 1h30.
  Aca decia 18-20, que son 12-13 por hora — la regla vieja cuya propia evidencia
  dice que con 12/hora ocho de cada diez sets no entraban en su horario y el 108
  duraba 2h59 con cartel de 2h. El solver ya no usa ese numero: calcula cuantos
  entran desde la duracion mediana del pool (`select_set.py`).

## Energía faltante

`post_import.py` procesa por CARPETA (`FolderPath LIKE '%Inbox%'`), así que lo
que entró a la biblioteca por otro camino nunca recibe energía y queda invisible
para `select_set.py`. Para eso está `backfill_energy.py`, que procesa por ESTADO.
Correrlo cuando `dump_pool.py` reporte menos tracks de los esperados.

## Pipeline de importación (automático desde 2026-10-19)

```
python scripts/importar.py --batch data/batch_x.txt   # baja de Muzpa e importa
python scripts/importar.py                            # importa lo que haya en Descargas
python scripts/importar.py --dry                      # muestra qué haría
```

Hace solo: cerrar Rekordbox → backup → `import_all.py` (Descargas → Inbox, sin
repetidos) → abrir Rekordbox e importar el Inbox con Ctrl+O → esperar el análisis
→ cerrarlo → `post_import.py` (cues v8 + energía) → `import_all.py --archive`
(Inbox → Nuevos/AAAA-MM). El pen va aparte: `sync_pen.py --dry` y, con el OK del
DJ, `sync_pen.py`. Lo que falta llevar está en `data/pen_pendiente.json`.

- **Rekordbox no tiene carpeta vigilada**, ni la 6 ni la 7.2 (manual 7.2.3 y
  notas de versión hasta 7.2.19). Lo automático es apretar el botón por el DJ:
  `src/plomo/rekordbox_app.py`. El import lo sigue haciendo Rekordbox mismo, que
  es la condición para que el export al pen no dé error [2].
- **El Inbox tiene solo lo que falta importar.** Si se llena de importados, se
  vacía con `import_all.py --archive`.
- Lanzar rekordbox.exe **sin `ELECTRON_RUN_AS_NODE`**: la terminal de VS Code lo
  hereda y rekordboxAgent no arranca. `rekordbox_app.abrir()` ya lo limpia.

## Estructura de archivos

Ver `docs/ARCHITECTURE.md` para reglas completas.

Resumen:
- `src/plomo/` → módulos core únicamente
- `scripts/` → scripts de pipeline activos
- `scripts/archive/` → one-offs ya ejecutados
- `scripts/hooks/` → hooks de Claude Code (guardarrailes)
- `rules/` → reglas de curaduría como dato versionado
- `data/` → datos medidos y chicos, versionados a propósito: las recetas de los sets
  (`set_targets/`, `set_configs/`, `setlists/`), los paquetes de YouTube, los capítulos.
  Lo personal, lo pesado y el scratch los ataja `.gitignore` (`pool.json`, `samples/`,
  los `*_scan_result.json`, los `.npz`). El criterio vive en `.gitignore`, no acá.
- `docs/` → documentación técnica y artística
- `.claude/agents/` → los agentes del proyecto
- `.claude/skills/` → los flujos invocables (`/sesion`, `/set`, `/reglas`, …)
- Raíz → solo config files

---

## Agentes y orquestación (2026-09-07)

Ver `docs/AGENTES.md`. Resumen de lo que cambia el modo de trabajo:

**Los agentes** viven en `.claude/agents/` (22 al 2026-12-18): `master` orquesta y
reparte; el dominio de cada uno está en `docs/AGENTES.md`. En paralelo, 3 como
máximo, cada uno con su lista de archivos.

**Las skills** en `.claude/skills/`: `/sesion` para arrancar, `/set` para armar,
`/reglas` para desafiar el criterio, `/vistas` para regenerar carpetas,
`/receta` para analizar un track.

**Las reglas ya no están hardcodeadas.** `scripts/select_set.py` lee sus números
de `rules/curaduria.json` vía `src/plomo/rules.py`. Cada regla lleva su valor, su
porqué y su evidencia. No se cambia una regla sin pasar por
`scripts/backtest_rules.py` y sin aprobación humana.

**Ojo con la circularidad:** medir las reglas contra los sets propios no prueba
nada — el solver las impone. Solo refuta una regla un setlist real de otro DJ que
la viole y funcione igual. Por eso `data/setlists/` (cargado con
`scripts/ingest_setlist.py`) es el trabajo pendiente más valioso.

**Carpetas: depósito y vistas.** El disco guarda, no organiza. Los archivos no se
mueven (así no se rompe ningún path de Rekordbox); la forma de navegar la
colección vive en `C:\Users\gonza\Music\Vistas`, un árbol de hardlinks que genera
`scripts/build_views.py` y que se borra y regenera sin consecuencias.

---

## Bitacora y aprendizajes (2026-09-08)

Dos archivos distintos, y confundirlos los arruina a los dos:

- `docs/BITACORA.md` — que se hizo, por fecha, lo nuevo arriba. No se edita lo
  viejo: si algo resulto estar mal, se corrige en una entrada nueva.
- `docs/APRENDIZAJES.md` — la leccion durable, sin la anecdota, con que paso,
  por que y como se aplica.

Para saber en cual va: si dentro de seis meses, en otro proyecto, la seguirias
aplicando, es aprendizaje. Si solo explica una fecha, es bitacora.

`arquetipo/` tiene el metodo empaquetado para arrancar otro proyecto con esta
forma de trabajo: `python arquetipo/nuevo_proyecto.py <destino> --nombre X`.

---

## El set de Live no se guarda: se reconstruye (2026-09-09)

Live no le expone `save` a los Remote Scripts, asi que el `.als` no se puede
escribir por codigo. En vez de tratarlo como un original que hay que cuidar, el
set se trata como el RESULTADO de una receta versionada:

```
python scripts/armar_set.py          # 13 pistas, instrumentos, efectos, niveles
python scripts/idea.py --nombre v1 --tema
python scripts/montar.py v1 --desde 161
```

Tres comandos, cinco minutos, y el tema entero vuelve a estar. Perder el set es
perder tiempo de maquina, no trabajo.

- `data/set_live.json` — la receta. Se regenera desde Live con
  `python scripts/armar_set.py --capturar`, y hay que hacerlo cada vez que se
  cambie algo a mano en Live, o deja de coincidir con la realidad.
- Cada instrumento lleva alternativas en `ALTERNATIVAS`, y la ultima de cada
  lista es siempre un MOTOR (Drift, Drum Rack, Simpler), no un preset. Esos tres
  estan en las tres ediciones de Live, asi que la receta sigue funcionando en
  Intro aunque falte el preset lindo.
- El MIDI de las versiones (`postproduction/bocetos/v1/`) SI se versiona. Las
  carpetas `repiques_*` y `comparacion_*` no: son transcripciones de temas
  comerciales, material de referencia como los samples.

**El tempo esta en dos lados y tienen que coincidir**: `BPM` en `armar_set.py` y
`--bpm` en `idea.py`. Estuvieron en 121 y 123 sin que nadie lo notara.

