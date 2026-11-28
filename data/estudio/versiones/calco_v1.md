# calco-v1 — el drop de Interlocutor, rehecho en el estudio (2026-11-28)

Ejercicio de aprendizaje: 16 compases del drop de *Tali Muss - Interlocutor (Kebin Van
Reeken Remix)* (compases 137-152, 122 BPM) rehechos con sonidos propios. **No se
publica**: el arreglo y las notas son ajenos.

## Lo que dijo el DJ

> "mejoro muchisimo he , MUCHISIMO , todavia no es un tema y se nota mucho margen de
> mejora, pero parece algo hecho por humano, versiona"

Primera vez que algo producido por el proyecto le suena hecho por humano. "Todavia no es
un tema": es un loop de 16 compases sin forma.

## Lo medido

| | distancia | |
|---|---|---|
| el real contra sus compases 153-168 (piso) | 0.768 | lo mejor que puede dar un calco |
| **calco-v1** | **0.922** | |
| v0 (el punto de partida) | 1.766 | |

Vara `1adb54642718` (ventana exacta, bpm de la receta, Demucs sin corrimiento), ruido
entre replicas 0.033. Detalle: `postproduction/render/estudio/calco_interlocutor/v1_medida.json`.

## Que tiene

| pista | fuente | de donde salio |
|---|---|---|
| kick | Core Library `Kick Rerubbed Punch` (51.8 Hz) + shelf -7 dB arriba de 1.2 kHz | bateria, E006 |
| clap | `Clap 909 Reviv`, cortado a 0.2 pulsos, ancho 2.2 | bateria, E002 |
| hat | `Hihat Closed Taka Harmony`, ancho 1.7, 7.5 ms adelante | bateria, E002 |
| shaker | `Shake Maracas Hard`, 12 pasos con los acentos del real | bateria, E002 |
| bajo | Surge `Basses/Theme` en D1 (no D2), el chorus del patch arriba de 176 Hz | bajo, E004 |
| pad | Surge `Polysynths/Melon`, D5 con octavas en el 1.5 y el 3.5, pasaaltos automatizado, -13 dB | armonia, E014/E021 |
| textura | Core Library `Rain and Train`, 3x pasaaltos 5 kHz, -7.8 dB | productor, E001/E025 |

La percusion de los pasos 6 y 14 salio: el golpe lo da el pad (C011, E022).

## Como se reconstruye

```
# una vez: los patches de Surge (ver docs/ESTUDIO.md)
python scripts/estudio.py data/estudio/versiones/calco_v1.json --etiqueta v1
python scripts/comparar_calco.py data/estudio/versiones/calco_v1.json v1
```

Las notas van en linea en la receta (el MIDI de `postproduction/` no se versiona por ser
transcripcion de un tema comercial). Surge con Melon no es determinista: el render no sale
igual bit a bit, sale igual dentro del ruido (0.033).

## Lo que falta

Forma (es un loop), el limitador trabajando ~5 dB, el bajo en una sola capa, el aire 9-14
dB abajo del real, y la capa media que crece desde el compas 144 en el real. La ronda 2
(`data/aprendizaje/rondas/r2.md`) ataca la mezcla, el bajo, lo melodico y el aire.
