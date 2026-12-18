# Arquitectura de agentes de Plomo

Como esta organizado el trabajo con Claude Code en este proyecto: quien hace
que, con que herramientas, y que cosas el sistema no deja hacer.

---

## El esquema

(No confundir con `arquetipo/`, que es el método empaquetado para arrancar otro
proyecto: ver `arquetipo/README.md`.)

Plomo no es un proyecto de software con una tarea. Son cinco dominios que se
tocan entre si, y 22 agentes (contados en `.claude/agents/` el 2026-12-18):

```
                                 master
                     (decide quien, en que orden, y consolida)
                                    |
  sets           medir y reglas   biblioteca          produccion            contenido
  curador        analista         tecnico             aprendizaje           video
  digweed        research         archivista          productor             editor
  hernan                                              musico, guitarra      director
                                                      bateria, bajo         redes
                                                      armonia, mezclador

  transversales: revisor (la compuerta antes del DJ), arquitecto (el sistema mismo)
```

Cada uno vive en `.claude/agents/<nombre>.md`. No son roles decorativos: cada
archivo lleva el conocimiento especifico del dominio — los comandos, las trampas
que ya costaron caro, y lo que tiene prohibido hacer.

| Agente | Dominio | Lo que no hace |
|---|---|---|
| `master` | orquestacion | ejecutar el trabajo de otro sin delegarlo |
| `curador` | armado de sets, criterio | armar sin conocer el contexto del set |
| `analista` | medicion, backtest, reglas | cambiar una regla sin evidencia |
| `research` | descubrir musica y setlists | proponer sin decir por que entra |
| `tecnico` | pipeline, Rekordbox, DB | tocar la DB con Rekordbox abierto |
| `archivista` | carpetas, deposito, vistas | mover un archivo sin relink |
| `musico` | melodia, armonia, forma y tension: escribe y critica ideas musicales | medir senal |
| `guitarra` | solos, frases, articulacion y cadena de amplificacion: lineas que suenan tocadas | programar una melodia de teclado y llamarla guitarra |
| `digweed` | la lente de John Digweed sobre un set: arquitectura del viaje, donde cae el pico, rol de cada tema | "Digweed siempre hace X" con un solo tramo medido |
| `productor` | analisis de produccion | opinar de oido en vez de medir |
| `video` | YouTube | publicar por su cuenta |
| `editor` | edicion y color de las piezas de video, tomas reales del DJ | recortarlo del fondo, mostrar algo sin revisarlo |
| `director` | direccion de lo animado por codigo: historia, cuadro, movimiento, luz, ritmo con la musica | stock, texto que no sea un tema, renders de mas |
| `hernan` | la lente de Hernán Cattaneo sobre un set, medida en 10 sets reales y 120 Resident (docs/HERNAN_PATRONES.md; desde el 27/11 hay 16 sets suyos en `data/setlists`) | reemplazar las decisiones del DJ, inventar patrones sin dato |
| `aprendizaje` | que el proyecto aprenda a producir: experimentos con metodo cientifico (pre-registro, ablacion, ramas paralelas, calco, hold-out, prueba ciega), reparte a los especialistas, cierra contra la medicion y ensena a los agentes lo que se sostiene (`docs/ESTUDIO.md`) | decidir que suena bien: eso es del DJ, a ciegas |
| `arquitecto` | arquitecto de IA del sistema: quien hace que y en que orden, briefs, herramientas compartidas, costo por ronda en tokens y minutos (`data/agentes/corridas.json`), fallas de handoff | trabajo de dominio (musica, sets, video) y el criterio musical de los agentes |
| `revisor` | ultima compuerta antes del DJ: contra `data/video/veredictos.json`, `energia_percibida.json` y la memoria | construir o arreglar; responde APROBADO o BLOQUEADO |
| `bateria` | bombo, clap, hats, percusion, groove (en el estudio: `bus: bateria`) | tocar buses, returns o master |
| `bajo` | el bajo y su relacion con el bombo (`bus: bajo`) | predecir por el stem del motor en vez de por Demucs |
| `armonia` | progresion y capas que sostienen (`bus: melodico`) | escribir una tercera que es un armonico |
| `mezclador` | buses, returns y master; el bucle render-medida | cambiar una capa de un especialista |
| `redes` | IG/TikTok, marca, metricas | publicar por su cuenta |

Los trabajos largos lanzados con `scripts/sin_ventana.py` quedan anotados en `data/en_curso.json`
(local, no se versiona): `python scripts/en_curso.py` dice que corre, que murio y que termino,
para retomar despues de un corte.

---

## Las skills: los flujos que se invocan por nombre

| Skill | Que hace |
|---|---|
| `/sesion` | arranque: estado real + preguntar el foco antes de tocar nada |
| `/set` | armar un set de punta a punta: Spotify primero, Rekordbox y el pen al cerrar |
| `/reglas` | desafiar el criterio con el backtest |
| `/vistas` | regenerar el arbol de carpetas navegable |
| `/receta` | ingenieria inversa de un track de referencia |
| `/boceto` | esqueleto de track para Ableton: clips MIDI + plano de arreglo |

El estudio sin Live (`docs/ESTUDIO.md`) no es una skill: son cuatro comandos —
`estudio.py` (render), `comparar_calco.py` (distancia), `aprender.py` (registro
cientifico) y `prueba_ciega.py` (el oido del DJ)— que usa el agente `aprendizaje`.
Y tres medidores comunes, con test, que salieron de lo que cinco agentes midieron
cada uno por su lado en la ronda 1: `inventario.py` (que hay por stem, banda, paso y
compas), `medir_capa.py` (una capa con `--solo` contra el stem real, sin Demucs) y
`fuga_demucs.py` (a que stem manda Demucs cada bus). Eso es para un drop de 16 compases
contra `comparar_calco.py`; para calcar un tema ENTERO el camino es otro: ver "El calco de
un tema entero" mas abajo.

Viven en `.claude/skills/<nombre>/SKILL.md`.

---

## Agentes en paralelo (regla del 2026-12-18)

Vale para cualquier tanda, del estudio o no, y para el arbol de trabajo compartido.

1. **Maximo 3 agentes Opus a la vez.** La ronda 1 lanzo cinco especialistas juntos: ~17.5 M
   eq y 73 min, y a mitad de ronda la vara resulto mal puesta para los cinco.
2. **El costo se estima antes de lanzar**, con `data/agentes/corridas.json` (`costo_medido.eq_M`)
   y no de cabeza: un especialista de unos 100 turnos costo ~3 M eq; una lente corta (`digweed`,
   `hernan`), 0.4-0.7 M eq. Si la tanda es grande, se le dice al DJ antes ("estas comiendo todos
   los tokens", 2026-10-26).
3. **Cada agente corre solo sus tests** (`pytest tests/test_<lo suyo>.py`); **el orquestador corre
   la suite entera al final**, una vez, con todos los cambios juntos. Si cada uno corre la suite,
   la corre tres veces y lee como propias las fallas del cambio del otro.
4. **El pedido lista los archivos de cada agente y los modulos que importan.** Que archivos son
   suyos y cuales no toca; y que modulos de `src/plomo/` usan los scripts que va a cambiar. Dos
   agentes que no comparten archivo igual se pisan si uno cambia un modulo que el otro importa.
   Un archivo, un dueño por tanda; lo compartido lo cambia el orquestador entre tandas.
5. Lo que no se comparte nunca a la vez: escribir master.db, abrir Rekordbox y renderizar. Uno
   por vez, avisando. Commitea el orquestador, por nombre de archivo.

---

## Las rondas del estudio: workflow v2, en fases (2026-11-28)

La ronda 1 repartio a cinco especialistas a la vez, sin calibrar y sin techo: 1.47 M
tokens, 73 min de pared, y a mitad de ronda aparecio que la vara estaba mal puesta (el
real contra si mismo daba 0.66, el render no era determinista, la referencia se media
con otra ventana). Desde la ronda 2:

| fase | quien | que | sale |
|---|---|---|---|
| 0 calibrar | orquestador | control positivo, replicas de la base, ventana y tempo | ruido de la distancia; dimensiones que no se leen |
| 1 inventario | `productor`, corto | `inventario.py` sobre la referencia; capas con dueño | `rN_inventario.json` |
| 2 especialistas | en paralelo solo lo independiente | ramas pre-registradas, con techo de tokens/min y criterio de corte | `rN_<agente>.json` (plantilla) |
| 3 combinar | orquestador | `combinar.py` + ablacion de los choques | la base de la ronda siguiente |
| 4 auditar | `arquitecto` | costo contra aporte (`data/agentes/corridas.json`), handoffs, herramientas a promover | cambios de sistema, cada uno como experimento |

- El brief se escribe una vez (`data/aprendizaje/rondas/plantilla_brief.md` -> `rN.md`)
  y se cita; el pedido a cada agente es corto.
- El reporte es un JSON (`plantilla_reporte.json`) para que combinar no dependa de prosa.
- Cada agente usa su carpeta del scratchpad (`<scratchpad>/<agente>/`); lo que dos
  miden igual pasa a `scripts/` con test entre rondas.
- Los instrumentos compartidos (`estudio.py`, `comparar_calco.py`, `traducir.py`,
  `separar.py`, la receta base) tienen un solo dueño, el orquestador: un agente que
  encuentra un defecto lo reporta y no lo arregla.
- Una iteracion de arquitectura por ronda; lo demas, declarado como confundido.
- **El costo se mide en contexto leido, no en "tokens" de la notificacion.** Los tokens que
  da el cierre de un agente son el contexto de su ULTIMO turno: el productor de la ronda 1
  reporto 267k y leyo 10.3 M a lo largo de 65 turnos. Desde la r3, cada entrada de
  `data/agentes/corridas.json` lleva `costo_medido` sacado del transcript: contexto leido,
  salida y **equivalentes** (lectura de cache x0.1, escritura de cache x1.25, entrada x1,
  salida x5; la unidad es un token de entrada). La ronda 1 entera fueron ~17.5 M eq, no 1.47 M.

**Estado (2026-11-30):** la ronda 2 en fases lanzo 1 de los 4 especialistas planeados (el
`mezclador`); desde ahi los experimentos E032-E053 los hizo el orquestador solo. El workflow
v2 nunca corrio entero: E015-E017 siguen abiertos y no se pueden cerrar como estan escritos.

---

## El calco de un tema entero (desde 2026-11-29)

El camino vigente para "que suene a X" (`docs/APRENDIZAJES.md`: "Los promedios de un estilo
no suenan a un tema"). Se eligio despues del "EMPEORO" del DJ sobre vu4; el veredicto del DJ
sobre el calco mismo sigue abierto (E047). Referencia en uso: Keep My Letters (Tantum,
Hyunji-A - Simon Vuarambon Remix), 122 BPM, grilla desde 0.32 s, stems en
`postproduction/stems/htdemucs/Tantum__Hyunji-A_-_Keep_My_Letters__Simo_0_446_1792419586_s0`.

| paso | comando | dueño | sale |
|---|---|---|---|
| 1 mapa del real | `separar.py` del tema entero; `mapa_stems.py <stems> 122 0.32 --json <salida>` | `productor` | `data/estudio/calcos/<tema>/mapa.json`: que suena en cada compas, por stem y banda |
| 2 calco | `calco_kml.py N <ajustes_kmlN.json>` -> `arreglo.py` -> `estudio.py` | orquestador (receta base) | la forma con la curva de cada stem, el material de `copiar_tema.py`, los efectos medidos con `traducir.py` |
| 3 color en Live | `estudio.py <r> --seco`; `live_efectos.py <stems secos> data/estudio/live/cadena_vN.json --receta <r> --salida <dir> --etiqueta <x>L` | orquestador: **Live tiene un solo dueño** | toma por Resampling en tiempo real (7.5 min por tema), alineada, con el master del estudio |
| 4 fuentes | `barrido.py <receta de 8 compases del drop> --pista <p> --patches/--valores-de ... --sin-cadena [--con ...]` | lo propone el especialista de la capa; corre en segundo plano | un ranking contra el stem de Demucs del real: una HIPOTESIS para la mezcla |
| 5 vara | `comparar_ref.py <wav> --stems <Demucs propio> --json <salida> [--base <json anterior>]` (mezcla por octava, LUFS y ancho por seccion; timbre y forma por stem; detecta el inicio de los stems), `robotico.py`, `comparar_mapas.py` | la leen todos; no se cambia a mitad de ronda | el desvio por seccion y por capa |

Lo que costo aprender el 11-29, para no pagarlo de nuevo:

- **Fase 0 tambien para esta vara.** La toma de Live no es determinista y el timbre de una
  pista que no cambio (la voz) se movio 0.64 entre tomas (E049). Ninguna vuelta del 11-29
  corrio replicas (E048 y E052 se cerraron sin ruido). Antes de leer menos de ~1 dB en una
  banda o 0.6 de timbre: dos tomas de la base por el mismo camino.
- **Una banda que sobra se descompone por capa ANTES del primer arreglo.** El +6.7 dB en
  125 Hz del drop se persiguio tres vueltas en el kick (E050-E052) y eran tres capas (bajo
  +3.4, bateria +3.0, melodico +5 en su forma); kml13L, antes del barrido, ya tenia +5.6.
  Y los numeros por stem de ese dia (timbre y forma) se midieron con los stems corridos
  10 s, 5 compases antes del drop: `separar.py` arranca la carpeta 10 s antes de su `desde`.
  Bien alineado, el timbre total de kml17L da 10.24 (no 9.77) y la forma de la bateria en
  125 Hz +3.9 (no +3.0). Es el cuarto defecto de la familia C004 (referencia y render por
  caminos distintos); `comparar_ref.py` ahora detecta el inicio y corta si no coincide.
  El medidor por pista (`solo_pistas.py`, render `--solo` normalizado a la mezcla) existia
  desde las 12:27 y no se uso en esa fase.
- **Un sonido elegido solo se vuelve a medir en la mezcla**, en toda la banda donde vive
  (E049-E051: el clap ganador 0.39 empeoro la mezcla 0.62 -> 1.30).
- **`robotico.py` y `comparar_mapas.py` en cada vuelta**: el 11-29 dejaron de correrse a las
  14:48, y las cuatro vueltas siguientes se leyeron solo por espectro y timbre.
- **Barridos**: de a uno o dos procesos con Surge (cuatro llevaron el pagefile a 22.8 GB y
  llenaron el disco); los de samples (kick, clap, hat, shaker) no cargan Surge. En segundo
  plano, con la notificacion de fin: nada de `until`/`sleep` para esperar.

### Que va a un agente y que no (auditoria del 2026-11-29)

El 11-29 (de las 21:36 del 28 a las 19:00 del 29) el orquestador trabajo solo: 463 turnos,
482 llamadas, ~5.2 h activas, 19 experimentos registrados (E034-E052) y 11 vueltas sin
registrar (kml1-kml11). Leyo 136 M de contexto y escribio 598k: **~17.9 M eq, lo mismo que
la ronda 1 entera** (cinco especialistas, aprendizaje y arquitecto, ~17.5 M eq). Por fase,
del transcript de la sesion:

| fase | experimentos | llamadas | min activos | M eq | contexto por turno | ¿agente? |
|---|---|---|---|---|---|---|
| a5 -> a8b | E034-E042 | 119 | 56 | 4.0 | 234k | no: cada vuelta salia de la medida anterior |
| vu1 -> vu4 | E043-E046 | 83 | 40 | 2.9 | 238k | no |
| kml1 -> kml11 | sin registrar; E047 | 70 | 46 | 3.6 | 400k | no, pero pre-registrado y en contexto nuevo |
| Live kml11L -> 13L | E048 | 52 | 51 | 3.1 | **536k** | no (Live tiene un dueño), en contexto nuevo |
| barridos + kml14L -> 17L | E049-E052 (2 de 11 predicciones) | 158 | 120 | 4.3 | 237k | barridos: fuera del contexto; el 125 Hz: `mezclador` con descomposicion por capa |

1. **Queda en el orquestador** la vuelta en serie de causa raiz, donde cada hipotesis sale de
   la medida anterior o del oido del DJ, y todo lo que pase por Live. Una vuelta suya costo
   0.4-1.1 M eq; un especialista de la ronda 1, ~3 M eq por tres ramas.
2. **Va afuera lo mecanico y largo**: los barridos de cientos de candidatos, con
   `run_in_background` y la notificacion de fin. Si hay que filtrar o elegir, un agente con
   modelo chico. El 11-29 hubo 43 sondeos (3.1 por trabajo largo) que releyeron 12.5 M de
   contexto, el 7% del dia (E057).
3. **Va a un especialista** el diagnostico con varias capas en juego (una banda que suman
   bajo, bateria y melodico), con la descomposicion por capa como primer paso. Con la
   definicion vieja no convenia delegarlo: un agente con definicion vieja es peor que
   ninguno. Las siete definiciones de produccion se pusieron al dia en la r3 (E056).
4. **Contexto nuevo cuando cambia la referencia o el metodo** (el 11-29 cambio cuatro
   veces: Interlocutor, el IQR de Simon, KML, Live, el barrido): un traspaso escrito y una
   sesion o un agente nuevos. A 536k por turno cada llamada cuesta ~60k eq; a 237k, ~27k.
5. **Lo que se mide dos veces va a `scripts/` el mismo dia.** El espectro por octava contra
   el real se escribio cinco veces en el scratchpad (`espectro_drop`, `stems_bandas`,
   `bandas_stems`, `forma_stem`, `vs_kml`); `stems_bandas.py` (12:22) y `bandas_stems.py`
   (18:00) son el mismo medidor reescrito en la misma sesion. Ahora es `comparar_ref.py`.

---

## Las tres capas de conocimiento

Lo que separa este setup de un prompt largo es que el conocimiento esta separado
por su naturaleza y cada capa se actualiza por su cuenta.

**Doctrina** — `docs/MI_SONIDO.md`, `docs/REGLAS.md`, `docs/YOUTUBE_SERIE.md`.
Que sonido se persigue, que se aprendio tocando, que apuesta se hizo con el
canal. Cambia despacio y la cambia una persona.

**Reglas operativas** — `rules/curaduria.json`. Los numeros que el solver usa,
cada uno con su valor, su porque y su evidencia. Cambia con datos y deja
historial versionado.

**Estado** — la DB de Rekordbox, `data/pool.json`, `data/set_targets/`,
`data/setlists/`. Cambia todo el tiempo y se consulta, nunca se memoriza.

Un agente que necesita saber "cuanto es el escalon maximo de energia" lee
`rules/curaduria.json`, no su propio prompt. Por eso la regla se puede discutir.

---

## Las reglas dejaron de ser constantes

Antes los numeros del criterio estaban hardcodeados en `scripts/select_set.py`:
`MAX_E_STEP = 1.3`, `if d > 1`, `- 0.6`. Un numero en el codigo no se puede
discutir — no tiene autor, no tiene fecha y no tiene evidencia.

Ahora viven en `rules/curaduria.json`:

```json
"max_escalon": {
  "valor": 1.3,
  "duro": true,
  "porque": "Un escalon mayor lo nota el publico como corte.",
  "evidencia": "PENDIENTE"
}
```

`src/plomo/rules.py` los sirve (`R.get("energia.max_escalon")`) y ademas expone
lo que el proyecto prefiere no ver: `R.conflictos()` lista donde lo escrito no
coincide con lo que corre, y `R.sin_evidencia()` lista las reglas duras que
nadie midio nunca.

`scripts/backtest_rules.py` cierra el circuito: mide cada regla como tasa de
violacion sobre dos corpus y emite un veredicto.

**La trampa que el sistema evita a proposito:** medir las reglas contra los sets
propios es circular — el solver las impone, siempre da 100% de cumplimiento. Por
eso hay tres corpus y no uno:

| corpus | de donde | que puede decir |
|---|---|---|
| PROPIO | `data/set_targets/` | nada: lo produjo el solver |
| TOCADO | `data/tocados/`, de `djmdHistory` via `ingest_history.py` | si la regla describe la practica propia |
| REFERENCIA | `data/setlists/` via `ingest_setlist.py` | si la regla es una ley del genero. El unico que refuta |

El corpus TOCADO sale del historial de Rekordbox: que se puso, en que orden y a
que hora, con key y BPM de la misma DB. Cobertura 100%, sin matcheo por nombre,
y no lo produjo el solver — es donde uno se desvia del plan arriba del escenario.
`data/tocados/` tiene 25 tandas y 340 temas, hasta el 2026-09-04 (contado el 2026-12-18; se
regenera con `ingest_history.py`). El juez de los pros no depende de esa carpeta: lee
`djmdHistory` directo y las tandas del pen que Rekordbox todavia no importo (`data/tandas_pen/`).

**Y una trampa que el sistema NO evitaba:** el cruce entre `set_targets` y
`pool.json` iba por ContentID, y los ContentID de Rekordbox cambian cuando se
reconstruye la biblioteca. Descartaba el 68% de los tracks, y lo que quedaba
eran justo los sets armados despues de la reconstruccion. El cruce ahora va por
`plomo.matching.clave()` — que conserva el remixer, porque una clave que descarta
los parentesis colapsa "Everlong (Original Mix)" con "Everlong (Karapetyan
Remix)" — y el backtest se niega a dar veredicto debajo del 80% de cobertura.

---

## Las carpetas: deposito y vistas

El disco guarda; no organiza.

**Deposito** — `Music/Biblioteca/AAAA-MM/`, por fecha de ingreso. Un archivo
entra una vez y no se mueve nunca mas. Mientras nada se mueva, ningun path de
Rekordbox se rompe. `scripts/tidy_library.py` hace la mudanza inicial en dos
fases, dry-run por defecto, y relinkea `FolderPath` en la misma operacion en que
mueve — si no puede relinkear, no mueve.

**Vistas** — `C:\Users\gonza\Music\Vistas`, arbol de hardlinks generado por
`scripts/build_views.py`. Por rol de set, energia, genero, key, BPM y sello.
Cero bytes extra: un hardlink apunta al mismo dato en disco. Se borra y se
regenera entero.

Cambiar de opinion sobre como ver la coleccion cuesta una funcion de tres lineas
en `VISTAS` y una corrida. Ese es todo el punto.

---

## Produccion: de un track a un estilo a un boceto

Tres herramientas encadenadas, cada una consumiendo el output de la anterior.

`scripts/reverse_engineer.py` mide **un** track: estructura por compases, curva
de energia, balance espectral, ancho estereo por banda, LUFS, densidad de eventos.

`scripts/derive_template.py` mide **muchos** del mismo autor o registro y devuelve
la mediana del estilo. La forma del arreglo se calcula por votacion posicion a
posicion: cada track se normaliza a 100 posiciones, cada posicion vota que tipo
de seccion es, y gana la mayoria. Promediar "donde arranca" y "cuanto dura" por
separado no sirve — son distribuciones independientes y producen un arreglo con
huecos que no encaja consigo mismo.

`scripts/make_sketch.py` genera el esqueleto: cinco clips MIDI de 8 compases
(acordes, bajo rodante, arpegio, bateria, melodia) en la tonalidad Camelot y el
BPM pedidos, mas un `ARREGLO.md` con los compases reales de la plantilla. El
escritor de MIDI (`src/plomo/midi.py`) es propio y sin dependencias: son ochenta
lineas, no valia sumar `mido` al proyecto por eso.

### El DAW

Ableton Live 12 Trial esta en `C:\ProgramData\Ableton\Live 12 Trial\`.
**Actualizado 2026-11-30:** el puente OSC ya existe (`src/plomo/live.py` + el
Remote Script de `remote_scripts/abletonosc`, con handlers propios como
`/live/clip_slot/create_audio_clip`), y desde el 2026-11-29 Live pone el color del
calco: `scripts/live_efectos.py` (ver "El calco de un tema entero"). Lo que el
puente no hace: automatizacion, returns ni master. Lo que sigue abajo es la
evaluacion original de los dos caminos:

- **MCP** — `ahujasid/ableton-mcp`, un Remote Script que abre un socket dentro de
  Live. Se copia en
  `C:\Users\gonza\AppData\Roaming\Ableton\Live 12.4\Preferences\User Remote Scripts\`
  y se agrega `uvx ableton-mcp` a la config de MCP (`uv` ya esta instalado).
- **AbletonOSC + pylive** — expone el Live Object Model por OSC. Mas trabajo,
  pero es una libreria y no un protocolo de chat: encaja con el resto del
  proyecto, donde todo es un script que se corre solo y se testea.

Los dos son codigo de terceros corriendo adentro del DAW: no se instalan sin
pedido explicito.

---

## El guardarrail

`scripts/hooks/guard_rekordbox.py` es un hook PreToolUse sobre Bash y PowerShell
(`"matcher": "Bash|PowerShell"` en `.claude/settings.json`, desde el 2026-12-17; antes
miraba solo Bash). Ve si el comando ejecuta un script que escribe en `master.db` o en
`masterPlaylists6.xml` y, si `rekordbox.exe` esta corriendo, corta la llamada antes de
que pase nada. Se mira tramo por tramo: un `--dry` en un tramo no habilita al siguiente.

Existe porque el error es silencioso y caro: Rekordbox carga la DB en memoria al
abrir y la vuelca al cerrar, asi que un cambio externo hecho con el programa
abierto se pierde sin dar ningun error. Este proyecto ya perdio una biblioteca
entera por eso.

En el mismo `settings.json` corre `scripts/hooks/guard_onedrive.py` sobre
`Write|Edit|NotebookEdit|Bash|PowerShell`: bloquea cualquier escritura en OneDrive.

La lista de scripts que escriben esta en la constante `ESCRIBEN` del hook;
`ESCRIBE_SOLO_CON` tiene los que escriben recien con un flag (`db_audit.py --aplicar`,
`purgar_borrados.py --si`, `build_arbol.py --escribir`, `tidy_library.py --si`), y
`EXCEPTUADOS` los que escriben sin bloquearse, con el porque (`importar.py`, que cierra
Rekordbox el mismo). Todo script nuevo que toque la DB tiene que sumarse:
`tests/test_guard_rekordbox.py` recorre `scripts/` y falla si aparece uno que escribe y
no esta en ninguna de las listas.

---

## Como se usa esto en la practica

```
/sesion                 arranque, estado y foco
/set                    armar un set (Spotify primero, Rekordbox y pen al cerrar)
/reglas                 discutir el criterio con numeros
/vistas                 regenerar las carpetas
/receta <track>         ingenieria inversa
/boceto                 esqueleto de track para Ableton
```

Para lo demas, pedirselo al `master` y que reparta.
