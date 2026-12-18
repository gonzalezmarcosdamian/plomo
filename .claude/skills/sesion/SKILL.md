---
name: sesion
description: Arranque de sesion de Plomo. Muestra el estado real de la biblioteca, las reglas y los pendientes, y pregunta el foco antes de tocar nada. Usar al empezar a trabajar.
---

# Arranque de sesion

No propongas nada antes de terminar los dos pasos.

## 1. Estado (ejecutar, no adivinar)

```bash
./.venv/Scripts/python.exe scripts/en_curso.py
./.venv/Scripts/python.exe scripts/backtest_rules.py --solo-propio
./.venv/Scripts/python.exe scripts/check_inbox.py
git -C . log --oneline -5
```

Si `en_curso.py` muestra algo "MURIO SIN TERMINAR", eso va primero. Se lee su log antes de
relanzar nada: un render que se retoma por piezas no se rehace entero. Si era una subida a
YouTube, el video quedo roto en el canal y hay que borrarlo.

El pen: leer `data/pen_pendiente.json` (con Read, sin correr nada) y mostrar su campo `resumen`
tal cual, en una linea. Dice que falta llevar al pen, cuantas listas viejas hay que borrar y desde
cuando, y contra que lectura del pen se calculo. Si dice "sin recalcular" (algo se marco para el
pen despues del ultimo calculo), `./.venv/Scripts/python.exe scripts/sync_pen.py --pendiente` lo
recalcula leyendo master.db en solo lectura, sin el pen. Si dice "paro", el detalle esta en el
`veredicto.txt` de la carpeta que nombra. Si dice "corriendo" y `en_curso.py` no lo muestra vivo,
se corto: su `salida.txt` dice hasta donde llego. No se diagnostica el pen mirando capturas ni export.pdb:
eso lo deja escrito cada corrida de `sync_pen.py` en `outputs/pen_diagnostico/`.

Reportar en cinco lineas como maximo:

- lo que quedo corriendo o murio a medias (`en_curso.py`)
- el pen (`resumen` de `data/pen_pendiente.json`)
- tracks en la biblioteca y cuantos sin energia (invisibles para el selector)
- cuantos sets hay y cual es el numero mas alto
- conflictos de reglas abiertos
- que hay sin importar en el Inbox
- en que quedo la sesion anterior

## 2. Preguntar el foco antes de buscar o armar

Gonzalo dejo dicho explicitamente que no arranques a buscar musica ni a armar
sets sin esto. Preguntar:

- **Que estilo / vibe** — no "progressive" a secas: apertura organica, meseta
  hipnotica, colorido, peak oscuro.
- **Artistas de referencia** para esta sesion.
- **Contexto del set** si hay uno: donde, a que hora, cuanto dura, que publico.
- **Foco de la sesion**: descubrir musica, armar sets, ordenar la biblioteca,
  contenido, o desafiar el criterio.

Si el pedido inicial ya trae todo eso, saltear la pregunta y decirlo.

## 3. Recien ahi, delegar

Segun el foco, al agente que corresponde: `research`, `curador`, `tecnico`,
`archivista`, `analista`, `productor`, `aprendizaje`, `video`, `redes` (la lista
entera, en `docs/AGENTES.md`). Para saber donde esta un set que ya existe:
`./.venv/Scripts/python.exe scripts/estado_sets.py N [--arbol X]`.
