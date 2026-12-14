# Navidad · Árbol

> **Al 14/12:** esta hoja es la del 168 v11, que está en Spotify para escuchar. **En Rekordbox y en el pen sigue la v8**, con
> Habana (#4), Kaleidoscope (#8), Nanda (#9, el nudo) y Eureka (#10). En el pen quedan al lado seis listas
> viejas del árbol: `2B · Crossing the Styx`, `3B · Get Down`, `4B · Tangiers` y los puentes `A Better Place > Reborn`,
> `Control > Get Down` y `Shine Tomorrow > Olimpo`. Van a borrarse a mano.

En Rekordbox va en: `0 Fechas / Navidad · Árbol`. La receta está en `data/arboles/navidad.json`
y se rearma con `python scripts/build_arbol.py navidad --escribir`.

Es el 165 y el 168 v11 cruzados. Arrancan igual, terminan igual y en el medio
se puede pasar de uno al otro en los nudos.

```
  0'  1 · TRONCO     Astronauts Nightmares → Simulator Reset → Molicocha
                                    │
 17'          ┌─────────────────────┴─────────────────────┐
       2A · 165 · MAGMA 38'                         2B · 168 · FOGBOWS 27'
       Magma · Roots · Sizer · State of             Fogbows · Love Made Me Do It ·
       Progression · A Better Place ·               Looking For You · Empathy ·
       Motor City · Control                         Feel That Way
              │                                            │
 ~50'  NUDO 1   Control ────────────────────→ Extassy
                A Better Place ─────────────→ Extassy   (salida temprana)
                Olimpo  ←──────────────────── Extassy
              │                                            │
       3A · 165 · OLIMPO 33'                        3B · 168 · EXTASSY 31'
       Olimpo · Amnesia · Thrill · Aria ·           Extassy · Nobody Knows · Don't Leave Me ·
       Eterno · Crisopea                            Now Is Just A Dream · Mesopotamia
              │                                            │
 ~90'  NUDO 2   Jumbo ──────────→ Pulente    (del 165 al 168)
                Tangiers ───────→ Jumbo      (del 168 al 165)
                Aria ───────────→ Permission (atajo desde el 165)
              │                                            │
       4A · 165 · JUMBO 16'                         4B · 168 · PULENTE 26'
       Jumbo · Nothing Like It Was · Mui            Pulente · Tangiers · Mantra ·
                                                    Permission · Estimulo
              └─────────────────────┬─────────────────────┘
       5 · CIERRE    desde 4B: Through The Clouds → Your Love
                     desde 4A: Mui → Your Love
```

Las ramas A son tu 165 tal como lo depuraste. Las B son el 168 v11: salen de lo que
depuraste del 166 y el 167, más Fogbows, que aprobaste, y tres que nunca tuviste en un set (Feel That Way, Extassy y
Nobody Knows). El orden lo armé yo. Cada lista lleva el tema por el que se entra y sus minutos.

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
- Ahora van Feel That Way (#8), Extassy (#9) y Nobody Knows (#10). Falta que los escuches, y faltan importar a Rekordbox.
  En `168 · Opciones` hay dos pares más para el #8 y el #9: 1 y 2, o 3 y 4. Tampoco estuvieron en un set tuyo.

## Qué cambia en cada nudo

- **Minuto 17:** 2A sigue el 165, con Magma ("viene volando") y Sizer ("muy
  bien"). 2B sigue el 168, que es más denso: densidad media 14.4 contra 13.1.
- **Minuto 50:** el nudo es Extassy. Se llega desde Feel That Way, desde Control o desde A Better Place, y de ahí seguís
  con Nobody Knows (168) o te vas a Olimpo (165). Después, cada rama sigue su set: 3A va de 122 a 125 BPM, 3B se queda en 123-124.
- **Minuto 90:** 4A es el final de tu 165: Jumbo, tu heroico de peak total, y
  después Nothing Like It Was y Mui, que después de Your Love son los más
  livianos (densidad 10.5 y 9.8). 4B es el final del 168: llega a 126 con Permission y
  cierra con Estimulo. 4A cierra entre 13 y 19 minutos antes.

## Cuánto dura cada camino

Los caminos que pasan por 2B o 3B son aproximados hasta que los tres temas nuevos estén en Rekordbox.

| Camino | Temas | Duración |
|---|---|---|
| A · A · A (= el 165) | 20 | 1h48 |
| B · B · B (= el 168) | 20 | 1h50 |
| A · A · B | 24 | 2h09 |
| A · B · A | 21 | 1h59 |
| A · B · B | 22 | 2h01 |
| B · A · A (con Extassy antes de Olimpo) | 19 | 1h46 |
| B · A · B | 23 | 2h06 |
| B · B · A | 19 | 1h48 |
| A · A, atajo Aria → Permission | 18 | 1h35 |
| B · A, atajo Aria → Permission | 17 | 1h32 |
| A Better Place → Extassy | 20 | 1h49 |

## Los puentes

`6 · Puentes` es una carpeta con una lista por puente, que se llama como el
pase: `Control > Extassy`, `A Better Place > Extassy`, `Extassy > Olimpo`, `Aria > Permission`,
`Tangiers > Jumbo`, `Jumbo > Pulente`. Los tres de Extassy se renderizaron el 2026-12-14 y
los otros tres el 2026-12-11; dieron ok cinco. En Control > Extassy los golpes caen justos, pero el volumen quedó sin medir. Con la key de Muzpa (7A; falta
la de Rekordbox) el más cómodo es Extassy > Olimpo (los dos 7A); Control > Extassy es un paso y A Better Place > Extassy, dos.

## Qué no se cruza

Nothing Like It Was y Mui van juntos, pero no con Tangiers ni con Pulente: el
groove salta demasiado (1.9 a 2.7, contra 1.25 de los pros). A 4A desde 4B se
entra por Jumbo, después de Tangiers, que en 4B es el segundo (Pulente, Tangiers).
