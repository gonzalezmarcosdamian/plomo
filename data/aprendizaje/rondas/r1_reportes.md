# Ronda 1 — lo que devolvio cada agente

Condensado de los reportes finales (los numeros son los de cada agente). Se completa
a medida que cierran.

## Lo que paso con el instrumento durante la ronda

- **Control positivo (orquestador, a mitad de ronda):** el drop real contra sus
  compases 153-168 da distancia **0.66**, 7 de 31 fuera: nivel melod vs bat, bajo
  suena, sidechain bajo, sidechain melodico, bajo ataques, cresta espectral
  melodico, centroide melodico. Se aviso a los cinco por mensaje.
- **No determinismo (productor):** con Ghost Pad dos renders de la misma receta
  difieren -16.5 dB contra una senal de -18.5 (Deep End ~33 dB abajo; samples bit a
  bit iguales). "melodia ataques" dio 2.80 / 5.07 / 5.13 / 1.80 en cuatro renders.
  Demucs corre con `--shifts 1` (corrimiento aleatorio). Retrigger de osciladores no
  lo arregla.
- **Ventana de la referencia (productor):** `separar` cachea por `int(desde)` y
  recorta con `min(desde, 10)`: el real se media desde 268.1 (0.448 s antes) y 35.74 s
  (calculado a 121 BPM), contra 31.48 s del render. Entraba el arranque de la capa
  que crece en el 144-152.
- **Un SyntaxError de ~1 minuto en comparar_calco** al agregar opciones a mitad de
  ronda (orquestador). Se aviso a todos.

## productor — 267k tokens, 68 herramientas, 35.5 min

- Inventario de 13 capas del drop real (tabla en su reporte): faltaban en v0 la
  percusion en la "a" (semicorcheas 3/7/11/15, lo mas fuerte en 300 Hz-6 kHz), hats
  estereo decorrelados (coherencia L-R 0.10 contra 0.89-0.95), ambiente de bateria
  entre golpes, armonicos del bajo (1-3 kHz +28.7 dB en el real), una capa en Re
  mayor que entra en el 144 y sube a Re5/La5 en el 152 con filtro que abre, y aire
  de fondo estable. `vocals` en el drop es fuga de Demucs; la voz/fx vive en el
  agujero 134-136. No hay risers adentro del drop.
- Sobraba en v0: pad 10 dB arriba y sin respirar; +5.6 a +8.7 dB en 250-400 Hz del
  bombo y clap 909.
- E001 `textura` (cama de aire -22 dB bajo los hats): mixta; deja el piso de agudo
  -23.3 contra -22.0 del real, la distancia no lo ve. **Combinar.**
- E003 `lavado` de entrada: refutada por su criterio pre-registrado (Demucs lo
  mando 97% a drums; el real lo lee como other). **No combinar.**
- Le falto en su definicion: dueño y nivel de las capas de produccion, ruido de
  medicion (re-render sin cambios antes de leer), seleccion ADITIVA de capas que se
  suman (barrido.py sirve para reemplazos), inventario por stem como metodo. Siete
  secciones de `productor.md` quedaron viejas con el estudio (lista en su reporte:
  frontmatter, limites OSC, Trial, "lo que falta" 1-2, Perfil -> receta,
  probar_instrumentos -> barrido, render --solo -> estudio --solo, Demucs y camas).
- Pidio: `scripts/inventario.py` a partir de sus scripts; dimension "piso agudo" en
  comparar_calco; pitch bend en `_mensajes`; pre-roll en el motor.
- Scripts en scratch: inventario, detalle, piso, tonal, crece, impacto, lavado_ref,
  elegir_cama, final_cama, elegir_lavado, ajustar_lavado2, determinismo.

## bateria — 305k tokens, 119 herramientas, 47.4 min

- Tres ramas encadenadas, todas bajaron: **1.580 -> 1.503 -> 1.292 -> 1.252**; solo
  sus 9 dimensiones 1.27 -> 0.42. 14 de 15 predicciones.
- a: samples estereo + ancho M/S por pieza + acentos y feel medidos -> ancho agudos
  0.22 -> 0.93 (real 0.89). Rompio de paso: clap +1.3, cresta bateria -1.0 (el
  limitador paso de -2.85 a -4.83 dB), sidechain melodico -1.1.
- b: kick Rerubbed Punch (51.8 Hz) + shelf -7 dB arriba de 1.2 kHz -> cresta
  espectral 25.1 -> 19.8. Fallo balance tonal: faltan 157-198 Hz, que en el real son
  del BAJO (centroide 109 contra 197), no del bombo.
- c: percusion afinada C#5 en los pasos 6 y 14 (lo que copiar_tema leyo como clap).
- Avisos de interaccion: con el kick nuevo el "sidechain bajo" medido pasa de -25 a
  -35 dB sin tocar el bajo (Demucs asigna al bombo el grave bajo su cola); el ancho
  2.2 del clap sube picos laterales y hace trabajar ~2 dB mas al limitador; con el
  pad 10 dB arriba Demucs le saca 1-2 kHz a la bateria.
- Le falto en su definicion: esta escrita para Live (Drum Rack, render.py --solo);
  nada sobre estereo por pieza; la tabla de humanizacion contradicha (hats -5 ms y
  clap -1.5 ms ADELANTE, no +5/+10 atras; los ~9 ms de Live no existen en el
  estudio); "abierto en 1 y 3" es estilo, no medida; como leer "clap x compas" (cuenta
  bombo + clap + percusion media); medidas de sonido del bombo; filtrar el barrido
  por forma de envolvente y ancho antes del espectro.
- Scripts en scratch: perfil (por paso con S/M por banda), eval_bat, feel, caida2,
  sub_dist, rama_bc.

## armonia — 3 ramas, ~10 de 24 predicciones (42%)

- El stem `other` no es D mayor: es **D5 abierto con octavas** (parciales impares de
  73.3 Hz = D2). La "F#" esta en 183.0 / 366.1 Hz, -18 cents: el 5to armonico de D,
  no la F# temperada (185/370). Rekordbox (10B) y copiar_tema dijeron "D mayor" por
  ese armonico. El Eb3 es fuga del Eb de paso del bajo. C y G en los compases 9-16
  son una figura melodica (del musico).
- **Respira:** golpes en el 1.5 y el 3.5 de ~1.5 pulsos, hueco de -20 a -23 dB en
  las semicorcheas 4-5 y 12-13, tambien en el 153-168. Timbre que se mueve: centroide
  3225 -> 1753 Hz, desde el compas 8 130-300 Hz +15 dB y 300-1200 Hz +20 (un
  pasaaltos que baja).
- a (Melon por barrido, golpes con hueco, pasaaltos automatizado 1200 -> 100 Hz,
  -13 dB): 1.580 -> 1.793. nivel melod vs bat -7.5 -> **-18.0** (real -17.9). Lo
  demas se rompio porque **`traducir` leyo 76.95 BPM** (conto 10 compases e inflo
  todos los conteos x1.6): Demucs mando el golpe con hueco a drums y el beat tracker
  sobre ese stem dio 80.75. En las otras ramas da 123.05.
- b (bordes blandos): 1.774, refutada por su criterio. No son los bordes.
- c (ablacion: mismos golpes, legato 2.0 pulsos): **1.564**, la mejor de armonia.
- Diagnostico aparte con tempo forzado a 130 de arranque: a 1.623 / b 1.609, igual
  peor que v0: aun con la grilla bien el golpe con hueco se reparte entre other y
  drums.
- **Defecto de instrumento:** `traducir` estima el tempo a ciegas y pliega a
  100-145; tiene que usar el bpm de la receta o avisar si se desvia > 3%.
- Coordinar con musico: su `stab` y el pad modelan la misma capa; entra uno solo. Su
  F# temperada es una nota que el real no toca.
- Le falto en su definicion: "sin huecos, 100%" vale para atmosfera, no para la capa
  armonica de un drop (real 87%); los golpes son de ~1.5 pulsos, no 0.55; procedimiento
  para separar tercera de armonico (cents); D5 con octavas como opcion del genero; la
  tabla de color de color_melodico.py no es comparable con el centroide de
  comparar_calco (empuja a patches oscuros); medir por el mismo camino (Demucs) y
  chequear el bpm de traducir antes de leer conteos; Melon tampoco es determinista.
- **El scratchpad es compartido: otro agente le piso `picos.py`.**

## musico — 3 ramas, 9 de 10 predicciones

- **El drop no tiene gancho, lead ni chop.** vocals.wav -67.3 dB RMS (vacio). 16
  ataques en 16 compases: las reentradas despues del hueco (pasos 6 y 14), no notas.
  Alturas D 1.00, A 0.88, F# 0.61 en los 22 compases; similitud de croma 0.85 a 1
  compas, 0.63 a 8: figura de un compas que no cambia; el desarrollo esta en filtro y
  nivel (other contra drums -28 dB en 1-7, -13 en el 16, -8.4 en 17-22).
- Capa media D3/A2 entra en el compas 8 tiempo 3 y se abre (+16 dB en 150-600 Hz).
- El 2.80 de "melodia ataques" de v0 es Demucs contando las recuperaciones del
  sidechain del pad como ataques (45 de 45 en pasos 2/6/10/14).
- Proxy de forma propio (correlacion con el perfil por semicorchea del real, 3 bandas x
  2 mitades): pad v0 0.51, acorde con hueco 0.69, acorde + capa media 0.73, gancho -0.05.
- a (`stab` Plucks/Lighter con hueco + `rodado` Oberheim Dreams que entra en el 8):
  1.580 -> 1.525, 4/4. b (ancho 0.45): 1.367, pero la ganancia vino del stem de BAJO:
  Demucs mando la capa angosta al bajo y tapo un bajo oscuro. c (falsacion: gancho en
  vez del acorde): 1.503, **la distancia no ve que sobra un gancho**.
- Recomienda combinar el `stab` de b con el `rodado` de a (sin ancho).
- Bugs: note-off y note-on de la misma altura en el mismo instante matan la nota nueva
  (un golpe perdido cada 16 compases); `separar` cachea por `int(desde)`.
- Pregunta abierta: bajo y bateria entran 2 tiempos antes de 268.548 y la capa nueva
  entra 8 compases despues de ese punto: el 1 real podria estar en ~267.57.
- Le falto en su definicion: medir si la referencia tiene gancho antes de escribir
  uno; "la capa que sostiene entra primero y no se va" tiene que decir QUIEN sostiene
  (aca bajo 94% y aire 97%, no lo melodico); la "apertura" (filtro/nivel) como tecnica
  de desarrollo; herramientas del estudio; "melodia ataques" es ruido; una capa no se
  juzga sobre una base con el melodico 10 dB arriba; Demucs asigna stem por ancho y
  registro.

## Choque de la ronda: el golpe de los pasos 6 y 14

Tres agentes lo construyeron: bateria (`perc` C#5, ~555 Hz, en el stem drums),
armonia (pad D5 con golpes en 1.5/3.5) y musico (`stab` con hueco). Demucs reparte
el golpe real entre other y drums (armonia), asi que puede ser UN evento visto desde
dos stems. Se resuelve por ablacion en la combinacion, no eligiendo a ojo.

## bajo — 3 ramas, 9 de 18 predicciones (6/6 en sonido, 3/12 en el camino de medicion)

- **La nota es D1 (26), no D2**: parciales 73 Hz 0 dB, 37 -7, 110 -6, 147 -6, 182 -11,
  220 -12 (110 y 182 no existen si fuera D2). Suena "en D2" porque manda el 2do
  armonico. La base transponia +12 con un sub casi senoidal y perdia 110-400 Hz.
- **El Eb no existe**: pyin da D1 al 100% en los pasos 3-7; en el golpe del bombo hay
  una caida de altura en el ataque (energia en 55 y 48 Hz que no son armonicos de D).
- Celula: ostinato de medio compas identico los 16 compases; una nota por medio
  compas que arranca en la 2da semicorchea despues del bombo del 1 y del 3, dura ~1.8
  pulsos y cruza sostenida el bombo del 2 y del 4 (ahi el sub cae 13-18 dB).
- a (E004, Basses/Theme en D1 fijo, mismo MIDI, ganancia 0): **1.580 -> 1.206, 6/6**.
  Centroide 107 -> 184 (real 197), cresta espectral 27.9 -> 21.5 (21.9), ancho medios
  0.06 -> 0.41 (0.34), cresta 9.85 -> 13.9 (14.8), nivel vs bat -4.31 (-4.21). El ancho
  sale del FX A1 del patch (delay 4 ms modulado, corte 176 Hz: chorus solo en medios).
- b (la linea transcripta en notas largas, sidechain 8 dB/300 ms): 1.434. bajo suena
  0.58 -> 0.82 pero se rompio el timbre. c (filtro abierto): 1.355, refutada:
  **Demucs escucha una sierra con chorus SOSTENIDA como sinte, no como bajo** (13.5 dB
  menos en 400-1200 Hz en el stem bass, +30 dB de grave a other).
- En nuestros renders Demucs hace el pump 9-12 dB mas hondo que el stem del motor
  (-13.5 en el motor, -22.1 medido).
- Siguiente: dos capas (sub senoidal mono en D2 sostenido + Theme en D1 con ataques
  y pasaaltos 150 Hz); la caida de altura del ataque (pedalboard rechaza floats en
  parametros de Surge que exponen texto: usar raw_value; alternativa nota de gracia +
  portamento 0.468); remedir con el kick de bateria_b antes de combinar.
- Trampas: pedalboard muestra los valores de fabrica, no los del patch cargado (leer el
  XML del .fxp); el unisono de Surge no es determinista (±1.4 dB de sidechain sin
  Demucs); los FX internos del patch pueden ser el efecto que importa.
- Le falto en su definicion: modo calco (octava por serie armonica, celula por
  envolventes de banda alineadas al bombo); "doblar la octava arriba" invita a
  transponer; articulacion: notas largas piden un sonido que siga siendo bajo
  sostenido; "frase de 4 con anclas" es estilo de una parte del repertorio; el caso
  "0% en el pulso, sostenido bajo el 2 y el 4"; sub mono abajo de ~150-180 Hz y chorus
  arriba; predecir a traves de Demucs, no del stem del motor.
