# Lente Digweed sobre a2b (arreglo_calco_v2), 2026-11-28

Tema: `postproduction/render/estudio/arreglo_calco_v2/a2b.wav`, 128 compases, 4:12, 122 BPM.
Pedido del DJ, textual: "el kick es muy brusco, necesito mas volador".

No lo escuché. Todo lo que sigue sale de medir los stems del motor (`a2b_stems/`),
la mezcla con `scripts/reverse_engineer.analizar` (la misma vara que generó
`data/recetas/lib/70531094.json`) y los stems Demucs del original que se está calcando
(Tali Muss - Interlocutor, remix de Kebin Van Reeken, en adelante KVR):
`postproduction/stems/htdemucs/Tali_Muss_-_Interlocutor__Kebin_Van_Reek_{268_35,189_82,207_30}_*`.

**Con qué muestra hablo.** La comparación es contra UN tema, el que se está calcando. Eso es
legítimo porque el ejercicio es calcar, pero no es "Digweed hace X". En los cinco setlists
de Digweed de `data/setlists/` no aparece Interlocutor ni ningún tema de Kebin Van Reeken
(n=0). En el resto de la referencia aparecen 25 temas de KVR, del 3% al 92% del set: el
productor no define el rol. El rol de abajo lo razono desde la forma del tema, no desde un
dato de Digweed.

**Cautela con Demucs.** En la referencia, el "kick" sale del stem drums de Demucs. El click y
la cresta se separan bien. La relación kick/bajo y la caída del kick son menos confiables,
porque Demucs puede pasar la cola grave del kick al stem bass. Donde pude, lo crucé con la
mezcla completa.

---

## 1. Rol en el viaje

### Medido

| | a2b | KVR (referencia) |
|---|---|---|
| duración | 128 c, 4:12 | 232 c, 7:40 (Original: 245 c, 8:02) |
| curva en la intro (fracción del pico) | **0.90** desde el c1 | 0.42 a 0.46 durante 31 c |
| rango dinámico (LUFS corto p95-p10) | **1.3 dB** | 5.1 dB |
| breakdown / drop (energía de sección) | 0.253 / 0.333 = **-2.4 dB** | 0.146 / 0.330 = -7.1 dB |
| peso del breakdown en el tema | 38 de 128 = **30%** | 36 de 232 = 16% |
| balance sub / bajo (mezcla) | 44.4 / 36.9 = **1.20** | 40.4 / 46.4 = 0.87 |

La regla `densidad.tracks_por_hora` = 8.8 da 6:49 por tema. a2b dura dos tercios de eso.

### Interpretado

Hoy es una **herramienta de pico corta**. Arranca al 90% de su energía máxima en el
primer compás, no tiene recorrido de entrada, la mitad del tema gira alrededor de un
breakdown y sale en 8 compases. En un viaje largo no puede **abrir** (no tiene subida,
arranca casi en el techo) ni **sostener** (es corto y el breakdown de 38 corta el rodaje).
El único rol que le queda es **tensar y soltar** en el último tercio: el breakdown como
momento, el drop calcado como pago. En el único tramo largo de Digweed que tenemos medido,
el pico cae al 90%, y ahí es donde iría.

Para cumplir ese rol, el breakdown tiene que sostener tensión y el drop tiene que pagar.
Hoy pasa esto:
- Entre breakdown y drop hay solo 2.4 dB, contra 7.1 en KVR.
- Casi todo el pago viene de la banda del kick: +54.7 dB en un compás, del c87 al c88.
- La dinámica de la mezcla no aporta: 1.3 dB de rango.

Es la misma queja del DJ dicha desde la arquitectura. El tema descansa entero en el kick.

**Rol en una línea:** tema de tensar y soltar para el último tercio, con el breakdown como
momento. Hoy está armado como herramienta de pico corta, sin la entrada ni la salida de un
tema de viaje.

Fuera de la zona de groove oscuro: sub 44.4 con aire 3.7. Faisal daba 64.4 con 1.6 (es una
pista, no una regla). No medí voz: voz1 y voz2 están en el breakdown. Si el tema se va a
tocar, pasa por `familia_159.medir` como cualquier otro.

---

## 2. Lo brusco

### 2a. El sonido del kick (medido en el drop, mediana por golpe)

a2b: 128 golpes, c89-120. KVR: 92 golpes, stem 268_35, que es justo el drop calcado.

| | a2b | KVR | diferencia |
|---|---|---|---|
| click: 2-8 kHz en los primeros 15 ms, contra el cuerpo <150 Hz | **-10.3 dB** | -20.1 dB | +9.8 dB de click |
| cresta: pico de los primeros 30 ms contra el RMS del tiempo | **11.0 dB** | 7.8 dB | +3.2 dB |
| kick (<120 Hz) sobre el bajo | **+8.3 dB** | +3.9 dB (a) | +4.4 dB |
| bombeo del bajo (0-50 ms contra 180-400 ms) | **9.9 dB** | 4.7 dB | el doble |

(a) Por Demucs. La dirección la confirma la mezcla completa: sub/bajo 1.20 contra 0.87.

Lo que lo explica en la receta (`data/estudio/arreglos/arreglo_calco_v2.json`):
- El kick es "Kick Rerubbed Punch". El calco v1 usaba "Kick 909 Prommer".
- `kick_sale` (el kick del breakdown, c49-57) no tiene el HighShelf de -7 dB que sí tienen
  `kick` y `kick_pick`.
- El compresor de `buses.bateria` tiene attack de 10 ms, ratio 2.5 y umbral de -12. Deja
  pasar el transitorio y aprieta el cuerpo, así que sube la cresta.
- El sidechain del bajo tiene 14 dB de profundidad y 220 ms de release.

Interpretado: cada golpe es un golpe, no un rodado. La relación kick/bajo y el bombeo son
la diferencia entre un groove que empuja con el kick y uno que rueda con el bajo. En
progressive, lo segundo es lo que se oye como "volador".

### 2b. Saltos de más de 6 dB compás a compás en la batería

| compás | qué pasa | a2b | KVR |
|---|---|---|---|
| c1-16 | el kick arranca al nivel del drop | -16.7 dB, igual que el drop | intro a 0.42 del pico |
| c57→58 | el kick se termina de ir | sale desde -55 (ya inaudible) | fundido de unos 18 c |
| **c65→66** | el resto de batería (hats a -34, nivel de drop -32.8) **corta a silencio** | **-58.8 dB en un compás** | los hats bajan de -26 a -73 en unos 14 c, nunca cortan desde pleno |
| c79→86 | vuelve la batería | +6.3 a +8.0 dB por compás, 36 dB en 7 c | unos +3.2 dB por compás, 12 c |
| c86 | techo de la subida, banda >5 kHz | **-25.9, 6.9 dB ARRIBA del drop** | -29, 3 dB debajo del drop (-26) |
| c80-86 | pulso grave antes del agujero | kick a -37 / -69 dB del pleno (casi nada) | **pulso a -22 / -30 dB del pleno, 7 c** |
| c86→87→88 | agujero y golpe | -18.9, después kick +54.7 dB | agujero a -78, después -16 y -13: el mismo salto, unos +62 |
| c58-87 | compases sin kick | **30** | unos 22 |

Bajo en el breakdown: entra y sale a pleno (+96 dB) en los c49, 68, 76 y 88. Vuelve a
-23.9, **1.2 dB arriba** de su nivel de drop (-25.1). En KVR también entra y sale, pero
vuelve entre -22 y -27 contra un drop de -16: **de 6 a 11 dB debajo**.

Interpretado: el golpe del agujero (c87→88) **está en el original**. No es el error, y si
se saca deja de ser el calco. Lo que cambia es lo que viene antes:
- KVR mantiene un pulso grave 7 compases a un tercio del pleno y no se pasa del drop
  en el agudo.
- a2b deja 30 compases sin kick y sube la batería al doble de velocidad hasta pasarse
  7 dB del drop.
- a2b corta los hats desde pleno en el c66.

Así el kick vuelve sobre nada. Eso, y el sonido de 2a, son los dos candidatos a lo
"brusco". Cuál de los dos dice el DJ no lo sé sin escuchar.

---

## 3. Para mezclar

- **Entrada:** 16 compases de batería sola. El bajo está a -120 hasta el c16, y lo melódico
  hasta el c32. KVR tiene 31. El bajo entra en frase (c17), pero a pleno en un compás:
  -25.4 dB, que ya es su nivel de drop. Una mezcla de 32 compases tiene el bajo entrando
  por la mitad, encima del bajo del tema que sale.
- **Lo único paciente:** lo melódico entra en el c33, en frase de 32, de -48.2 a -35.5 en
  12 compases. Está bien.
- **Salida:** el bajo cae -65.9 dB en el c120→121 y lo melódico -14.9 y después -41.3.
  Quedan 8 compases de batería sola. KVR termina con unos 30 compases de groove a 0.90-0.99
  y un corte de 2.
- **Se mezcla 32 compases con otro?** No, ni al entrar ni al salir. Hoy es 16 adentro y
  8 afuera. Para salir en 32 hay que entrar el tema siguiente en el c97, en medio del drop.

---

## 4. Volador (lo que se puede medir)

| | a2b | KVR |
|---|---|---|
| ancho de lo melódico en el breakdown (lado-medio / corr L-R) | **-5.5 dB / 0.56** (angosto) | -0.5 dB / 0.05 (abierto) |
| ancho de lo melódico en el drop | -0.3 dB / 0.04 (abierto) | -5.7 dB / 0.57 |
| ancho de la mezcla (corr L-R, medio / aire) | 0.443 / 0.223 | 0.219 / 0.172 |
| subida de lo melódico en el breakdown | de -29.5 a -24 en 6 c (c49-55), **después plano 30 c** | de -26 a -18 en 36 c, sigue subiendo |
| piso del agudo >6 kHz (p90-p10 en ventanas de 10 ms; menos es más cama), drop | **29.0 dB** | 25.2 dB |
| lo mismo en la intro | **35.0 dB** | 31.8 dB |
| cola de lo melódico al final (a -36 dB) | 3.05 s | sin medir |
| lo melódico contra el kick, drop | -15.5 dB | -15.6 dB: igual, el calco anda |

Interpretado, con lo que haría Digweed:
- **El estéreo se abre al revés.** a2b abre en el drop y cierra en el breakdown. KVR abre
  donde se vuela, en el breakdown.
- **La tensión se resuelve en el c55** y después solo espera, con un golpe de chop o voz
  cada 8 compases (-17.7 / -17.9 / -18.4 dB en c62, 70, 80 y 86). En KVR lo melódico sigue
  subiendo los 36 compases.
- **Entre golpe y golpe el agudo se cae 3.5 dB más hondo** que en KVR. Son golpes sobre
  silencio, sin cama.
- El pad va casi seco: reverb 0.08 y delay 0.0 en la receta.

---

## Tres cambios para la próxima iteración, por prioridad

### 1. El kick suena menos a golpe y más a rodado (lo que nombró el DJ)

**Toca:** la fuente y la cadena de `pistas.kick`, `kick_pick` y `kick_sale` (por ejemplo,
volver al 909 Prommer del calco v1, o bajar el shelf de 1.2 kHz y ponérselo también a
`kick_sale`), `buses.bateria` (attack más corto o sacar el kick del bus), y
`sidechain.profundidad_db` de las cuatro pistas de bajo (14 a 7 aprox.). Más bajo o menos
kick, de 3 a 4 dB.

**Números a mover:**

| | hoy | objetivo | KVR |
|---|---|---|---|
| click | -10.3 | -17 o menos | -20.1 |
| cresta | 11.0 | 9 o menos | 7.8 |
| kick sobre el bajo | +8.3 | +4 aprox. | +3.9 |
| bombeo | 9.9 | 5 aprox. | 4.7 |
| sub/bajo de la mezcla | 1.20 | 1.0 o menos | 0.87 |

**Se verifica** con la medición por golpe (la de 2a) y con `reverse_engineer.analizar`.
**Punto a escuchar:** el c89, el primer compás pleno del drop.

### 2. El breakdown vuelve con paciencia y con pulso

**Toca:** la automatización de `kick_sale`, `hat_sale`, `shaker_sale`, `clap_sale`,
`redoble`, `kick_pick` y `bajo_bd`, más `drone`, `voz1` y `voz2` para la subida. Concretamente:
- El corte del c65→66 pasa a ser un fundido de 8 compases o más.
- Pulso grave entre los c80 y 86, entre -22 y -30 dB del kick pleno.
- La subida a +3 dB por compás aprox. en 12 compases, con el techo del agudo en el nivel
  del drop o debajo.
- El bajo del breakdown entre -6 y -10 dB debajo de su drop.
- Lo melódico sube a lo largo del breakdown en vez de quedarse plano desde el c55.
- El agujero y el golpe del c87→88 no se tocan: son del original.

**Números a mover:**

| | hoy | objetivo |
|---|---|---|
| saltos de más de 6 dB en la batería fuera del agujero | 5 (c65→66, 79→80, 80→81, 82→83, 84→85) | 0 |
| kick en los c80-86, relativo al pleno | -37 a -69 | -22 a -30 |
| agudo del c86 contra el drop | +6.9 | ≤0 |
| bajo del breakdown contra el drop | +1.2 | -6 a -10 |
| breakdown / drop | -2.4 dB | -5 o más (KVR -7.1) |

Lo último sale de bajar lo melódico del breakdown y dejarlo crecer, no de subir el drop.
**Se verifica** con la tabla por compás (la de 2b) y con `analizar`.
**Puntos a escuchar:** los c66, c80-88 y c49.

### 3. Entrada y salida de viaje, con aire

**Toca:** `arreglo.secciones`:
- Intro de 16 a 32 compases sin bajo, con el bajo en el c33 y en frase.
- Salida de 8 a 32 compases, sacando cosas de a poco. Lo melódico sale primero y el bajo
  16 compases antes del final.
- Total de unos 176 a 192 compases (5:45 a 6:17), todavía debajo de los 232 de KVR.

Además:
- Que hats y shaker entren de a poco en la intro.
- `textura` de +4 a +6 dB: hoy está 44 dB debajo de la batería en el bus fx.
- El melódico del breakdown abierto: ancho al pad, al drone o a las voces, y algo de delay
  al pad.

**Números a mover:**

| | hoy | objetivo | KVR |
|---|---|---|---|
| compases de batería sola al entrar | 16 | 32 | |
| compases de salida mezclable | 8 | 32 | |
| curva de la intro | 0.90 | 0.6 o menos | 0.42 |
| rango dinámico | 1.3 dB | 3 o más | 5.1 |
| piso del agudo en el drop | 29.0 | 26 o menos | 25.2 |
| ancho melódico en el breakdown (lado-medio / corr) | -5.5 / 0.56 | -2 o más / 0.3 o menos | |

El cambio 1 ya baja la curva de la intro, porque el kick deja de ser casi todo.
**Se verifica** con `analizar` (curva, rango, ancho) y la medición de ancho y piso de 4.
**Punto a escuchar:** el c1-32 contra el final de otro tema, que es donde se juega si es
de viaje.

---

**Qué no sostengo con dato:**
- Si "brusco" es el sonido (2a) o la vuelta (2b). Por eso van primero y segundo, y los dos
  se escuchan.
- Que Digweed tocaría este tema en el último tercio. Es una lectura de su forma, no un dato
  de él (n=0).
- Las mediciones de la referencia por compás salen de stems Demucs con una grilla
  aproximada (122 BPM desde el arranque del stem). Los niveles relativos son confiables;
  el compás exacto, ±1.

Scripts de medición (scratch, no versionados), en
C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad/ :
medir1.py (por compás y saltos), medir2.py (por golpe), medir4.py (ancho, piso y cola).
