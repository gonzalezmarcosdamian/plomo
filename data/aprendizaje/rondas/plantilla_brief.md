# Ronda N — <que se calca o que se prueba> (AAAA-MM-DD)

Brief comun. Lo arma `aprendizaje`; la forma la cuida `arquitecto`. Se escribe una
vez, se cita por ruta en cada pedido (el pedido a cada agente es corto: su capa, sus
numeros, su presupuesto). Workflow en fases: `docs/AGENTES.md` -> "Las rondas del estudio".

## Para que (3 lineas)

- Referencia, ventana (`desde`, compases, bpm) y receta base con su medida.
- **Iteracion de arquitectura que se mide en esta ronda** (UNA): <orden | presupuesto |
  modelo | herramienta | ...>, experimento E0NN. Lo demas queda igual que la ronda
  anterior; si cambia algo mas, se declara aca como confundido.

## Fase 0 — calibracion (la corre el orquestador ANTES de repartir)

La vara es `comparar_calco.py` para un drop de 16 compases y `comparar_ref.py` para un tema
entero (`docs/AGENTES.md` -> "El calco de un tema entero"). Con cualquiera de las dos, el
ruido se mide por el MISMO camino que van a usar las ramas: si pasan por Live, las replicas
son tomas de Live (no deterministas: el timbre de una pista quieta se movio 0.64, E049).

| control | comando | resultado | lectura |
|---|---|---|---|
| control positivo (el real contra otra ventana suya) | `comparar_calco.py ...` | distancia ___, ___ fuera | el piso de la vara |
| replicas de la base (>= 3 re-renders sin cambios; >= 2 tomas si pasa por Live) | `comparar_calco.py <r> v0 --replicas` o `comparar_ref.py` sobre cada toma | ruido de la distancia ___ (o por banda / por stem) | menos que esto no es un cambio |
| ventana y tempo | `--ventana-exacta`, bpm de la receta | ___ | mismo arranque y largo de los dos lados |

**Dimensiones que no se leen esta ronda** (ruido >= tolerancia, o el control positivo
las da fuera): ___. No se predice sobre ellas.

## Fase 1 — inventario (productor, primero y corto)

`scripts/inventario.py ref --receta <r> --json data/aprendizaje/rondas/rN_inventario.json`
y una tabla de capas: capa | stem | banda | pasos | nivel | **dueño**. Techo: ___ tokens,
___ min. Los especialistas arrancan cuando esta tabla existe, no antes.

## Fase 2 — especialistas (en paralelo solo lo independiente)

| agente | pistas / capa | dimensiones (nombres de `<base>_medida.json`) | techo tokens / min | modelo |
|---|---|---|---|---|
| bateria | | | | opus |
| bajo | | | | opus |
| ... | | | | |

**Criterio de corte, para todos**: si en 2 ramas la distancia no bajo mas que el ruido
de la Fase 0, devolve lo que tengas. Maximo 3 ramas.

**Capas compartidas** (las ve mas de un agente; decide UNO, el resto propone): ___.

## Herramientas comunes (no reescribirlas)

- `scripts/inventario.py` — por stem/banda/paso/compas: nivel, M/S, coherencia L-R,
  planitud, piso p10, perfil por semicorchea, f0 y parciales, feel.
- `scripts/medir_capa.py <r> --solo <pistas> [--dims ...]` — bus directo contra el stem
  real, sin Demucs; incluye el proxy de forma. Descarta rapido; no cierra.
- `scripts/fuga_demucs.py <etiqueta>` — a que stem manda Demucs cada bus, por banda.
- `scripts/barrido.py` — rankea patches/samples contra el stem real (reemplazos).
- `scripts/comparar_calco.py` — la lectura que cierra una rama de un drop. `scripts/aprender.py` —
  pre-registro y cierre.
- Tema entero: `scripts/comparar_ref.py` (mezcla por octava y seccion, timbre y forma por
  stem), `scripts/robotico.py`, `scripts/mapa_stems.py` + `scripts/comparar_mapas.py`,
  `scripts/calco_kml.py`, `scripts/live_efectos.py` (solo el orquestador: Live tiene un dueño).
- Las esperas (render, toma de Live, barrido) van con `run_in_background` y la notificacion
  de fin, no con `until`/`sleep`: cada sondeo relee todo el contexto.

Si te falta una medida, escribila en **`<scratchpad>/<tu agente>/`** (nunca en la raiz
del scratchpad: en la ronda 1 a armonia le pisaron `picos.py`) y nombrala en el reporte.

## Archivos con dueño (no se tocan a mitad de ronda)

`src/plomo/estudio.py`, `scripts/comparar_calco.py`, `scripts/traducir.py`,
`scripts/separar.py`, la receta base, `data/aprendizaje/experimentos.json` (solo via
`aprender.py`): los cambia el orquestador entre rondas. Si encontras un defecto,
**reportalo** en `defectos_de_instrumento`; no lo arregles.

## Reglas de la ronda

Las 7 de `r1.md` siguen vigentes, salvo lo que cambie aca: ___.

## Mensajes a mitad de ronda

Solo hechos que cambian la lectura (un control nuevo, un instrumento roto, una capa
descubierta). Van a todos los afectados a la vez y dicen: **no cambies lo pre-registrado**.

## Lo que devolves

`data/aprendizaje/rondas/plantilla_reporte.json` completada, guardada en
`data/aprendizaje/rondas/rN_<agente>.json`. El mensaje final es corto y cita ese archivo.

## Costo estimado (se le avisa al DJ ANTES de lanzar)

Suma de techos: ___ tokens, ___ min de pared. Ronda 1: 1.47 M tokens y 73 min de pared (el mas largo, bajo), cinco
especialistas sin techo, contra E015: < 800k y < 60 min.
Ojo con la unidad: los "tokens" del cierre de un agente son su ultimo contexto, no lo que
costo. El costo es `costo_medido.eq_M` de `data/agentes/corridas.json` (ronda 1: ~17.5 M eq;
el orquestador solo el 2026-11-29: ~17.9 M eq). Un techo de 150k "tokens" por agente es,
medido, ~1 M eq (el mezclador de la r2 reporto 168k y costo 0.91 M eq; el bateria de la r1, 305k y 3.2 M eq).
