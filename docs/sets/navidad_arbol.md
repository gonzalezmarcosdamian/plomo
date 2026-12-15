# NAVIDAD 2026 · Árbol

> **Al 15/12:** esta hoja es la del 168 v13. Está en Spotify, en Rekordbox y en el pen. El pool paralelo (abajo) está solo en Spotify.
> Ese mismo día los sets dejaron de llamarse "After Bibi": ahora todo dice **NAVIDAD 2026**, en Spotify y en Rekordbox. El pen quedó al día esa misma tarde: las 22 listas de Navidad iguales a la compu, tema por tema, y ninguna con el nombre viejo.

En Rekordbox va en: `0 Fechas / NAVIDAD 2026 · Árbol`. La receta está en `data/arboles/navidad.json`
y se rearma con `python scripts/build_arbol.py navidad --escribir`.

Es el 165 y el 168 v13 cruzados. Arrancan igual, terminan igual y en el medio
se puede pasar de uno al otro en los nudos.

```
  0'  1 · TRONCO     Astronauts Nightmares → Simulator Reset → Molicocha
                                    │
 17'          ┌─────────────────────┴─────────────────────┐
       2A · 165 · MAGMA 38'                         2B · 168 · FOGBOWS 29'
       Magma · Roots · Sizer · State of             Fogbows · Love Made Me Do It ·
       Progression · A Better Place ·               Looking For You · Empathy ·
       Motor City · Control                         In The Ocean
              │                                            │
 ~50'  NUDO 1   Control ────────────────────→ TCL
                A Better Place ─────────────→ Impossible  (salida temprana)
                Olimpo  ←──────────────────── Impossible  (salida temprana)
                Olimpo  ←──────────────────── TCL
              │                                            │
       3A · 165 · OLIMPO 33'                        3B · 168 · IMPOSSIBLE 26'
       Olimpo · Amnesia · Thrill · Aria ·           Impossible · Love It ·
                                                    Lasa · TCL ·
       Eterno · Crisopea                            Mesopotamia
              │                                            │
 ~90'  NUDO 2   Jumbo ──────────→ Pulente    (del 165 al 168)
                Tangiers ───────→ Jumbo      (del 168 al 165)
                Aria ───────────→ Permission (atajo desde el 165)
              │                                            │
       4A · 165 · JUMBO 16'                         4B · 168 · PULENTE 38'
       Jumbo · Nothing Like It Was · Mui            Pulente · Metro · Grey Area ·
                                                    Tangiers · Mantra ·
                                                    Permission · Estimulo
              └─────────────────────┬─────────────────────┘
       5 · CIERRE    desde 4B: Through The Clouds → Your Love
                     desde 4A: Mui → Your Love
```

Las ramas A son tu 165 tal como lo depuraste. Las B son el 168 v13: salen de lo que
depuraste del 166 y el 167, más Fogbows e In The Ocean, que aprobaste, cuatro que nunca tuviste en un set (Impossible, Love
It, Lasa y TCL) y los dos de Simon que pediste agregar (Metro y Grey Area). El orden lo armé yo. Cada lista lleva el tema por el que se entra y sus minutos.

Lo que escuchaste y lo que no:

- Escuchaste el 168 v2 hasta Shine Tomorrow (#10) y cambiaste Smooth, Amethyst
  y Giza.
- Los primeros reemplazos (Crossing the Styx, Kromaky y Sonora Stone) los
  sacaste de Spotify, y también Get Down. Después sacaste Levitate
  y Kohannya.
- Pulente pasó antes de Tangiers, para que Mesopotamia no entre a Tangiers
  (el groove saltaba 1.35).
- Los segundos reemplazos (I Wish, Distant Memories y Neuroleptic) tampoco te
  gustaron y salieron.
- En su lugar entraron Habana (#4) y Debri (#8). Debri también lo sacaste, junto con Shine Tomorrow y Reborn.
- Love Made Me Do It pasó antes que Looking For You, como los pusiste en tu última tanda.
- Después cambiaste Habana, Kaleidoscope, Nanda y Eureka.
- Fogbows (#4) quedó aprobado. Nocte, Elevation y Subversion los cambiaste: pediste más color, emoción y brillo,
  siguiendo el final disco de Empathy.
- If I Win, Around the World y Blackbirds mejoraron la energía, pero ya los habías tenido en otros sets y los cambiaste.
- Nobody Knows (#10) quedó aprobado. Feel That Way y Extassy "no estuvieron mal", pero los cambiaste para hacer un puente:
  Nobody Knows es más tecnoso que Empathy.
- In The Ocean (#8) "estuvo muy bien" y quedó aprobado. Movin' On, Nobody Knows, Don't Leave Me y Now Is Just A Dream
  salieron sin veto: están en la lista `168 · Pool · NAVIDAD 2026` de Spotify.
- En su lugar van Impossible (#9), Love It (#10), Lasa (#11) y TCL (#12), buscados en el registro de In The Ocean. TCL es del
  mismo Estiva que la remezcló. Falta que los escuches.
- Metro (#15) y Grey Area (#16) son agregados: pediste verlos ubicados y decidir después si los tocás. Si no los tocás,
  Pulente sigue directo a Tangiers, como antes.
- En `168 · Opciones` hay dos más: 1 en lugar de Love It, y 2 entre TCL y Mesopotamia. Tampoco estuvieron en un set tuyo.
- Love It quedó en 6A en Rekordbox, y Muzpa decía 9B. El audio acompaña más a 9B. Si al mezclarlo con Impossible o Lasa algo
  choca, el reemplazo es Revizor, el 1 de `168 · Opciones`.
- Impossible figura con energía 3.6 en Rekordbox. Es un error del cálculo, no su energía.

## El pool: un 168 paralelo (15/12)

Lo pediste así: "que cada tema del set que voy a tocar en navidad tenga un camino alternativo por el pool, mas progresive".
Está solo en Spotify, en `168 · Pool · NAVIDAD 2026`. Rekordbox y el pen siguen con los 4 de antes.

- **Del 1 al 22 es un set entero** (2h08). El tema N reemplaza al #N del 168: entra desde el tema anterior del 168 y sale al
  siguiente. Podés irte al pool en cualquier lugar y volver al 168 en el próximo, o seguir por el pool.
- **Del 23 al 44**, una segunda opción para cada lugar, del #1 al #22, que también entra y sale por los vecinos del 168.
- **Del 45 al 48**, los que ya estaban: Movin' On (va en el #1), Now Is Just A Dream (#8), Don't Leave Me (#11) y Nobody Knows.
  Nobody Knows no entra limpio desde ningún tema del 168 de ahora.

| # | En el 168 | Camino paralelo (1-22) | Segunda opción (23-44) |
|---|---|---|---|
| 1 | Astronauts Nightmares | Four Candles - Eudaimonia 303 | Berni Turletti - Onix |
| 2 | Simulator Reset | Ruben Karapetyan - Monteverde | Zehv - Are We Dreaming |
| 3 | Molicocha | Gai Barone - Daedalu | Golan Zocher - Sayonara (Paul Deep Remix) |
| 4 | Fogbows | Simos Tagias - Illusions of Me | Christian Smith - Passion (Lean Robotti Extended Remix) |
| 5 | Love Made Me Do It | Andrés Moris - Evolver | Monuloku - Floor Control (Yohai Mor Remix) |
| 6 | Looking For You | FAERO - Symmetry | Simon Vuarambon - Quiral |
| 7 | Empathy | Lean Robotti - Mercurio | Ignacio Salgado - Zuma |
| 8 | In The Ocean | Death on the Balcony - Quiet Storm (Martin Fredes & Matthew Sona Remix) | Aubrey Fry - Begone (Nick Stoynoff Remix) |
| 9 | Impossible | John Cosani - Vulgare | Jamie Stevens - Zero Dark |
| 10 | Love It | Budakid - Lovin' Sun (Guy J Remix) | UCCELLI - The Soul Flows (Michael A Remix) |
| 11 | Lasa | Max Wexem - Jumper | HAFT - Ascendance |
| 12 | TCL | Jerome Isma-Ae - Baharat (GMJ & Matter Remix) | Callecat - The Balance Of Being (Simos Tagias Remix) |
| 13 | Mesopotamia | Eelke Kleijn - 8 Bit Era (Nick Warren & Nicolas Rada Extended Remix) | John Cosani - Donga |
| 14 | Pulente | Nico Sparvieri - Bionik | Cristoph - The Sound |
| 15 | Metro | Redspace - Phantom Sun (Sebastian Valencia Extended Mix) | HAUMS - The Hermit |
| 16 | Grey Area | Elliot Moriarty - Only Time | Ruben Karapetyan - Cycling Through Amsterdam (HAFT Remix) |
| 17 | Tangiers | Amtrac - Just (Patrice Baumel Remix) | Maze 28 - Iguana |
| 18 | Mantra | Kamilo Sanclemente - Our Last Day | Paul Ikky - Becoming |
| 19 | Permission | Mike Rish - GT (Kasper Koman Remix) | Luke Hunter - Dive On (Jerome Isma-Ae Extended Remix) |
| 20 | Estimulo | Stas Underhill - Avalanche | Dilby - Can You Flow |
| 21 | Through The Clouds | Dosem - Levitize | Nico Sparvieri - Inertia |
| 22 | Your Love | Omid 16B - Escape (Driving To Heaven) (Guy J Remix) | Kasper Koman - Biome (Mike Rish Remix) |

- "Más progressive" lo medí así: el 168 tiene 17% de su energía en medios y brillo, y lo que tocan Cattaneo, Guy J, Nick Warren,
  Digweed y Sasha tiene 14%. Elegí temas con menos medios que el que reemplazan y, primero, lo que tocaron ellos. Es mi lectura:
  si al escucharlos no es lo que pediste, decime para qué lado.
- Ninguno estuvo en el 165 al 169, ni en versiones viejas. 38 de los 44 nunca estuvieron en un set tuyo. Los otros: Quiet Storm
  (106 y 162), Only Time (144), Our Last Day (156), GT y Quiral (161), y Phantom Sun en otra versión (64).
- Se renderizaron el camino entero y cada cruce con el 168: 110 pases, todos bien. Dos segundas opciones fallaron y se cambiaron
  (Cromo por Donga en el #13, Turn Up The Juice por Inertia en el #21).
- Energía sin dato confiable en Eudaimonia (#1), Evolver (#5), Floor Control (#5 B) y Escape (#22): el cálculo da menos de 4.

## Qué cambia en cada nudo

- **Minuto 17:** 2A sigue el 165, con Magma ("viene volando") y Sizer ("muy
  bien"). 2B sigue el 168, que es más denso: densidad media 14.4 contra 13.1.
- **Minuto 50:** el nudo es el tramo de Impossible a TCL. Del 168 salís a Olimpo desde Impossible, apenas entra, o desde TCL, tres temas
  después. Del 165 entrás a Impossible desde A Better Place, o a TCL desde Control. Después, cada rama sigue su set: 3A va de 122 a 125 BPM, 3B se queda en 123-124.
- **Minuto 90:** 4A es el final de tu 165: Jumbo, tu heroico de peak total, y
  después Nothing Like It Was y Mui, que después de Your Love son los más
  livianos (densidad 10.5 y 9.8). 4B es el final del 168: llega a 126 con Permission y
  cierra con Estimulo. Si venís por 3A, 4A cierra
  media hora antes que 4B; si venís por 3B y pasás por Tangiers, las dos terminan casi a la misma hora.

## Cuánto dura cada camino

Metro y Grey Area suman 11 minutos a los que pasan por 4B.

| Camino | Temas | Duración |
|---|---|---|
| A · A · A (= el 165) | 20 | 1h48 |
| B · B · B (= el 168) | 22 | 1h57 |
| A · A · B | 26 | 2h20 |
| A · B · A (entra por TCL) | 20 | 1h49 |
| A · B · B (entra por TCL) | 21 | 1h51 |
| B · A · A (con Impossible antes de Olimpo) | 19 | 1h44 |
| B · A · A tarde (de Impossible a TCL y Olimpo) | 22 | 1h59 |
| B · A · B | 25 | 2h16 |
| B · B · A | 21 | 1h56 |
| A · A, atajo Aria → Permission | 18 | 1h35 |
| B · A, atajo Aria → Permission | 17 | 1h31 |
| A Better Place → Impossible | 22 | 1h55 |

## Los puentes

`6 · Puentes` es una carpeta con una lista por puente, que se llama como el
pase: `A Better Place > Impossible`, `Control > TCL`, `Impossible > Olimpo`, `TCL > Olimpo`, `Aria > Permission`,
`Tangiers > Jumbo`, `Jumbo > Pulente`. Los cuatro primeros se renderizaron el 2026-12-14 y
los otros tres el 2026-12-11; dieron ok los siete. De los dos que van a Olimpo, TCL es el más parejo: los dos están en 7A.
Impossible y TCL tienen el bombo más cargado que Olimpo (1.41 y 1.31 de groove, contra 1.25 de los pros).

## Qué no se cruza

Nothing Like It Was y Mui van juntos, pero no con Tangiers ni con Pulente: el
groove salta demasiado (1.9 a 2.7, contra 1.25 de los pros). A 4A desde 4B se
entra por Jumbo, después de Tangiers, que en 4B es el cuarto (Pulente, Metro, Grey Area,
Tangiers).
