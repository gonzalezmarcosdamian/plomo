# Navidad · Árbol

> **Al 14/12:** esta hoja es la del 168 v10, que está en Spotify para escuchar. **En Rekordbox y en el pen sigue la v8**, con
> Habana (#4), Kaleidoscope (#8), Nanda (#9, el nudo) y Eureka (#10). En el pen quedan al lado seis listas
> viejas del árbol: `2B · Crossing the Styx`, `3B · Get Down`, `4B · Tangiers` y los puentes `A Better Place > Reborn`,
> `Control > Get Down` y `Shine Tomorrow > Olimpo`. Van a borrarse a mano.

En Rekordbox va en: `0 Fechas / Navidad · Árbol`. La receta está en `data/arboles/navidad.json`
y se rearma con `python scripts/build_arbol.py navidad --escribir`.

Es el 165 y el 168 v10 cruzados. Arrancan igual, terminan igual y en el medio
se puede pasar de uno al otro en los nudos.

```
  0'  1 · TRONCO     Astronauts Nightmares → Simulator Reset → Molicocha
                                    │
 17'          ┌─────────────────────┴─────────────────────┐
       2A · 165 · MAGMA 38'                         2B · 168 · FOGBOWS 29'
       Magma · Roots · Sizer · State of             Fogbows · Love Made Me Do It ·
       Progression · A Better Place ·               Looking For You · Empathy ·
       Motor City · Control                         If I Win
              │                                            │
 ~50'  NUDO 1   Control ────────────────────→ Around the World
                A Better Place ─────────────→ Around the World   (salida temprana)
                Olimpo  ←──────────────────── Around the World
              │                                            │
       3A · 165 · OLIMPO 33'                        3B · 168 · AROUND THE WORLD 30'
       Olimpo · Amnesia · Thrill · Aria ·           Around the World · Blackbirds · Don't Leave Me ·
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

Las ramas A son tu 165 tal como lo depuraste. Las B son el 168 v10: salen de lo que
depuraste del 166 y el 167, más cuatro que ya tocaste (Fogbows, If I Win, Around the World y Blackbirds). El orden
lo armé yo. Cada lista lleva el tema por el que se entra y sus minutos.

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
- Ahora van If I Win (#8), Around the World (#9) y Blackbirds (#10). Falta que los escuches en este lugar. En
  `168 · Opciones` hay cuatro más: 1 y 2 para el #8, 3 para el #9 y 4 para el #10.

## Qué cambia en cada nudo

- **Minuto 17:** 2A sigue el 165, con Magma ("viene volando") y Sizer ("muy
  bien"). 2B sigue el 168, que es más denso: densidad media 14.4 contra 13.1.
- **Minuto 50:** el nudo es Around the World. Se llega desde If I Win, desde Control o desde A Better Place, y de ahí seguís
  con Blackbirds (168) o te vas a Olimpo (165). Después, cada rama sigue su set: 3A va de 122 a 125 BPM, 3B se queda en 123-124.
- **Minuto 90:** 4A es el final de tu 165: Jumbo, tu heroico de peak total, y
  después Nothing Like It Was y Mui, que después de Your Love son los más
  livianos (densidad 10.5 y 9.8). 4B es el final del 168: llega a 126 con Permission y
  cierra con Estimulo. 4A cierra entre 13 y 19 minutos antes.

## Cuánto dura cada camino

| Camino | Temas | Duración |
|---|---|---|
| A · A · A (= el 165) | 20 | 1h48 |
| B · B · B (= el 168) | 20 | 1h51 |
| A · A · B | 24 | 2h09 |
| A · B · A | 21 | 1h58 |
| A · B · B | 22 | 2h00 |
| B · A · A (con Around the World antes de Olimpo) | 19 | 1h47 |
| B · A · B | 23 | 2h07 |
| B · B · A | 19 | 1h49 |
| A · A, atajo Aria → Permission | 18 | 1h35 |
| B · A, atajo Aria → Permission | 17 | 1h33 |
| A Better Place → Around the World | 20 | 1h48 |

## Los puentes

`6 · Puentes` es una carpeta con una lista por puente, que se llama como el
pase: `Control > Around the World`, `A Better Place > Around the World`, `Around the World > Olimpo`, `Aria > Permission`,
`Tangiers > Jumbo`, `Jumbo > Pulente`. Los tres de Around the World se renderizaron el 2026-12-14 y
los otros tres el 2026-12-11; dieron ok los seis. Con la key de Rekordbox los más cómodos
son A Better Place > Around the World y Around the World > Olimpo (un paso); Control > Around the World salta dos.

## Qué no se cruza

Nothing Like It Was y Mui van juntos, pero no con Tangiers ni con Pulente: el
groove salta demasiado (1.9 a 2.7, contra 1.25 de los pros). A 4A desde 4B se
entra por Jumbo, después de Tangiers, que en 4B es el segundo (Pulente, Tangiers).
