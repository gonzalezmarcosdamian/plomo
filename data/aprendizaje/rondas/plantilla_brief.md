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

| control | comando | resultado | lectura |
|---|---|---|---|
| control positivo (el real contra otra ventana suya) | `comparar_calco.py ...` | distancia ___, ___ fuera | el piso de la vara |
| replicas de la base (>= 3 re-renders sin cambios) | `comparar_calco.py <r> v0 --replicas` | ruido de la distancia ___ | menos que esto no es un cambio |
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
- `scripts/comparar_calco.py` — la lectura que cierra una rama. `scripts/aprender.py` —
  pre-registro y cierre.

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
