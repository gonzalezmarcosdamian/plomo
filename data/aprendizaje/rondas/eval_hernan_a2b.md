# Lente Hernán sobre a2b (arreglo_calco_v2), 2026-11-28

Pedido del DJ, textual: "el kick es muy brusco, necesito mas volador, usar los agentes dj para evaluar".
No escuché nada: todo sale de medir. Los scripts quedaron en el scratchpad (kick.py, curva.py, bombeo.py), no en el repo.

## Referencias
- **Nicolas Viana - Coral (Extended Mix)**, 122. La tocó Hernán en el b2b con Nick Warren en Loveland (2025-08-10).
- **Guy Mantzur, Khen - Shine Tomorrow**, 123. La tocó en el all night long de Denver (2024-11-30).
- **Tali Muss - Interlocutor (Kebin Van Reeken Remix)**, 122. Es la fuente del calco. Esta remezcla no aparece en sus 10 sets; de KVR tocó "Sax Talk" en Sunsetstrip día 1 (2026-04-11).

Ventanas de 16 compases: el drop de a2b (c88), el drop de IL (268.5 s), Coral desde 251.8 s y Shine desde 343.4 s. El bombo se midió en la mezcla; a2b e IL también en el stem de batería (IL con Demucs).

## Tabla
| Dimensión (medido) | Coral / Shine / IL | a2b | Qué cambiar |
|---|---|---|---|
| Ataque: nivel a 2 ms del inicio, contra el pico | -2.1 / -13.0 / -8.5 dB | -2.5 (stem -3.1) | Ablandar: -7 dB o menos a 2 ms |
| Ataque: de -20 dB al pico | 10 / 37 / 30 ms | 11 ms | Llevarlo a 25-35 ms |
| Caída del grave (40-150 Hz) a -10 y a -20 dB | 125-147 / 91-121 / 182-354 ms | 178-258 ms | Acortar la cola: -20 dB en unos 150 ms |
| Sub contra cuerpo (stems de batería) | IL -16.2 dB | -9.5 dB | Menos sub en el bombo |
| Click contra cuerpo (mezcla, intro) | -10.0 / -13.9 / -17.6 dB | -26.4 dB | No le falta click: le sobra opacidad (el shelf de -7 dB) |
| Bombo sobre la mezcla (drop) | +3.8 / +4.1 / +3.0 dB | +1.9 dB | No subirlo: el nivel no es el problema |
| Golpe sobre los 100 ms previos (drop) | 8.1 / 9.1 / 8.8 dB | 4.9 dB | Ídem |
| Intro, grave y total contra el p95 | -10.9 y -5.8 / -0.5 y -1.2 / -8.2 y -7.3 | 0.0 y -0.8 | Intro con el grave a unos -8 dB |
| Agudos (>4 kHz) en la intro | -0.0 / -6.2 que abre en 48 c / -4.8 | -0.1 | Rampa de agudos y de ancho |
| Ancho M/S en la intro | 0.38 / 0.08 que llega a 0.28 / 0.36 | 0.17 plano | Que abra a lo largo de la intro |
| Caídas de nivel en el tema | 3 / 3 / 3, de -5 a -10 dB | 1 | Que respire cada 16-32 c |
| Nivel total del breakdown | -6.3 / -2.5 a -6 / -7 a -9.7 dB | -2.1 a -3.7 dB | Más hondo: -6 dB o menos |
| Ancho en el breakdown | 0.51 / 0.28-0.39 / 0.75-0.87 | 0.45-0.55 | Hacia 0.7 |
| Aire (>8 kHz) en el drop | -17.2 / -16.6 / -18.3 dB | -20.3 dB | Sumar 2-3 dB |
| Ancho >1 kHz en el drop | 0.61 / 0.48 / 0.78 | 0.84 | Ya es el más ancho: no tocar |
| Subida de filtro más larga (centroide) | 13 / 11 / 30 c | 14 c | Abrir el breakdown en 24-30 c |
| Bombeo de medios tras el bombo (mezcla) | -2.9 / -3.2 / -11.4 dB | -3.5 dB; el stem melódico, 0.0 | Que respiren los pads, no el master |
| Duración | 417 / 455 / 460 s (212-233 c) | 252 s (128 c) | Hernán toca versiones extendidas |

## Qué es "brusco", según lo medido
**El nivel no es.** El bombo de a2b sobresale menos que en los tres temas de referencia: +1.9 dB sobre la mezcla contra +3.0 a +4.1, y un golpe de 4.9 dB contra 8.1 a 9.1.

**El click tampoco.** Tiene menos agudo que todos: -26 dB contra -10 a -18.

Hay tres cosas que sí lo separan:
1. **El ataque.** Llega a 2.5 dB del pico en 2 ms y al pico en 11 ms. Shine e IL tardan 30-37 ms y a los 2 ms están 8 a 13 dB abajo. Coral es la excepción: tiene un ataque rápido como el de a2b (2 de 3).
2. **La cola de grave.** Tarda 250 ms en caer 20 dB, la mitad del pulso de 492 ms. En Coral y Shine son 121-147 ms. IL también es larga, y de ahí viene el calco.
3. **Cómo entra en las secciones.** Bombo y bajo están al máximo desde el compás 0: los compases 0-48 quedan todos a menos de 1 dB del pico. Coral e IL arrancan con el grave 8 a 11 dB abajo. Shine arranca con el bombo pero con los agudos 6 dB abajo y el ancho en 0.08, y los abre en 48 compases.

**Interpretado:** es un bombo opaco, que entra al instante y deja una cola larga de sub, puesto al frente desde el segundo 0. Eso se oye como un pisotón y no como un pulso que empuja.

## Volador, en sus temas
**Medido:**
- **La paciencia está en los agudos y en el ancho, no en el bombo.** En Shine los agudos pasan de -6.2 a -1.9 en 64 compases y el ancho de 0.08 a 0.28.
- **El tema respira.** Cada referencia tiene 3 caídas de -5 a -10 dB; a2b tiene una sola.
- **Los breakdowns son más hondos.** Bajan de -6 a -10 dB, y los de IL son mucho más anchos (0.75-0.87).
- **Hay más aire arriba de 8 kHz,** entre 2 y 3.7 dB más.

**Lo que a2b ya tiene:** el ancho arriba de 1 kHz en el drop es el mayor de los cuatro (0.84). Ahí no hay que tocar.

**Interpretado:** el breakdown de a2b es una pared. Está solo 3 dB abajo del drop y se oscurece durante 32 compases: el centroide va de 5066 a 1885 Hz. Después abre todo en 8 (de 2597 a 6405). IL abre durante 30.

## Curva por secciones
Nivel total contra el p95, y entre paréntesis el grave:

| Sección | Compases | Total | Grave |
|---|---|---|---|
| intro | 16 | -0.8 | 0.0 |
| groove | 16 | 0 | 0 |
| pleno | 12 | -0.1 | -0.1 |
| bajón | 4 | -1.0 | -0.4 |
| breakdown | 38 | -2 a -3.7 | -10 a -15 |
| agujero + pickup | 2 | | |
| drop | 32 | -0.1 a -0.4 | -0.1 a -0.6 |
| salida | 8 | -0.8 | 0.0 |

Del drop no se mide un salto en el total: es solo grave, +13 dB en el c87 a 88.

**Medido:** el 37% del tema (48 compases) es una meseta al máximo antes de que pase algo. El breakdown dura el 30% del tema.

**Interpretado:** él pide "patience and dynamics", y a2b tiene lo contrario. Empieza en el techo, después hace un solo valle, y ese valle es poco hondo en nivel. Sus temas suben en escalones de 16-32 compases y respiran tres veces.

**Medido, por la forma en que mezcla:**
- Cambia de tema cada 4.7-5.4 min en club, y las tres referencias duran 7-7.7 min.
- Con 16 compases de intro al máximo (31 s), a2b no deja dónde mezclar: el bajo se sumaría entero al del tema anterior.

## 3 cambios para la próxima iteración, en orden
1. **Bombo: ataque y cola, no nivel.** Lo pide el ataque de Shine e IL (2 de 3). Metas:
   - a 2 ms del inicio, de -2.5 a -7 dB o menos;
   - del inicio al pico, de 11 a 25-35 ms;
   - caída del grave a -20 dB, de 255 a ~150 ms (Coral 147, Shine 121);
   - sub contra cuerpo en el stem, de -9.5 a ~-14 dB.

   El bombo sobre la mezcla tiene que quedar entre +2 y +4 dB, así que **no subirlo**. Sacar o abrir el shelf de -7 dB arriba de 1.2 kHz es secundario y la confianza es baja: el click de las mezclas también trae hats.
2. **Intro con paciencia.** Lo piden Coral e IL en el grave y Shine en los agudos y el ancho. Metas:
   - intro con el grave a unos -8 dB y el total entre -5 y -7;
   - el primer compás con el grave a -3 dB, del 0 al 16 o más;
   - los agudos, de una rampa de 0 compases a una de 32 o más;
   - el ancho de la intro, de 0.17 plano a abrir hasta ~0.3.

   Si el tema es para tocar en un set, alargarlo a 6 min o más, con 32 compases de intro.
3. **Que el breakdown respire y vuele.** Lo piden las caídas de -6 a -10 dB y el ancho de IL. Metas:
   - nivel total del breakdown, de -3 a -6 dB o menos;
   - ancho, de 0.5 a ~0.7;
   - la apertura del filtro, de 14 compases de subida a 24-30 (IL 30);
   - aire arriba de 8 kHz en el drop, de -20.3 a ~-17.5;
   - que el stem melódico bombee con el bombo, de 0.0 a -3 a -6 dB (Coral y Shine están en -3 a -6 en la mezcla).

   Ojo: del breakdown el DJ no dijo nada, ni a favor ni en contra (escuchas.json). Esto es la lente de Hernán, no una corrección suya.

## Límites
- Solo 3 temas de referencia, y uno de ellos (IL) no está en sus sets.
- El ataque mide la envolvente de banda ancha alineada con el pico del grave.
- En las mezclas, el click y el sub incluyen hats y bajo, así que solo es comparable de stem a stem: a2b contra la batería de IL.
- Ninguna medida reemplaza escucharlo. Sigue siendo un punto a escuchar.
