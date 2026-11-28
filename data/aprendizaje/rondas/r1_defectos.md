# Ronda 1 — defectos de instrumento que no se arreglan en la ronda

Un defecto de un archivo con dueño se anota aca y no se toca (regla del estudio). Cada
uno dice que pasa, con que se vio y a quien le afecta.

## Fase 3 (aprendizaje, 2026-11-28)

### aprender.py: no hay forma de pre-registrar un efecto NULO
- **Que:** la direccion `=` juzga `abs(desvio) <= 1`, o sea "la dimension esta en
  tolerancia contra la referencia". Para `distancia` el desvio es la distancia misma, asi
  que `distancia:=` solo acierta si la distancia es <= 1. No existe "la rama no se mueve
  mas que el ruido contra la base", que es la prediccion de toda ablacion que espera
  que una capa NO cambie la distancia (la textura del productor, E025).
- **Evidencia:** `_juzgar` en `scripts/aprender.py`; en E025 hubo que predecir
  `ancho mezcla agudos:+` en vez de "distancia sin cambio" y dejar el criterio real
  (piso p10 de inventario) en `--refuta-si`, que `cerrar` no contrasta.
- **Propuesta:** una direccion `~` = "|rama - base| <= rango de ruido.json".
- **Afecta a:** aprendizaje, productor (capas que la distancia no ve).

### aprender.py registrar: `--receta` es una RUTA, y sin ella revienta con traceback
- **Que:** `--receta calco_interlocutor` (el nombre, como lo usan `cerrar` y `estado`)
  da `FileNotFoundError` sin mensaje; hay que pasar `data/estudio/calco_interlocutor.json`.
- **Afecta a:** todos los que registran.

### comparar_calco.py: "aire suena" satura en 1.0
- **Que:** v0, las 14 ramas de r1 y las 6 variantes de v1 dan `aire suena` = 1.00
  (real 0.96). La dimension no puede ver una cama de aire, ni a favor ni en contra.
  Lo que si la ve es el piso p10 de `inventario.py` (mezcla, 6-12k y 12-20k): real 7.0 /
  -2.9, v1_comun -7.1 / -19.2, con la textura -2.3 / -11.2.
- **Propuesta:** la dimension "piso agudo" que pidio el productor (p10 de 6-12k y
  12-20k contra el real), con tolerancia del control.
- **Afecta a:** productor, mezclador.

### El limitador trabaja 5 dB en todas las combinaciones
- **Que:** desde el ancho del clap de bateria_a el limitador del master pasa de -2.85 a
  -5.0/-5.45 dB en v1_*. No es un defecto de codigo, es un efecto que ninguna dimension
  aisla: aplasta la cresta de la mezcla y se reparte entre todos los stems.
- **Afecta a:** mezclador (es su capa), bateria.

### comparar_calco.py: con etiquetas ya medidas tarda como si las midiera de nuevo
- **Que:** `comparar_calco.py <r> v0 r1_bateria_c r1_bajo_a r1_musico_a r1_armonia_c` (todas
  con `_medida.json` y stems ya separados) paso los 120 s; con 9 etiquetas (6 nuevas)
  tardo ~8 min, ~50-90 s por etiqueta. No verifique si re-corre Demucs o solo re-mide;
  el `_medida.json` de v0 no cambio de hora.
- **Propuesta:** reusar la medida si el wav y el instrumento no cambiaron (hash).
- **Afecta a:** todos (es el paso mas caro de cada vuelta).

### medir_capa.py: la "forma" no predijo la mezcla
- **Que:** stab+rodado forma 0.71 contra 0.33 del pad de armonia_c; en la mezcla 1.167
  contra 0.974. La tolerancia de la forma (0.15) no esta calibrada (lo dice su docstring).
- **Afecta a:** musico, armonia. Ver C012.
