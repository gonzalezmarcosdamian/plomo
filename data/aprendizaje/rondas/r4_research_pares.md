# Ronda 4 — research de pares: quién hace lo mismo y qué le funcionó (2026-11-30)

Investigación sin instalar ni bajar nada. Cada hallazgo tiene link, madurez, costo y si se puede usar
acá (Windows 11, Python 3, Live 12 Suite en Trial sin guardar ni exportar, Surge XT, CPU; la NVIDIA no
cuenta). "Paper" = resultado publicado sin herramienta lista; "demo" = código que anda con esfuerzo;
"producto" = se instala y se usa.

---

## 0. Lo que cambia después de leer esto

1. **El timing es el sospechoso más débil de "suena robótico".** Hay cinco estudios de percepción que
   no encuentran que el microtiming suba el groove, y dos donde lo baja. Lo que sí aparece una y otra
   vez es la **dinámica con forma**, la **envolvente y el timbre de cada golpe**, el **sidechain** y que
   **la parte esté tocada y no loopeada** (los productores del vecindario graban los sintes en una
   toma). Ya teníamos aprendido que la humanización va por rol y con dirección; lo que suma esta ronda
   es correr el foco del *cuándo* suena una nota al *cómo* suena cada nota y cada compás.
2. **Nuestras métricas no ven el tiempo, y otros ya se chocaron con lo mismo.** Espectro por octava,
   timbre por stem, LUFS y croma promedian adentro de una ventana, así que no cambian si todo se corre
   110 ms (0.9 semicorcheas). Un laboratorio abierto que maneja FL Studio con un agente llegó al mismo
   resultado negativo: las métricas agregadas no separaban los temas bien puntuados de los malos. Lo
   que les sirvió fue una **cadena de verificación por eslabones** y **controles que rompen una sola
   cosa**.
3. **El sound matching automático todavía no copia un sonido; lo que anda es buscar bien en un espacio
   chico.** Un paper de 2025 dice textualmente que no es todavía una herramienta práctica. Lo que
   funciona en 2026: búsqueda sin gradiente (CMA-ES), **pocos parámetros**, arranque desde el análisis
   espectral, y un EQ al final. Y para el Virus hay algo mejor que imitarlo: **una emulación del chip
   real, gratis** (Osirus). Eso convierte "parecerse al Virus" en "programar un Virus".
4. **El match de master (Matchering) resuelve el último tramo, no el robótico.** Sirve para sacar de la
   distancia lo que es solo master y ver qué queda.

---

## 1. Que la música programada no suene robótica

### 1.1 Lo que dice la evidencia sobre microtiming

| Hallazgo | Qué mostró | Madurez | Para nosotros |
|---|---|---|---|
| Davies, Madison, Silva, Gouyon 2013, *Music Perception* — [registro](https://repositorio.inesctec.pt/items/38083482-243e-4090-bfa6-735d148ee1ff) | Variaron el microtiming sistemático desde cero hasta el doble del natural: **bajó** el groove, el gusto y la naturalidad. La única excepción fue el shuffle de jazz. A los expertos les molestó más. | paper | No hay que buscar la vida en correr notas. |
| Frühauf, Kopiez, Platz 2013, *Musicae Scientiae* — [doi](https://sage.cnpereading.com/doi/10.1177/1029864913486793) | Un patrón de rock con corrimientos de 15 y 25 ms: la versión **cuantizada** fue la mejor puntuada, y lo adelantado fue lo peor. Hablan de una "estética de la exactitud". | paper | El house es de la misma familia: grilla. |
| Senn et al. 2016, *Frontiers* 7:1487 — [texto](https://www.frontiersin.org/articles/10.3389/fpsyg.2016.01487/text) | Bajo y batería profesionales: el original y el cuantizado dieron **el mismo** groove. | paper | Igual que arriba. |
| Kilchenmann & Senn 2015, *Frontiers* 6:1232 — [texto](https://www.frontiersin.org/article/10.3389/fpsyg.2015.01232) | En expertos, lo que más movió el cuerpo fue un microtiming **ajustado pero distinto de cero**, no el cuantizado perfecto. | paper | Coincide con lo que medimos en Vuarambón: el clap a −7.6 ms, sistemático y no al azar. |
| Senn et al. 2018, *PLoS ONE* — [texto](https://pmc.ncbi.nlm.nih.gov/articles/PMC6025871) | El microtiming residual y la variabilidad rítmica **no tuvieron efecto** en el groove. | paper | El jitter no es la palanca. |
| Hennig et al. 2011, *PLoS ONE* — [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC3202537) | Los desvíos humanos tienen **correlación de largo alcance** (ruido 1/f), no son ruido blanco. Los oyentes prefirieron el 1/f al aleatorio; según la nota de prensa, 64% lo prefirió y 79% lo escuchó "más preciso". Los humanizadores de los DAW son generadores aleatorios planos. | paper | Si corremos notas, que sea con ruido 1/f y con la dispersión medida en el real, nunca con ±N ms uniforme. |
| Roger Linn en *Attack* 2013 — [entrevista](https://www.attackmagazine.com/features/interview/roger-linn-swing-groove-magic-mpc-timing/) | Pone al swing primero: **54%** "afloja semicorcheas rectas sin que suene a swing". Después viene la **velocidad del hat**. Del timing aleatorio dice: "nunca encontré que sirviera de mucho". | práctica | Medir el swing de los hats del real; probar 52-56%. |
| Danielsen et al. 2023, *Popular Music* 42(1), entrevistas a productores de EDM — [texto](https://www.cambridge.org/core/product/BBC410F9849DB982AEBFACEA14D38F32/core-reader) | Seeb usa el swing-quantize de Ableton dentro de un "bolsillo" de **22-40%**. Abrir despacio un hat "cambia todo el groove". Un desbalance de **2 dB** "empobrece el groove". El sidechain del bombo cambia la forma del hat y por eso su swing. Que el hat sea "t-t-t" o "tch" "tiene un efecto enorme". | paper (cualitativo) | La palanca es la envolvente y el nivel de cada golpe. |
| Brøvig-Hanssen, Sandvik, Aareskjold-Drecker 2020, *MTO* 26.2 — [texto](https://www.mtosmt.org/issues/mto.20.26.2/mto.20.26.2.brovighanssen.html) | El sidechain cambia el ataque y con eso **dónde se oye** la nota (su P-center): un ataque más lento se escucha más tarde. | paper (cualitativo) | Un detector de onsets no mide lo que oye el oído. El "−14 escrito para medir −7" que ya aprendimos es esto. |
| "The Organic Grid", *Music Theory Spectrum* 2022, y [nota de RITMO](https://uio.no/ritmo/english/news-and-events/news/2023/this-is-how-they-created-the-track-that-has-more-t.html) | En EDM alcanzan "unos pocos ms". En el remix de Seeb de "I Took a Pill in Ibiza" los acordes de los tiempos 2 y 4 van **23 ms atrás**. | paper | Ejemplo de desvío sistemático por rol. |
| Estudio UCL, *Music Perception* 42(2) 2024 — [pdf](https://discovery.ucl.ac.uk/10204599/1/Move%20your%20Body.pdf) | 179 oyentes y 20 clips de house: el groove fue máximo con **mucha amplitud grave más bajo sincopado**, y mínimo con poco grave, con o sin síncopa. | paper | El bajo manda el groove. Por eso el bajo una semicorchea adelantado era fatal y ninguna métrica lo vio. |

**No encontré cifras publicadas de cuántos ms empujan o arrastran los hats en house o progressive.**
Los corpus de microtiming son de bateristas acústicos ([Senn 2021, EMR](https://ojs.library.osu.edu/index.php/EMR/article/download/7642/6270)).
La cifra hay que sacarla del real, que es lo que ya hicimos con Lake Of Fire.

### 1.2 Herramientas para extraer groove y humanizar

| Herramienta | Qué hace / qué mostró | Madurez y costo | ¿Usable acá? |
|---|---|---|---|
| Ableton **Extract Groove** + Groove Pool — [manual Live 12](https://www.ableton.com/en/live-manual/12/using-grooves/) | Saca timing y volumen de un clip de audio o MIDI y lo aplica a otro. Parámetros: Base (resolución), Quantize, Timing, **Random** (distinto por voz), **Velocity** (−100 a +100) y Global Amount (hasta 130%). *Commit* lo escribe en las notas. | producto, incluido en Live | **Con reservas.** Anda dentro de la sesión, pero en Trial no se guarda. Conviene replicarlo en Python, donde además puede ir por banda (kick, clap, hat, bajo) y no por clip entero. |
| **GrooVAE** / Magenta Studio "Groove" — [paper ICML 2019](https://arxiv.org/abs/1905.06118), [Magenta](https://magenta.tensorflow.org/groovae), [Studio v2](https://magenta.tensorflow.org/studio) | Humaniza una partitura de batería cuantizada: 9 piezas, semicorcheas, 2 compases. En la escucha **no hubo diferencia significativa contra el baterista real**, y le ganó al groove template (KNN). Entrenado con 13.6 h de 10 bateristas en un kit electrónico (Groove MIDI Dataset). | demo + plugin M4L gratis (Live 10.1 Suite o más) | **No para esto.** Humaniza hacia un baterista acústico, que es justo lo que la estética de grilla del house no tiene. Solo batería, nada de bajo ni sintes. Serviría como control negativo. |
| NIME 2024, transformer en Eurorack — [pdf](https://nime.org/proceedings/2024/nime2024_39.pdf); "Dynamics Needed", velocidades con MDN — [HF](https://huggingface.co/yalishanda/dynamics-needed-mdn) | Ritmo de una voz a batería humanizada; predicción de velocidad por nota entrenada en E-GMD. | artefactos de investigación | No. Entrenados con bateristas. |
| Seeb y el swing-quantize de Ableton (arriba) | Bolsillo de 22-40%. | práctica | Sí, como rango para probar. |

### 1.3 Variación compás a compás: lo que hacen los del vecindario

- **Guy J graba todo con sintes y en una toma**: "con sintes y equipo analógico trabajás el proyecto y
  cuando grabás, tenés una pasada"
  ([Dancing Astronaut](https://dancingastronaut.com/2018/09/lesson-letting-flow-guy-j-progressive-pioneer-interview/),
  [MusicRadar](https://www.musicradar.com/news/tech/israeli-producer-guy-j-tells-us-why-hes-addicted-to-analogue-631114)).
  En su disco *Nirvana* usó Virus TI, Nord Lead 4, Prophet 12 y Poly Evolver
  ([ask.audio](https://ask.audio/articles/premiere-guy-j-on-new-track-provokoter)).
  **Consecuencia:** en el real, el bajo y los sintes son una *performance* grabada. Ningún compás es
  copia de otro, aunque las notas sean las mismas. Un loop MIDI con el mismo patch queda idéntico
  compás a compás, y eso es lo robótico aunque el timing esté perfecto.
- Lo que ya sabemos (`docs/APRENDIZAJES.md`): la variación tiene que tener un período que no divida
  al de la repetición, y la dinámica va con forma de frase. Lo nuevo es **medir cuánta variación tiene
  el real entre compases que se repiten** y apuntar a ese número, ni a cero ni al azar.

---

## 2. Gente que rehace temas: método y orden

**No hay un método publicado y sistemático para que "suene igual".** Lo que hay son prácticas que se
repiten:

| Fuente | Qué hacen | Lección para nosotros |
|---|---|---|
| EDMProd, "Remake other music" — [nota](https://www.edmprod.com/remake-music/) | Sacan cada elemento de donde suena **aislado**: la batería en la intro, el lead en el breakdown. Rehacen el tema entero porque "se aprende en contexto", y paran cuando el rendimiento empieza a bajar. | Hacer el sound matching sobre los compases donde el bajo o el lead están solos, no sobre el drop. |
| Attack Magazine — [drums a MIDI](https://www.attackmagazine.com/?p=140385) | Aíslan la batería, la cortan a MIDI, dibujan un compás y después ajustan cada sonido contra el original. | La batería del real casi seguro es de samples. Se **identifica y reemplaza**, no se sintetiza. |
| MusicRadar, A/B contra referencia — [nota](https://musicradar.com/how-to/how-to-ab-against-commercial-reference-tracks-in-your-daw) | Igualan el nivel antes de comparar y alinean el drop. | Lo nuestro ya lo hace (LUFS). |
| Syntorial, entrenamiento del oído — [sitio](https://syntorial.com/) | Reconstruyen un patch en orden: forma de onda, filtro (corte, resonancia, key-track), envolventes de amplitud y filtro, LFO y efectos al final. | Un barrido automático en ese orden, de a un bloque por vez, en vez de todos los parámetros juntos. |
| Sonic Academy, "How To Make" — [Kangiten, Paolo Mojo (concurso con Sudbeat)](https://www.kvraudio.com/news/sonic-academy-releases-how-to-make-kangiten-with-paolo-mojo-and-exclusive-remix-contest-with-sudbeat-music-42324), [Darin Epsilon, *One Thousand & One Nights*](https://forums.sonicacademy.com/t/how-to-make-one-thousand-one-nights-with-darin-epsilon-532/33715) | El productor desarma su propio tema de progressive en video: acordes, ritmo y groove, capas, arreglo, premaster. | **Producto, GBP 34.95** el de Kangiten (2018). Es la forma más barata de ver cómo programa groove y automatización un productor del circuito Sudbeat. |
| Top Music Arts, "Ableton remakes" — [ej. Matt Fax & Hugo Cantarra](https://topmusicarts.com/products/matt-fax-hugo-cantarra-vibration-ableton-remake-progressive-house) | Venden el `.als` de un remake con MIDI y presets, casi siempre de Serum. | Abrir el proyecto anda en Trial; los presets piden Serum, que es pago. Sirve para ver dónde se conforma un remaker profesional. |

**El orden que se repite:** primero el arreglo y el mapa de secciones, después la batería (samples), el
bajo y los acordes, y al final las capas secundarias y los efectos. Siempre se juzga **por elemento
aislado y a igual nivel**.

---

## 3. Agentes de IA que manejan un DAW o producen con herramientas

| Proyecto | Qué logró | Dónde falla / cómo evalúa | Madurez | ¿Usable acá? |
|---|---|---|---|---|
| **ableton-mcp** (ahujasid) — [GitHub](https://github.com/ahujasid/ableton-mcp) | MCP más Remote Script: crea pistas y clips, maneja tempo y dispositivos. | Un set fijo de herramientas; timeouts; hay que reiniciar Live y Claude. | demo popular, gratis | Ya tenemos AbletonOSC; no suma nada. |
| **LivePilot** — [listado](https://mcpservers.org/de/servers/dreamrec/livepilot) | 104 herramientas MCP para Live 12 (diseño de sonido, mezcla). | Sin evaluación publicada. | demo | Mirarle las herramientas, no adoptarlo. |
| **Producer Pal** — [GitHub](https://github.com/adamjmurray/producer-pal) | Dispositivo M4L más API REST para leer y editar el set. Tiene carpeta `evals`. | Pide Live 12.3 o más con M4L. | demo activa, MIT | Con reservas por el Trial. |
| **ableton-live-mcp** (bschoepke) — [GitHub](https://github.com/bschoepke/ableton-live-mcp) | "Agent Audio Tap": un M4L que **captura audio en cualquier punto de la cadena** y se lo pasa a Python para analizar. Es el lazo medir-ajustar. | Probado solo en Live Suite 12.3.8 en macOS. Avisa que puede corromper el set. | demo | Es la idea que nos falta, pero en Trial no hay que usarla para saltear el "no exporta". Con licencia (Intro alcanza, ya medido) sí. |
| **DAWZY** — [arXiv 2512.03289](https://arxiv.org/abs/2512.03289) | Asistente para REAPER: texto, voz o tarareo, convertidos en acciones reversibles por MCP. | **Refresca el estado del DAW antes de cada cambio** y aplica scripts atómicos con undo. Evalúan con éxitos en 3 intentos por tarea más un MOS de usuarios. | paper + código | El patrón sí: leer el estado de Live antes de tocarlo y que cada cambio se pueda deshacer. |
| **TOMORI** — [arXiv 2610.25344](https://arxiv.org/abs/2610.25344) (**retirado** por la empresa) | Agente que escribe Lua para REAPER. Benchmark de 110 ediciones y 990 casos. | Las instrucciones **explícitas** coinciden mucho con la referencia; los pedidos **abstractos** ("que suene a…") bajan la coincidencia y la mejora del audio. Medir el audio dentro del lazo **no dio una ganancia clara** y sumó llamadas. | paper retirado; solo el abstract | La lección: no pasarle al agente "más analógico". Pasarle objetivos medibles por stem. |
| **RIME** — [arXiv 2607.19605](https://arxiv.org/pdf/2607.19605) | Postproducción sobre stems con un agente multi-turno. Estudio de oyentes sobre si el pedido coincide con lo que se oye. | Cuenta como falla devolver nada dentro del límite de turnos. | paper | Referencia de diseño. |
| **LLM2Fx** (Sony/KAIST, WASPAA 2025) — [arXiv 2505.20770](https://arxiv.org/abs/2505.20770), [demo](https://seungheondoh.github.io/llm2fx-demo) | Un LLM sin entrenar predice parámetros de EQ y reverb a partir de texto, y compite con métodos de optimización. Mejora con rasgos DSP del audio en el contexto. | Solo EQ y reverb, desde texto y no desde una referencia. | paper | Poco: nosotros tenemos la referencia, que es mejor que el texto. |
| **LLM2Fx-Tools** (ICLR 2026) — [arXiv 2512.01559](https://arxiv.org/abs/2512.01559) | El LLM elige los efectos, su orden y sus parámetros (Qwen3-4B ajustado). Según un resumen secundario: MUSHRA **62.8** contra 56.5 de Gemini y 54.8 de DeepAFx-ST. | Mejora modesta; MUSHRA lejos de 100. | paper | Confirma que el LLM solo no alcanza para efectos finos. |
| **Text2FX** (ICASSP 2025) — [arXiv 2409.18847](https://arxiv.org/abs/2409.18847) | Optimiza parámetros de efectos para acercar el embedding CLAP del audio a un texto. | Solo efectos diferenciables, EQ y reverb. | paper + código | No: CLAP no ve 110 ms. |
| **ST-ITO** (Steinmetz, ISMIR 2024) — [arXiv 2410.21233](https://arxiv.org/abs/2410.21233), [código](https://github.com/csteinmetz1/st-ito), [demo](https://csteinmetz1.github.io/st-ito) | **Busca los parámetros de una cadena de efectos arbitraria (VST incluido) para parecerse a una referencia.** Usa CMA-ES y una métrica de "estilo de producción" autosupervisada (AFx-Rep). Le gana a DeepAFx-ST en la escucha. | El ejemplo corre 25 iteraciones de ES. El checkpoint se carga con `use_gpu`; CPU sin confirmar. | paper + código | **Sí, la idea.** Es lo que hacemos a mano con los efectos de Live, pero con un optimizador. Se puede hacer con pedalboard + `pycma` en CPU, con nuestra métrica o con AFx-Rep. |
| **Loop Copilot** — [arXiv 2310.12404](https://arxiv.org/html/2310.12404v2); **WavCraft** — [arXiv 2403.09527](https://arxiv.org/pdf/2403.09527) | Un LLM orquesta modelos generativos y edición de audio. | Loop Copilot: entrevistas con 8 usuarios, útil para inspirarse y no como reemplazo. WavCraft: casos de estudio y ningún test formal. | papers | No: son generativos, no calcan. |
| **Laboratorio abierto "medir, no promptear"** sobre FL Studio — [hilo HF](https://discuss.huggingface.co/t/an-open-research-lab-for-measuring-not-prompting-music-production-in-a-daw/180782), [repo](https://codeberg.org/sookoothaii/fruity-project) | El par más parecido a nosotros: Windows, un agente maneja el DAW y todo se mide. **Cadena de verificación:** (1) el estado del DAW cambió, con snapshot, escritura, relectura y rollback; (2) el render pasa un control (LUFS, cresta, clipping, sub, tempo); (3) la consecuencia acústica se mide y se prueba con ABX; (4) el percepto nombrado; (5) recién ahí la preferencia. | **Resultado negativo:** las métricas agregadas no separaron los temas bien puntuados de los malos. Sobre la humanización, un revisor señaló que el A/B solo igualaba la dispersión global y propuso un control: **dejar los mismos desvíos y barajar a qué nota van**. | demo, MIT, un solo oyente | **Sí, el método.** Es nuestro problema 2 con nombre y apellido. |

**Cómo evalúan "suena bien":** MUSHRA, MOS o SUS con pocos usuarios, puntajes CLAP o
[Audiobox Aesthetics](https://huggingface.co/facebook/audiobox-aesthetics) (Meta 2025, `pip`, cuatro
ejes). A este último [Cyanite](https://cyanite.ai/?p=19826) le marcó que las etiquetas de calidad y
complejidad no coinciden con su significado a nivel tema. **Nadie tiene una métrica automática que
reemplace al oído para "suena igual a este tema".** Los que avanzan miden dimensiones separadas y
validan cada una.

---

## 4. Sound matching de sintes

| Trabajo | Resultado concreto | Madurez y costo | ¿Usable acá? |
|---|---|---|---|
| InverSynth 2019 — [arXiv 1812.06349](https://arxiv.org/pdf/1812.06349) | Una CNN clasifica cada parámetro cuantizado. | paper | No: hay que entrenar por sinte. |
| DiffMoog 2024 — [arXiv 2401.12570](https://arxiv.org/pdf/2401.12570) | Sinte modular diferenciable. Estimar la frecuencia por gradiente "sigue abierto", y las cadenas con FM **no convergieron**. | paper | No. |
| Salimi, Hindle, Zaïane 2025 — [arXiv 2506.22628](https://arxiv.org/abs/2506.22628) | 16 combinaciones de sinte y pérdida, 300 pruebas cada una: la mejor pérdida **depende del sinte**. Las tres medidas de evaluación coinciden poco entre sí. Dicen que el matching "no es todavía una herramienta práctica". | paper | La lección: elegir la pérdida validándola contra el oído en nuestro caso. |
| **Instrumental** 2026 — [arXiv 2603.15905](https://arxiv.org/abs/2603.15905) | Sustractivo de 28 parámetros: **CMA-ES le gana al gradiente**; **más parámetros no mejoran** siempre; arrancar desde el análisis espectral converge más rápido; pérdida compuesta (STFT mel + centroide + MFCC). De 8 hipótesis, solo el **EQ paramétrico** posterior mejoró de verdad. | paper | **Sí, la receta.** Pocos parámetros, CMA-ES y un EQ al final, sobre Surge XT con pedalboard. |
| Neural proxies (JAES 73(9) 2025) — [arXiv 2509.07635](https://arxiv.org/abs/2509.07635) | Una red que lleva presets de sintes de caja negra a un espacio de embeddings de audio; resultados "alentadores" en 3 sintes comerciales. | paper sin código visible | No por ahora. |
| **Syntheon** — [PyPI](https://pypi.org/project/syntheon/), [foro Vital](https://forum.vital.audio/t/has-anyone-tried-syntheon-for-vital-synplant-ai-for-vital/13617) | Infiere un preset de **Vital** desde audio. | demo, con dependencias rotas entre versiones (pin de torch) | Con reservas: Vital es gratis, pero la precisión no está demostrada. |
| MicroMusic — [Synthtopia](https://synthtopia.com/content/2024/05/13/micromusic-ai-powered-synth-preset-generator-recreates-patches-from-audio) | Audio a preset de Vital. | producto comercial | Para probar como semilla, no como copia. |
| **Synplant 2 Genopatch** (Sonic Charge) — [CDM](https://cdm.link/2023/10/synplant-2-hands-on/), [KVR](https://www.kvraudio.com/forum/viewtopic.php?p=8758257) | Genera patches de Synplant parecidos a un sample. En los foros: un buen punto de partida, una copia irregular, y depende mucho de su reverb. | producto pago | No: es otro sinte y otra estética. |
| DDSP-VST (Magenta) — [repo](https://github.com/magenta/ddsp-vst), [blog](https://magenta.tensorflow.org/ddsp-vst-blog) | Se entrena un sinte neuronal con **unos minutos de audio monofónico** en un Colab con GPU gratis; el plugin corre en tiempo real. | **archivado en oct-2024** | Experimento posible con el stem de bajo, pero el filtro que se mueve a mano no lo aprende. Prioridad baja. |
| **DawDreamer** — [GitHub](https://github.com/DBraun/DawDreamer), [paper](https://arxiv.org/abs/2111.09931) | Render offline de VST desde Python en Windows, con **automatización por arrays de numpy** y parámetros por nombre. | producto open source | Sí, como alternativa a pedalboard cuando haga falta automatizar parámetros del sinte, por ejemplo el corte. |
| `surgepy` — [carpeta en el repo de Surge](https://github.com/surge-synthesizer/surge/tree/main/src/surge-python) | Bindings de Python de Surge XT. | hay que compilarlo (CMake) | Con reservas: pedalboard ya carga el VST3. |

### Los sintes del productor

- **Virus → Osirus / OsTIrus (Gearmulator)** — [GitHub](https://github.com/EMATech/gearmulator),
  [BPB](https://bedroomproducersblog.com/2024/04/23/ostirus/),
  [hilo KVR](https://kvraudio.com/forum/viewtopic.php?p=8894529). No imita al Virus: **emula el DSP
  Motorola 56300 y corre el firmware original**. GPLv3, gratis, VST3 en Windows. Desde la 1.2.29
  (feb-2023) **arranca con los archivos MIDI de actualización de sistema que Access publicó en su
  sitio**, así que no hace falta conseguir una ROM por otro lado
  ([BPB](https://bedroomproducersblog.com/?p=45815)). Corre en CPU, con picos según las voces; un
  i7-8700K anda en ~6%. **Riesgo:** no está probado que cargue y renderice offline en pedalboard o
  DawDreamer, porque la emulación arranca asíncrona. Si no carga, va en Live por OSC.
- **Minitaur → no hay emulación.** Lo más cercano: Boog Minotaur, gratis, viejo y solo Windows
  ([Synthtopia](https://synthtopia.com/?p=38842)); Taurus pagos y gratis
  ([Lowdown, USD 39](https://synthanatomy.com/?p=65688)); Minimoog con filtro ladder
  ([Mini V](https://www.arturia.com/products/analog-classics/mini-v/overview), pago). Con lo que hay:
  Surge XT con 2 osciladores saw/square, un filtro ladder de 24 dB, drive y **sin retrigger de fase y
  con drift**. Que el drift de oscilador existe lo confirma el
  [manual del port a Rack](https://surge-synthesizer.github.io/rack_xt_manual); los nombres exactos del
  filtro y del retrigger en el plugin no los verifiqué. Eso es lo que hace que cada nota de un
  analógico arranque distinta.

---

## 5. Match de mezcla y master contra una referencia

| Herramienta | Qué hace | Madurez y costo | ¿Usable acá? |
|---|---|---|---|
| **Matchering 2.0** — [GitHub](https://www.github.com/sergree/matchering), [PyPI](https://pypi.org/project/matchering) | Le iguala al target el **RMS, la respuesta en frecuencia, el pico y el ancho estéreo** de la referencia, con su propio limitador. Uso: `mg.process(target=..., reference=..., results=[...])`. | open source (GPL-3.0), CPU, `pip` | **Sí.** Al final de la cadena y para medir cuánto de la distancia es solo master. |
| iZotope Ozone 12 — [Standard](https://www.pluginboutique.com/product/2-Effects/52-Mastering-Suite/15507-Ozone-12-Standard), [Advanced](https://www.pluginboutique.com/product/2-Effects/52-Mastering-Suite/15503-Ozone-12-Advanced) | Master Assistant con referencia, Match EQ y Track Referencing. Tonal Balance Control va aparte. | USD 219 / 499 | Pago y en el DAW. Matchering cubre lo mismo en Python. |
| FabFilter Pro-Q 4, EQ Match — [ayuda](https://www.fabfilter.com/help/pro-q/using/eqmatch) | Analiza la referencia y calcula cuántas bandas hacen falta. Ojo: compensa mal el nivel; [igualar antes](https://prod.fabfilter.com/forum/topic/7860/pro-q-4-match-eq). | pago | No hace falta: el EQ por stem se calcula en Python. |
| **Diff-MST** (ISMIR 2024) — [arXiv 2407.08889](https://arxiv.org/abs/2407.08889) | Pistas sueltas más una mezcla de referencia dan ganancia, paneo, EQ de 4 bandas, compresor y bus master. | paper + código | Con reservas: entrenado; probar en CPU. Es la versión "por stem" de Matchering. |

**Cuidado:** igualar el EQ contra un stem de Demucs copia sus artefactos de separación. El EQ por stem
se calcula sobre nuestro render **pasado por Demucs**, que es lo que ya hace `comparar_ref` para que la
comparación sea simétrica.

---

## Lo que les falló a otros (no repetirlo)

- **Humanizar con ±N ms uniforme en todo**: Linn, Hennig, Davies y nuestro propio aprendizaje.
- **GrooVAE para house**: humaniza hacia un baterista acústico.
- **Genopatch o Syntheon como copia**: dan una semilla, no el sonido.
- **Pedirle al agente un objetivo perceptual abstracto** (TOMORI): baja la coincidencia. Se traduce a
  un número por stem.
- **Usar métricas agregadas como proxy de calidad** (el laboratorio de FL Studio y nosotros con los
  110 ms).
- **Matching por gradiente con FM o muchos parámetros** (DiffMoog, Instrumental).

---

## TOP 5 — ordenado por cuánto ataca "suena robótico" y "no suena al real"

### 1. Banco de defectos y una dimensión de ritmo en `comparar_ref` (ataca los dos problemas)

Antes de iterar el sonido, que la vara vea lo que el oído ve. Sobre los stems **del real** se fabrican
versiones rotas a propósito, cada una con una sola cosa mal:

- todo corrido 30, 60 y 110 ms;
- el bajo adelantado una semicorchea;
- velocidades planas;
- un compás copiado 16 veces;
- jitter blanco de ±10 ms;
- un control nulo de −0.5 dB.

Una métrica que no se mueve más que el ruido de la distancia (`calibracion.json`) ante su defecto es
ciega a ese defecto. Se agrega la dimensión **ritmo**:

- fase de los onsets plegada a la grilla de semicorcheas, en ms;
- desfase del bajo contra el kick, por correlación de envolventes de onset;
- vector de acento de 16 posiciones;
- dispersión entre compases que se repiten.

Todo con numpy y scipy, en CPU.

**Primer paso:** un script que tome los stems de KML del compás 164 al 196, genere esas seis versiones
mezclando los stems, corra `comparar_ref.py` sobre cada una y escriba una tabla de qué dimensión
detecta qué defecto. Pre-registrado en `experimentos.json` como validación de la vara.

### 2. Plantilla de groove del real (un "Extract Groove" en Python, por banda)

Se amplía `ritmo_real.py` para que, por cada banda (kick 30-150, clap 700-5000, hat 5000-11000,
percusión, bajo 0-400) y por cada semicorchea, saque:

- probabilidad de golpe;
- corrimiento medio contra el kick, en ms;
- acento medio, en dB;
- desvío entre compases.

Hoy la ventana es de ±3 cuadros (~9 ms); para medir corrimientos hace falta ±30 ms. Se aplica al MIDI
el **acento** (lo que Linn y Danielsen ponen primero) y el corrimiento sistemático. El residuo va como
**ruido 1/f** con la dispersión medida, nunca blanco.

Hay que pre-registrar dos cosas:

- si el residuo de los hats del real da menos de unos 3 ms, el timing no es la palanca y el esfuerzo
  va al acento y al timbre;
- el control: **los mismos desvíos barajados entre posiciones**. Si el oído o el crítico no los
  distingue de los ordenados, la estructura no es lo que importa.

**Primer paso:** correr `ritmo_real.py` en la banda 5000-11000 del stem de batería, compases 164-196,
con la grilla en 0.21. Después agregarle la salida de corrimiento y acento por posición.

### 3. Que ningún compás sea copia de otro: calcar la variación, no solo las notas

Medir en el bajo y el other del real, por **tiempo** y no por compás, el centroide y el RMS de cada
nota. Medir también cuánto difiere el compás k del k+8, que es la firma de repetición que ya usamos, y
apuntar a ese número.

Hoy el corte del pad sigue al centroide con un factor fijo de 1.6. Hay que **calibrar el mapa
corte→centroide** renderizando un barrido con el mismo patch e invirtiéndolo, y extenderlo al bajo.
Para la variación por nota, en Surge XT: velocidad al corte, oscilador sin retrigger y drift. Es lo que
da la toma grabada de Guy J o de Vuarambón.

**Primer paso:** calcular la distancia entre el compás k y el k+8 del stem de bajo del real y de
kml25 en los compases 164-196. Si el real da más de cero y nosotros cero, ese es el objetivo medible.

### 4. El sinte correcto antes que el preset más parecido: Osirus para el Virus y CMA-ES chico para el Minitaur

**Virus:** probar Osirus con el sistema operativo del Virus C que publicó Access. Bajarlo necesita el
OK del DJ.

**Minitaur:** un patch de Surge XT restringido (2 osciladores, ladder de 24 dB, drive) y CMA-ES
(`pycma` en CPU) sobre **8 parámetros como máximo**, más un EQ paramétrico al final, que es la receta
de *Instrumental*:

- se busca en el orden de Syntorial: oscilador, filtro, envolventes;
- se arranca desde el análisis espectral;
- la pérdida es STFT mel + centroide + MFCC;
- el blanco son **notas aisladas** del stem, sacadas de compases donde el bajo suena solo, y
  renderizadas con el mismo MIDI y la grilla corregida.

**Primer paso:** buscar en el mapa de stems los compases de KML donde el bajo suena sin el resto y
cortar 8 notas con su MIDI. En paralelo, con el OK, ver si `pedalboard.load_plugin` carga Osirus y
renderiza una nota offline.

### 5. Matchering al final, para separar lo que es master de lo que es sonido

Sobre el último render contra la ventana del real. Se mide `comparar_ref` antes y después: lo que se
cierra con Matchering era master; **lo que queda es arreglo, timbre o ritmo**, y ahí va el esfuerzo.
Más adelante, buscar los efectos de Live estilo ST-ITO (CMA-ES sobre la cadena de pedalboard) en vez
de tocarlos a mano.

**Primer paso:** con el OK, `pip install matchering` y
`mg.process(target=<kml25.wav>, reference=<ventana real>, results=[mg.pcm24(<salida>)])`. Después,
`comparar_ref.py` sobre los dos.
