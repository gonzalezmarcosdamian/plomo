# Navidad · Árbol

En Rekordbox: `0 Fechas / Navidad · Árbol`. La receta está en `data/arboles/navidad.json`
y se rearma con `python scripts/build_arbol.py navidad --escribir`.

Es el 165 y el 168 v5 cruzados. Arrancan igual, terminan igual y en el medio
se puede pasar de uno al otro en los nudos.

```
  0'  1 · TRONCO     Astronauts Nightmares → Simulator Reset → Molicocha
                                    │
 17'          ┌─────────────────────┴─────────────────────┐
       2A · 165 · MAGMA 38'                         2B · 168 · I WISH 41'
       Magma · Roots · Sizer · State of             I Wish · Looking For You ·
       Progression · A Better Place ·               Love Made Me Do It · Empathy ·
       Motor City · Control                         Distant Memories · Neuroleptic ·
                                                    Shine Tomorrow
              │                                            │
 ~55'  NUDO 1   Control ────────────────────→ Reborn
                Olimpo  ←──────────────────── Shine Tomorrow
                A Better Place ─────────────→ Reborn   (salida temprana)
              │                                            │
       3A · 165 · OLIMPO 33'                        3B · 168 · REBORN 23'
       Olimpo · Amnesia · Thrill · Aria ·           Reborn · Don't Leave Me ·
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

Las ramas A son tu 165 tal como lo depuraste. Las B son el 168 v5: salen de lo que
depuraste del 166 y el 167, más tres que elegí yo con la onda de Empathy, como
pediste. El orden también lo armé yo.
Cada lista lleva el tema por el que se entra y sus minutos.

Lo que escuchaste y lo que no:

- Escuchaste el 168 v2 hasta Shine Tomorrow (#10) y cambiaste Smooth, Amethyst
  y Giza.
- Los primeros reemplazos (Crossing the Styx, Kromaky y Sonora Stone) los
  sacaste de Spotify, y también Get Down. Después sacaste Levitate
  y Kohannya.
- Pulente pasó antes de Tangiers, para que Mesopotamia no entre a Tangiers
  (el groove saltaba 1.35).
- En su lugar van I Wish, Distant Memories y Neuroleptic, elegidos por parecido
  a Empathy. Esos tres no los escuchaste todavía.
- De Reborn (#11) en adelante no sé cuánto escuchaste: sacaste dos de ahí.

Esta hoja ya es la v5, pero en Rekordbox y en el pen sigue el 168 v3. Se pasan
cuando termines de escuchar en Spotify.

## Qué cambia en cada nudo

- **Minuto 17:** 2A sigue el 165, con Magma ("viene volando") y Sizer ("muy
  bien"). 2B sigue el 168, que es más denso: densidad media 14.1 contra 13.1.
- **Minuto 55:** cada rama sigue su set: 3A va de 122 a 125 BPM, 3B se queda en 123-124.
- **Minuto 90:** 4A es el final de tu 165: Jumbo, tu heroico de peak total, y
  después Nothing Like It Was y Mui, que después de Your Love son los más
  livianos (densidad 10.5 y 9.8). 4B es el final del 168: llega a 126 con Permission y
  cierra con Estimulo. 4A cierra entre 13 y 19 minutos antes.

## Cuánto dura cada camino

| Camino | Temas | Duración |
|---|---|---|
| A · A · A (= el 165) | 20 | 1h48 |
| B · B · B (= el 168) | 21 | 1h56 |
| A · A · B | 24 | 2h09 |
| A · B · A | 20 | 1h51 |
| A · B · B | 21 | 1h53 |
| B · A · A | 20 | 1h51 |
| B · A · B | 24 | 2h12 |
| B · B · A | 20 | 1h54 |
| A · A, atajo Aria → Permission | 18 | 1h35 |
| B · A, atajo Aria → Permission | 18 | 1h38 |
| A Better Place → Reborn | 19 | 1h41 |

## Los puentes

`6 · Puentes` es una carpeta con una lista por puente, que se llama como el
pase: `Control > Reborn`, `Shine Tomorrow > Olimpo`, `A Better Place > Reborn`,
`Aria > Permission`, `Tangiers > Jumbo`, `Jumbo > Pulente`. Se renderizaron el
2026-12-11 y dieron ok. `Control > Reborn` reemplaza a `Control > Get Down`,
porque Get Down salió del 168.

## Qué no se cruza

Nothing Like It Was y Mui van juntos, pero no con Tangiers ni con Pulente: el
groove salta demasiado (1.9 a 2.7, contra 1.25 de los pros). A 4A desde 4B se
entra por Jumbo, después de Tangiers, que en 4B es el segundo (Pulente, Tangiers).
