# Ronda r3 — iterar el repo con los agentes (2026-11-30)

Pedido del DJ: "luego continua iterando el repo agenticamente, y luego itera el tema". Despues de esta ronda se
sigue iterando el calco de Keep My Letters (kml17L), asi que lo que salga tiene que servir para eso.

## Que paso el 2026-11-29 (leer, no repetir)

`docs/BITACORA.md`, las cuatro entradas de arriba del 2026-11-29 (de "escucha mejora" a "usa esos instrumentos"), y
`docs/APRENDIZAJES.md`, las primeras ocho lecciones. Experimentos E043-E052 en `data/aprendizaje/experimentos.json`.
En corto: el calco paso de copiar promedios de un estilo (vu4, "EMPEORO") a calcar un tema entero (calco_kml.py),
despues a pasar los stems secos por efectos de Ableton Live (live_efectos.py, Live en Trial, grabado por
Resampling), y despues a elegir cada instrumento por barrido contra los stems del real (barrido.py). Todo eso lo hizo
el orquestador solo, SIN agentes: los agentes de produccion (productor, mezclador, aprendizaje, bateria, bajo,
armonia, musico) no saben nada de esto.

## Lo que se perdio o quedo viejo (hipotesis del orquestador, a verificar)

1. **Herramientas de medicion en el scratchpad.** Usadas 4-6 veces cada una y en un lugar que se borra. Copias en
   `postproduction/herramientas_scratch_2026-11-29/` (no versionado):
   - `vs_kml.py`: espectro de la mezcla por octava (normalizado a 1-2 kHz), LUFS y correlacion L/R contra KML en
     tres ventanas (groove 40-56, breakdown 132-150, drop 164-180 compases). KML hardcodeado.
   - `timbre_vs_kml.py`: timbre por stem de Demucs (rasgos y puntaje de barrido.py) contra los stems de KML en el drop.
   - `forma_stem.py`: forma espectral por octava de cada stem de Demucs, normalizada a su octava mas fuerte, contra KML.
   - `bandas_stems.py`: energia por octava de los stems SECOS del estudio, entre dos versiones (que instrumento pone
     un exceso).
   - `nivel_fuentes.py`: correccion de ganancia al cambiar la fuente de una pista (RMS viejo menos nuevo).
   - `receta_barrido_kml.py`: el loop recortado a 8 compases del drop con KML como referencia, para barrido.py.
   - `que_toca.py`, `pad_partes.py`: analisis de que toca cada stem; barrido en procesos paralelos.
2. **barrido.py sin timeout por candidato**: un patch de Surge ("Black-Sided Sun/Pads/Early Electronic 1") colgo un
   proceso 7+ minutos. Y en paralelo, cuatro procesos de Surge llevaron la RAM al limite (pagefile a 22.8 GB, disco
   lleno).
3. **Definiciones de agente viejas**: productor, mezclador, aprendizaje (y quiza bateria/bajo/armonia) no conocen
   calco_kml.py, live_efectos.py, barrido.py con --patches/--sin-cadena/--con, estudio.py --seco, ni las lecciones
   (un sonido elegido solo se mide en la mezcla; el brillo de una seccion no se arregla en el master; lo robotico se
   mide; Demucs reparte distinto la mezcla propia).

## Reglas de la ronda

- Python: `./.venv/Scripts/python.exe`. Tests con pytest; los que existan tienen que seguir en verde.
- NO tocar master.db ni Rekordbox (otra sesion los usa), ni Ableton Live (lo usa el orquestador), ni OneDrive.
- No lanzar renders largos ni barridos: esta ronda es de sistema, no de musica. Si hace falta audio de prueba, los
  stems de Demucs que ya estan en `postproduction/stems/htdemucs/` (KML entero: `Tantum__Hyunji-A_-_Keep_My_Letters__Simo_0_446_1792419586_s0`;
  kml17L: `kml17L_322_35_*`, `kml13L_322_35_*`) y `postproduction/render/estudio/arreglo_kml17_live/kml17L.wav`.
- Cada cambio de codigo o de agente se pre-registra en `scripts/aprender.py registrar --objeto codigo|agente`
  ANTES de hacerlo, con prediccion y refuta_si; se cierra con lo observado.
- No commitear: el orquestador commitea por nombre al final. Reportar la lista exacta de archivos tocados.
- Texto en castellano rioplatense, sin tildes en el codigo (como el resto del repo).
