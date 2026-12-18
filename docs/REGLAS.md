# Reglas del proyecto DJ IA

> Sincronizado con `C:\Users\gonza\Documents\Music\_Rekordbox\DJ_IA_PROJECT_REGLAS.md`

## Reglas de oro (NUNCA romper)

- ❌ Modificar master.db con `rekordbox.exe` corriendo (sobrescribe los cambios al cerrar)
- ❌ Cerrar Rekordbox con la X (siempre System Tray → Quit)
- ❌ Generar IDs > 32-bit unsigned (max 4,294,967,295) — Rekordbox UI los ignora
- ❌ Crear playlist en DB sin agregar `<NODE>` en `masterPlaylists6.xml`
- ❌ Setear `rb_local_usn = NULL` en filas nuevas
- ❌ Marcar cues manualmente
- ❌ Pagar herramientas comerciales (Mixed In Key, Beatport DJ)

## Estructura de carpetas

- `Music\2026\Nuevos\YYYY-MM\` — subcarpeta por mes de descarga (ej: `2026-05`)
- Permite saber qué temas son más recientes dentro de Nuevos

## Siempre

- ✅ Backup de master.db Y masterPlaylists6.xml antes de cada cambio
- ✅ Per-track commit (no bulk inserts >50)
- ✅ IDs random `random.randint(1500000000, 4000000000)`
- ✅ `rb_local_usn` del contador de Rekordbox (`agentRegistry.localUpdateCount`, con `rekordbox_db.next_usn`), no `MAX(rb_local_usn)`
- ✅ DB integrity check después de cada cambio (`PRAGMA integrity_check`)
- ✅ Verificar en Rekordbox antes de avanzar al siguiente lote

## Algoritmo de cues v8 (layout v9)

Hasta 10 markers por track (`src/plomo/cue_engine.py`):

| # | Tipo | Color | Posición |
|---|------|-------|----------|
| Cue 1 / M1 | Mix-IN First Beat | Rojo | Primer onset absoluto |
| Cue 2 / M2 | Bass IN | Verde | Primer kick sustained |
| Cue 3 / M3 | Breakdown | Cyan | Longest kick-absent stretch |
| Cue 4 / M4 | DROP | Azul | Kick re-entry post-breakdown |
| Cue 5 (E) | Medio | — | Solo si el tramo final pasa de 32 compases: la frase o el respiro del medio |
| Cue 6 (F) | Mix-OUT | Amarillo | 16 bars antes del último kick |

Acá figuraba el Mix-OUT como Cue 5: desde el layout v9 el Medio se queda con la E y
el Mix-OUT pasa a la F, para que las letras sigan el orden del tiempo.

**Sin loops** (desde 2026-08-06). El engine no escribe ningún cue con `OutMsec`
ni `BeatLoopSize`. El loop se arma a mano en el CDJ.

## Reglas de curaduría de sets (2026-08-13)

### Repetición: lo que escucha el que te vio dos veces

La regla vieja era "un artista por set". Medida contra la biblioteca, no estaba
midiendo lo que importa: había un track en **14 sets** distintos, otro en 13 y dos
en 10 — y como eran de artistas distintos, la regla no los detectaba.

Regla nueva:

```
dentro de un SET:
  máx 4 tracks por productor      (repeticion.max_por_artista_en_set: el default de todo el código;
                                   el remixer cuenta como productor, así que entra en este tope)
  pueden ir pegados               (repeticion.separacion_minima = 1 desde la v1.23.0)
  escritas, sin código que las aplique: máx 3 por remixer, máx 4 por sello
                                  (max_por_remixer_en_set y max_por_sello_en_set: nadie las lee)

entre SETS:
  en una misma noche (un config con varios momentos): un tema no se repite entre momentos
  entre sets numerados en general: no hay regla que corra (ver abajo)
```

**Entre sets no se filtra (2026-12-18).** Acá decía "entre sets consecutivos: 0 tracks
repetidos, 0 detonantes repetidos". Las dos reglas siguen escritas en
`rules/curaduria.json` (`repetidos_entre_sets_consecutivos` y
`detonantes_repetidos_entre_sets`, en 0) pero **ningún código las lee**: el backtest las
lista sin lector. Lo que sí corre es más chico: `select_set.py` no repite un tema entre
momentos distintos de un mismo config (son la misma noche) y `reemplazar.py` no trae lo
que ya suena esa noche. Y el DJ, el 2026-12-17: *"los set que toque son 150 y 159
solamente ... cualquier otro set puede ser reutilizado"* y *"son diferentes publicos
asique puedo tocar cualquier cosa"*. `plomo.usados` informa en qué set tocado estuvo un
tema; no filtra.

El remixer se cuenta parseando `(X Remix|Mix|Edit|Version)` del título además
del campo artista — ver `names()` en `scripts/select_set.py`. Cuidado con los
sufijos: "Marsh's Extended Mix" tiene que normalizar a `marsh`, si no el solver
mete dos temas del mismo productor sin darse cuenta.

**Efecto lateral de la regla vieja:** con 31 tracks de Kamilo y techo de 1 por
set, hacían falta 31 sets para usarlos. Por eso había 78 sets. La regla no
limitaba la pereza dentro del set: la exportaba hacia afuera.

**Un solo tope, leído de la regla (2026-12-18, v1.23.0).** El tope por artista
tenía cinco valores: 4 en la regla, 1 por defecto en `select_set.py`, 3 en
`build_set.py`, 99 en el target de `set_desde_setlist.py` y 2 en su llamada al
solver. Ahora todos leen `R.get("repeticion.max_por_artista_en_set")`; un config
lo puede bajar. La única excepción es la copia **fiel** de un setlist, que lleva
como tope su propio largo: recortarla borraría lo que se estudia.

**Separación: dos del mismo productor pueden ir pegados (2026-12-18, v1.23.0).**
La regla escrita pedía 5 temas entre dos del mismo productor y el código usaba
3 (`MIN_GAP`). Ninguno de los dos describía a nadie: medido sobre 137 setlists
de referencia sin b2b, sin contar las producciones del propio DJ ni el mismo tema
listado dos veces, el **47%** repite un productor ajeno a menos de 3 temas y el
**34%** lo pone pegado; de sus 384 repeticiones, el 18% va pegada, el 30% a menos
de 3 y el 46% a menos de 5. Las tres separaciones posibles (2, 3 y 5) pasan el 15%
de los pros: son restricciones nuestras. Lo tocado (73 tandas de `data/tocados`,
v1.23.2): 51% repite a menos de 3 y 44% pega; las 71 tandas de 5+ de djmdHistory
dan 49% y 41%. Es como se arman los momentos de a pares (ver
abajo). `separacion_minima` quedó en 1 y `separacion_minima_codigo` se borró; lo
que limita la repetición es el tope por artista.
Armando en seco 9 sets con tope 4, el solver pegó un par del mismo productor en
4 de los 9 (44%; los pros, 34%) y no movió la medida contra la referencia
(16/27 con separación 3 y con separación 1). Tres seguidos del mismo productor
salió en 1 de 9; en los pros pasa en el 2,9% de los sets (4 de 137) y en lo
tocado en el 25% (18 de 71): no hay regla para eso y por ahora no hace falta.

> **Corrección (v1.23.1).** La primera versión de este párrafo decía 66%, 44,5% y
> 8,8%: la cuenta contaba como dos temas del mismo productor al mismo tema listado
> dos veces (hay 226 así en los setlists, 73 pegados a sí mismos: un ID largo que el
> tracklist parte en dos). La decisión no cambia. La medida vive ahora en
> `backtest_rules.py`, que la da para los tres corpus.

### Restricciones duras de tocabilidad

Sin estas, el optimizador produce sets que se ven bien en la planilla y son
injugables. Están implementadas en `select_set.py` como condiciones duras:

1. Escalón de energía **<= 2.3** entre tracks consecutivos. Medido el 2026-12-18
   (v1.23.2): los pros lo pasan en el 6.6% de sus pases (n=378) y lo tocado en el
   4.7% (n=809). Es un default con excepciones, no una ley; con la energía de
   septiembre daba 9.7% porque el bug del 1.4 fabricaba escalones de 4 y 5 puntos.
2. **El cierre NO baja del arranque** (`energia.cierre_no_baja_del_inicio`). El DJ,
   2026-09-23: *"quiero que no baje"*. Acá decía lo contrario —"el cierre baja al
   menos 0.6 del pico, nunca terminar arriba"— que era `baja_minima_al_cierre`,
   en **0.0** desde la v1.12.0 justamente porque forzaba a que los ocho sets de la
   noche terminaran bajando.
3. Retroceso de energía durante la subida hasta **1.8** (decía 0.4). Los pros bajan
   más de 1.8 antes del 60% del set en el 7.7% de esos pases (n=246, 2026-12-18)
4. BPM **±3.0** entre consecutivos (decía ±2). La key **ya no es dura**: ver abajo.
5. Penalizar quedarse en la misma key más de 2 tracks seguidos (es un costo)

> Los cinco números de esta lista estuvieron vencidos hasta el 2026-09-27, y el 2
> decía justo lo contrario de lo que el DJ pidió. **Un número copiado a un doc se
> queda viejo solo**: el valor vive en `rules/curaduria.json` y se lee con
> `R.get(...)`. Si esta lista y la regla no coinciden, gana la regla.

**Prioridad cuando compiten:** el arco de energía manda. Un salto de Camelot se
tapa con una transición larga o un corte de bajos; un bache de energía en el
medio del set no se tapa con nada.

### La rueda: un costo, no un filtro (2026-12-18, v1.23.0)

`armonia.max_camelot_dist` era un filtro duro de 2 y quedó con `duro: false`.
Medido sobre los 159 setlists de referencia, solo posiciones consecutivas y con
la key de Rekordbox en los dos temas (n=320): los pros se quedan en la misma key
el 32% de las veces, dan un paso el 22%, dos el 13% y **pasan de 2 el 34%**. Con
la key de la tienda, que era la fuente externa que pedía la sospecha vieja, da
más, no menos: 39% (n=2195). Aun descontando los pases a la tonalidad paralela
(el error típico del analizador), 27%. Lo tocado por el DJ: 28% (n=872). El 168
que le gusta salta más de 2 en 5 de 23 pases.

Ahora cada pase paga `armonia.costo_por_distancia`, que es `-ln(p_d / p_0)`: lo
raro que es esa distancia para los pros comparado con quedarse en la key. La
leen `select_set.py` y `pool_paralelo.py` (que tenía dos tablas a mano que
premiaban los saltos de 3+ para pasar al juez viejo). Los valores viven en la
regla, no acá.

**No es una cuota.** El 150 y el 159 no saltan nunca y le gustan: un set que va
de a un paso no paga nada de más, y un config puede pedir `max_camelot` (el 159
lo tiene en 1) y el solver lo respeta como tope. Si la regla vuelve a
`duro: true`, `select_set.py` la aplica otra vez como filtro.

Lo que hizo al aplicarla, armando en seco los mismos configs sobre el mismo pool:
contra las ventanas reales (`medir_contra_referencia.py`, techo 80%) los 30
momentos pasaron de 65/90 a 70/90 y los 9 sets de cumple, vecindario, housero,
158, 159 y 153 de 18/27 a 16/27. Set por set son 17 ganancias contra 14
pérdidas: no empeora, pero tampoco es una mejora probada. El 159 salió idéntico.
El detalle está en el `historial` de la v1.23.0.

**Todo el código la sigue (v1.23.1).** `reemplazar.py`, `reordenar_set.py`,
`reordenar_groove.py` y `sim_sonido_propio.py` la usaban como tope de 2; ahora
cobran cada pase con la misma función del solver (`select_set.costo_cam`) y solo
topean si el config del set pide `max_camelot` (`R.tope` y
`plomo.rules.pedido_del_set`: el 159 y el 154 piden 1, el 143 pide 4).
`spotify_borrador.py` pasó en la misma tanda. La excepción a propósito es
`ordenar_como_150.py`: es el modelo del 150 (rueda a 2 = 15, a 3 o más prohibido),
no la regla general. En la v1.23.2 se borró `armonia.peso_salto_camelot`, el precio
fijo por paso que ya no cobraba nadie, junto con `PESO_CAM`, la constante de
`select_set.py` que lo leía sin usarlo.

Lo que cambió en las salidas, en seco y contra el juez de los pros:
- `reemplazar.py`, lugar por lugar en el 168 y el 169: antes elegía lo que estaba
  justo en el borde (la mitad de los contactos con sus vecinos a 2 pasos, ninguno a
  3+); ahora la mayoría queda a 0 o 1 y uno de cada seis salta 3 o más. Contra la
  distribución de los pros queda a la mitad de distancia que antes.
- `reordenar_set.py` y `reordenar_groove.py`: de 8 órdenes (150, 159, 168, 169 con
  cada uno), el juez daba 5 fuera de los pros; ahora 4 de esos 5 quedan dentro (el
  del 159 con `reordenar_set` sigue fuera, menos raro) y ninguno empeoró. Pero los
  dos ya le cambiaban el orden al 150 antes de este cambio (por tres saltos de BPM),
  y ahora lo hacen con saltos de rueda de 5: **los sets que el DJ tocó (150 y 159)
  no se reescriben sin `--forzar`**.

**El backtest ya no la da REFUTADA.** Una regla con `duro: false` no se juzga como
tope: `backtest_rules.py` mide si `costo_por_distancia` sigue a los pros distancia
por distancia, con su error de muestreo. Con los 324 pases de key de Rekordbox: las
8 distancias dentro de 2 errores estándar.

### Detonantes

Los tracks de E>=7.5 viven en `[POOL] Detonantes`. El criterio escrito
(`detonantes.*` en las reglas): un set de 2h+ lleva **uno o dos**, entre el 70% y
el 85% del set, nunca al final, nunca dos seguidos.

**Es criterio, no código (2026-12-18).** Ningún script ubica detonantes ni lee
`detonantes.*` (el backtest las lista sin lector). El 7.5 está copiado a mano en
`exportar_copia.py` y `build_views.py` para armar carpetas, y un config que no
quiere detonantes lo pone de techo en `e_pool` (el 159 va hasta 6.8). Que un set
de 2h lleve uno o dos al 70-85% no lo controla nadie, y "no se repite en dos sets
consecutivos" no corre (ver Repetición).

El peak de un set progressive no lo hace el track de peak: lo hacen las dos
horas de contención anteriores.

### Momentos: de a dos o tres, no tema por tema (2026-12-13)

**El DJ:** "y pensa en generar momentos de un par de temas, no en temas solamente". (No son los momentos de la noche
de `data/set_configs/momentos.json`: acá un momento son dos o tres temas pegados.)

- El set se piensa como una cadena de momentos: adentro los temas se parecen y se quedan en la key; el cambio va
  entre un momento y el otro. El 150 ya está hecho así: 11A-11A, 10A-10A, 9A, 8A-8A, 7A ×5, 6A-6A, 5A, 4A-4A, 3A.
- Un reemplazo se elige de a pares: primero que los dos vayan juntos, después cómo entra y cómo sale el par.
- Las listas de opciones también van de a pares.
- Lo que cambia en un set cambia en sus combinaciones (árbol, cruces): "si lo curo en uno tiene que ser curado en sus
  convinaciones". Los sets cerrados y los de origen no se tocan.

El parecido entre dos temas se midió con la receta (balance, ancho, densidad y rango): dos al azar de la biblioteca dan
1,35, los pases del DJ 1,19 y los de los pros 1,11. Es una guía, no un umbral probado. Y por key, los pros no muestran
pares: el 69% de sus tandas en la misma zona son de un solo tema.

### Groove: más parejo que los pros (2026-12-18)

`groove.salto_tolerado` (1.25) es hasta dónde el salto de groove entre dos temas
(densidad + graves, normalizados) no paga en `select_set.py`. Nació como la mediana
de los pros (236 pares, 2026-09-23). Remedido con el índice de hoy: la mediana de
los pros es **1.73** (259 pares consecutivos de 67 setlists) y la de lo tocado 1.72
(813). El 1.25 no se reproduce ni con el índice de septiembre. Los sets que le gustan
al DJ van más parejos que los pros: 150 1.03, 168 1.08, 159 1.56. El valor queda; lo
que cambió es su porqué (ya no es "la mediana de los pros") y `perfilar_gusto.py` lo
lee de la regla en vez de tenerlo a mano. Subirlo a 1.73 no se puede validar con
`medir_contra_referencia`, que no mide groove.

`entrenar_criterio.py` tomaba ese 1.25 como "el objetivo de los pros" (lo leía del
índice, donde `perfilar_gusto.py` copia la regla). Desde la v1.23.2 lo mide en el
momento, sobre posiciones consecutivas con los dos temas en el índice: **1.89** de
mediana por tramo (70 tramos, que es como mide nuestros sets) y 1.75 agrupando los
pares (n=305 de 78 setlists).

### La energía de referencia, sin el bug (2026-12-18, v1.23.2)

Los setlists guardaban la energía del día que se cargaron, con 22 temas en el 1.4
del bug (resuelto el 17/12). `scripts/refrescar_energia_setlists.py` la relee de la
biblioteca: cambiaron 123 temas de 56 setlists (16 del bug a un número, 6 a `E:?`,
23 re-medidos y 78 que entraron a la biblioteca después de cargarlos). Un `E:?`
queda en `null` con `energia_sin_medir`: es faltante, no cero. Volver a correrlo
cada vez que cambie la fórmula o entren temas.

El backtest no se movió (ya releía la energía de la biblioteca). `medir_contra_referencia`,
que la lee del archivo, sí: con los mismos sets, los 30 momentos pasan de 66/90 a
81/90. **No mejoraron los sets: cambió la vara.** El 1.4 metía picos hacia abajo
que hacían ver a los pros más zigzagueantes y con más recorrido. Y la vara es
finita: las ventanas de 8 a 18 temas con energía salen de **4 setlists** (Emi
Galván, Ezequiel Arias, Digweed Transitions, Mariano Mellino), así que pasar el
techo del 80% no dice nada. El `span_objetivo` de 2.9 salía de ahí: las 6
ventanas de Digweed tenían un 1.4 y medían 4.7; sin el bug, la mediana es 2.6.

### Caja, no playlist

Cuántos temas entran lo dice `densidad.tracks_por_hora`: **8.8 por hora**, o sea
unos 13 para 1h30. Acá decía "18-20 tracks para 1h30", que son 12-13 por hora: la
regla vieja, cuya propia evidencia dice que con 12 por hora ocho de cada diez sets no
entraban en su horario (el 108 duraba 2h59 con cartel de 2h). El 8.8 sale del reloj
de djmdHistory: 6.8 minutos por tema, sonando el 93% del archivo. `select_set.py` no
lee ese número: calcula cuántos entran con la duración mediana del pool del set por
0.93, que da lo mismo con material de 7.3 minutos. La caja para leer la pista se arma
con la reserva del set, no inflando la lista.

## Aprendizajes técnicos críticos

### Problema: Playlist visible pero VACÍA en Rekordbox UI

**Root cause:** ID > 32-bit no se mapea a hex de 8 chars en `masterPlaylists6.xml`.

**Fix permanente:** ID generado con `random.randint(1500000000, 4000000000)` + agregar NODE al XML.

### Problema: Rekordbox sobrescribe cambios al cerrar

**Root cause:** Rekordbox carga master.db en memoria al abrir. Cualquier cambio externo se sobrescribe al cerrar (Quit).

**Fix:** Verificar `psutil` que `rekordbox.exe` NO esté corriendo antes de tocar DB.

### Problema: Cowork mount async write lag (sandbox-specific)

**Root cause:** El cowork mount no propaga writes inmediatamente.

**Fix:** `cp -f` shell + `sync` + `time.sleep(0.3)`. NO aplica corriendo local nativo.

### Problema: DB corruption por timeout

**Root cause:** Si el bash sandbox corta a mitad de un commit SQL, master.db queda corrupto.

**Fix sandbox:** batches de 3-5 tracks. **Fix local:** sin timeouts, no aplica.

### Problema: librosa key detection es impreciso

**Root cause:** Krumhansl-Schmuckler simple yerra ~30% de keys mayor (B-side).

**Workaround actual:** confiar en Rekordbox post-Analyze para keys reales. Fix futuro: Essentia o madmom.

## Checklist obligatorio antes de tocar DB

1. ¿Rekordbox cerrado? (`psutil` no detecta `rekordbox.exe`)
2. ¿Backup hecho? (master.db + masterPlaylists6.xml)
3. ¿IDs en rango 1.5B-4.0B?
4. ¿`rb_local_usn` del contador de Rekordbox (`rekordbox_db.next_usn`)?
5. ¿NODE agregado al XML para playlists nuevas?
6. ¿DB integrity check después?
