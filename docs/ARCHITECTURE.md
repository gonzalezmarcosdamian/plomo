# Arquitectura del Proyecto Plomo

Toolkit Python para automatización de DJ workflow con Rekordbox 7.2 (unos 3300 temas).

---

## A) Estructura del Proyecto

```
plomo/
├── src/plomo/          # Módulos core reutilizables (NO tocar sin refactor)
├── scripts/            # Scripts de pipeline activos
│   └── archive/        # Scripts one-off ya ejecutados (solo referencia)
├── data/               # JSONs de datos y estado (ignorados por git si son personales)
├── docs/               # Documentación técnica y artística
├── tests/              # Tests automatizados (pytest)
├── postproduction/     # Output de postproducción (ignorado por git)
├── .env                # Secrets locales (NUNCA al repo)
├── pyproject.toml      # Config del proyecto
├── requirements.txt    # Dependencias
└── README.md           # Documentación principal
```

### Reglas por carpeta

| Carpeta | Qué va | Qué NO va |
|---------|--------|-----------|
| `src/plomo/` | Módulos importables, clases, engines | Scripts ejecutables, lógica one-off |
| `scripts/` | Scripts del pipeline activo usados regularmente | Archivos de prueba, one-offs |
| `scripts/archive/` | Scripts one-off ya ejecutados exitosamente | Scripts activos del pipeline |
| `data/` | JSONs de datos, setlists, batches, state | Código, configs del repo |
| `docs/` | Markdown técnico y artístico | Código, datos |
| Raíz | `.env`, `pyproject.toml`, `requirements.txt`, `README.md`, `.gitignore` | Scripts, JSONs de datos, audio |

---

## B) Scripts Activos del Pipeline

| Script | Cuándo usarlo | Qué hace |
|--------|---------------|----------|
| `scripts/importar.py` | Siempre que entre música nueva | El ciclo entero: descarga opcional, backup, import_all, Rekordbox importa y analiza solo (Ctrl+O), post_import, archivo del Inbox. |
| `scripts/import_all.py` | Fase 1 del pipeline | Pasa Descargas → Inbox, sin repetidos; `--archive` vacía el Inbox a `Nuevos/AAAA-MM`. Para tracks ya en DB: fija FolderPath y DeliveryControl para export USB sin error [2]. NO importa a DB ni aplica cues. |
| `scripts/post_import.py` | Fase 3 del pipeline (después de que RB analice) | Cues v8 y energía para lo de `Nuevos`/`Inbox` que todavía no tiene `E:` y ya tiene BPM. Escribe con Rekordbox cerrado, backup verificado y `next_usn`; `--dry` solo lista. Desde el 2026-12-18 no restaura playlists ni copia ANLZ al pen. |
| `scripts/db_audit.py` | Después de importar | Duplicados, huérfanos, listas vacías. Sin flags solo reporta; `--aplicar` limpia, con Rekordbox cerrado y backup verificado. |
| `scripts/purgar_borrados.py` | Cuando la base crece | Cuenta las lápidas de djmdCue y djmdSongPlaylist; `--si` las borra y compacta en el lugar. Reemplaza a `vacuum_db.py`, que copiaba la base encima sin tocar el -wal. |
| `scripts/respaldo_externo.py` | Respaldo | Copia a `D:\Respaldo PC` y verifica por hash. Exige `RESPALDO_PC_TESTIGO.txt` en la raíz del disco y corta si tiene `PIONEER` (el pen también monta como D:). |
| `scripts/muzpa_download.py` | Cuando hay tracks nuevos en Muzpa | Descarga tracks desde la plataforma Muzpa. |
| `scripts/build_set.py` | Escribir un set en Rekordbox | Toma el target JSON y crea la playlist; `--renombrar` le pone el nombre de la receta. Es el que ESCRIBE; `select_set.py` es el que ELIGE. Para sets en curso, `pasar_a_rekordbox.py` lo corre con todo lo demas. |
| `scripts/reordenar_set.py` | Reordenar un set cerrado | Cambia el orden sin cambiar los temas. Acepta tolerancia y topes por set. |
| `scripts/organizar_sets.py` | Ordenar la carpeta de sets | Mueve las playlists a una jerarquia por pico de energia. |
| `scripts/recalcular_energia.py` | Recalcular energia | Reescribe `E:` en toda la biblioteca con `plomo.energy`, que es la formula vigente. |
| `scripts/analyze_set.py` | Análisis y exploración | Analiza composición y métricas de un set. |
| `scripts/backfill_energy.py` | Cuando hay tracks sin energía | Aplica cues + energía a lo que quedó fuera del pipeline. Elige por ESTADO (sin `E:`), no por carpeta como `post_import.py`. Idempotente y reanudable; preserva el comentario previo como `E:5.4 \| /* ... */`. `--recalcular` toma los `E:1.4` y los `E:?` y mide lo que les falta (`--dry` primero). |
| `scripts/dump_pool.py` | Antes de armar sets | Exporta la biblioteca a `data/pool.json` para `select_set.py`. Marca qué tracks ya están en algún set numerado. Los `E:?` van aparte, a `data/pool_sin_energia.json` (`plomo.pool.por_id` lee los dos). |
| `scripts/select_set.py` | Armar un set nuevo | Beam search que ELIGE los tracks respetando a la vez la rueda (costo `armonia.costo_por_distancia`), arco de energía, BPM y tope por artista/remixer. Con `duration_h` calcula cuántos entran desde la duración mediana del pool. Config JSON en `data/set_configs/`. |
| `scripts/audit_sets.py` | Después de armar o al revisar | Audita sets existentes: arco de energía, saltos de Camelot y de BPM. |
| `scripts/sync_pen.py` | Llevar los sets al pen | Historial del CDJ, SYNC, verificación y borrado de lo que sobra, en un comando. Ver "El pen". |
| `scripts/limpiar_cache.py` | Cuando falta espacio en C: | Borra separaciones de stems ya medidas, recortes y renders de prueba. Por defecto solo muestra; `--borrar` para borrar y `--proteger 165 ... --arbol X` para dejar los temas de los sets en curso. |
| `scripts/bitacora.py` | Al cerrar una tanda de trabajo | `nueva "titulo" --archivo texto.md` agrega la entrada arriba con fecha, numero y separador; `revisar` encuentra separadores que faltan y entradas fuera de orden. |
| `scripts/ingest_history.py` | Despues de traer historial del CDJ | Pasa lo tocado de `djmdHistory` a `data/tocados` (fuera de git), con las tandas del CDJ. |
| `scripts/refrescar_energia_setlists.py` | Despues de recalcular energia | Pone en `data/setlists` la energia de la biblioteca de hoy. |

> `scripts/watcher.py` no está en la tabla: es un esqueleto con TODO que no procesa nada (y
> planeaba `add_content`, prohibido). `importar.py` lo reemplazó (BACKLOG 7.12).

> **Cinco scripts salieron de esta tabla el 2026-09-27** y estan en
> `scripts/archive/`: `build_set_v2.py`, `rebuild_all_sets.py`,
> `reorder_sets_energy.py`, `apply_energy_v2.py` y `build_setlist_sets.py`.
> Estaban listados como activos y ninguno se usa desde mayo. El peor era
> `apply_energy_v2.py`: reescribia la energia de toda la biblioteca con
> `plomo.energy_v2`, una formula que el pipeline abandono, y `select_set.py`
> elige con esos numeros. Una tabla de "scripts activos" que miente es peor que
> no tenerla, porque mantiene vivo lo que habria que borrar.

### Flujo correcto del pipeline de importación

Desde 2026-10-19 los pasos 1-5 los corre `python scripts/importar.py` (con
`--batch` baja de Muzpa antes). Los pasos sueltos siguen sirviendo:

```
1. python scripts/import_all.py         # Descargas → Inbox, sin repetidos, fix metadata
2. Rekordbox importa el Inbox            # importar.py: Ctrl+O + espera del análisis
3. Cerrar Rekordbox                      # importar.py: WM_CLOSE, espera que salga
4. python scripts/post_import.py        # Cues v8 + energy (backup y Rekordbox cerrado)
5. python scripts/import_all.py --archive  # Inbox → Nuevos/AAAA-MM
6. python scripts/db_audit.py           # Duplicados post-import (solo reporta; --aplicar limpia)
7. python scripts/sync_pen.py --dry     # y con el OK del DJ, sync_pen.py
```

Rekordbox no tiene carpeta vigilada: el paso 2 lo hace `plomo.rekordbox_app`
manejando la ventana. Ver CLAUDE.md → "Pipeline de importación".

### Flujo para armar un set: Spotify manda

"spotify manda siempre, hay que actualizar hacia abajo" (el DJ, 2026-10-27). El set se
itera en Spotify, donde el DJ escucha y decide; la receta (`data/set_targets/set_NNN.json`)
se publica ahí en cada vuelta, y Rekordbox y el pen se tocan recién cuando el set se cierra.
Rekordbox CERRADO en los pasos 2, 7 y 9.

```
1. python scripts/backfill_energy.py     # Solo si hay tracks sin energía
2. python scripts/dump_pool.py           # data/pool.json (y los E:? a pool_sin_energia.json)
3. Editar data/set_configs/<nombre>.json # Concepto, BPM, banda de energía, duration_h
4. python scripts/select_set.py data/set_configs/<nombre>.json   # Escribe la receta
5. python scripts/spotify_sync.py <num>  # La lista en Spotify, en orden; el DJ escucha ahí
6. Cada cambio: cambiar_tema.py (ver abajo) y spotify_sync.py <num> otra vez
7. Al cerrar: python scripts/importar.py # Lo que falte; los muzpa: pasan a su ContentID
8. python scripts/duracion_set.py <num> --escribir           # El nombre, al cuarto de hora
9. python scripts/pasar_a_rekordbox.py <num> --dry, y sin --dry   # Corre revisar_set y corta si hay algo
10. python scripts/ordenar_playlists.py  # El set nuevo a su lugar (los nuevos arriba)
11. python scripts/armar_sessions.py     # Solo si el set es una Session (data/sessions.json)
12. python scripts/sync_pen.py --dry     # Y con el OK del DJ, sin --dry
```

Si el DJ tocó la lista desde el teléfono, `spotify_sync.py` frena (lee antes y compara con
`data/spotify_publicado.json`): manda la de él, y se baja a la receta. Para iterar con el
catálogo entero de Spotify, `spotify_borrador.py`. `estado_sets.py <num> [--arbol X]` dice
dónde está cada set. Con árbol y pool, los comandos llevan `--arbol X --pool <num>`.

### Cambiar un tema de un set ya armado (2026-12-16)

Un ciclo entero, sin scripts sueltos. Los comandos y el orden estan en `.claude/agents/curador.md`
("El ciclo de cambiar un tema"). Lo que vive donde:

| Pieza | Donde | Que hace |
|-------|-------|----------|
| Chequeos + juez | `scripts/cambiar_tema.py` | genero, ya ofrecido, sets donde estuvo, corte, parecido, juez; `--sale/--entra`, `--agrega B --en P` (agregar sin sacar); `--escribir` cambia set, hermanos y arbol y lanza los renders de los pases nuevos |
| Juez de los pros | `src/plomo/juez_pros.py`, `scripts/juez_pros.py` | key y BPM contra ventanas de 18 de los setlists de otros DJs y de lo que toca el DJ; informa, no bloquea: FUERA es afuera de los dos |
| Parecido por stems | `src/plomo/parecido.py`, `scripts/stems_desc.py` | "entra cerca de como TERMINA el anterior"; mediciones en `data/medidas/stems_*.json` |
| Corte por bombo | `src/plomo/corte_bombo.py` | breakdown mas largo; `data/medidas/corte_bombo.json`. Es aviso solo adentro del `_tramo_sin_breakdown` de la receta |
| Pases | `scripts/renderizar_pases.py`, `src/plomo/pases.py` | renderiza de a uno los pases que faltan en `data/medidas/pases.json` (sets, arbol, puentes; los cruces del pool no) |
| Pases sueltos | `scripts/mezclar_lista.py`, `src/plomo/grilla.py` | renderiza una lista con temas sin importar; `--plan` = solo la duracion |
| Nombre | `scripts/duracion_set.py`, `src/plomo/textos_set.py` | la duracion de la mezcla de la receta; `--escribir` pone el nombre, al cuarto de hora (`minutos_del_nombre`); las ramas del arbol, sin minutos |
| Opciones | `scripts/opciones_spotify.py`, `data/opciones_ofrecidas.json` | la lista de Opciones desde la receta; no repite lo pasado; publica con `spotify_sync` (frena si el DJ la toco, `--pisar`) |
| Control mecanico | `scripts/revisar_set.py` | pases sin render, textos viejos, bitacora contra la receta, ids; sale 1 si encuentra algo. Los cruces del pool son aviso |
| Estado | `scripts/estado_sets.py` | receta, Spotify, Rekordbox, pases y pen de unos sets, sin escribir |
| A Rekordbox | `scripts/pasar_a_rekordbox.py` | revisar_set (corta), backup, sets, arbol, cues (`recuear.py` con todos los sets juntos, con cache por tema) y verificacion contra las recetas |

`data/medidas` se versiona: son mediciones chicas (unos 250 KB) y caras de rehacer (Demucs, ~1 min por tema).

### El pen

El pen tiene que verse igual que la PC: en la raiz **Sessions, Pro DJ Library y
MI SONIDO**. Guarda dos bibliotecas con el mismo arbol: la Device Library
(`export.pdb`, CDJ viejos) y la OneLibrary (`exportLibrary.db`, cifrada, CDJ-3000X y
compañia). Rekordbox escribe las dos recien al cerrarse.

**Todo en un comando (desde el 2026-12-15):** `python scripts/sync_pen.py --dry` muestra el
historial del CDJ y que falta, que cambio y que sobra en el pen; sin `--dry` lo hace: guarda el
historial, copia el pen a `outputs/`, SYNC, verifica contra la compu, reintenta una vez lo que no
llego, borra lo que sobra en una segunda sesion (solo si lo nuevo ya esta) y vacia la cache. El
borrado por pantalla anduvo con el pen el 2026-12-16 (BITACORA de ese dia). `--ensayo "<lista>"`
hace todo y aprieta Cancel: usarlo si cambio algo de la pantalla de Rekordbox. Las piezas: `src/plomo/pen.py` (leer el
`export.pdb` y compararlo con la compu), `src/plomo/pen_ui.py` (Sync Manager y Devices por OCR) y
`scripts/historial_cdj.py`.

**Diagnostico y pendiente (desde el 2026-12-18):** cada corrida deja en
`outputs/pen_diagnostico/<fecha>_<modo>/` lo leido del pen, lo esperado, las capturas con su OCR y
`veredicto.txt` (OK / FALTA ARREGLAR / PARO): se lee eso antes de mirar capturas a mano.
`data/pen_pendiente.json` dice que falta llevar y que lista vieja sobra. `marcar_cambio` anota lo
marcado y `sync_pen.py --pendiente` lo recalcula sin el pen, con la base en solo lectura.
`--fondo` corre en segundo plano, con un candado contra dos corridas a la vez.

- **Pro DJ Library y MI SONIDO** los lleva el Sync Manager, que Rekordbox 7 abre solo
  al enchufar el pen; el DJ aprieta SYNC. Crea en su carpeta las listas que faltan,
  y decide si una cambio por el `Timestamp` de su nodo en `masterPlaylists6.xml`, contra
  el de `playlists3.sync` del pen. Si son iguales no la toca, aunque en la base haya
  otros temas. Desde el 2026-12-13 `build_set.py`, `build_arbol.py` y `mover_a_carpeta.py`
  ponen esa fecha (`rekordbox_db.marcar_cambio`). Una lista renombrada entra como NUEVA y
  la anterior queda al lado: la borra `sync_pen.py` en la segunda sesion. Por eso el nombre
  de un set lleva la duracion al cuarto de hora (`duracion_set.py`): casi nunca cambia.
- **Sessions** no esta en el Sync Manager: va con click derecho en Sessions ->
  Export Folder -> D:USB, que la crea en la raiz del pen. Para sumar una Session,
  borrar Sessions del pen y exportarla de nuevo.
- **Export Folder / Export Playlist pueden dejar una copia en la RAIZ del pen.** Paso
  con Sets Armados (Export Folder, 2026-10-26) y con el 157 (Export Playlist,
  2026-10-20); con PEN — Todo no. No exportar a mano lo que ya lleva el Sync Manager.
- **Borrar en el pen**: Devices -> D:USB -> cada biblioteca -> click derecho -> Delete.
  Hay que hacerlo en la Device Library Y en la OneLibrary: borrar en una no borra en la
  otra.
- **Verificar** con Rekordbox cerrado: `python scripts/sync_pen.py --verificar` compara el pen
  con la compu, tema por tema; `python scripts/read_pen_playlists.py` muestra el arbol del pen
  con los temas de cada lista (`... Session Sunset` lista los temas).

---

## C) Archivos que se movieron / deben estar en `data/`

Los siguientes archivos viven en `data/` y NO en la raíz:

| Archivo | Tipo | Va al repo |
|---------|------|------------|
| `data/muzpa_batch.json` | Batch de tracks Muzpa | NO |
| `data/muzpa_batch_50.json` | Batch Muzpa 50 tracks | NO |
| `data/muzpa_batch_set3h.txt` | Texto de batch Muzpa | NO |
| `data/muzpa_api_calls.json` | Registro de llamadas API | NO |
| `data/setlists_muzpa.json` | Setlists desde Muzpa | NO |
| `data/available_ids.json` | IDs disponibles | NO |
| `data/dj_sets_new.json` | Sets generados | NO |
| `data/sunset_day2.json` | Set sunset day 2 | NO |
| `data/sunset_trip_muzpa.json` | Set sunset trip | NO |
| `data/track_playlist_mapping.json` | Mapeo track→playlist del 22/5; sin uso desde el 2026-12-18 (`post_import` dejo de restaurar listas: las 12 ya no existen) | NO (dato personal) |
| `data/pool_sin_energia.json` | Los `E:?` que `dump_pool` deja fuera de `pool.json`; `plomo.pool.por_id` junta los dos | NO (se regenera) |
| `data/transition_feedback.json` | Feedback de transiciones | SI (config del sistema) |

> Regla: JSONs de datos personales → NO al repo. JSONs de configuración del sistema (que afectan el comportamiento del pipeline) → SÍ al repo.

---

## D) Naming de Nuevos Scripts

| Prefijo | Uso | Destino final |
|---------|-----|---------------|
| `pipeline_*.py` | Pasos del pipeline principal | `scripts/` permanente |
| `build_*.py` | Construcción de sets o playlists | `scripts/` permanente |
| `fix_*.py` | Fixes one-off puntuales | `scripts/archive/` después de ejecutar |
| `muzpa_*.py` | Operaciones con plataforma Muzpa | `scripts/` si es recurrente, `archive/` si es one-off |
| `analyze_*.py` | Análisis y exploración de datos | `scripts/` si es recurrente, `archive/` si es one-off |

**Regla general:** si un script se ejecuta más de una vez → `scripts/`. Si se ejecutó una sola vez para resolver algo puntual → moverlo a `scripts/archive/` inmediatamente después.

---

## E) Reglas de Commits

### Qué NUNCA va al repo

Lo dice `.gitignore`, y solo ahí. Esta sección tenía una copia y quedó vieja sin
avisar: no traía los tokens de YouTube ni `grabaciones/` ni los rasgos del video.
El criterio, en corto: secretos (por patrón), audio y video, lo que se regenera
con un script (`.npz`, caches, scan results), lo personal (`pool.json`, batches) y
el scratch. Para chequear que nada ignorado quedó adentro:
`git ls-files -ci --exclude-standard` tiene que salir vacío.

### Qué SÍ va al repo

- Todo código en `src/plomo/` y `scripts/`
- `data/` medido y chico: `set_targets/`, `set_configs/`, `setlists/`, `youtube/`, `video/`
  (capítulos, alineación, ganancias; los `.npz` no), `transition_feedback.json`
- `docs/` completo
- `tests/` completo
- `pyproject.toml`, `requirements.txt`, `README.md`, `.gitignore`

### Formato de commits

```
<tipo>: <descripción en español o inglés>

Tipos: feat, fix, refactor, docs, test, chore, perf
```

---

## F) Módulos Core (`src/plomo/`)

| Módulo | Responsabilidad |
|--------|----------------|
| `config.py` | Paths y variables de entorno |
| `rekordbox_db.py` | Acceso a la base de datos SQLCipher de Rekordbox |
| `cue_engine.py` | Análisis de tracks y aplicación de cues v8 |
| `energy.py` | Energy score (`calculate_energy`) y `energia_con_respaldo`: sin cue de bajo o sin drop mide el audio sobre la grilla de Rekordbox, y si no puede deja `E:?` en vez del 1.4 inventado (2026-12-17). `energy_v2.py` se borro ese dia: solo lo usaban dos one-offs de `scripts/archive/` |
| `set_builder.py` | Lógica de construcción de sets |
| `camelot.py` | Utilidades de Camelot wheel (compatibilidad de keys) |
| `cli.py` | Interfaz de línea de comandos |
| `rules.py` | Sirve `rules/curaduria.json` (`R.get("seccion.clave")`) |
| `pool.py` | `por_id`: los temas por content_id, de `pool.json` y `pool_sin_energia.json` |
| `cues_mezcla.py` | Los cues con la misma estructura que usa la mezcla (`recuear.py`), con cache por tema |
| `textos_set.py` | Textos de una receta que quedaron viejos; `minutos_del_nombre` (el cuarto de hora del nombre) |
| `lugares.py` | Los `#N` guardados como número (opciones, ofertas, caminos del árbol), corridos al entrar o salir un tema |
| `pases.py` | El registro de pases renderizados (`data/medidas/pases.json`) |
| `pen.py`, `pen_ui.py` | Leer el `export.pdb` del pen y compararlo con la compu; Sync Manager y Devices por OCR |
