# Aprendizajes

Lo que sirve después, sin la anécdota. Cada uno con **qué pasó**, **por qué** y
**cómo se aplica**.

Se corrigen cuando se demuestra que estaban mal: un aprendizaje equivocado es
peor que ninguno, porque se aplica con confianza.

---

## Una medida entre dos puntas usa el mismo umbral en las dos (2026-12-23)

**Qué pasó.** El corte por bombo mide la corrida más larga sin bombo entre que entra el bajo y el último bombo. "Sin bombo"
era un compás con menos de 2 de 4 golpes, pero "el último bombo" era el último compás con 3 de 4. En un tema cuyo bombo
alterna compases fuertes y suaves (Fractured Lens), el último compás con 3 de 4 era el 36 de 275: la medida se cortaba ahí,
daba 1 compás, y el tema entró a un tramo con tope 16 teniendo un breakdown de 25. El mismo número falso hacía que el plan de
mezcla lo sacara al minuto, así que el set parecía 6 minutos más corto. Se vio recién porque el render de sus dos pases dio REVISAR.
**Por qué.** Cada umbral tenía sentido por separado: 3 de 4 sirve para la mezcla (dónde termina el groove lleno) y 2 de 4
sirve para el corte. Juntos dejaban un hueco donde un compás no cuenta ni como bombo ni como corte. Y un resultado "perfecto"
(0 cortes en un tema de 9 minutos) no levantó sospechas: parecía una virtud.
**Cómo se aplica.** Cuando una medida va de un punto a otro, los dos puntos y lo que se cuenta en el medio se definen con el
mismo criterio (`corte_bombo.fin_del_bombo`). Un valor extremo a favor (0 cortes, 100% de algo) se mira antes de usarlo como
argumento: de 803 temas, los 6 con corte 0 eran los sospechosos, y dos estaban mal medidos.

---

## Una automatización que anda a veces: mirar qué apretó, no qué contestó (2026-12-21)

**Qué pasó.** El sync al pen fallaba un día sí y uno no desde el 16/12, y cada vez se le encontró una causa distinta (la
casilla destildada, el mapeo viejo, un cartel). El 21/12 se sacó una foto por segundo y se vio: el script buscaba el botón
como "el texto más a la derecha que empieza con *sync*", y ese texto era el de la casilla, "Synchronize playlists with a
device". No apretaba SYNC: daba vuelta la casilla. Andaba cuando la corrida anterior la había dejado destildada.
**Por qué.** El test del botón usaba tres textos elegidos a mano y le faltaba justo el que lo confundía. Y las causas
anteriores eran reales, así que cada arreglo parecía el último.
**Cómo se aplica.** Si algo anda una vez sí y otra no, buscar qué estado se da vuelta en cada corrida. En pantalla, guardar
dónde cayó el click y la foto de después. Un botón se busca por la palabra entera, y el test lleva TODO lo que el OCR leyó de
la ventana, no el recorte que hace falta.

---

## Lo que la compuerta ataja dos veces, lo ataja el comando antes (2026-12-16)

**Qué pasó.** En un dia el #8 del 168 cambio cinco veces. El revisor freno la v18 dos veces y la v21 una, y casi todo lo que
encontro era mecanico: un tema que ya se habia ofrecido para ese lugar y no se eligio (dos veces), la lista de sets donde ya
estuvo un tema incompleta (dos veces), un corte por bombo que habia ido subiendo de 16 a 24 sin que el DJ lo dijera, y una nota
que afirmaba algo que nadie habia contado ("todos los de esta energia tienen cortes de 21 a 24": habia con 1, 15, 17 y 18).
Cada freno costo una vuelta entera. Y las herramientas de cada vuelta (juez, aplicar, opciones, ranking) se reescribian en la
carpeta temporal con un numero nuevo: el juez, la medicion por stems y la de cortes vivian solo ahi, con 270 temas medidos que
un reinicio borraba.
**Por qué.** La compuerta del final mira todo con la misma atencion, asi que lo que una maquina resuelve en un segundo se paga
con una revision entera y, si falla, con otra vuelta. Y lo que se escribe "para esta vuelta" en un lugar temporal no se
mejora: se vuelve a escribir, con los mismos huecos.
**Cómo se aplica.** Cuando la compuerta frena dos veces por lo mismo, ese chequeo pasa a un comando que se corre antes y avisa
solo (`scripts/cambiar_tema.py`), y la compuerta se queda con lo que no se mide. Lo que se ofrece queda registrado
(`data/opciones_ofrecidas.json`) para poder preguntarle a una maquina "ya se lo ofreci?". Una herramienta que se usa en dos
vueltas sale de la carpeta temporal a `scripts/` con su test, y sus mediciones a `data/`. Una frase con "todos" o "ninguno"
en una nota se escribe despues de contar.

## Un camino que nunca corrio no esta probado: ensayarlo entero antes de dejarlo borrar (2026-12-16)

**Qué pasó.** El borrado de listas viejas del pen por pantalla tenia tests y nunca habia corrido contra Rekordbox. El primer
ensayo (todo el camino y Cancel al final) paro tres veces seguidas, por tres cosas que ningun test veia: el pen aparecio
plegado; al desplegar una carpeta el OCR lee la flecha ("Playlists" pasa a "v Playlists") y la fila sube 3 px, y se la buscaba
desde la altura exacta de antes; y la carpeta a borrar tenia una gemela con el mismo nombre en la carpeta de al lado. La
segunda falla la habia atribuido a "Rekordbox tarda en desplegar" y agregue una espera que no arreglaba nada: lo vio una
captura con el OCR en el tiempo (2, 6 y 15 s despues del click).
**Por qué.** Los tests de una interfaz se escriben con lo que uno cree que la pantalla muestra. Lo que cambia al hacer click
(una flecha que aparece, una fila que se corre, un nodo que viene plegado) solo se ve corriendo. Y una explicacion
razonable de una falla ("tarda") se acepta facil si no se mira la pantalla en el momento.
**Cómo se aplica.** Una automatizacion que borra o escribe tiene un modo ensayo que recorre todo y no confirma, y se corre
hasta que pase limpio antes de la primera vez de verdad. Cuando falla, capturar lo que se lee antes y despues del paso que
fallo antes de suponer la causa. Una fila de pantalla no se busca por su posicion exacta de antes de un click: con la misma
tolerancia con que se agrupan las palabras en filas.

## Antes de medir contra la grilla de Rekordbox, alinear el audio con lo que decodifico Rekordbox (2026-12-16)

**Qué pasó.** Un pase marco el bombo 9 ms abierto al salir de Infusion. Midiendo el bombo contra la grilla, Infusion daba
+34 ms y los demas -4 ms: parecia una grilla corrida 38 ms, que en el CDJ con sync seria un bombo doble. No era eso.
Correlacionando el audio con la forma de onda que guardo Rekordbox en el ANLZ (PWV3, 150 por segundo), Python decodifica
los MP3 con encabezado LAME 25 ms antes que Rekordbox, y a Infusion (sin encabezado, el unico) igual. Descontado eso, la
diferencia real era ~10 ms, lo mismo que marco el render.
**Por qué.** librosa (mpg123/ffmpeg) recorta el retardo del encoder que el encabezado LAME declara; Rekordbox y el CDJ no.
Un MP3 viejo sin ese encabezado no se recorta en ningun lado. Entonces la misma grilla parece corrida o no segun el
archivo, y el error tiene el tamaño justo de un problema real.
**Cómo se aplica.** Antes de concluir que una grilla, un cue o un tiempo de Rekordbox esta corrido, medir el desfase del
decodificador contra el PWV3 de ese mismo tema y restarlo. Para la mezcla manda el render (`mezclar.py`), que corrige la
grilla tema por tema: si el render no marca golpe, la grilla sirve.

## Un empate de redondeo es una decision: decidirla a proposito (2026-12-15)

**Qué pasó.** Los cues se llevan a la frase de 8 compases con `round(compas / 8) * 8`. Un drop a mitad de frase (156) iba
al 160 y otro (132) al 128: `round` de Python redondea al par, asi que la mitad de los empates caia para cada lado. Dos
temas del set tenian el DROP cuatro compases despues del drop, y nadie lo habia elegido.
**Por qué.** El empate no es un caso raro: cuando la musica viene en bloques de 4, cae justo en la mitad de una frase de 8
bastante seguido (5 de 68 drops). Y los dos lados no valen lo mismo: un cue antes del momento deja escucharlo venir, uno
despues se lo pierde.
**Cómo se aplica.** Cuando un numero se lleva a una grilla y adelantarse no cuesta lo mismo que atrasarse, no usar `round`:
escribir hacia donde va el empate y por que, con un test en el valor justo de la mitad.

## "Mas bailable" se busca en el sub y en los medios, no en la densidad (2026-12-15)

**Qué pasó.** Pidio un tramo "un poco mas bailable" y un pool de peak time. Para tener con que medirlo se miraron los
temas en los que el dijo si o no al groove (`energia_percibida`, `groove_ok`). Los que si: sub ~56% de la energia y
medios+aire ~13.5%. Los que no: ~44% y ~19%. La densidad de eventos era parecida en los dos grupos.
**Por qué.** Lo que empuja en la pista es el grave que se siente en el cuerpo. Un tema lleno de cosas en los medios
(melodias, pads, voces) puede ser denso y no mover; uno con poco arriba y mucho sub, mover. No alcanza para predecir su
oido (Milo y Power Pink tienen mucho sub y no le movieron), pero si para ordenar candidatos.
**Cómo se aplica.** Para "bailable" comparar el balance de la receta (sub contra medios+aire) con el tema del lugar y con
los de sus veredictos de groove, no con la densidad. Y decirle que es una pista medida en 12 temas, no una regla.

## Un bajo sostenido no es un bombo: medir el breakdown con el detector de golpes (2026-12-15)

**Qué pasó.** Para sacar los breakdowns largos de un tramo se midio con `estructura.py`, que clasifica cada compas por
energia en bandas. Un compas sin bombo pero con el bajo sonando lo contaba como groove. Paradox daba 8 compases de
breakdown y tiene 40 sin bombo; Avalanche daba 4 y tiene 48. El tramo "corregido" tenia casi los mismos breakdowns que el
que el DJ habia pedido cambiar.
**Por qué.** La energia en graves no distingue un golpe de un sostenido. El que escucha un breakdown escucha que se fue
el bombo, aunque el bajo siga.
**Cómo se aplica.** El largo de un breakdown se mide con `plomo.mezcla.medir` (golpe de grave en cada tiempo, el mismo
de los cues): la corrida mas larga de compases con bombo en menos de la mitad de los tiempos. Y antes de usar una medida
nueva para filtrar, pasarla por los temas que el DJ ya juzgo: si los que el llamo largos no salen largos, la medida esta mal.

## Que un tema siga a otro se mide contra como TERMINA el otro, y por timbre (2026-12-15)

**Qué pasó.** El #8 se eligio por groove (densidad y sub) contra el promedio de Empathy. El DJ dijo que no tenia nada
que ver con el que se iba. Medido por stems contra los ultimos 24 compases de Empathy antes del mix-out, el que habia
gustado en ese lugar quedaba a 0.51 y el rechazado a 1.18.
**Por qué.** En el pase se oyen el final de uno y el cuerpo del otro. El groove dice cuanto empuja un tema, no a que
suena; y el promedio de un tema no es su final (Empathy termina mas oscuro y con menos sincopa que su medio).
**Cómo se aplica.** Para el tema que entra despues de X: medir el tramo de X que suena antes del mix-out con los stems,
comparar contra el cuerpo de cada candidato, y validar la medida con los que el DJ ya aprobo o rechazo en ese lugar antes
de elegir. Despues, el croma del pase para ver que no choquen.

## Chequear la unicidad con la misma regla con que se busca (2026-12-15)

**Qué pasó.** El plan de borrado del pen comprobaba que el nombre de la lista vieja fuera único comparando el texto
exacto. La pantalla, en cambio, la buscaba por parecido (OCR, 95% de letras iguales y sin signos). `Techno [PEAK]` y
`Techno (Peak)` son dos listas para la compu y una sola para la búsqueda. El cartel de confirmación usa el mismo
parecido, así que tampoco frenaba. Lo encontró un revisor antes del primer uso.
**Por qué.** "Es único" depende de con qué regla se busca. Si quien actúa compara más flojo que quien chequea, el
chequeo aprueba casos que la acción va a confundir.
**Cómo se aplica.** Antes de una acción destructiva que busca por nombre, contar las colisiones con la regla de la
acción, en las dos direcciones e incluyendo los elementos fijos de la pantalla. Si hay más de una, va a mano.

## Borrar lo viejo recién cuando lo nuevo ya está (2026-12-15)

**Qué pasó.** El primer `sync_pen.py` borraba las listas viejas del pen apenas el SYNC volvía. Pero "volvió" incluía
"no se vio progreso". Si el SYNC no había corrido, el pen quedaba sin la versión vieja y sin la nueva.
**Por qué.** Borrar es irreversible y copiar puede fallar callado. Si el reemplazo falla, dos versiones son un estorbo;
cero versiones es una noche sin set.
**Cómo se aplica.** Primero copiar, después leer el destino y verificar que lo nuevo está, y recién ahí borrar, en otro
paso. Esto vale para el pen, para las listas de Spotify y para cualquier reemplazo.

## Un contador que entra en un byte puede ser la parte baja de otro (2026-12-15)

**Qué pasó.** El lector del `export.pdb` tomaba la cantidad de filas de una página de un solo byte. En realidad son
13 bits repartidos en tres bytes. Una página con 284 filas se leía como 28, y faltaban temas en 21 a 23 listas por
copia del pen.
**Por qué.** Los ejemplos chicos entran en un byte, así que el error solo aparece cuando una página pasa las 255
filas, y entonces parece un pen mal exportado.
**Cómo se aplica.** Un número de un formato binario se lee según la especificación (para el pen,
`rekordbox_pdb.ksy`), no según los ejemplos. El test tiene que pasar el límite del byte.

## Un botón buscado por su texto puede estar dos veces (2026-12-15)

El Sync Manager tiene dos "SYNC >": iTunes → rekordbox a la izquierda y rekordbox → pen a la derecha. Buscar por texto
exacto no encontraba ninguno, y el primero que coincidiera habría sido el equivocado. Al automatizar una pantalla, primero
listar todo lo que se lee y decidir por posición cuál es el botón, con un test hecho con esa lectura real.

## Borrar una carpeta del pen no libera a sus hijas (2026-12-15)

**Qué pasó:** se renombró la carpeta del árbol. El SYNC creó la carpeta nueva en el pen con solo dos de sus ramas
(las que habían entrado hacía un día) y con la subcarpeta de puentes vacía. Al borrar la carpeta vieja del pen, el
siguiente SYNC no creó las ramas que faltaban.

**Por qué:** el Sync Manager decide qué copiar mirando el mapeo del pen (`playlists3.sync`) y la fecha de cada nodo
en `masterPlaylists6.xml`. La carpeta tenía fecha nueva por el renombre, pero sus hijas no, y en el mapeo las hijas
seguían apuntando a la carpeta vieja. Borrar esa carpeta desde Rekordbox no limpió el mapeo de lo que tenía adentro.

**Cómo se aplica:** al renombrar o mover una carpeta, `marcar_cambio` va sobre la carpeta **y todo lo que contiene**,
con Rekordbox cerrado, antes del SYNC. Si ya pasó, se marca lo que falta y se sincroniza de nuevo. El orden en el pen
sale bien porque el Sync Manager reordena los hermanos según la compu. Después de un sync, abrir la carpeta en el
pen y contar: que la carpeta esté no quiere decir que esté completa.

Un camino paralelo: cada alternativa entra y sale por los vecinos del set

**Que paso.** El 2026-12-15 pidio que el pool del 168 fuera "un set paralelo": cada tema del set con una o dos variantes,
para poder irse por otro lado en el momento.

**Por que.** Una variante que solo se parece al tema que reemplaza no se puede usar en la cabina: tiene que entrar desde el
tema anterior del set y salir al siguiente. Y para que sea un camino, y no una pila de sueltos, la variante de un lugar
tiene que mezclar con la del lugar siguiente.

**Como se aplica.**
- La alternativa del lugar N se mide en key, BPM y groove contra el N-1 y el N+1 del set, no contra el N.
- La vara es la del par original cuando el set ya la rompe. Pulente 4A va a Metro 12A: exigirle a la alternativa 2 pasos
  de rueda dejaba ese lugar sin ninguna.
- Las primeras variantes se eligen juntas, como un camino de costo minimo (Viterbi), sin repetir obra ni version y con el
  tope por artista contando remixers y lo que ya hay en el set. Elegidas de a una, cada lugar se lleva al mejor tema y el
  camino no encadena.
- Se renderiza el camino entero y cada cruce: el tema anterior del set, la alternativa, el tema siguiente del set.
- En la lista van primero las del camino, en orden de lugar (se escucha como un set), y despues las segundas variantes.
- El camino tambien pasa por el juez de los pros. Elegido premiando la rueda quieta salio "demasiado prolijo": 5% de pases
  de 3 o mas, cuando los pros van de 15% a 67%. Sin premio, se lleno de pases de 2 (29%, el techo es 21%). Los pros se
  quedan o saltan lejos, casi nunca 2. El costo que paso: 0 pasos 0, 1 paso 0.4, 2 pasos 1.3, 3 o mas -0.3 (siempre dentro
  de la vara del par original).

---

## "Mas progressive" se midio: menos medios, y lo que tocan los de progressive clasico

**Que paso.** El genero no distingue nada: 21 de los 22 temas del 168 dicen Progressive House. Medido por receta, el 168
tiene 17% de su energia en medios y aire. Los 386 temas de la biblioteca que aparecen en setlists de Cattaneo, Guy J, Nick
Warren, Digweed, Sasha, Mellino o Rada tienen 14%, igual que la mediana de la biblioteca.

**Por que.** El 168 se armo hacia "color, emocion, brillo", con Empathy como referencia, y eso es justamente mas medios.

**Como se aplica.** Para "mas progressive", medios y aire por debajo del tema que se reemplaza, y prioridad a lo que tocan
esos DJs. Es una lectura del pedido, no algo que el DJ dijo: se le avisa con el numero y su escucha la corrige.

---

## Filtrar por "ya esta en Spotify" trae solo lo que ya estuvo en sets

**Que paso.** `data/spotify_matches.json` se llena cuando se publica un set. Entre los candidatos con match, casi todos
habian estado en sets suyos, y el primer camino paralelo salio con 20 usados de 22.

**Por que.** El cache es un efecto de lo que ya se publico, no un indice del catalogo.

**Como se aplica.** Primero se elige con la medida. Despues se buscan en Spotify (`spotify_sync.Spotify.buscar`, con la
duracion del archivo) los que no tienen match y nunca estuvieron en un set. El 2026-12-15 fueron 95 busquedas y aparecieron
los 95, con el nombre verificado uno por uno.

---

## Un agregado se ubica por como esta hecho el set

**Que paso.** Metro y Grey Area entraron al 168 sin sacar nada. Los ubique por historial y por los pros, y corrigio: "que
sea conforme a como esta hecho el 168, segun tu criterio de dj".

**Por que.** El set ya tiene su forma: donde crece, donde respira, que tramo es de que color. Un agregado puesto donde
dice la estadistica de otros puede caer en el medio de un momento que ya estaba armado.

**Como se aplica.**
- Mirar como crece el set y en que tramo va el color del agregado.
- Lo que estaba no se mueve.
- El pase que se abre tiene que seguir funcionando: se renderizan el par de antes y el de despues.

---

## Un puente reparte el cambio, y el volumen se mide en el tramo entero

**Que paso.** Entre Empathy y Nobody Knows ("mas tecnoso") el DJ pidio "una buena transicion". Los dos temas del medio
combinaban con el de antes, y todo el salto caia en el ultimo pase.

**Por que.** Un puente sirve si cada pase se lleva una parte del cambio. Si uno solo se lleva casi todo, no es puente.

**Como se aplica.**
- Antes de elegir, mirar los dos extremos: que cambia entre ellos (nivel de la melodia, acordes, sincopa, bajo) y que no.
- Los del medio se eligen de a pares, repartiendo el salto.
- El volumen se mide renderizando el tramo entero. En un pase suelto, el final recortado da saltos que no existen.

---

## "Sin perderlos" es una lista al lado, no un veto

**Que paso.** Al pedir cambiar cuatro temas del 168 dijo "sin perderlos y dejarlo en un pool".

**Como se aplica.**
- El set tiene su lista "NNN · Pool · ..." en Spotify, y en Rekordbox y en el pen si la va a tocar.
- Queda en el campo `_pool` de `data/set_targets/set_NNN.json`, con ids reales.
- En `energia_percibida.json` cada tema lleva `_no_es_veto_NNN`.
- Un tema del pool puede volver al set sin volver a preguntar si gusta.

---

## La key de la tienda puede ser la mayor de la misma tonica

**Que paso.** Love It: Muzpa y el analisis de audio dicen 9B, Rekordbox dice 6A. Es sol mayor contra sol menor. Paso lo
mismo con Kaleidoscope y con Nanda.

**Por que.** Con acordes ambiguos el detector duda entre el mayor y el menor de la misma tonica.

**Como se aplica.** Despues de importar, el juez se corre otra vez con la key de Rekordbox, que es la que el DJ ve en el
CDJ. Si cambia algun pase, se le avisa. Antes de importar se usa la de la tienda, sabiendo que puede moverse.

---

## La energia de un tema recien importado se mira antes de usarla

**Que paso.** Impossible entro con E3.6. El bajo arranca en el segundo 0 y la formula lo toma como desconocido. Ademas tomo
como breakdown el respiro corto de 4:56, y no el grande de 3:22 a 4:09.

**Como se aplica.** Una E menor a 4 en un tema de progressive es sospechosa, como el 1.4. No se corrige a mano: se estima
por receta y se marca. Arreglar la formula sigue pendiente.

---

## El sync al pen no borra: una lista renombrada entra como nueva

**Que paso.** Despues de pasar de v8 a v13 con nombres nuevos, el pen tenia las listas nuevas y tambien las 14 viejas.

**Por que.** El Sync Manager compara el Timestamp de cada nodo y agrega lo que falta. Lo que ya no existe en la PC no lo
saca del pen.

**Como se aplica.** Si se renombraron listas, despues del sync se leen las del pen con Rekordbox cerrado
(`scripts/read_pen_playlists.py`) contra las recetas, y las viejas se borran en el pen, en las dos bibliotecas.

---

## Borrar listas en el pen: leer el nombre dos veces y buscar el boton por OCR

**Que paso.** Las 14 viejas se borraron desde la interfaz de Rekordbox: clic derecho, Delete Playlist. El primer intento
clickeaba OK en una posicion fija. El dialogo cambia de ancho segun el nombre, y en los nombres cortos caia en Cancel.

**Como se aplica.**
- Ensanchar la barra lateral hasta leer el nombre entero.
- Confirmar el nombre en la fila y en el texto del dialogo, con el OCR de Windows (`Windows.Media.Ocr`).
- Buscar el boton OK por OCR, nunca por coordenada.
- Contarla como borrada recien cuando la fila desaparece.
- La biblioteca de la PC no se toca aunque el dialogo diga "all synced devices". Verificado: 303 listas y 3304 temas,
  antes y despues.

---

## Un script que dice "listo" sin mirar el resultado miente

**Que paso.** El ayudante de borrado imprimio BORRADA veinte veces mientras clickeaba Cancel.

**Por que.** Informaba la accion que hizo, no el estado en que quedo.

**Como se aplica.** Toda accion termina leyendo el estado que tendria que haber cambiado: la fila ya no esta, la lista de
Spotify leida coincide con la receta, el pen leido coincide con Rekordbox, la unidad ya no esta montada. Si no se puede
verificar, se informa como "hecho sin verificar".

---

## Si el pen no se expulsa, Windows dice quien lo tiene

**Que paso.** El verbo Expulsar del Explorador no hacia nada, porque el SanDisk figura como disco fijo. La expulsion pedida
al dispositivo USB devolvia veto 6. El evento 225 de Kernel-PnP nombraba a dllhost con vp9fs.dll: Docker Desktop y WSL
montan las unidades por Plan9 y las retienen.

**Como se aplica.** `scripts/expulsar_pen.ps1` pide la expulsion al padre USB, verifica que la unidad ya no este y, si
sigue, muestra el evento 225. Con Docker: `docker stop` del contenedor, `docker desktop stop` y expulsar de nuevo. Lo que se
para se avisa para que lo levanten, porque odonto-mariadb no se reinicia solo.

---

## Por wsl.exe desde Git Bash se pierden las variables

**Que paso.** Un chequeo adentro de docker-desktop dio "no montado" porque la variable llego vacia. Git Bash convierte las
rutas y wsl.exe vuelve a interpretar la linea.

**Como se aplica.** El script se pasa por la entrada estandar: `MSYS_NO_PATHCONV=1 wsl.exe -d X sh -s <<'EOF' ... EOF`. Y si
la salida de un chequeo se ve rara (vacia, con una ruta cortada), primero se chequea el chequeo.

---

## Antes de pisar una lista de Spotify, ver que siga como la dejaste

**Por que.** El DJ escucha en Spotify y saca o mueve temas desde el telefono. En el 168 v5 saco tres y saco Get Down. Pisar
la lista sin mirar le borra lo que curo.

**Como se aplica.** Se leen los items y se comparan con lo ultimo que se publico. Si no coinciden, lo que hizo el entra
primero al registro. Despues de escribir, se lee otra vez.

---

## Al pasar a Rekordbox, cada id provisorio se cambia por el real, tambien en el pool

**Que paso.** Lo bajado de Muzpa vive como `muzpa:NNN` en la receta hasta que se importa. Cambie los del set y quedo sin
cambiar Nobody Knows en el pool. Lo encontro el revisor.

**Como se aplica.** Despues de importar se busca "muzpa:" en `set_targets`, en los configs y en `arboles`, incluido
`_pool`. Tiene que dar cero antes de escribir Rekordbox.

---

## Si la medida ya fallo con su oido, no se elige mejor con ella: se le dan opciones

**Que paso.** Seis reemplazos del 168 elegidos por parecido medido (tres al promedio del tramo, tres a Empathy), seis
rechazados. La segunda medida se habia validado contra lo que el DJ ya habia sacado (0.76 de los pares) y fallo igual:
esa validacion era con 14 temas y sin replica en otro set.

**Por que.** Con pocos temas cualquier rasgo separa algo por azar. Probado despues con vara fijada de antemano (AUC
0.65 en el 168 y 0.60 en los 165-167), no paso ninguno: receta, embeddings de audio, tema ya tocado, artista que toca
mucho. Lo que se mide sirve para saber si dos temas empalman, no si le van a gustar.

**Como se aplica.**
- La medicion descarta lo que no empalma (key, BPM, groove, graves). Lo que queda lo elige el DJ.
- Tras un rechazo, entra un tema en el set y va al lado una lista corta de opciones por lugar, numerada.
- Una medida de gusto se valida en un set y se replica en otro antes de usarla para elegir.

---

## Si el DJ nombra una referencia, se mide contra ella sola, y antes se verifica que este medida

**Que paso.** En el 168 (2026-12-11) los reemplazos se eligieron por parecido al promedio de los otros temas del
tramo. El tema que el DJ tenia en la cabeza, Empathy, no entraba en ese promedio porque no estaba en el indice:
su receta existia, pero `groove_index.json` no se habia regenerado. Salio Kromaky, que contra Empathy queda en el
puesto 1018 de 2860. Su respuesta fue "muy lejos de lo que quiero, no se que te paso", y saco los tres reemplazos
de Spotify.

**Por que.** El promedio de siete temas distintos cae en un sonido generico que no se parece a ninguno. Y un tema
sin medir no falla: el filtro lo saltea sin avisar, asi que el resultado parece completo.

**Como se aplica.**
- Cuando el DJ dice "la onda de X", X es la referencia unica. El parecido se mide contra X, no contra la familia.
- Antes de buscar, confirmar que la referencia y los vecinos tienen medida. Si a alguno le falta, medirlo de la
  receta o regenerar el indice. Que un tema tenga receta no quiere decir que este en el indice.
- Validar la medida con lo que el ya decidio: lo que saco tiene que quedar mas lejos de la referencia que lo que
  dejo. En el 168, 37 de 49 pares (0.76).

---

## Liberar espacio: se borra lo que se rehace solo; lo unico se copia y se verifica antes

**Que paso.** El 2026-12-01 C: tenia 2 GB libres y el DJ pidio "libera espacio coherentemente". 31 GB eran caches y
versiones superadas que un script rehace solo:
- el cache de Demucs (`separar.py`): 16 GB, con entradas de renders propios que ya no existian, mas 4.5 GB de recortes
  de entrada que nadie vuelve a leer;
- el cache del estudio;
- transiciones de prueba de las mezclas.

Otros 64 GB no tenian quien los rehiciera: masters de video, mezclas, stock y Descargas.

**Por que.** Si se borra sin clasificar, se va algo unico. Si no se borra nada, el disco se llena y rompe los renders:
hubo MemoryError y tomas cortadas. Ademas, cuando la clave de un cache incluye la fecha del archivo (`separar.py`), la
entrada de un render que despues se piso queda huerfana para siempre: nadie la vuelve a pedir y nadie la borra.

**Como se aplica.**
- Clasificar por si tiene regenerador, no por tamano. Se borra sin preguntar:
  - lo que un script rehace solo: cache, recorte, prueba;
  - una version superada que ningun archivo vigente cita (grep en `data/`, `docs/`, `.claude/` y en los arreglos
    vigentes).
- Lo que no tiene regenerador se consulta. Si sale de C:, primero se copia a otro disco y se compara archivo por archivo
  por SHA-256. Despues se borra solo lo verificado.
- Avisar cuando la copia del disco externo queda como la UNICA, porque cambia lo que significa perder ese disco.
- Todo cache lleva tope: ver "Un cache sin tope es un disco lleno con retraso". El de Demucs todavia no lo tiene.

---

## La fuerza de ataque no es el volumen: el acento se mide en nivel

**Que paso.** Para copiar los acentos de los hats de Keep My Letters (2026-11-30) se uso la fuerza de ataque
(`librosa.onset.onset_strength`) de cada semicorchea. Daba la semicorchea "e" al 53% del contratiempo; medida como
nivel (dB RMS de los primeros 30 ms) esta 18 dB abajo. Cuatro versiones tocaron el patron al reves (las "e" fuertes y
las "a" suaves) y la metrica de QA, hecha con la misma fuerza, no lo veia.

**Por que.** La fuerza de ataque es el AUMENTO de energia, promediado en bandas de mel en escala logaritmica: depende
de lo que sonaba justo antes y de bandas casi vacias, no de cuanto suena el golpe.

**Como se aplica.** Para saber SI hay un golpe y donde cae, fuerza de ataque. Para cuanto suena (acento, velocity,
balance por semicorchea), nivel en una ventana corta despues de la grilla (`ritmo_real.niveles_db`). Y la velocity
se traduce con la respuesta medida del instrumento (el hat de AG Techno Kit: 0.19 dB por punto), no linealmente.

---

## Las tomas de Live salen tarde contra sus notas, y cada instrumento distinto

**Que paso.** El DJ sobre kml27: "la siento a destiempo en la parte de mayor energia". Midiendo cada toma contra sus
propias notas MIDI: hats +20 ms, bajo +12, shaker +6, clap -6 (aunque hats, shaker y clap son del mismo kit), y el
kick del estudio +8.7 contra el real -5.8 por una rampa de ataque de 28 ms. Contra el real, en el drop: kick +15 ms,
hats +27, bajo +29, y la voz (la del real) en 0.

**Como se aplica.** Despues de grabar una toma, medir su corrimiento contra sus notas y correr su `desde_s`; despues,
el tiempo de cada capa contra la misma capa del real en el drop (`qa_tema.py`, "tiempo por capa", tope 6 ms). Un
desfase de 10-15 ms entre capas no se ve en ninguna metrica de espectro ni de ritmo promedio, y se oye como desprolijo
justo donde suena todo junto.

---

## La grilla se mide en el bombo del stem, antes de transcribir nada

**Que paso.** Veinticuatro versiones del calco de Keep My Letters (2026-11-28 a 11-30) usaron la grilla del real en
0.32 s. El bombo arranca en 0.21 s: 110 ms antes, 0.9 de semicorchea a 122 BPM. La transcripcion cuantizo cada nota
del bajo una semicorchea antes de donde estaba, asi que el bajo golpeaba justo antes de cada bombo, fuera del
sidechain, y la voz real entraba adelantada. El DJ: "es horrible". Las varas de timbre y de espectro decian que
kml23L era la mejor de la serie, porque 110 ms no cambian ni el espectro ni el croma por compas.

**Por que.** Un error de grilla menor a un pulso no lo ve ninguna medida por compas ni por ventana larga, y la
grilla se habia sacado una vez, a ojo, y nunca se verifico. Ademas el transcriptor pone notas donde el stem tiene
ataque, y en un stem de bajo de Demucs el bombo filtrado tambien es ataque: aun corrida, la transcripcion acertaba
45% de los golpes del bajo.

**Como se aplica.** Antes de transcribir o de comparar ritmo contra un real: el ataque del stem de bateria en grave
tiene que caer en las semicorcheas 0, 4, 8 y 12 de cada compas (`scripts/ritmo_real.py` lo verifica y corta si no).
El ritmo de un instrumento se mide directo del stem, semicorchea por semicorchea; las alturas pueden venir de la
transcripcion. Y siempre que una vara diga "mejor" y el oido diga "horrible", buscar primero lo que la vara no ve
(tiempo, afinacion, fase), no una dimension mas de timbre.

---

## Antes de iterar el sonido, verificar que la musica este en fase con el real

**Que paso.** Dieciocho versiones del calco de Keep My Letters (2026-11-28 a 11-30) se iteraron en timbre, efectos
y mezcla con el bajo y los acordes 4 compases corridos: el loop se repetia desde el compas 0 del tema y la
transcripcion arrancaba en el 164. El bajo tocaba debajo de acordes que no eran los suyos y el drop entraba a mitad
de la progresion. Se encontro midiendo el croma por compas contra el real: -0.17 en fase, +0.80 corrido 4.

**Por que.** Todas las varas que se usaban (espectro por octava, timbre por stem, balance por seccion) son ciegas
a la altura: dos temas con las mismas notas corridas miden igual.

**Como se aplica.** Antes de la primera vuelta de sonido, croma por compas de bajo y acordes contra el real, con
corrimientos de -8 a +8 compases: si el maximo no esta en 0, la musica esta corrida. Y siempre que un material
transcripto de un compas N se repita en un loop, el loop tiene que caer con N en su lugar.

---

## Varios temas del artista para rasgos discretos; uno solo copia sus excepciones

**Que paso.** Calcando un solo tema (KML) se copio su cola de reverb de 0.23 s en el melodico. En cinco originales
de Simon esa cola es 0.05 s en los cinco: KML era la excepcion. Con el kick (suena 40-63% del pulso) y los
fantasmas de semicorchea de la percusion paso lo mismo.

**Como se aplica.** No contradice "los promedios de un estilo no suenan a un tema": el promedio del espectro no
sirve como objetivo. Lo que si sirve de varios temas son los rasgos DISCRETOS de produccion (cola de reverb, largo
del kick, patron de fantasmas, cuanto bombea cada capa): si aparecen en todos, son del productor; si el tema que se
calca no los tiene, el calco esta copiando una excepcion. `traducir.py` sobre el drop de cada uno los da.

---

## Live graba varias pistas a la vez si se arman al final

**Que paso.** Para que los instrumentos los toque Ableton (2026-11-30) cada pista MIDI con su preset se graba por
una pista de audio que la toma de entrada. Tres trampas: cargar un preset por el browser selecciona y auto-arma su
pista MIDI y desarma las de grabacion; mandar 8000 notas de a una por OSC atraganta a Live; y Live escribe y
renombra las tomas recien al deshacerlas, asi que una diferencia de conjuntos de archivos las pierde.

**Como se aplica.** `scripts/live_instrumentos.py`: las pistas de grabacion se arman despues de cargar todo y se
verifica el armado; las notas van de a 64 por mensaje esperando respuesta entre tandas; las tomas se buscan por
nombre de pista y fecha despues de deshacer; una pista "Marca" con un rim en el pulso 0 da el inicio exacto; un
Utility a -6 dB despues de cada instrumento evita que la toma llegue a 0 dBFS.

---

## Excluir por nombre en robocopy excluye sin distinguir mayusculas

**Que paso.** El respaldo excluia las Vistas (hardlinks de la biblioteca) con `/XD Vistas`; robocopy tambien
salteo `.claude/skills/vistas`, y la verificacion en Python (que si distingue) lo dio por faltante.

**Como se aplica.** Lo que se excluye por ser de un lugar se excluye por RUTA completa; por nombre solo lo que se
llama igual en todos lados (.venv, __pycache__), y comparado igual en la copia y en la verificacion.

---

## Un sonido elegido solo se vuelve a medir en la mezcla, y en toda la banda donde vive

**Que paso.** Para "usa los instrumentos de Simon" (2026-11-29) cada fuente se eligio por `barrido.py` contra los
stems de Keep My Letters, sin la cadena de la pista. Tres cosas salieron mal en la mezcla y ninguna se veia en el
barrido: el clap que gano solo (0.39) quedo peor que el viejo en la mezcla (0.62 -> 1.30); el kick que gano en
30-150 Hz puso +9.6 dB en 125 Hz, porque su cuerpo vive en 125-250 y la banda no lo miraba; y sacarle a cada pista
la EQ del sonido viejo dejo el bajo nuevo +25-47 dB arriba de 1 kHz, que es el brillo que aparecio en el breakdown.

**Por que.** El barrido compara FORMA en una banda, no nivel ni lo que pasa afuera de la banda, y no ve lo que
Demucs hace con la mezcla entera. Una fuente elegida sin cadena tampoco trae su EQ: la vieja estaba afinada para
otro sonido.

**Como se aplica.** La banda del barrido cubre todo el instrumento (kick 30-400, no 30-150). El ganador entra con su
volumen igualado por RMS y sin la EQ vieja, y despues se mide la FORMA de su stem de Demucs contra la del real en la
mezcla (`forma por octava`): lo que sobra o falta ahi es la EQ nueva. Un sonido no queda elegido hasta pasar la
mezcla.

---

## Lo que el artista dice que usa no es una receta

**Que paso.** Simon Vuarambon produce con un Moog Minitaur y un Virus Snow (la unica entrevista que hay). Los 16
patches "Moog" de Surge midieron entre 1.17 y 4.6 contra el bajo de Keep My Letters; el mas parecido (0.62) se llama
"Vaguely Latelyish" y no tiene nada de Moog en el nombre. Los tipo Virus/Juno tampoco ganaron en los acordes.

**Como se aplica.** El equipo de un productor sirve para saber donde buscar, no para elegir. Se elige midiendo
contra un tema suyo; el nombre del patch no dice como suena.

---

## El disco que desaparece puede ser el pagefile

**Que paso.** Con cuatro procesos de Surge en paralelo (1.3 GB cada uno) y un render largo, la RAM quedo en 1.8 GB
libres y Windows agrando `C:\pagefile.sys` a 22.8 GB: el disco paso de 8.3 GB libres a 56 MB en quince minutos sin
que ninguna carpeta creciera, y el render fallo al escribir.

**Como se aplica.** Si el disco se vacia y las carpetas no explican la diferencia, mirar `pagefile.sys` y la RAM
libre antes de borrar nada. Los barridos con Surge van de a dos procesos como mucho. El pagefile vuelve a su tamano
al reiniciar.

---

## Live sin exportar: stems secos adentro, Resampling afuera, el master en Python

**Que paso.** Con Live en Trial y un puente OSC que no escribe automatizacion ni llega al master (2026-11-29), los
efectos de Live igual se pudieron usar: el estudio exporta los stems sin sus reverbs ni delays, cada uno entra a
Live como clip de audio (Live 12: `ClipSlot.create_audio_clip`), pasa por una cadena fija de dispositivos, y el
master se graba por Resampling. La toma se alinea contra la suma de los stems por correlacion (la escena arranca
hasta un compas tarde) y se le pone el master del estudio.

**Por que.** El movimiento (curvas, filtros que se mueven) necesita automatizacion y eso lo tiene el estudio; el
color (compresion, saturacion, reverbs) no necesita moverse y eso lo puede poner Live. Separar las dos cosas
evita pelear con lo que el puente no puede.

**Como se aplica.** `scripts/live_efectos.py <stems secos> <cadena.json>`. Los parametros de Live se ajustan al
valor que muestra la pantalla, pero los que cambian de unidad (ms/s, Hz/kHz) o tienen rango -1..1 o son listas se
escriben en crudo (`raw:`) o por Hz: la busqueda por pantalla dejo un Decay en 60 s y un Transients al maximo.
Leer SIEMPRE lo que quedo (el script lo imprime) antes de grabar 7 minutos.

---

## El brillo de una seccion no se arregla en el master

**Que paso.** Con los efectos de Live el drop quedo 3.5 dB brillante en 4-8 kHz contra Keep My Letters y el
groove 7 dB oscuro en 8-16 kHz. Bajar el drive y la saturacion no movio el drop (E048, refutada): el brillo eran las
colas de eco y reverb de voces y melodico, que suenan en el drop y no en el groove. Un shelf de master arreglaba el
drop y hundia el groove.

**Como se aplica.** Antes de corregir un balance espectral, ver si el desvio tiene el mismo signo en todas las
secciones. Si cambia de seccion en seccion, la causa es una capa que entra y sale: se corrige en esa capa (el
filtro del eco, el EQ de la reverb), no en el master.

---

## Los promedios de un estilo no suenan a un tema

**Que paso.** El 2026-11-29 la maqueta se llevo al rango (IQR) de 24 temas de Simon Vuarambon en 15 de 18 rasgos:
balance espectral, ancho, largo del breakdown, drop final, LUFS, kick. El DJ: "EMPEORO, no tan robotico". Despues
se calco UN tema suyo entero (Keep My Letters): la curva de cada stem compas a compas, su bajo y sus acordes, sus
efectos medidos, su balance por seccion. Lo robotico medido bajo de 33% de compases clonados a 3%.

**Por que.** Un promedio no tiene musica: ningun tema de Simon tiene el balance mediano, el ancho mediano y la
forma mediana a la vez, y lo que hace que un tema suene vivo (que algo se abra durante 30 compases, que el bombo se
vaya en 6, que la voz cante ahi) no aparece en ningun rasgo global. Un tema real es una solucion coherente; un
promedio de veinte es una lista de restricciones.

**Como se aplica.** Para "que suene a X": elegir un tema de X (uno que el DJ marco), separarlo entero con Demucs
y calcar su mapa por stem (`mapa_stems.py`, `calco_kml.py`), su material (`copiar_tema.py`) y sus efectos
(`traducir.py`). El rango del estilo sirve para no arreglar lo que esta bien, no como objetivo.

---

## Lo robotico se mide: clones, dinamica de golpes, y la bateria adelante

**Que paso.** Contra Keep My Letters, a8b y vu4 tenian el micro-tiempo del real (~9 ms) y aun asi sonaban a
maquina. Lo que los separaba: 33% de compases identicos al de 16 despues (el real 13%: el loop teselado), golpes
que variaban 2.1-2.3 dB de intensidad (el real 3.3), y una mezcla con la bateria adelante: bajo 4-5 dB y melodico
4-6 dB por debajo del real en todas las secciones. Un loop de bateria quieto adelante y la musica atras.

**Como se aplica.** `robotico.py` en cada vuelta (clones, repeticion a 16, dinamica, micro-tiempo, novedad) y el
nivel de cada stem por seccion contra el real. Un loop de 16 compases da clones a 16 por construccion: el loop
tiene que ser mas largo que la ventana que se compara (con 32 compases, 0-3%).

---

## Una curva por compas interpolada llena los agujeros

**Que paso.** kml1 seguia la curva del real con un punto por compas y rampa lineal entre puntos. Donde el real
salta (el agujero antes del drop, la vuelta del bombo en el compas 80) la rampa subia todo durante el compas
anterior: el agujero quedaba lleno y la entrada perdia el salto.

**Como se aplica.** Al convertir una curva medida por compas en automatizacion, donde salta mas de ~6 dB de un
compas al otro se sostiene el valor hasta el borde (escalon); la rampa solo donde el real tambien rampea.

---

## Demucs reparte distinto la mezcla propia: separar las dos antes de comparar balances

**Que paso.** Nuestros stems son los buses puros y los del real salen de Demucs. Separando tambien kml3 con Demucs,
Demucs le corria +2 dB al bajo (se lleva parte del bombo) y +1.4-3.4 al melodico respecto de los buses. Sin esa
correccion los +4 dB que "faltaban" de bajo y melodico eran +2.

**Como se aplica.** Para comparar el balance entre stems contra un real separado con Demucs, separar UNA vez la
mezcla propia con Demucs, medir la diferencia con los buses y descontarla en las vueltas siguientes.

---

## Un estilo es un rango de muchos temas, no un tema

**Que paso.** La maqueta se midio durante dos dias contra Interlocutor (Kebin Van Reeken), y todo lo que no se le
parecia se trataba como defecto: se saco "barro" de 250-400 Hz, se subio el bajo a Re2. Cuando el DJ pidio el
sonido de Simon Vuarambon (2026-11-29) se midieron 24 temas suyos: ese barro esta adentro de su rango, y lo que de
verdad separaba la maqueta de el (sub, aire, ancho, la forma) no aparecia contra Interlocutor porque Interlocutor
tambien lo tenia. Contra el IQR de Simon, Interlocutor mismo cae afuera en 9 de 18 rasgos.

**Por que.** Un tema solo mezcla el estilo con sus rarezas, y no hay forma de separarlas mirando ese tema. Con
veinte, lo que todos comparten se vuelve un rango estrecho (el pico grave de Simon cae en 47-51 Hz en 24 de 24
temas, en cualquier tonalidad: es el bombo) y lo que varia se vuelve un rango ancho que no hay que perseguir
(su 20-40 Hz va de -5 a +5.5).

**Correccion, el mismo dia.** vu4 entro al IQR de Simon en 15 de 18 rasgos y el DJ dijo "EMPEORO, no tan
robotico". Lo que se sostiene es la mitad del diagnostico: medir contra un tema solo confunde sus rarezas con el
estilo. Lo que no se sostiene es la receta: llevar los promedios globales (balance, ancho, proporciones de forma)
al rango del estilo NO hace que algo suene a ese estilo, y puede empeorarlo. Ver "Los promedios de un estilo no
suenan a un tema".

**Como se aplica.**
- Para saber que es parte de un estilo, medir todos los temas de X que haya (`vara_estilo.py`, `perfil_estilo.py`):
  un rasgo de IQR ancho no es parte del estilo, y lo que se iba a "arreglar" puede estar adentro.
- Para que algo SUENE como X, calcar un tema de X entero (ver arriba), no perseguir el IQR.
- Un tema solo sirve para copiar una forma o un gesto (el calco), no para decidir si algo esta bien.
- Antes de "arreglar" algo medido contra una referencia, ver si el estilo lo tiene.

---

## El ancho que no se mueve esta en otra pista: medir la correlacion por bus

**Que paso.** El grave de vu2 media 0.95 de correlacion L/R (Simon 0.99). Se hizo mono el grave del bus melodico,
que tenia los sintes con chorus, y el numero no se movio (E045, refutada). Medido por bus, el melodico ya estaba
casi mono en el drop; el estereo estaba en el bus del BAJO (0.86), porque el patch de Surge lo trae. Mono el bajo
hasta 250 Hz: 0.99.

**Por que.** La correlacion de la mezcla la pone la pista estereo mas fuerte en esa banda, y en el grave esa es el
bajo aunque uno "sepa" que el bajo es mono. Un patch o un sample pueden traer chorus, unison o un Haas escondido.

**Como se aplica.**
- Antes de cambiar el ancho de nada, medir la correlacion por bus en la banda que falla (los stems de cada render
  lo permiten) y tocar el que la baja.
- Lo mismo para un exceso de banda: el 400-630 del drop no era el rodado que se sospechaba sino el pad, con un
  barrido de pasaaltos hasta 100 Hz que nadie miraba. El aporte por pista (render solo con el kick, por el
  sidechain) lo dice en 20 segundos.

---

## Un laboratorio chico no mide la misma ventana que el tema

**Que paso.** En el laboratorio de 16 compases del drop (2026-11-29) el 400-630 Hz quedo adentro del rango de
Simon (+0.6). En el render entero, medido del compas 8 al 24 del drop como se mide a Simon, dio +2.5. En esos
compases suena el rodado que se abre y el pad barre su pasaaltos; en los primeros 16 no del todo.

**Por que.** Las capas que entran o se abren a mitad de seccion no estan en la ventana corta, y la ventana del
laboratorio no era la de la vara.

**Como se aplica.** El laboratorio sirve para descartar rapido; lo que decide se confirma en el render largo, en
la MISMA ventana en que se midio la referencia. Si difieren, la diferencia dice que capa entra despues.

---

## La referencia se alinea por un golpe, no por un numero

**Que paso.** Durante todo el calco del breakdown (2026-11-28 y 29) los stems de Demucs del real se leian desde
10.04 s, un numero que venia de antes. Medido, el primer golpe del drop caia en el compas 39.48 del stem, no en el
40: la referencia estaba medio compas corrida. Con eso las cuatro frases de voz "entraban un compas antes que las
del real", la bateria del principio del breakdown "estaba 6 dB alta" y el agujero parecia de un compas. Alineado
por el golpe (9.02 s), las voces caian un compas antes de verdad, pero la bateria estaba casi bien y el agujero
era de dos compases.

**Por que.** Una curva por compas corrida medio compas mezcla cada compas con el vecino: las transiciones se
corren y se ablandan, y cualquier correlacion contra ella mide la mitad de lo que deberia. Un desfasaje asi no se
ve en el numero final: da correlaciones de 0.7 en vez de 0.9 y parece un defecto de la copia.

**Como se aplica.**
- Antes de comparar curvas por compas, ubicar el mismo evento en los dos lados (el primer golpe del drop, el
  agujero) y alinear por ahi. Un offset heredado se verifica cada vez que cambia el fragmento.
- Si una comparacion da "todo un poco corrido en el mismo sentido", sospechar de la alineacion antes que del
  arreglo.

---

## Un pasaaltos suave no saca un sub, y el patch puede traer uno escondido

**Que paso.** El drop no pasaba de -10 LUFS (2026-11-28). En 20-40 Hz habia +5.5 dB contra el real. El bajo
estaba en Re1 (37 Hz) y el patch de Surge ("Basses/Theme") trae un sub-oscilador una octava abajo: aun tocando
Re2 el pico del stem quedaba en 37 Hz. El pasaaltos de 28 Hz que tenia el kick era el `HighpassFilter` de
pedalboard, de 6 dB por octava: no le sacaba nada. Con el bajo en Re2 y un `LadderFilter` en `HPF24` a 50 Hz, el
master pudo subir 1.3 dB antes de saturar y la distancia del calco bajo de 1.12 a 0.93.

**Por que.** El grave que no se oye se come el techo igual: el limitador ve los picos del sub, el LUFS casi no lo
cuenta (la ponderacion K lo atenua). Y la nota escrita no dice donde esta la energia: lo dice el espectro del stem.

**Como se aplica.**
- Para saber donde esta el grave, medir el pico espectral de cada stem contra el de la referencia (kick y bajo
  por separado), no leer la altura de la nota.
- Un corte de graves de verdad es de 24 dB/oct (`{"tipo": "LadderFilter", "mode": "HPF24"}`). El
  `HighpassFilter` de 6 dB/oct sirve para inclinar, no para sacar.

---

## Una prediccion de un solo lado no ve que te pasaste

**Que paso.** En E037 (2026-11-29) predije "el agujero queda a -9.5 dB del drop o mas". Quedo a -4.3: la
prediccion dio "acierta" y el agujero estaba 4 dB mas fuerte que el real (-8.5). Lo vi midiendo por tiempos, no
por el registro.

**Por que.** Cuando el objetivo es parecerse a una referencia, el error tiene dos lados. Un umbral minimo solo
cuida uno, y el cambio que se pasa de largo cuenta como acierto.

**Como se aplica.** Si la meta es un valor del real, la prediccion se escribe contra el desvio (`|x - real|`
baja) o con los dos umbrales, y en el cierre se anota el valor del real al lado.

---

## Un "cambios" reemplaza el campo: lo relativo se calcula desde la base

**Que paso.** En la forma v8 (2026-11-29) quise bajar 2.5 dB los hats y el shaker de la intro y escribi
`cambios.ganancia_db = -2.5`. `cambios` REEMPLAZA el campo del loop: los hats pasaron de -6 a -2.5 (+3.5 dB) y el
shaker de -13 a -2.5 (+10.5 dB). Los agudos de la intro subieron en vez de bajar, y dos predicciones del
experimento quedaron invalidas.

**Por que.** Una variante es la pista base con campos pisados, no con campos sumados. Escribir el delta en vez del
valor final es el error natural, y no falla: suena distinto y nada avisa.

**Como se aplica.** Un cambio relativo se escribe como valor final leyendo la base (`base['hat']['ganancia_db'] -
2.5`), y despues de armar se imprime el campo resultante antes de renderizar.

---

## Un master a LUFS integrado nivela las secciones de un tema largo

**Que paso.** La maqueta a3 (2026-11-28) se masterizaba a -9 LUFS medidos sobre el tema entero. El drop ya
estaba contra el techo y no podia subir mas, asi que para llegar al numero el master subio la intro, el
breakdown y la salida. El breakdown termino 1 dB MAS fuerte que el drop (-7.9 contra -8.8 LUFS); en el real
esta 3 dB abajo (-11.0 contra -8.0). La prueba: bajar 5 dB los medios del breakdown antes del master no cambio
nada despues (contraste de 1.1 a 1.0 dB), porque el master lo volvia a subir.

**Por que.** El LUFS integrado promedia todo lo que pasa la compuerta, y en un tema de pista la mitad del
tiempo son partes suaves. Si lo fuerte no tiene margen, el objetivo lo pagan las partes suaves. Ningun cambio
de arreglo sobrevive a un master que compensa.

**Como se aplica.**
- Un tema de pista se masteriza por su parte mas fuerte (`master.lufs_ventana_compases` en la forma), no por el
  promedio. El integrado sale como salga.
- Antes de culpar a un instrumento o al arreglo por un contraste chato, medir la curva antes y despues del
  master: si el contraste existe antes y desaparece despues, es el master.
- Que el cambio sobreviva al master se prueba sobre los stems, sin volver a renderizar (sumar, cambiar,
  masterizar).

---

## Un cache sin tope es un disco lleno con retraso

**Que paso.** El cache de pistas del estudio (2026-11-28) guardaba cada pista renderizada de cada rama, y en un
dia llego a 14.5 GB. El disco C: quedo con 60 MB libres, el render se corto escribiendo, y el `.npy` a medias
que quedo se leyo despues como si estuviera bueno. Solo 5 de los 184 archivos servian a las recetas vigentes.

**Por que.** Un cache que solo crece no avisa: anda bien hasta que llena el disco, y entonces rompe tambien lo
que no es suyo (la base de Rekordbox, la otra sesion). Y escribir directo al archivo final deja basura que
parece dato.

**Como se aplica.** Todo cache lleva tope y poda (lo menos usado primero), se escribe a un temporal y se
renombra, y si un archivo no se puede leer se descarta y se rehace en vez de cortar.

---

## Un instrumento se calibra antes de repartir, no mientras se mide

**Que paso.** La ronda 1 del estudio (2026-11-28) se lanzo con cinco agentes en paralelo y sin control ni
replicas. A mitad de ronda aparecieron, de a uno, cuatro defectos de la vara: el real contra si mismo no da 0
(da 0.66, y 0.77 con la ventana bien puesta); el render con Surge da otro audio cada vez; la referencia se media
0.448 s corrida y con ~18 compases contra 16 del render; y el tempo se adivinaba (77-81 BPM en vez de 122 en
dos ramas). Hubo que re-renderizar y volver a medir las 14 ramas, y cambiaron veredictos: las dos ramas del
productor, que habian "bajado" la distancia, quedaron refutadas.

**Por que.** Un numero sin piso y sin ruido no dice si algo se movio. Y tres de los cuatro defectos eran el
mismo: la referencia y lo propio medidos por caminos distintos.

**Como se aplica.**
- Fase 0 antes de cualquier ronda: `scripts/calibrar.py` (control positivo, replicas sin cache, ventana exacta,
  version del instrumento). Un efecto menor que el ruido es nulo, aunque vaya en la direccion predicha.
- Cada medida lleva el sello del instrumento; dos medidas con sellos distintos no se comparan.
- Un bug de medicion se arregla con un test que lo reproduce y falla antes del arreglo.

---

## El separador decide a que stem va un sonido por como suena, no por que es

**Que paso.** En la ronda 1, Demucs mando un bajo de sierra con chorus tocado en notas largas al stem "other"
(13.5 dB menos en 400-1200 Hz en el stem de bajo), una capa melodica angosta al stem de bajo (y la distancia
"mejoro" 0.16 por la razon equivocada), un acorde con huecos en parte al de bateria (y el tempo leido se fue a
80 BPM), y una cama de ruido 97% a bateria.

**Por que.** Demucs aprendio lo que suele ser cada cosa: lo sostenido y ancho suena a sinte, lo angosto y grave a
bajo, lo que ataca con huecos a bateria. Medir lo propio por Demucs es justo (es el mismo camino que la
referencia), pero un cambio puede mover un numero porque cambio el stem al que va, no porque se parezca mas.

**Como se aplica.** Antes de creer una mejora grande de una capa, mirar a que stem la mando Demucs
(`scripts/fuga_demucs.py`). Una mejora que aparece en el stem de OTRO agente es sospechosa.

---

## Una distancia no ve lo que sobra

**Que paso.** El musico agrego a proposito un gancho que el drop real no tiene, como prueba de falsacion. La
distancia lo puntuo 0.02 mejor que el acorde (dentro del ruido), aunque la forma ritmica del gancho no se parece
en nada (correlacion -0.05 contra 0.69 del acorde).

**Por que.** La distancia promedia densidades, espectros y anchos: una capa de mas que cae en bandas ya ocupadas
no la mueve. Mide cuanto se parece en lo que mide, no si hay algo que no deberia estar.

**Como se aplica.** Para la pregunta "¿sobra algo?" no alcanza la distancia: hace falta una medida de forma
(`scripts/medir_capa.py`, el proxy del musico) y, al final, la prueba ciega con el DJ.

---

## El que propone un cambio sobreestima su efecto

**Que paso.** El arquitecto predijo que el cache por pista y Demucs sin corrimiento bajarian el ruido de la
distancia debajo de 0.01 (dio 0.033), que fijar el tempo devolveria el bombo inflado a tolerancia (de 7.9 bajo a
4.88, no a 4.42), y estimo su propio costo en ~125 mil tokens (fueron 167 mil). Acerto la direccion las tres
veces y se paso en el tamano las tres.

**Por que.** Quien diseña un arreglo ve el mecanismo que arregla y no los que quedan: el ruido que quedaba era de
Surge, no de Demucs; el bombo inflado era tambien Demucs mandando el acorde a bateria.

**Como se aplica.** Las predicciones de los agentes se registran con umbral, no solo con direccion (por azar se
acierta la mitad de las direcciones), y la tasa de aciertos con umbral es la que dice cuanto pesa la proxima
propuesta de ese agente. Vale para el arquitecto igual que para un especialista.

---

## "Sin tocar" quiere decir "sin tocar desde que empieza el historial"

**Que paso.** Para el 165 se eligio Pantheon (Emi Galvan Remix) porque `plomo.tocados` decia "sin tocar". El DJ:
"cambia phantheon lo toque muchas veces". djmdHistory tiene 113 tandas y la primera es del 2026-06-05, el dia
despues de la recuperacion de la base corrupta: todo lo tocado antes se perdio con la biblioteca vieja.

**Por que.** Un historial que empieza en una fecha no dice nada de lo anterior, y la ausencia de dato se leyo como
"nunca". Es el mismo error que "un dato que falta no aprueba un filtro", del lado de la memoria.

**Como se aplica.**
- Antes de proponer un tema "sin tocar", mirar si estuvo en los sets 01-36 (mayo-junio, antes del historial). Si
  estuvo, decir "puede que lo hayas tocado antes de junio".
- Lo que el DJ dice que toco pisa al historial siempre.

---

## Un tema de otro set trae su lugar, no solo su sonido

**Que paso.** Para estirar el 165 se sumaron temas del 150, que el DJ aprobo entero. Se los trato como "de la
familia" con distancia 0 y sin la posicion en sus tandas. El buscador puso Abundance en el 13, Sizer en el 16 y
Painting in the Sky en el 17. Abundance abre el 150 y el DJ la pasa al 19% de sus tandas; Sizer al 38%. Su
respuesta: "abundance comenzaba el otro set ahora esta 13 es raro eso".

**Por que.** Que un tema este aprobado dice que le gusta, no donde va. El lugar es parte de como lo oye, y su
intensidad se lee en el orden en que toca, no en su etiqueta: Sizer esta marcado "pico" y lo pasa temprano. Dar
familia 0 encima hizo que el set se llenara de temas del 150.

**Como se aplica.**
- Todo candidato con historia en `djmdHistory` lleva su posicion media. Paga la distancia a su lugar en el set,
  y lo que el pasa antes del 40% no va despues del 60%.
- Lo aprobado en otro set no es identico a lo de este: lleva su distancia real a lo que manda en este set (aca,
  los 3 primeros) con descuento, y con tope de cantidad.

---

## Un dato que falta no aprueba un filtro

**Que paso.** El filtro del 165 cortaba lo oscuro, lo flaco de graves y lo que tenia la densidad
fuera de banda, con un "si falla, afuera". Gorkiz - Solar Wind no tenia receta: densidad y color
vacios. Ningun corte lo rechazo y llego al tema 15 del set con E:1.4 (el bug de la formula) y seis
markers rotos. Lo vio la revision de duraciones, no el filtro.

**Por que.** Escrito como "rechazar si el valor esta fuera", un valor ausente no esta fuera de
nada y pasa. El tema del que menos se sabe termina tratado como el que mejor cumple.

**Como se aplica.**
- Un filtro de calidad exige el dato: sin medida, el candidato queda afuera o se mide primero.
- Contar cuantos pasan sin medir. Si son muchos, el filtro no esta filtrando.
- Lo mismo para "ajeno", "tocado" o cualquier bandera: ausente no es "ok".

---

## La intensidad del DJ se lee en como toca, no en el audio ni en sus etiquetas

**Que paso.** El 163 se pidio "en orden de intensidad y sosteniendo el groove". Se midieron 12
medidas de las recetas contra las 14 energias que el DJ dijo de oido:
- la mejor fue la E calculada, con rho 0.22;
- LUFS dio 0.02;
- sub dio 0.07;
- la curva de energia dio -0.43, al reves de lo esperado.

Sus etiquetas tambien contradecian lo que hace. Silver Lily esta marcado "warm" y lo pasa
anteultimo. Fading esta marcado "el que siento mas polenta" y lo pasa cuarto.

Lo que si dio un orden coherente fue djmdHistory: quien va antes de quien en 64 tandas de 5 o mas
temas, y que pases hizo de verdad. Ahi aparecio la columna del 150, que baja por la rueda de 11A a
3A y cierra siempre con Touch The Sky.

**Por que.** La intensidad que el DJ ordena es relativa al vecino y al momento de la noche. No es
una propiedad del archivo. El orden en que los toca ya tiene adentro su oido, el groove y el
contexto. Un numero por tema no tiene nada de eso.

**Como se aplica.**
- Para ordenar por intensidad, partir de las precedencias y los pases de sus tandas
  (`djmdHistory`, `TrackNo`). Un pase que toco vale aunque rompa la regla de rueda o de BPM.
- Usar una medida de audio solo para lo que no toco nunca, y avisar que ahi es formula.
- Ojo con una tanda que encadena dos sets: el 159 antes del 150 hizo que Blazing Ice "fuera antes"
  que todo el 150. Eso es contexto, no intensidad.

---

## Un timeout en una automatizacion de GUI es "algo tapa", hasta que se demuestre otra cosa

**Que paso.** `importar.py` corto dos veces con "el dialogo Import Track: no paso en 60 s". La
primera, el 2026-11-08 con el 161, se anoto como "la sesion de Windows estaba bloqueada" y el
import quedo pendiente once dias. La segunda, el 2026-11-19, se miraron las ventanas de
rekordbox.exe y la sesion no estaba bloqueada: LogonUI no corria. Lo que habia eran dos carteles
nuevos de Rekordbox encima de la principal, "Guidance for Install the FirmwareUpdateManager" e
"INFO". Se cerraron con WM_CLOSE y el import siguiente entro entero, 31 de 31.

**Por que.** Ctrl+O va a la ventana que tiene el foco. Un cartel que la app no conoce se queda
con las teclas y el dialogo nunca aparece. Desde afuera eso es igual a una sesion bloqueada, y
"bloqueada" es una historia que cierra sin mirar nada.

**Como se aplica.**
- Ante un timeout de GUI, listar primero las ventanas visibles del proceso con titulo y tamano
  (`rekordbox_app._ventanas`).
- Recien despues pensar en la sesion: `LogonUI.exe` corriendo es la prueba de que esta bloqueada.
- Si se encuentra un cartel nuevo, se agrega a `TITULOS_AVISO` con su fecha. Cerrarlo nunca
  instala ni acepta nada.

---

## El largo del plano se decide contra el largo del material

**Qué pasó.** La Session 05 se planeó con planos de 32 compases, de 63 a 134 s con los fundidos,
para que fuera más calma que la 04. Recién con 64 clips bajados y medidos se vio lo que cubren:
de 20 a 78 s, con una mediana de 49. Ningún plano entraba a velocidad real.
- Hubo que estirar todos con RIFE, x1.3 a x2.8.
- Con 57 clips limpios para 76 planos, cada uno fue dos veces: el mismo clip entero, espejado.
- El revisor lo bloqueó como carrusel de repeticiones.

Para llegar a eso se gastaron unos 520 mil tokens.

**Por qué.** El banco de stock da sobre todo clips de 10 a 60 s. Un plano largo no pide un clip,
pide un clip largo, y esos son pocos. El largo del plano era una decisión de estilo que se tomó
sin mirar el material.

**Cómo se aplica.** Antes de fijar `frase` y `min_plano` en la receta de un video con material
de stock:
1. medir el largo que cubren los candidatos (`revisar_clips.py`, campo `largo`);
2. elegir el plano para que la mediana de los clips llegue sin estirar más de x1.5;
3. contar clips distintos contra planos: si no alcanzan para que cada clip vaya una vez por
   etapa, bajar más antes de asignar, no después.

Un plano largo se puede hacer con un timelapse de cielo, que aguanta el estiramiento; con agua
o con pasto al viento, no.

---

## Dos analizadores dan keys distintas: para mezclar manda el del que mezcla

**Que paso.** En el 159 elegi Luminor para un hueco entre 6A y 7A porque Muzpa lo
daba 6A. Rekordbox lo analiza 5B: a 2 y 3 pasos de sus vecinos. Coral: 9A en Muzpa,
8A en Rekordbox. Los dos casos son tonalidades vecinas o relativas.

**Por que.** Cada analizador estima la tonalidad con su metodo, y las relativas
(5B/5A) y las vecinas comparten casi todas las notas: ahi es donde mas difieren. El
DJ mezcla con lo que exporta Rekordbox al CDJ, no con lo que dice la tienda.

**Como se aplica.** Para decidir si dos temas mezclan, la key sale del mismo
analizador que usa el DJ en la cabina. La de la tienda vale para filtrar lo que
todavia no se bajo, y se revisa de nuevo despues de importar.

---

## Un hardlink es una copia: antes de volver a bajar lo borrado, buscarlo en los otros enlaces

**Que paso.** El DJ borro 198 temas de la biblioteca y se volvieron a bajar de Muzpa.
Despues, midiendo el disco, aparecieron vivos en `Music\Vistas`: el arbol de
hardlinks los mantenia. Se podrian haber recuperado de ahi en vez de bajarlos.

**Por que.** Un hardlink no es un acceso directo: es otro nombre del mismo archivo.
Borrar un nombre no borra los datos mientras quede otro.

**Como se aplica.** Cuando falta un archivo, buscar primero por nombre en los arboles
de hardlinks (Vistas) antes de volver a bajarlo. Y al regenerar ese arbol, saber que
se liberan los ultimos enlaces de lo que ya no esta en la biblioteca.

---

## La cuota de una API se gasta explorando: cachear por dia y no confundir "sin cuota" con "no existe"

**Que paso.** Buscar parecidos en todo Spotify (76 playlists, catalogos de sellos,
discografias) dos veces seguidas agoto la cuota diaria de la app: 429 con Retry-After
de 85569 s. El script lo informaba como "no existe en Spotify".

**Por que.** La exploracion son cientos de llamadas y casi todas devuelven lo mismo
de una vuelta a la otra; lo caro es repetirla, no hacerla una vez. Y un 429 dice
"no te contesto", no "no hay nada".

**Como se aplica.** Lo que se explora se guarda por dia y se reusa. El 429 corta con
su tiempo de espera. Las escrituras quedan pendientes en un borrador local para
publicarse cuando vuelve la cuota. Tener una segunda via con otra cuota (el conector
de Spotify) para lo que es solo lectura.

---

## Un tipo de "oscuro" es la melodia en registro grave, y se mide en el stem melodico

**Que paso.** En el 159 (organic con brillo para trabajar) el DJ saco The Observer
("muy oscuro para este set") e Hypnotize ("lo mismo"). El color del proyecto no los
separaba de los seis que aprobo (0.86 y 0.72, dentro del rango). Lo que si los separa
es donde vive la melodia: medida sobre el stem `other` de Demucs, los aprobados tienen
el centroide entre 533 y 765 Hz y 0.078-0.212 de su energia entre 1 y 4 kHz; The
Observer 379 Hz / 0.028, Hypnotize 303 Hz / 0.022.

**Por que.** El color y el tilt miden la mezcla entera, y en el organic el brillo de
la percusion y los pads los empuja arriba aunque la linea que uno sigue este abajo.
El oido sigue la melodia, y si la melodia esta grave el tema suena oscuro con
platillos brillantes encima. Por eso en el 143 lo que el DJ llamo oscuro media MAS
brillante: se media la mezcla, no la melodia.

**Como se aplica.**
- Para "brillo" en un set, mirar la capa melodica (centroide y 1-4 kHz del stem
  `other`), no `color_pct`. Las mediciones quedan en `data/capa_melodica.json`.
- Es UN tipo de oscuro, no todos. Fuera del 159 la zona grave la tienen 3 de los 8
  temas que el DJ llamo oscuros y 3 de los 40 que aprobo. Los otros cinco oscuros
  tienen la melodia arriba y son oscuros por otra cosa que todavia no se midio.
- Con 2 casos de un set es una pista, no una regla: va como penalizacion del set
  (`familia_159.py`) y se confirma o se cae con cada nueva escucha.

---

## El criterio del revisor se le da al editor antes, y medible

**Que paso.** La Session 04 de paisajes paso cuatro veces por el revisor. Cada vuelta costaba
de 4 a 6 horas entre editor, render y revision. El editor se revisaba solo con el detector de
objetos y cuadros sueltos cada 2 o 3 s, en hojas reducidas. El revisor, a 1:1, encontro:
- gente en la playa, barcos, un camino de ripio, una ciudad en el valle, una antena;
- aviones, cinco lunas de dos fases, luces de pueblo de noche;
- un dia que anochecia y volvia a la tarde dos veces.

Ademas, para arreglar un salto de luz el editor reordeno la etapa entera: 29 clips nuevos y 29
riesgos nuevos. Las vueltas tocaron 43, 52 y 5 planos.

**Por que.** "Todo naturaleza, con un sentido" se lee distinto si no se dice como se mide. Lo
que un detector no marca (un pueblo a 20 px, una estela, la luz de una ciudad en las nubes) solo
aparece a resolucion completa. Y "que la luz no vuelva atras" no se cumple midiendo la luz media,
que sube con la nieve o con el disco del sol: se cumple con la hora del dia.

**Como se aplica.** Desde el primer encargo al editor:
- cada plano lleva su fase del dia en la nota ([A] tarde ... [G] noche), y la fase nunca vuelve
  a una anterior;
- cada clip se mira a 1:1, un cuadro por segundo, en el cuadro entero. Se busca: gente,
  construcciones, caminos, cables, torres, barcos, aviones y estelas, lunas, y luces fijas de
  noche;
- se cambia lo minimo: un plano roto se arregla en su lugar, sin reordenar la etapa.

El revisor recibe las mismas reglas y la lista de lo que el editor dejo a sabiendas.

---

## Lo caro va despues del APROBADO: subir, y renderizar todo

**Que paso.** Tres subidas de la Session 04 se cortaron a la mitad porque el revisor bloqueo la
version que estaba subiendo en paralelo. Cada una era hora y media de subida, y cada corte dejo
en el canal un video privado de 0 s trabado en "processing", que hubo que buscar y borrar.
Antes, dos tramos de un render de 2 horas fallaron por filtros mal escritos: un clip 4K sin
escalar y una curva con dos puntos en el mismo x. El error aparecio recien al final, porque
los tramos se esperaban en orden.

**Por que.** Una pieza que todavia no paso el revisor tiene mas chances de volver que de salir,
asi que subirla en paralelo casi nunca ahorra. Un filtro roto se ve en un segundo con dos cuadros,
pero el render lo descubre cuando llega a su tramo.

**Como se aplica.**
- Se sube recien con el APROBADO del revisor.
- `naturaleza.py render` valida el filtro de cada plano antes de empezar (`naturaleza.py
  validar` lo hace solo) y avisa cada tramo que falla en el momento.
- Si una subida se corta, se listan las subidas del canal y se borra la rota.

---

## Una correccion de un video por piezas rehace solo los tramos que cambian

**Que paso.** Despues de cada bloqueo hacia falta el video entero otra vez, y los tramos ya se
habian borrado para hacer lugar en el disco. Rehacerlo todo eran dos horas y media por vuelta.
Se partio el video verificado en sus tramos sin recodificar y se rehicieron solo los que tocaban
los planos cambiados: 10 de 27, una hora.

**Por que.** Cada tramo es un archivo de x264 que arranca en un cuadro clave, asi que el
segmentador de ffmpeg corta exactamente ahi. Lo de afuera no cambia ni un bit. Unir tramos,
video sin audio y final a la vez ocupa tres veces el video (40 GB con un disco al 94%). Borrando
los tramos apenas el video unido tiene todos sus cuadros, ocupa dos.

**Como se aplica.** `naturaleza.py partir` el video verificado, borrar los tramos que tocan los
planos cambiados, `render --tramos` esos y `render` sin --tramos para unir. La union cuenta los
cuadros de cada tramo y compara el audio del final con la mezcla por md5.

---

## Un tema pedido por nombre se busca primero entre lo parecido de la biblioteca

**Que paso.** El DJ pidio una b2b con "la cancion gray matter" de hilo conductor. Se busco
"Gray/Grey Matter" afuera y se armaron dos sets: uno con el de Sirch, que rechazo por oscuro, y
otro con el de Erdem Yetim. Era "el tema nuevo de simon grey": Simon Vuarambon – Grey Area, que
estaba en la biblioteca desde el dia anterior.

**Por que.** Un nombre dicho de memoria es una pista, no una clave exacta. "Gray matter" y
"Grey Area" comparten la palabra que el DJ recordaba, y lo que acaba de bajar es lo que tiene
en la cabeza. Buscar el titulo exacto afuera encuentra muchos temas con ese nombre y ninguno
es el suyo.

**Como se aplica.** Cuando el DJ nombra un tema:
- buscar primero en la biblioteca por cada palabra del titulo, sin exigir el titulo entero;
- poner arriba lo importado en las ultimas dos semanas;
- mostrar esos candidatos con su artista antes de los de Muzpa o Spotify;
- preguntar el artista si hay mas de uno: una pregunta cuesta menos que un set armado sobre
  el tema equivocado.

---

## Un video armado por piezas se verifica contra la fuente, no a ojo

**Que paso.** El video de la Session 04 con clips se armo con 1387 piezas: un ffmpeg por plano
y uno por fundido, unidas sin recodificar con el audio de la mezcla. Los cuadros revisados se
veian bien y la duracion parecia correcta. Pero el md5 del audio no daba igual que el de la
mezcla, y sobraban 29 cuadros. Aparecieron tres errores, ninguno visible a ojo:
- el primer plano arrancaba en el primer beat (0.03 s) y no en el cero, asi que la union
  recortaba el audio desde ahi;
- un fundido mas largo que el plano anterior superponia dos piezas;
- con `-avoid_negative_ts make_zero`, el `-t` del audio cortaba los ultimos 32 ms.

**Por que.** Un error de un cuadro no se ve en un cuadro suelto ni se oye en un minuto: corre
todo 33 ms, o solo afecta los bordes. Las pruebas cortas tambien lo esconden. Cortar en 60 s, o
unir 40 piezas, daba audio identico. En el video entero, el corrimiento si estaba.

**Como se aplica.** Al armar una linea de tiempo por piezas:
- la primera pieza empieza en el cuadro 0 y la ultima termina en el total;
- se suman los cuadros de todas y se comparan contra el total;
- se buscan huecos y superposiciones entre piezas seguidas;
- el audio final se compara con la fuente muestra por muestra, y no "suena bien".

Si el md5 no da, antes de tocar nada se busca el desfase con una correlacion en varios puntos
del set. Si es constante, el error esta al principio. Si crece, se pierden muestras en el medio.
Si falta solo el final, es un recorte.

---

## Un tema que entra para llenar un paso de la rueda, desde lo menos parecido, no va

**Que paso.** Para completar una lista del DJ se sumaron 9 temas de la biblioteca que pasaban
los pisos de sonido, se parecian en energia, densidad, graves y color, eran del mismo genero y
nunca los habia tocado. Despues un buscador eligio cuales entraban y en que orden, cobrando
solo los saltos de energia, de rueda y de BPM. El DJ saco dos al escuchar: "algo asi no va" y
"tampoco va". Los dos venian de la mitad de abajo en parecido con lo que el eligio (el 21 y el
27 de los candidatos, distancia 0.51 y 0.54, contra 0.14 a 0.41 de los cuatro de arriba), y los
dos entraron a llenar un paso de la rueda: un 6A entre un 5A y un 6B, un 9B entre un 9A y un
10B. Sin ellos el paso era a 2, y eso costaba 15. Uno de los dos era ademas el unico ajeno de
los 9: ni el artista ni el sello aparecen nunca en lo que toco. El otro no: a ese artista lo
toco.

**Por que.** Un buscador que solo cobra la rueda llena el hueco de tonalidad con el candidato
que haya, por lejos que este en sonido. El pool que se le dio ya era la seleccion: los 25
primeros que pasaban los filtros llegaban hasta una distancia de 0.54. Lo ajeno es una senal
aparte, y fuerte: el 2026-09-23 los 4 temas que el DJ rechazo escuchando eran los 4 ajenos, y
por forma de onda eran indistinguibles del resto. Pero no lo explica todo: el segundo
rechazado de esta vez no era ajeno.

**Como se aplica.**
- Al buscador se le da solo lo que esta cerca de lo que el DJ eligio, no los primeros N que
  pasan los filtros.
- Si un tema entra solo para que la rueda vaya de a uno y viene de la mitad lejana, se
  prefiere el salto de 2: bien mezclado, se escucha menos que un tema que no va.
- Lo que el DJ elige se respeta aunque sea ajeno (la apertura del 157 lo es). Lo ajeno que
  agrega el buscador sale del pool: `ordenar_como_150.py` lo saca por defecto, y con
  `--con-ajenos` lo deja, marcado.
- Todavia no hay un corte de distancia, pero la franja habla. Despues el DJ pidio cambiar un
  tercero, tambien de la franja lejana (el 30, distancia 0.54): de los 5 que sume desde 0.50
  para abajo salieron 3, y de los 4 mas cercanos (0.14 a 0.41), ninguno. Quedan dos de esa
  franja sin comentar. Es poco para escribir un numero, y alcanza para no volver a llenar
  huecos desde ahi.
- El reemplazo de un lugar se elige igual: `reemplazar.py` mira solo los vecinos y propuso un
  remix de Kyotto (el artista de uno de los rechazados). Entro el mas parecido a lo del DJ que
  cabia, el 2 de 60, aunque la rueda saltara a 2.

---

## Un respaldo con la cuota llena falla callado

**Que paso.** OneDrive tenia la carpeta Documentos de Windows, la biblioteca
entera y los proyectos: 62 GB. La cuota se habia llenado un mes antes y desde
ahi no subia nada. Aun asi, los archivos se veian sincronizados, y una nota de
respaldo daba cosas por "ya en OneDrive". La unica senal estaba en el registro
(`QuotaWallTimestamp`, `ItemCantFitInQuotaTimesShown`).

**Por que.** Un sincronizador muestra el estado del archivo local, no si existe
la copia remota. Cuando el destino se llena no se rompe nada local, entonces
nadie lo nota hasta el dia en que hace falta la copia.

**Como se aplica.** Un respaldo se verifica del lado del destino (la web, el
remoto, el disco externo), nunca por el icono local. Si una carpeta
sincronizada no entra en el plan, se saca: en el mismo disco, mover es un rename
instantaneo, y Windows convierte los placeholders en archivos normales al
salir. Antes de mover, buscar quien guarda la ruta absoluta: la base de la app
(FolderPath de Rekordbox), los configs de otras apps (`Library.cfg` de Ableton),
los datos versionados y el `.env`.

---

## Un 404 en todo es una ruta que se movio, no un recurso que falta

**Que paso.** Muzpa encontraba los temas pero la descarga daba 404, tambien para
temas que ya se habian bajado antes. El cuerpo era `404 page not found`, 19
bytes: el texto que devuelve el ruteador cuando no conoce la ruta, no el de un
archivo inexistente (ese es `{"message": "Not found"}`). La web de Muzpa ya
descargaba de `/a/ms/track/{id}/download/mp3`; `/dwnld/track/{id}.mp3` habia dejado
de existir.

**Por que.** Un error que le pasa a TODO, incluido lo que antes funcionaba, no
habla del recurso: habla del camino. Y el cliente oficial siempre sabe cual es la
ruta actual, porque la esta usando.

**Como se aplica.** Antes de concluir "no esta" o "nos cortaron": probar con algo
que seguro existe; si tambien falla, mirar la forma del error (el del ruteador o
el de la aplicacion), y buscar la ruta en el JavaScript del cliente oficial. Es
el mismo patron que el 403 de Spotify, mas abajo.

---

## Una app lanzada desde VS Code hereda el entorno de Electron

**Que paso.** Rekordbox lanzado desde un script en la terminal de VS Code salia
con "Communication with rekordboxAgent failed". Abierto a mano andaba. VS Code
corre sobre Electron y exporta `ELECTRON_RUN_AS_NODE=1` a sus terminales; el hijo
lo hereda, y rekordboxAgent, que es una app Electron, arranca como Node pelado.

**Por que.** Un proceso hijo hereda el entorno entero del padre, incluidas las
variables que el padre usa para si mismo. Electron lee esa variable al arrancar,
venga de donde venga.

**Como se aplica.** Para lanzar una app de escritorio desde un script, pasarle un
entorno sin `ELECTRON_*` (`rekordbox_app.entorno_limpio`). Si una app arrancada
por codigo falla y a mano no, comparar el entorno antes que cualquier otra cosa.

---

## Lo que una app no automatiza se automatiza por su dialogo de Windows

**Que paso.** Rekordbox no tiene carpeta vigilada ni API de import, y dibuja su
interfaz con JUCE, que no expone controles: no hay boton que apretar por codigo.
Pero su atajo Ctrl+O abre el dialogo comun de Windows para abrir archivos, y ese
dialogo si es accesible por UIAutomation: se escribe la carpeta, despues los
nombres entre comillas, Enter. El import queda hecho por Rekordbox mismo, que era
la condicion (si lo hace otro, el export al pen falla).

**Por que.** Las apps con interfaz propia igual delegan en el sistema lo que no
quieren reinventar: elegir archivos, imprimir, guardar. Esos dialogos son los
mismos en todas y son manejables.

**Como se aplica.** Cuando una app no tiene API, buscar primero un atajo de
teclado que abra un dialogo del sistema (en los `.mappings` de la app suele
estar la lista). Solo si no hay, clicks por coordenadas, y siempre con una
verificacion afuera de la ventana (aca: la fila en la base con BPM y ANLZ).

---

## Un archivo abierto no es un arreglo en memoria

**Que paso.** El render de video iba a 12-17 cuadros/s y lo atribuiamos a la GPU:
se forzo la NVIDIA, se codifico en NVENC, se discutio la integrada. El cuello era
otro. `np.load` de un `.npz` devuelve un objeto que vuelve a leer y armar el arreglo
ENTERO del zip en cada `r["clave"]`, y el bucle pedia ocho por cuadro: 22 MB por
cuadro, mas de 300 MB/s de memoria tirada. Con `dict(np.load(...))` paso a 40
cuadros/s, codificando en la CPU, que se suponia mas lenta.

**Por que.** La sintaxis de un diccionario no dice si lo que hay atras es memoria
o disco. Y la explicacion que se tenia a mano (la GPU) era coherente, asi que nadie
midio.

**Como se aplica.** Antes de cambiar de hardware o de codificador, medir donde se va
el tiempo de UN cuadro. Todo lo que se lee adentro de un bucle caliente se carga
una vez afuera, aunque la lectura se vea como un indice.

---

## Un estirador de tiempo puede dejar el largo exacto y correr la grilla adentro

**Que paso.** Rubber Band (via pedalboard `time_stretch`) en alta calidad estiro un
tema 1.2% y el largo total salio exacto, pero los bombos quedaron corridos de 0 a
+109 ms a lo largo de cuatro minutos. Con `high_quality=False` el error es 1.5 ms.

**Por que.** El largo es lo que el algoritmo garantiza; la posicion de cada evento
adentro no. Medir solo la duracion de la salida dice que esta bien.

**Como se aplica.** Despues de estirar, medir donde caen los golpes contra la grilla
esperada, no el largo. Un factor fijo por tema; el variable de Rubber Band aplica
sus cambios cada 23 ms y suma un retardo propio.

---

## Dos cosas se alinean una contra la otra, no cada una contra su grilla

**Que paso.** Corregir cada tema contra su grilla de Rekordbox dejaba tres temas
corridos 12-27 ms: el retardo del mp3 casi siempre es -24 ms, pero en uno era 0 y
en dos el primer ataque no era el bombo. Empujar el entrante contra el saliente en
los compases donde suenan juntos —lo que hace un DJ con el plato— los dejo a 0-3 ms.

**Por que.** Cada correccion individual arrastra su propio error de medicion; lo que
se escucha es la diferencia entre los dos.

**Como se aplica.** Cuando dos senales tienen que coincidir, medirlas una contra la
otra. Y verificar en ventanas que NO se usaron para corregir: si el enganche es
real, se sostiene antes, durante y despues.

---

## La ley de un componente se mide con una senal conocida antes de usarlo

**Que paso.** El Limiter de pedalboard no recorta en el umbral: sube la senal en
(-umbral + 3.75) dB y recorta en 0 dBFS. Un bucle que bajaba el umbral "para
limitar mas" subio un mix de 89 minutos a -2 LUFS, y se escribio encima del bueno.

**Por que.** Se uso el componente con la ley que su nombre sugiere. Dos senoidales
de nivel conocido la hubieran mostrado en un segundo.

**Como se aplica.** Antes de meter un componente de terceros en un bucle de ajuste,
pasarle una senal conocida y medir que hace. Y el archivo bueno no se pisa: la
salida nueva se verifica antes de escribirla.

## Lo rapido es elegir que se decodifica, no decodificar mas rapido

**Que paso.** Un short de 20 segundos con 26 minutos de video 4K60 comprimidos
77 veces. Con `setpts=PTS/77`, ffmpeg decodificaba los 93.000 cuadros para
quedarse con 600: cuarenta minutos. Con `-skip_frame nokey` decodifica solo los
keyframes —en un video de telefono caen cada uno o dos segundos, mas de los 600
que hacian falta— y tardo once segundos. Mismo resultado a la vista. La paleta
del video del atardecer uso el mismo truco: un cuadro chico cada 2 s, dos minutos.

**Por que.** Decodificar es lo caro, y la mayoria de lo decodificado se tiraba.
Cuando la salida necesita una fraccion chica de la entrada, el costo lo pone
cuanto se lee, no cuan rapido se procesa lo leido.

**Como se aplica.** Antes de optimizar un paso lento, contar cuanto de lo que lee
termina en la salida. Si es poco, buscar la forma de no leer el resto (keyframes,
rangos, un indice) antes que paralelizar. Esta en `scripts/short_rapido.py`.

## Un tema se reconoce en una mezcla por su coherencia, no por su mejor puntaje

**Que paso.** Para sacar el tracklist de una grabacion de consola sin historial
se probo primero chroma con DTW: los costos salian todos parecidos y el "mejor"
caia en el silencio del principio. Despues, mel con busqueda de tempo: una
veintena de temas daban correlacion 0.6 con la grabacion, y solo cuatro eran de
verdad. Los falsos tenian buen puntaje y posiciones incoherentes; los reales,
cinco fragmentos del tema cayendo en la grabacion separados exactamente como en
el tema (±0 a 16 s contra ±80 a 500 s de los falsos).

**Por que.** En un mismo palo —misma tonalidad, mismo tempo, mismo bombo— un
fragmento de groove se parece a cualquier otro groove. Chroma solo ve notas, y
en temas del mismo key no separa nada. El timbre separa mas, pero un groove
generico igual correlaciona 0.6 con cualquier cosa. Lo que no puede fingir un
falso positivo es la GEOMETRIA: que varios pedazos del tema aparezcan en la
mezcla en el orden y con la distancia que tienen en el tema.

**Como se aplica.** Para identificar material en una mezcla (tracklist de un set
ajeno, verificar que sono lo que se dice), nunca aceptar un match por el puntaje
de un fragmento: pedir varios fragmentos y que la posicion implicita del inicio
del tema coincida entre ellos. Normalizar por la ventana local de la grabacion,
y enmascarar el silencio: dividir por un desvio de casi cero hace ganar a
cualquiera. Ver `docs/BITACORA.md` 2026-09-28.

---

## Tres rondas persiguiendo un numero que era ruido de medicion

**Que paso.** El loop de entrenamiento venia diciendo, ronda tras ronda, que
nuestros sets movian poco el tempo: paso mediano de BPM 1.0 contra 2.0 de los
pros. Movi pesos, ensanche bandas, sume un arco de tempo. Antes de agregar un
termino para forzarlo, mire de donde salia el 2.0.

Los setlists de referencia traen el BPM de dos fuentes: `biblioteca` (el
analisis de Rekordbox sobre nuestra copia del track) y `muzpa` (el dato de la
tienda). Separando los pares:

| pares consecutivos | paso mediano de BPM |
|---|---|
| los dos de la misma fuente (n=182) | **1.0** |
| fuentes mezcladas (n=114) | 2.0 |

Nuestros sets, medidos todos con Rekordbox, daban 1.0. **Ya estabamos igual que
ellos desde el principio.** El 2.0 era la diferencia entre dos formas de medir
el mismo tema, no entre dos formas de armar un set.

**Por que importa.** El loop optimiza contra el objetivo que uno le da, y lo
hace bien: durante tres rondas movio pesos reales para acercarse a un numero que
no existia, y de paso distorsiono lo demas (eligio `max_bpm_jump` 3.0 para
perseguirlo). Un objetivo mal medido no se nota nunca desde adentro del
optimizador: la perdida baja igual.

**Como se aplica.** Antes de optimizar contra una diferencia, verificar que la
diferencia no sea de instrumento: comparar solo lo medido con la misma vara. En
`data/setlists/` eso es filtrar por `fuente_datos`, y el entrenador ahora lo
hace. Con los objetivos limpios, corr(posicion, energia) nos dio +0.12 contra
+0.11 de los pros, que es el rasgo donde mas lejos estabamos hace dos dias.

Esto es primo hermano de [[feedback_tilt_espectral_no_es_registro]] y del tilt
espectral: dos mediciones que parecen la misma cosa y no lo son.

---

## Tocabamos mas lento y mas fuerte que la referencia, todo el tiempo

**Que paso.** El DJ escucho la ronda anterior y dijo: "estan o muy oscuros o muy
pasados o muy lentos". Tres quejas distintas en una frase, que sonaban a que
sobraban dos o tres temas. Eran tres mediciones:

| | los pros | nosotros |
|---|---|---|
| BPM mediana | **123** (igual en los tres tercios) | 120 el warm, 122 los de pico |
| energia mediana | **5.7** | 6.0 a 7.2 |
| energia p90 / tope | **6.9** | 8.2 a 8.5 |
| tonalidad mayor | 11% | 0% |

"Lento", "pasado" y "oscuro" no eran temas sueltos: era la ZONA entera. Y el
tempo de los pros no rampea —123 en el primer tercio, 123 en el segundo, 123 en
el ultimo—, asi que un warm que arranca en 117 y sube no se parece a nada de lo
que ellos hacen.

**El error que cometi arreglandolo, otra vez.** Subi el piso de la banda de BPM
a 122, el p25 de los pros. Eso dejo afuera a Open Sea en 121, a Haunted en 121 y
a un ancla del warm, y los dos sets de pico salieron SIN SOLUCION. El p25 es,
por definicion, el punto debajo del cual esta el 25% de lo que ellos tocan:
poner el piso ahi es prohibir una cuarta parte de la referencia. Lo que habia
que mover era la MEDIANA, y eso lo hace el arco de tempo tirando del centro con
la banda ancha. Segunda vez en dos dias que intento arreglar una distribucion
con un tope duro.

**Un pico anclado, no un arco arriba.** Bajar el arco a la banda de los pros
dejo al solver sin temas de 8.1+, y sin uno de esos la regla de bajar 0.6 del
pico hace imposible cerrar con Fragma en 7.5. La salida no es subir el arco
entero: lo que se escucha "pasado" es la mediana del set, no que exista un tema
grande donde corresponde. Se ancla UN pico entre el 62% y el 88% y el resto
baja. Quedo Alafia en E8.6, que es el que el DJ ya habia elegido a mano.

**Como se aplica.** Cuando el DJ describe un set con adjetivos, medir los tres o
cuatro rasgos obvios contra la referencia ANTES de tocar temas sueltos: es mas
probable que este corrida la zona a que sobren dos canciones. Y para mover una
distribucion, mover su centro, nunca cortarle la cola.

---

## Un 403 sin cuerpo puede ser un endpoint viejo, no un permiso

**Que paso.** El DJ pidio sus sets como listas de Spotify. Con el token de
usuario recien sacado, todas las lecturas daban 200 y todas las escrituras 403
con `{"error": {"status": 403, "message": "Forbidden"}}` y nada mas. Crear una
lista, agregarle un tema, guardar una cancion, seguir a un artista: 403.

Investigue en la direccion que sugiere la palabra "Forbidden": scopes (estaban
los 19), cuenta premium (si), usuario habilitado en el dashboard (lo agrego),
redirect mal configurado (lo arregle), consentimiento viejo (volvi a autorizar).
Cerre el tema diciendole al DJ que Spotify bloquea la escritura para apps en
modo desarrollo y que habia que pedir Extended Quota Mode. **Estaba
equivocado.**

El DJ dijo "esto anduvo asi que en loop busca caminos" y al seguir probando
aparecio esto:

| endpoint | resultado |
|---|---|
| `POST /users/{id}/playlists` | **403** |
| `POST /me/playlists` | **201** |
| `POST /playlists/{id}/tracks` | **403** |
| `POST /playlists/{id}/items` | **201** |
| `PUT /playlists/{id}/tracks` | **403** |
| `PUT /playlists/{id}/items` | **200** |

Los dos que fallaban estan deprecados. Spotify no devuelve 404 ni un mensaje que
lo diga: devuelve 403 pelado, que se lee como un problema de permisos y manda a
buscar donde no esta.

**Por que importa.** Un error mal etiquetado dirige toda la investigacion, y
cuanto mas plausible es la explicacion falsa, mas lejos lleva. "Forbidden" +
"app en modo desarrollo" es una historia coherente, con documentacion que la
respalda, y me hizo escribir en el repo que algo era imposible cuando era un
endpoint viejo. Casi lo dejo asi.

**Como se aplica.** Ante un 403 sin cuerpo en una API conocida, probar la
version nueva del mismo endpoint ANTES de investigar permisos: cuesta una
llamada. Y si el resultado es "esto no se puede", revisarlo dos veces: es la
conclusion que mas barato sale y la que mas caro se paga.

---

## "Oscuro" no era falta de agudos: era falta de cuerpo (SUPERADO)

**CORREGIDO el 2026-09-24:** la conclusion de abajo es correcta en que el aire de mas suena oscuro, pero incompleta. Restar el aire linealmente hace ganar a los temas SIN aire, y el DJ tambien los rechaza. Ver el aprendizaje sobre los casos etiquetados.

**Que paso.** El DJ escucho el set 143 entero y fue nombrando: "airbone baja
toda la energia totalmente", "moho tambien arranca muy abajo", "shades of blue
muy oscuro", "joris voorn blinding lights muy oscuro", "faunus muy oscurooo",
"tension release poca energia", "alafia oscuro". Siete de diecisiete, incluido
el pico anclado.

Con siete rechazos y diez sobrevivientes del MISMO set hay con que medir:

| | quedan (10) | salen (7) |
|---|---|---|
| medios | **14.5** | 11.4 |
| aire | **5.4** | 7.4 |
| rango dinamico | **5.1 dB** | 3.7 |
| breakdown mas largo | **43 compases** | 34 |
| tonalidad mayor | 11% | **60%** |

Para su oido "oscuro" es un tema finito y comprimido: pocos medios, mucho aire,
poco aire para respirar. La formula que yo tenia para "colorido" era
`brillo = medio + 2 * aire`, o sea que pesaba al DOBLE justo lo que el rechaza.
Estuve empujando el set hacia lo que no quiere y llamandolo color.

**Y la cuota de modo mayor que agregue el dia anterior lo empeoro.** El 60% de
lo que saco estaba en tonalidad mayor contra el 11% de lo que dejo: al pedirle
al solver un 25% de mayores, lo obligue a buscar mayores donde no habia buenos.
Ojo con la conclusion facil: If I Win, que el mismo llamo TEMAZO TOTAL, es 12B.
El problema no es la tonalidad, es pedirla como cuota y que el material que la
cumple no tenga cuerpo.

**Por que importa.** Dos dias midiendo contra los pros y acertandole a la
correlacion posicion-energia con dos decimales, y al mismo tiempo el termino que
define el caracter del set estaba con el signo cambiado. Ninguna metrica contra
la referencia lo iba a mostrar: los pros no tienen opinion sobre el aire de un
tema, y el DJ si.

**Como se aplica.** Cuando el DJ rechaza varios temas del mismo set, comparar
los que saca contra los que deja: es un experimento con control que el armo sin
querer, y vale mas que cualquier regla traida de afuera. Y antes de definir un
adjetivo como formula, chequear el signo de cada termino contra un caso real.
`estilo.cuerpo` = medios - aire + rango dinamico. Muestra chica (7 contra 10) y
un solo set: se vuelve a medir con el proximo que escuche.

---

## Un validador que compara contra su propio cache no valida nada

**Que paso.** El DJ miro la lista del 143 en Spotify y dijo "no esta bien". Los
23 temas estaban, en orden, y `spotify_validar.py` decia OK. Seis eran otra
version: el remix de Roman en vez del de L.GU., tres cortes "- Mixed" de
compilaciones mezcladas, y dos edits de cuatro minutos donde la biblioteca tiene
extendeds de ocho.

El validador leia lo que habia quedado vivo en Spotify y lo comparaba contra
`data/spotify_matches.json`, que es lo que el buscador habia elegido. O sea que
verificaba que el buscador fuera consistente consigo mismo. Un match equivocado
validaba perfecto, y cuanto mas seguro estaba el buscador, mas limpio se veia el
informe.

**Por que importa.** Es la forma mas cara de error de medicion: no falla, tranquiliza.
Los nueve informes anteriores decian "todas las listas dicen exactamente lo que
dice su set" y ninguno era cierto.

**Como se aplica.** Un chequeo tiene que comparar contra la FUENTE, no contra un
paso intermedio del propio proceso. Ahora compara contra Rekordbox: el remixer
que nombra el titulo tiene que estar acreditado en Spotify, y el largo del
archivo tiene que parecerse. Antes de escribir un validador, preguntarse contra
que compara — si la respuesta es "contra lo que guardo el paso anterior", no es
un validador.

---

## Un caracter invisible puede desactivar una regla durante dias

**Que paso.** `REMIX` en `spotify_sync.py` tenia un lookahead para no tratar
"(Original Mix)" y "(Extended Mix)" como remixes. Adentro habia un byte 0x08 —un
backspace— que se colo al generar el archivo, y que convertia el lookahead en una
condicion imposible. La regla estaba escrita, comentada, con su porque, y no
corria. Desde el PRIMER commit de Spotify, hace cuatro dias: el comentario de
arriba explica el bug que supuestamente arreglaba.

Como aparecio: escribiendo codigo con un heredoc de bash, las barras invertidas
se comen un nivel. `"...instrumental))"` con `\\b` en otra linea termino como
`"...instrumental)<0x08>)"`. En pantalla no se ve, el archivo compila, los tests
pasan y el regex hace otra cosa.

**Por que importa.** No hay forma de revisarlo leyendo. El diff se ve bien, el
codigo se ve bien, y el comportamiento es el de antes del arreglo.

**Como se aplica.** Dos cosas. La primera: al generar codigo desde un heredoc,
NUNCA escribir una barra invertida literal — se arma con `chr(92)` o con un
caracter marcador que despues se reemplaza. La segunda: despues de tocar un
regex, imprimir `patron.pattern` con `repr()` y probarlo contra tres casos, uno
que tiene que dar y dos que no. Un `ast.parse` no alcanza: el archivo compilaba
perfecto. Barrer el repo entero por caracteres de control cuesta diez lineas y
aparecio uno solo, este.

---
## Un adjetivo del DJ se define con sus casos, y puede costar tres intentos

**Que paso.** "Colorido" tardo tres versiones en quedar bien medido, y cada una
la refuto un caso nuevo que el DJ puso sobre la mesa.

| version | formula | que la refuto |
|---|---|---|
| brillo | `medio + 2 * aire` | los temas que llamo oscuros salian PRIMEROS: Shades Of Blue tiene aire 14.9 |
| cuerpo | `medio - aire + rango` | Leuben ganaba con medios 21.2 y aire 1.8, y lo rechazo |
| color | `medio * campana(aire, centro 5.5)` | ordena bien los ocho casos etiquetados |

Lo que destrabo la tercera fue una frase: "suma Ariana de Sebastien Leger, a eso
llamo color". Ariana tiene medios 19.2 **con** aire 5.7. Puesta al lado de lo
que rechazo el mismo dia (Leuben: 21.2 y 1.8) y de lo que llamo oscuro semanas
antes (Shades Of Blue: 5.8 y 14.9), el patron aparece solo: **oscuro es
cualquiera de los dos extremos**. Sin aire suena apagado; sin medios, hueco. El
aire no es bueno ni malo, tiene un punto justo, y por eso va una campana y no
una suma ni una resta.

**Por que importa.** Las dos primeras formulas eran razonables y cada una
explicaba los datos que habia en ese momento. El error no fue elegir mal: fue
que ninguna de las dos se podia refutar con los casos que tenia. Una formula con
dos o tres ejemplos a favor no esta validada, esta sin probar.

**Como se aplica.** Cuando el DJ nombra un tema y dice "a eso llamo X", ese caso
vale mas que cualquier razonamiento sobre que deberia ser X: medirlo contra los
que rechazo y ver si la formula vigente los ordena bien. Si no los ordena, la
formula esta mal aunque suene sensata. Y guardar los casos etiquetados: son ocho
y ya alcanzan para descartar dos hipotesis.

---

## Reordenar un set cerrado no es el mismo problema que armarlo

**Que paso.** El DJ pidio reordenar el 143 sin cambiar los temas. El solver
devolvio SIN SOLUCION tres veces seguidas, y aflojar a ciegas no ayudaba.
Probando cada restriccion por separado aparecio la respuesta: con esos 18 temas
exactos **no existe ningun orden** que respete `max_retroceso_en_subida` en 1.8.
Ademas los temas fuertes estan todos en 6A-7A y los suaves en 2B-12A, asi que la
armonia estricta obliga a poner los grandes al principio, que es justo lo que el
DJ no queria.

**Por que importa.** Los limites se calibraron ARMANDO, o sea eligiendo 17 de
2800. Con esa libertad casi cualquier limite es satisfacible. Reordenando, el
conjunto esta fijo y el espacio de soluciones es una permutacion: un limite que
nunca molestaba pasa a ser imposible. Es el mismo numero midiendo dos cosas
distintas.

**Como se aplica.** `max_camelot` y `max_retroceso` ahora se pueden pasar por
set. Armando desde la biblioteca siguen valiendo los globales, que es donde se
midieron. Y cuando algo da SIN SOLUCION, probar las restricciones de a una
—apagando cada una y viendo cual lo destraba— en vez de aflojarlas todas: en
este caso la respuesta fueron seis corridas de dos segundos.

---

## Pedir cambiar un tema no es rechazarlo

**Que paso.** El DJ pidio sacar dos temas de Sebastien Leger que yo habia puesto
("coloridos pero no de ese artista"). Lo facil era vetarlos. No los veto: lo que
rechazo fue que el set tuviera tres temas del mismo artista de referencia, no
esos temas. Vetarlos habria escrito en `data/energia_percibida.json` —que es lo
que define "mi sonido" y alimenta el perfil de gusto— que no le gustan dos temas
que nunca dijo que no le gustaran.

**Por que importa.** Ese archivo es la unica fuente de verdad sobre su oido.
Cada entrada falsa desvia el perfil, el emparejamiento por forma y los
reemplazos futuros, y no hay forma de distinguir despues un veto real de uno
puesto por comodidad.

**Como se aplica.** `scripts/reemplazar.py` gana `--posiciones` (rehacer un
lugar sin vetar lo que sale) y `--sin` (excluir artistas solo en ese reemplazo).
Antes de escribir un veto, preguntarse si el DJ rechazo el TEMA o el lugar que
ocupaba.

---

## "Colorido" era un nombre, no un numero — y el set entero estaba en menor

**Que paso.** El DJ escucho el set de 1 a 3 y dijo: "un par medios oscuros para
ser el colorido". Buscando esos dos temas aparecio algo mas grande: los SIETE
sets del cumple tenian **0% de temas en tonalidad mayor**. No un par de temas
oscuros: el set entero en modo menor, de punta a punta.

Los numeros, sobre 15 setlists de referencia con key:

| | mayor | cambios de modo entre temas |
|---|---|---|
| los pros | 11% (p25 8%, p75 20%) | **25%** |
| Ezequiel Arias, que el DJ sigue | 25% | |
| nuestros sets | **0%** | **0%** |

Nada lo prohibia. Pasar de 8A a 8B es distancia 1 en Camelot y estaba
permitido con `max_camelot_dist` en 2. Lo que no habia era algo que lo
premiara, y como el 84% de la biblioteca esta en menor, el solver nunca tenia
motivo para cruzar. Una preferencia que no se escribe en el costo no existe.

Los dos temas oscuros que el DJ escucho eran, efectivamente, los dos primeros:
Imentet (percentil 33 de brillo) y Open Sea (43). Son la apertura que el eligio
para el 139 y ahi estan bien; la variante colorida los heredaba del config base
y abria oscura por herencia, no por decision.

**Por que importa.** "Colorido" venia implementado como una lista de preferidos
por brillo aplicada por AFUERA del costo. Empujaba, pero no impedia nada: el
set podia arrancar con lo mas oscuro que tuviera y seguir llamandose colorido.
Un adjetivo que no es un numero no se puede cumplir ni verificar.

**Como se aplica.** Cuando el DJ pide un caracter ("colorido", "oscuro",
"organico"), traducirlo a rasgos medibles ANTES de armar, calibrarlos contra la
referencia, y meterlos en el costo. Colorido son dos numeros: `modo_mayor_
objetivo` 0.25 (donde esta Ezequiel Arias) y `color_peso` sobre el brillo. Y el
control que lo hubiera cachado antes: mirar el reparto del rasgo en el set
terminado, no solo si los temas "suenan" al pedido.

---

## Una cuota sobre algo binario hay que cobrarla de los dos lados

**Que paso.** La cuota de tonalidad mayor, recien puesta, movio el set colorido
de 0% a 6% cuando el objetivo era 25%. El codigo copiaba la cuota de genero:

    c += (mayores_hasta_aca / (i + 1) - objetivo) * peso

Con generos funciona porque el contador es del genero del candidato: un tema de
House mueve el contador de House. Con una variable binaria no: el contador solo
sube con los mayores, asi que un tema MENOR dejaba el cociente abajo del
objetivo y el termino le daba un DESCUENTO, justo cuando faltaban mayores. La
cuota empujaba para el lado contrario al que decia.

**Por que importa.** El bug no rompe nada, no tira ningun error y deja el set
armado: solo hace lo opuesto de lo que se le pidio, un poco. Del 0% subio a 6%
—por el otro termino, el de brillo— y eso alcanzaba para parecer que andaba.

**Como se aplica.** Una cuota sobre algo binario se cobra en las dos caras: el
mayor contra su objetivo, el menor contra el complemento. Y siempre verificar
una cuota nueva barriendo su peso: si el rasgo no se mueve al subirlo, el
termino esta mal escrito. Aca el barrido lo mostro de una: 2.0 daba 12%, 5.0
daba 24%, y de 5.0 a 9.0 no se movia mas.

---

## La jerarquia estaba escrita en la doc y al reves en el codigo

**Que paso.** El DJ escucho los sets del cumple y saco tres cosas: un tema de
afro house, Meduza - Friends y "nada afro" como categoria. Despues dijo donde
estaba el problema de fondo: "quiero que domine la energia y groove constante,
luego lo progresivo y luego recien la cuota de genero; artistas le gana,
productores le gana a cuota de genero".

Medido en el codigo, la escala real era:

| termino | peso |
|---|---|
| cuota de genero (`peso_mezcla`) | **8.0** |
| desvio del arco de energia | 3.0 |
| groove | no existia |
| de que escena viene el tema | no existia |

La cuota de genero pesaba 2.7 veces mas que la energia, y los cuatro temas que
el DJ rechazo entraron todos por ahi: pedir "20% de House" obliga al solver a
meter el House que haya, y lo que habia era Meduza, David Guetta y Kiko Navarro.
Peor: los seis configs del cumple traian `"peso_mezcla": 8.0` escrito adentro,
asi que bajar la regla no hubiera cambiado nada. Dos capas de la misma decision,
y la de abajo ganando en silencio.

**El eje que faltaba no era el que yo pensaba.** Primero probe medir "mi sonido"
por la FORMA del audio (donde cae el breakdown, balance espectral, rango
dinamico), que es lo que ya teniamos indexado. No los distingue: los cuatro
rechazados quedaban a 2.6-3.7 de sus favoritos contra una mediana de 2.40 de la
biblioteca entera. Un umbral que los cortara se comia media coleccion.

Lo que si los separa es la PROCEDENCIA. Cruzando artista y sello contra
`djmdHistory` —lo que el DJ efectivamente toco, que no lo escribio el solver—:
los cuatro rechazados eran los cuatro unicos temas de esos sets con artista Y
sello ajenos a su historial. Y el set 140, el unico que elogio entero, tiene
cero ajenos en 17 temas.

**Por que importa.** El solver optimizaba key, energia, BPM y cuota de genero.
Para el, dos temas en 9A a 124 BPM con E7.2 son intercambiables aunque uno sea
Cendryma y el otro David Guetta. Le faltaba la pregunta que un DJ se hace
primero: de que mundo viene esto.

**Como se aplica.** La jerarquia vive en `rules/curaduria.json` 1.6.0 y el orden
lo fija el DJ, no el optimizador. Un veto es por CATEGORIA (genero, artista), no
por track: sacar un tema de afro house y que vuelva otro del mismo palo es no
haber entendido el veto. Y antes de agregar un eje nuevo, medir si el que ya
existe lo ve: la forma del audio no veia nada, y me hubiera ahorrado el termino.

---

## Cuando el loop se clava, sospechar del techo — y despues creerle al loop

**Que paso.** Con la jerarquia puesta, el DJ pidio "un loop de entrenamiento de
tus criterios mirando los pro que me gustan". `scripts/entrenar_criterio.py`
hace descenso por coordenadas: mueve un peso por vez, arma los sets, los mide
con la misma vara que a los 40 setlists de referencia, y se queda con el que
acorta la distancia.

La primera corrida bajo la perdida de 3.40 a 2.55 y ahi se clavo, con una
diferencia sistematica que ningun peso movia:

| rasgo | nuestro | pro |
|---|---|---|
| paso de energia entre temas | 0.55 | **1.00** |
| paso de BPM | 1.00 | **2.00** |
| corr(posicion, energia) | +0.35 | +0.11 |

Nuestros sets se mueven MENOS que los de los pros, no mas. La hipotesis obvia
era el techo: `energia.max_escalon` estaba en 1.3 y el p90 de los pros es 2.50,
o sea que el solver tenia prohibido el paso que ellos dan. Entraron al loop
`max_escalon` y `max_bpm_jump` como coordenadas propias.

**El loop refuto la hipotesis.** Aflojar el techo a 1.8, 2.3 o 2.8 da 3.107 de
perdida contra 2.467 con el techo en 1.3, y las tres dan exactamente lo mismo:
pasos mayores a 1.8 no aparecen ni cuando se permiten. El freno no era el limite
duro, era el costo. Lo que si mejoro fue subir energia (6.0 -> 8.0) y groove
(4.0 -> 6.0), que dejaron la perdida en 2.467.

**Por que importa.** Un optimizador siempre devuelve un optimo, y el optimo
adentro de una caja chica parece un buen resultado, asi que sospechar del techo
cuando el loop se clava es el reflejo correcto. Lo que no es correcto es
quedarse con la sospecha: yo ya habia escrito el aprendizaje con el techo como
culpable antes de que terminara la corrida que lo desmintio.

**Como se aplica.** Cuando un rasgo no cierra, probar el limite duro COMO UNA
COORDENADA MAS y dejar que el numero decida. Y no escribir la conclusion antes
del resultado, por mas que la hipotesis parezca obvia. Los tres rasgos siguen
cortos: es lo proximo a entender, y todavia no se por que.

---


## Un set sin tracklist igual se puede medir: el arco esta en el audio

**Que paso.** El DJ mando un set que le volo la cabeza (Maze 28 en La Biblioteca,
29/08/2026, tres horas) y pidio aprender de el. No tiene tracklist publicado: en
los comentarios hay cuatro personas pidiendolo y nadie contesta. Con el metodo de
siempre —nombres de temas, cruzarlos contra la biblioteca, sacar energia y key—
el set era inservible. Bajando el audio y midiendolo por bloques de un minuto
(`scripts/arco_de_audio.py`) salieron tres horas de dato de un DJ que el DJ
admire, tocando en el club que le importa.

**Por que.** La evidencia de referencia del proyecto eran setlists: texto. Eso
deja afuera la mayoria de los sets buenos, y ademas la energia que les
atribuimos sale de NUESTRO calculo sobre NUESTRA copia del track, no de lo que
sono esa noche. El audio del set no tiene ninguno de los dos problemas: es el
set entero, en orden, con las mezclas y el EQ reales. Se pierde la identidad de
los temas y se gana el arco, que es justamente lo que el solver decide.

Dos trampas que costaron tiempo:

- **El RMS de un set de YouTube no es energia.** La plataforma normaliza y el
  sistema del club comprime: 10 dB de rango en tres horas, plano. Lo que
  sobrevive es el brillo (banda de aire), la densidad de onsets y el tempo.
- **Un estimador de tempo devuelve valores de una grilla.** Los 178 bloques
  dieron 117.5 exacto y eso parecia un bug. Tres metodos independientes
  (`tempo()`, `beat_track`, tempograma con interpolacion parabolica) en cinco
  momentos distintos dieron 117.45-117.83: era real. Un numero sospechosamente
  redondo se confirma con otro metodo antes de tirarlo Y antes de creerlo.

**Como se aplica.** Cuando un set de referencia no tiene tracklist, medirle el
arco igual: `python scripts/arco_de_audio.py <audio.wav> --nombre <slug>`, y
comparar contra los nuestros con la MISMA vara (para los nuestros, aire y
densidad de `data/recetas/lib/` puestos minuto a minuto). Nunca comparar la
curva del audio contra la escala E1-E10 de la biblioteca: son unidades
distintas.

---

## Lo que el pro no hace tambien es dato: meseta, no rampa

**Que paso.** Medido el set de Maze contra nuestra noche del cumple (140 + 139 +
141, 381 min), con la misma vara:

| | corr(posicion, energia) | pico | meseta (+-0.3 z) | BPM |
|---|---|---|---|---|
| Maze, 3 h | **-0.05** | 36% | **74% del set** | 117.5 plano |
| nuestra noche | +0.19 | 83% | 60% | rampa por set |
| 140 warm | **+0.71** | 92% | 50% | 118 -> 122 |
| 139 pico | +0.25 | 43% | 53% | |
| 141 cierre | +0.32 | 48% | 46% | |

El set del pro **no sube**. Entra abajo, sube en los primeros 40 minutos, y hace
meseta dos horas dentro de una banda angosta hasta un corte brutal en los
ultimos cinco minutos (-2.2 z; el nuestro cierra en -0.4). Y lo hace **sin tocar
el tempo**: 117.5 BPM durante tres horas.

**Por que importa.** Nuestro modelo de arco tiene forma de campana: un
`pico_en_pct` y una `caida_post_pico_pct`. El pro no tiene un pico, tiene una
meseta, y la variedad la mete DENTRO de la meseta, no subiendo. Nuestro warm es
el caso extremo opuesto: correlacion +0.71, o sea una rampa casi limpia que
termina arriba de todo.

**Cuanto vale esta evidencia.** Es UN set contra tres nuestros, medido con un
proxy (brillo + densidad) que no es la escala de energia de la biblioteca, y
contra material puesto punta a punta que no puede capturar lo que el pro hace
con el EQ. Ademas el pro toca la noche entera solo, y una meseta puede ser
consecuencia de eso y no una decision. Por eso NO se cambio ninguna regla: queda
como candidato a medir con mas sets de audio antes de tocar `pico_en_pct`.

**Como se aplica.** Antes de dar por buena una rampa, mirar cuanto del set queda
dentro de una banda angosta. Y sumar sets de audio de referencia: con tres o
cuatro mas, "meseta larga + corte final" pasa de anecdota a regla.

---

## Un filtro que falla en silencio es peor que no tener filtro

**Que paso.** Tres veces en la misma sesion el sistema ignoro una instruccion del
DJ sin decir nada. (1) Los vetos se detectaban buscando palabras en la nota
—"tecnoso", "se cae", "lento"—; el DJ escribio "muy abajo" y "malisimo", y los
dos temas que rechazo volvieron al set. (2) Tres temas anclados para dar onda al
arranque no entraron porque no estaban en el pool: el ancla se ignoraba en
silencio. (3) La version "colorida" de un set salio IDENTICA a la base, porque
heredaba las exclusiones del base y el color solo podia reordenar el mismo
material.

**Por que.** Las tres son la misma forma: una instruccion que no se cumple y un
sistema que sigue adelante sin avisar. El resultado se ve bien —hay 17 temas, 0
transiciones flojas— y solo se descubre leyendo el tracklist tema por tema.

**Como se aplica.**
- El veto es una MARCA (`"veto": true` en `data/energia_percibida.json`), no una
  palabra a adivinar en un texto libre.
- `select_set.py` avisa cuando un ancla, una apertura o un cierre no esta en el
  pool, en vez de ignorarlo.
- Una variante que hereda el pool de otra no es una variante. La colorida arma
  el suyo, ordenado por su propio criterio.
- Al terminar, comparar la variante contra su base: si comparten 17 de 17, algo
  no se aplico.

---

## Fijar un tema no fija sus vecinos; y deduplicar por artista no es deduplicar por cancion

**Que paso.** Armando la noche del cumple de Zorro aparecieron dos errores que
ninguna metrica marcaba. Con `cierre_fijo` = Haunted, el set llegaba a Haunted con
un salto de 5 en la rueda: fijar el ultimo tema le salteaba al solver el control
de key del anteultimo. Y en el warm entraron dos remixes de la misma cancion
(Cry of the Deserts): el solver cuenta artistas, no canciones, y con
`max_per_artist` 2 las dos versiones eran legales. Antes, entre sets, Muse habia
sonado dos veces en la noche en dos remixes distintos.

**Por que.** Cada restriccion nueva que saltea las duras (apertura fija, cierre
fijo) deja sin cubrir las transiciones de su borde. Y la identidad de un tema
para el DJ es la CANCION, no el archivo ni el artista.

**Como se aplica.** Toda posicion fija obliga a su vecino a empalmar con ella
(ya en `select_set.py`). Antes de escribir una noche de varios sets, chequear
canciones repetidas por titulo base —sin versiones ni "feat."— dentro de cada set
y entre todos. Y mirar la transicion de entrada y salida de cada tema fijo.

---

## El oido del DJ es la verdad de base; un patron de una escucha no es una regla

**Que paso.** El DJ escucho el set 139 y corrigio tema por tema. Nuestra energia
calculada estaba invertida en varios pares: Sizer daba 5.2 (el mas bajo del set)
y el DJ lo siente de pico; Low Era daba 7.5 y lo siente oscuro y bajo. Error
medio de la formula contra su oido: **1.3 puntos** sobre 7 temas, con dos de 2.5.

En sus correcciones habia patrones claros: los dos temas que rechazo por "baja
energia" eran los dos con menos medios del set (4.2% y 4.3%), el que "se cae
fortisimo" tenia el breakdown mas profundo (26% de su energia de groove), y el
"tecnoso" era el unico sin aire arriba (1.4%).

**Por que.** La energia calculada sale de DONDE caen los cues (Bass IN, Breakdown,
DROP), no de lo que suena. No ve medios, ni profundidad de breakdown, ni brillo.

Pero antes de convertir los patrones en regla se midieron contra los pros: tocan
temas sin medios a la misma tasa que la biblioteca (10.9% contra 8.2%), y
breakdowns que se desploman tambien (18.6% contra 17.4%). No son reglas del
oficio: son el gusto del DJ para esa noche.

**Como se aplica.**
- Lo que el DJ escucho PISA el calculo en todo el sistema:
  `data/energia_percibida.json`, leido por el solver y por el auditor. Cada
  correccion queda como dato para recalibrar la formula cuando haya suficientes.
- Un patron que sale de una escucha va como filtro DE ESE SET y como preferencia
  documentada. Pasa a regla global solo si los pros tambien lo evitan.
- Dos herramientas quedaron por esto: `inicio_fijo` (los primeros temas en el
  orden del DJ, sin restricciones duras) y `anclas_en` (DONDE tiene que caer un
  ancla, no solo que este).

---

## Cuando cuatro palancas distintas dan el mismo numero, el limite no es la palanca

**Que paso.** Los sets recorrian 1.9 puntos de energia donde una ventana del
mismo largo en un set real recorre 2.9: solo 1 de 18 caia en el rango de los DJ
reales, con probabilidad 4%. Se probaron cuatro cosas distintas para moverlo:
ensanchar las bandas `e_lo`/`e_hi`, ensanchar el `e_pool`, subir el beam de 1200
a 4000, y subir el umbral de paso plano de 0.08 a 0.75 —que efectivamente llevo
el escalon tipico de 0.50 a 0.90, el valor de la referencia—. El rango se planto
en 2.0 en las cuatro.

**Por que.** El pool de cada momento, ya filtrado por genero y BPM, tiene su
p10-p90 en 1.4 puntos de energia. Los temas de los extremos existen pero son
poquisimos, y llegar a ellos choca con las otras restricciones —Camelot, tope por
artista, cuota de generos— todas a la vez. Con pasos mas grandes el solver sube
0.9 y baja 0.9: oscila mas fuerte adentro del mismo span. El techo no estaba en
como elegimos sino en entre que elegimos.

**Como se aplica.** Antes de seguir tuneando, mirar la distribucion del POOL, no
la del resultado. Si el p10-p90 del material disponible es mas angosto que lo que
se quiere producir, ninguna funcion de costo lo va a inventar. La accion correcta
sale del dominio del algoritmo y entra en el de la biblioteca: hay que conseguir
material en los extremos. Y el sintoma que lo delata es justamente este —varias
palancas independientes convergiendo al mismo numero—.

---

## Una regla que se lee y no se usa es peor que no tenerla

**Que paso.** `energia.umbral_paso_plano` vivia en `rules/curaduria.json` con su
valor, su porque y su evidencia. `select_set.py` la leia en la linea 45 y no la
usaba en ningun lado: el umbral real era un `max(0.08, ...)` escrito a mano en la
linea 213. El valor documentado, 0.15, no tuvo efecto nunca.

**Por que.** El proyecto tiene las reglas como dato justamente para que cambiarlas
sea discutir el criterio y no editar codigo. Una regla desconectada rompe eso en
la peor direccion posible: no falla, no avisa, y cualquiera que lea el JSON —o que
corra el backtest— cree que esta midiendo algo que el solver mira. Encima esta
importaba: de ese umbral depende el tamano del escalon tipico del set.

**Como se aplica.** Toda constante leida de las reglas tiene que usarse, y la
forma barata de garantizarlo es que no exista una constante equivalente escrita a
mano al lado. Cuando aparezca un `max(<numero>, ...)` o un default junto a un
`R.get(...)`, sospechar: o el numero deberia salir de la regla, o la regla sobra.

---

## Un objetivo que se persigue punto por punto deja de ser un objetivo

**Que paso.** El solver cobraba `|energia - arco(t)| * 3.0` en cada posicion del
set. El arco es una funcion del reloj, asi que minimizar ese costo es,
literalmente, pedir que la energia sea funcion del reloj. Medido: la correlacion
posicion-energia daba +0.79 en nuestros sets contra +0.11 en los de referencia,
fuera del rango entero del corpus (el maximo observado en un set real era +0.60).
El set subia porque el reloj avanzaba, no porque la pista lo pidiera.

**Por que.** Habia dos cosas distintas confundidas en un mismo termino: la FORMA
de la noche, que si es un objetivo, y la POSICION exacta de cada track dentro de
esa forma, que no lo es. Cobrar el desvio punto por punto impone las dos. Un DJ
real respeta la forma y se mueve libre adentro de ella.

La correccion fue convertir el arco en una BANDA: solo se cobra el desvio que se
SALE de la banda, que vale 0.9 del rango de energia del set. La forma sobrevive
—el pico sigue cayendo donde tiene que caer— y adentro hay lugar para subir y
bajar. Con eso la correlacion paso a +0.18, adentro del IQR de referencia.

**Como se aplica.** Cuando una restriccion blanda se cumple demasiado bien,
sospechar que se convirtio en la unica cosa que el optimizador hace. La prueba es
medir la correlacion entre lo optimizado y su variable independiente: si da mucho
mas alto que en los ejemplos reales, el objetivo esta sobre-especificado. La
respuesta casi nunca es bajarle el peso —eso lo unico que hace es una rampa mas
suave, y de hecho empeoro la metrica— sino darle una zona muerta.

---

## Tres casos no son una muestra: la mitad de lo que medi era ruido

**Que paso.** Barri la tolerancia del arco sobre un banco de 3 sets. `tol=1.00`
salio claramente mejor que todo lo demas: correlacion posicion-energia +0.02,
practicamente el +0.11 de referencia. Antes de aplicarlo a los 18 sets lo repeti
sobre un banco de 6, uno por cada momento de la noche. El mismo `tol=1.00` dio
**+0.37**. El ganador real era `tol=0.90`, que en el banco de 3 no se distinguia.

**Por que.** Cada set es un numero, no una medicion repetida: la mediana de 3
salta con que un solo set caiga distinto. Y los 3 del primer banco eran todos del
mismo caracter (Color), asi que compartian pool, generos y banda de energia — no
eran tres muestras, eran casi la misma muestra tres veces.

**Como se aplica.** El banco de validacion tiene que cubrir los ejes por los que
las configuraciones difieren, no repetir el mas comodo. Para sets: uno por
momento, no tres del mismo tipo. Y cualquier ganador que aparezca en el BORDE de
la grilla barrida es sospechoso por default — o el optimo esta mas afuera, o es
ruido. Las dos cosas se chequean igual: ampliando la grilla o el banco.

---

## Un hueco en un setlist no es una transicion

**Que paso.** Para comparar nuestros sets contra el corpus de referencia habia
que medir la autocorrelacion de los saltos de energia. Los setlists reales tienen
tracks sin identificar: si se toman los tracks con energia y se calculan los
saltos entre consecutivos DE ESA LISTA, se esta midiendo el salto entre el track
12 y el 15 como si fueran vecinos. Esa transicion nunca ocurrio.

**Por que.** Es el mismo error que hizo sonar horrible la reconstruccion del set
de Simon: sacar posiciones fabrica adyacencias. En una medicion el efecto es mas
silencioso —no suena mal, solo da un numero equivocado— y por eso es peor.

**Como se aplica.** Los saltos solo se calculan dentro de tramos de posiciones
CONSECUTIVAS. Con esa correccion el corpus quedo en 15 setlists usables de 40, y
las ventanas de 18 tracks seguidos directamente no existen: la mas larga que el
corpus banca es de 12. Conviene saber eso antes de citar un `n=40`.

---

## Cuidado con la metrica que ya contiene la respuesta

**Que paso.** El DJ pidio sets "de mucha energia sin que los BPM se vayan para
arriba". El solver no podia: el score de energia sumaba el BPM como uno de sus
cinco componentes, el 30% del total. Un tema lento tenia un techo de energia que
no podia superar aunque tuviera el drop mas grande del mundo. De 180 tracks con
energia alta, solo 16 eran de tempo bajo.

**Por que.** La metrica no estaba midiendo la cosa: estaba midiendo la cosa MAS
una de sus causas. Cualquier pedido de la forma "quiero mas A sin mas B" es
irrealizable si B esta adentro de la definicion de A, y el sintoma es que el
optimizador siempre devuelve lo mismo por mas que se cambien los pesos.

**Como se aplica.** Antes de tocar las reglas de un optimizador que no da lo que
se le pide, abrir la funcion que calcula la variable objetivo y ver de que esta
hecha. Si contiene una de las variables que se quieren controlar por separado,
ese es el bug y no hay peso que lo arregle. Y al sacar el componente, reescalar
los que quedan para que los umbrales viejos sigan queriendo decir lo mismo.

---

## Reordenar y rearmar son dos problemas distintos

**Que paso.** Habia sets curados a mano en sesiones viejas que con la metrica
nueva quedaron con el arco roto. Rearmarlos desde cero perdia la curaduria, asi
que habia que reordenarlos. El primer intento reuso el solver de seleccion
pasandole como pool los tracks del propio set: devolvio "sin solucion" para
todos. Escrito como busqueda que PENALIZA en vez de filtrar, mejoro 37 sets, el
peor de 25 a 8 violaciones.

**Por que.** Elegir y ordenar se parecen pero tienen factibilidad opuesta. Al
elegir, las restricciones duras son baratas: si un candidato no sirve hay
quinientos mas. Al ordenar, el conjunto esta fijo y lo mas probable es que
NINGUNA permutacion cumpla todo — la respuesta correcta no es "no existe" sino
"esta es la menos mala".

**Como se aplica.** Cuando un solver que filtra se usa sobre un dominio cerrado,
convertir las restricciones duras en costos altos. Se pierde la garantia de
cumplimiento y se gana que siempre devuelva algo, mas la medida de cuanto hubo
que ceder — que suele ser la informacion mas util: un set que necesita saltar
media rueda esta diciendo que el problema es la seleccion, no el orden.

---

## Un setlist al que le falta la mitad no es ese setlist

**Que paso.** Se reconstruyo el set de Simon Vuarambon conservando los 32 tracks
que estaban en la biblioteca de las 59 posiciones reales, en el orden original, y
se entrego como set. Sonaba mal. Al medirlo: 29 transiciones flojas de 31, con
saltos de media rueda de Camelot y de 11 BPM. El DJ que lo escucho lo dijo antes
que la herramienta: "el de Simon horrible estaba, y no fue asi".

**Por que.** Conservar el orden no conserva las transiciones. De cada dos tracks
seguidos en la reconstruccion, trece de treinta y uno no eran seguidos en la
noche: entre ellos habia un tema que faltaba, y ese tema era justamente el puente
que hacia funcionar el salto. Sacar los eslabones y dejar las puntas pegadas
produce una secuencia que ningun DJ toco nunca.

**Como se aplica.** Cuando falta una porcion grande de una secuencia, hay dos
productos posibles y ninguno es "la secuencia": o se entrega FIEL —con los huecos
marcados y la advertencia de que no se mezcla, sirve para estudiar el orden— o se
entrega TOCABLE, usando lo que hay como anclas y dejando que el solver ponga los
puentes con el resto de la biblioteca. Lo segundo ya no es el set de ese DJ y el
nombre tiene que decirlo: "Con el material de X", no "X en tal lado".

---

## Lo que valida no sirve si no se corre

**Que paso.** `audit_sets.py` existia, marca cada transicion floja con su motivo,
y se corrio sobre los tres sets nuevos —dieron cero— pero no sobre los cuatro
reconstruidos, que se entregaron sin auditar. Uno tenia 29 transiciones flojas de
31. La herramienta habria mostrado el problema en dos segundos.

**Por que.** El paso de validacion se salteo justo donde el resultado parecia no
necesitarlo: "es el orden real de un DJ profesional, que puede fallar". Esa
confianza era el error, no el codigo.

**Como se aplica.** El validador se corre sobre TODO lo que se entrega, sobre todo
cuando el material viene de una fuente que se presume buena. Y si un generador
produce algo entregable, que imprima el comando de validacion en su propia salida
—`set_desde_setlist.py` ahora termina diciendo "ahora: build_set.py N &&
audit_sets.py N"— para que saltearlo requiera ignorar una instruccion explicita.

---

## Un hueco borrado en un setlist fabrica una transición que nunca existió

**Qué pasó.** El parser de setlists de referencia descartaba las líneas
`ID - ID` por considerarlas ruido. En un set de tres horas eso es la mitad de las
posiciones: dos tracks que estaban a diez minutos uno del otro quedaban
consecutivos en el JSON, y el backtest medía el salto de Camelot entre ellos como
si el DJ los hubiera mezclado.

**Por qué.** Un tracklist no es una lista de tracks, es una secuencia. El valor
está en la adyacencia, y un `ID` no es la ausencia de un dato: es la presencia de
un track cuyo nombre no se sabe. Borrarlo no deja un agujero, junta los bordes.

**Cómo se aplica.** En cualquier corpus donde se mida la relación entre elementos
vecinos, lo desconocido se guarda como hueco explícito que rompe el par, nunca se
omite. Vale igual para transiciones de un set, para huecos en una serie temporal
y para pasos salteados en un log.

---

## Si el dato propio no alcanza para medir, traelo de donde esté

**Qué pasó.** El corpus de setlists de otros DJs existía para refutar las reglas
propias, pero se enriquecía cruzando contra la biblioteca propia: 6-29% de
cobertura contra el 80% que el backtest exige. El corpus estaba cargado y no
medía nada. Muzpa tenía key y BPM de casi todos esos tracks, incluso de los que
no se tienen; con eso la cobertura pasó a 78-80% y el backtest dio su primer
veredicto no circular.

**Por qué.** El solapamiento entre la colección propia y el repertorio de otro es
justo lo que el corpus vino a medir: usarlo también como fuente de datos hace que
solo se pueda medir lo que uno ya tiene, que es la circularidad de nuevo, un piso
más abajo. La fuente de los metadatos tiene que ser independiente de la hipótesis.

**Cómo se aplica.** Antes de dar por inviable una medición por falta de datos,
preguntarse si el dato existe en un catálogo externo. Y al cruzar entre fuentes,
no usar como clave el campo que cada fuente escribe distinto — acá el artista
("D-Shift & Drunken Kong" vs "Drunken Kong, D-SHIFT"): se cruza por título más
remixer, y el artista se usa después como confirmación.

---

## Una restricción es una forma de no estar equivocado, no es una idea

**Qué pasó.** Se midió todo lo medible —densidad de arreglo, colocación del bajo,
color del timbre, continuidad, largo de las secciones— y se compuso satisfaciendo
cada número. El resultado cumplía todas las restricciones del género y su propio
DJ dijo *"la música no me dice nada"*.

**Por qué.** Cada restricción acertada elimina una manera de estar equivocado; no
agrega una manera de estar bien. El promedio de muchos temas buenos no es un tema
bueno: es la ausencia de cualquier idea en particular. Y una mediana de todo el
repertorio no es ningún momento de la noche — es el centro de gravedad entre una
apertura y un peak, que no se parece a ninguno de los dos.

**Cómo se aplica.** Primero la idea, después las restricciones, y solo las que no
la peleen. Las mediciones sirven para descartar familias enteras —eso funciona y
está probado— pero la figura se escribe, no se deriva. Y un artefacto se hace
para un momento concreto, no para la mediana.

Relacionado: [[sin-grupo-de-control-no-medis-preferencia]]

## Vacío y golpeado son el mismo problema

**Qué pasó.** Una intro con bajo, hat y rim se escuchaba percusiva y vacía a la
vez. Parecía contradictorio y no lo era.

**Por qué.** Cuando todo lo que suena ataca y nada sostiene, el oído registra los
golpes **y** el silencio entre ellos. Lo que falta no son eventos: es algo que
dure entre evento y evento.

**Cómo se aplica.** La capa que sostiene no es un elemento del arreglo que
aparece y desaparece: es el piso. Entra primero y no se va. Y si tiene huecos
—aunque sean de 146 ms— reataca al descubierto en cada frontera, y ese ataque
sin nada que lo tape es un golpe más.

## La humanización es por rol y con dirección, no jitter parejo

**Qué pasó.** Aplicar el mismo desplazamiento aleatorio de ±6 ms a todas las
capas no sonó humano. Separarlo por rol y darle dirección sí.

**Por qué.** El groove no está en que las notas se muevan: está en la **relación
fija entre capas**. El bombo clavado porque es el reloj, el bajo 4 ms adelante
empujando, el clap 10 ms atrás. Si todo se mueve al azar hacia los dos lados, esa
relación no existe y lo que queda se escucha como error de cuantización.

**Cómo se aplica.** Un perfil por instrumento: corrimiento, dispersión, swing,
dinámica. Y la dinámica con forma —una curva a lo largo de la frase—, no
variación al azar.

## Una variación con período que divide al de la repetición es invisible

**Qué pasó.** Para romper la repetición se alternó un elemento por compás **par**.
No cambió nada: la célula se repite cada 8 compases y 8 es par, así que la
paridad se conserva y el compás 9 seguía siendo idéntico al 1. Con período 16 la
repetición pasó de 67% a 0%.

**Por qué.** Una variación solo se percibe si su período no divide al período de
lo que se repite.

**Cómo se aplica.** Antes de agregar variación, mirar cada cuánto se repite lo
que se quiere romper y elegir un período que no lo divida. Y medirlo después: la
repetición se cuenta comparando firmas, no se estima.

## Un cambio sin aproximación se escucha como brusco

**Qué pasó.** El bombo entraba entero en un compás, con la suma de velocidades
saltando 97% de un compás al siguiente, y no había **una sola nota** en todo el
loop que preparara un cambio. Se escuchaba como un interruptor, no como una
transición.

**Por qué.** El oído no juzga un evento por su nivel absoluto sino por la
diferencia con lo inmediatamente anterior. Un cambio grande sin rampa se lee como
corte.

**Cómo se aplica.** Preparar con lo que ya está sonando —subir la velocidad de la
percusión existente en los dos compases previos— antes que agregar elementos
nuevos. Y repartir los elementos que entran: dos en un compás y uno más adelante,
no cuatro juntos. Un desarrollo también se parte: primero el registro, después el
cuerpo.

## La duración decide más que la altura

**Qué pasó.** Una melodía "muy atmosférica" y un bajo "cortado" se arreglaron sin
mover una sola nota, solo cambiando cuánto duran.

**Por qué.** A 123 BPM una nota de 0.18 pulsos dura 88 ms: eso es un click, no una
nota. Y al revés, una tríada sostenida cuatro compases con reverb suena a órgano
de iglesia — no es la séptima ni el registro, es la duración.

**Cómo se aplica.** En una línea, la duración sale del hueco hasta la nota
siguiente y no de una constante: al 70% del hueco es una línea, al 30% son golpes
sueltos. Y antes de reescribir notas, medir duraciones.

## Una alarma que avisa mal es peor que ninguna

**Qué pasó.** La herramienta de continuidad marcaba la percusión como "cortada" al
16% de cobertura. Pero es un Drum Rack: el sample se dispara entero y el largo de
la nota no cambia lo que suena. Y sobre un tema completo la cobertura mide el
arreglo, no el corte — una capa que suena en la mitad de las secciones da la
mitad.

**Por qué.** Una alarma con falsos positivos entrena a ignorarla, y entonces
tampoco avisa cuando el problema es real.

**Cómo se aplica.** Cuando una métrica no aplica a un caso, excluirlo
explícitamente en vez de dejar que dispare. Y elegir el indicador que mide la
causa —la duración mediana— y no el que correlaciona con ella.

## Sin grupo de control no medís preferencia, medís el dominio

**Qué pasó.** Se midieron LUFS, rango dinámico, balance espectral y ancho estéreo
sobre los 48 temas más tocados, y también sobre 20 comparables que nunca se
tocaron. Salieron estadísticamente idénticos: LUFS p=0.46, rango dinámico p=0.27,
balance p=0.17. Lo único que separó los dos grupos fue el tiempo — duración
(7.85 vs 7.37 min, p=4.1e-18 sobre 1816 tracks) y largo del breakdown (31 vs 24
compases).

**Por qué.** Toda la biblioteca sale del mismo circuito de sellos y está
masterizada igual. Medir solo lo elegido describe cómo es el género, no qué
prefiere la persona. Sin el control, esos números parecían el criterio.

**Cómo se aplica.** Antes de derivar una regla de una muestra, conseguir la
muestra comparable que **no** se eligió. Si la métrica no separa los dos grupos,
no es criterio: es cómo funciona el dominio, y perseguirla es perseguir lo que ya
viene gratis.

Relacionado: [[el-backtest-contra-lo-propio-es-circular]]

## Una métrica que separa dos cosas no es necesariamente *la* métrica

**Qué pasó.** El tilt espectral parecía distinguir registros musicales; medía qué
sintetizador se usó. Dos bocetos de registros opuestos midieron igual, y el ±1.4
contra la referencia era coincidencia.

**Por qué.** Una correlación en una muestra chica se consigue con muchas
variables, y la que uno nombró no es necesariamente la que actúa.

**Cómo se aplica.** Antes de creerle a un número, preguntarse **qué otra cosa
podría estar midiendo**, y buscar el caso que lo refutaría. Si no existe un
resultado que te haría cambiar de opinión, no estás midiendo.

## Una herramienta que produce algo para escuchar tiene que verificarse sola

**Qué pasó.** Se hizo escuchar una transcripción sin saber que el detector había
devuelto 43 golpes irregulares donde había 32 parejos, 106 "claps" repartidos en
las 16 semicorcheas y 23% de notas fuera de tonalidad. La persona escuchó basura
y dijo "suena mal", lo cual no informaba nada sobre la pregunta real.

**Por qué.** El costo de verificar son minutos. El costo de no verificar es que
la persona gasta su atención —el recurso escaso— evaluando ruido del detector.

**Cómo se aplica.** Toda herramienta que produzca algo para evaluación humana
chequea su propia salida contra lo esperado y **reporta el chequeo, también
cuando sale bien**. `copiar_tema.py` avisa si el bombo no da ~4 por compás;
`make_sketch.py` imprime su densidad al lado de la medida.

## El número al lado del otro encuentra lo que dos iteraciones de escuchar no

**Qué pasó.** Un boceto sonaba "a robot". Se buscó en el timing —swing, jitter—
y el jitter máximo eran 6 ms. El problema era densidad: 44 notas por compás
contra las 17.7 de los temas que se tocan, con un arpegio de semicorcheas sin un
hueco en ocho compases.

**Por qué.** El oído detecta que algo está mal pero nombra mal la causa. "Suena a
robot" apuntaba al timing y era falta de aire.

**Cómo se aplica.** Cuando una queja perceptual no se resuelve en dos intentos,
dejar de ajustar y **medir lo generado contra la referencia, dimensión por
dimensión**. Y dejar esa comparación impresa en la herramienta, para que la
próxima vez esté a la vista.

## Comparar de a uno es lento y además engañoso

**Qué pasó.** Se probaron presets uno por uno durante varias rondas, sin
converger. Cargarlos todos a la vez en pistas paralelas resolvió la comparación
en un click.

**Por qué.** Entre el primero y el cuarto pasan minutos, y el oído no compara
contra un recuerdo: compara contra lo que acaba de escuchar.

**Cómo se aplica.** Cuando haya que elegir entre alternativas perceptuales,
presentarlas simultáneas y alternables, no secuenciales.

## Analizar la mezcla completa no funciona: separar primero

**Qué pasó.** La detección por bandas sobre la mezcla daba bombos irregulares
porque la banda de 30-110 Hz contiene el bajo tanto como el bombo, y pyin seguía
armónicos del pad en vez de la fundamental del bajo. Con stems de Demucs: BPM
exacto, 93% de bombos en grilla, 4% de notas fuera de tonalidad contra 23%.

**Por qué.** Ningún filtro separa instrumentos que comparten registro. Es un
límite del enfoque, no un parámetro mal puesto.

**Cómo se aplica.** Si la señal a medir convive con otras en la misma banda,
separar fuentes antes de medir. Y si eso no es posible, decir que la medición no
es confiable en vez de reportar el número.

## Verificar en runtime antes de aceptar una corrección ajena

**Qué pasó.** Un informe acusó a `ajustar_a_hz()` de asumir un rango 0-1 que no
correspondía, con una tabla de rangos sacada de los XML de los presets. Se
preguntó en runtime: el parámetro en cuestión **sí** es 0-1. La tabla era el
rango de mapeo MIDI, no el del `DeviceParameter`. Pero el fondo del planteo era
correcto: otro parámetro del mismo device va de 0 a 9, así que asumir 0-1
tampoco vale.

**Por qué.** Una fuente puede estar equivocada en el caso concreto y en lo
cierto en el principio. Aceptar o descartar en bloque pierde la mitad útil.

**Cómo se aplica.** Cuando una herramienta, un informe o un agente contradiga
algo propio: **preguntarle al sistema**, no discutir. Y separar la acusación
específica del principio general — pueden tener valores de verdad distintos.

## Las operaciones tienen que ser deterministas, no depender de qué había antes

**Qué pasó.** `create_clip` sobre un slot ocupado no reemplaza: devuelve error,
sigue, y las notas se agregan al clip viejo. El resultado dependía de qué hubiera
antes. Zafó por casualidad una vez.

**Por qué.** Una API que falla parcialmente y continúa produce estados que
parecen correctos hasta que no lo son.

**Cómo se aplica.** Borrar antes de crear, y **verificar el resultado contra lo
pedido**, no contra el archivo de origen. Lo mismo con `load_item` de Live, que
inserta en vez de reemplazar y deja dos instrumentos apilados sonando juntos.

## Un archivo generado no se actualiza solo porque el código se arregló

**Qué pasó.** `data/mi_sonido.json` decía 1004 reproducciones y son 510. El fix
del doble conteo estaba en el código desde hacía horas, pero el JSON nunca se
había regenerado porque el script solo escribe con `--json`.

**Por qué.** El artefacto y el código tienen ciclos de vida distintos, y nada
los sincroniza.

**Cómo se aplica.** Al arreglar un bug de cálculo, regenerar los artefactos que
dependían de él **en el mismo movimiento**. Y ante un número sospechoso,
comparar la fecha del dato contra la del código.

## La energía de un arreglo es contraste, no nivel

**Qué pasó.** Para que un drop suene a drop no alcanzó con agregarle capas. Lo
que lo hizo funcionar fueron los compases sin batería que vienen antes.

**Por qué.** La percepción de intensidad es relativa a lo inmediatamente
anterior, no absoluta.

**Cómo se aplica.** Donde algo tenga que sentirse grande, dejar que lo anterior
sea chico. Vale para un arreglo musical y para un set.

**Corrección (2026-09-09).** Este aprendizaje decía además "antes de agregar,
sacar", y esa frase suelta es la que hizo perder una tarde entera. Es verdadera
solo cuando hay algo que sacar. Aplicada sobre un arreglo que ya venía plano
produjo un pozo de una capa antes del drop, un final que soltaba capas hasta
quedar en el 5% del pico, y un gancho que se callaba para dejarle lugar al
arpegio en el momento más grande del tema. El DJ lo resumió mejor que la
medición: *"hacé que explote, que sumen cosas, no restes"*.

El contraste no se hace restando donde no sobra. Se hace acumulando y después
soltando, en ese orden. Está desarrollado en [El contraste no se hace
restando](#el-contraste-no-se-hace-restando).

## Un agente cuya definición quedó vieja es peor que no tenerlo

**Qué pasó.** `.claude/agents/productor.md` decía que el agente "no controla el
DAW" y listaba AbletonOSC como una de tres opciones a evaluar, cuando ya estaba
instalado, con extensión propia y tres scripts usándolo. Describía menos de la
mitad de sus herramientas.

**Por qué.** Un agente responde con confianza sobre el mundo que su definición
describe. Si ese mundo quedó atrás, la confianza es el problema.

**Cómo se aplica.** Cuando el código se mueve, revisar los agentes que lo
mencionan. Y que cada definición declare tres cosas: sus herramientas con el
comando exacto, sus reglas de operación **con el error que las originó**, y sus
límites — qué no puede hacer y qué no prueba lo que mide.

## Guardar el resultado no siempre es guardar el archivo

**Que paso.** Todo el armado del set de Live —trece pistas con instrumentos,
cadenas de efectos, filtros calibrados y niveles— vivia solo en la RAM de Live.
El `.als` en disco tenia cuatro meses. Live no le expone `save` a los Remote
Scripts (probado: no hay handler, y es deliberado), y la licencia Trial tampoco
deja guardar a mano.

**Por que.** El set no es un original: es el RESULTADO de una receta. Trece
pistas, cada una con un instrumento buscado por nombre en el browser, unos
efectos y unos numeros. Eso entra en un JSON de cuatro kilobytes.

**Como se aplica.** Cuando no se puede guardar el artefacto, se guarda lo que lo
produce y se verifica que lo produzca. `data/set_live.json` + `armar_set.py` +
`idea.py` + `montar.py` reconstruyen el tema entero en cinco minutos de maquina.
El script tiene los dos sentidos —`--capturar` lee el set y reescribe la
receta— porque una receta que hay que mantener a mano deja de coincidir con la
realidad en la primera sesion.

Y hay que CORRERLO antes de decir que sirve. Un script de reconstruccion sin
probar es peor que no tenerlo: da por resuelto un riesgo que sigue abierto.

El efecto de costado resulto valer mas que el objetivo: como cada instrumento
lleva su lista de alternativas y la ultima es siempre un motor y no un preset,
cambiar de edicion de Live —donde muchos presets no existen— pasa a ser cambiar
un nombre en un JSON.

## "A destiempo" casi nunca es fuera de grilla: es adelante o atrás

**Qué pasó.** El DJ dijo tres veces "el clap está a destiempo". Se sacaron
golpes que anticipaban, se revisó la humanización, se buscaron flams. Cuando
por fin se midió el render propio contra Lake Of Fire con el mismo detector,
el dato fue simple: el clap propio caía **+13 ms después** del bombo y el de
Vuarambón **−7.6 ms antes**. Veinte milisegundos, todos los golpes en su
lugar de la grilla. Los hats +19 contra −5.5.

**Por qué.** El oído no escucha posiciones, escucha relaciones: un clap que
llega después del bombo "arrastra", uno que llega antes "empuja". Ninguno de
los dos suena fuera de tiempo mirando la grilla, y los dos suenan a destiempo
respecto del estilo que se tiene en la cabeza. Los perfiles de humanización
venían de Moonflare, que toca atrás; el pedido era Vuarambón, que empuja.

Y una trampa de calibración: entre lo que se escribe en el MIDI y lo que mide
el detector hay un arrastre de unos 9 ms —el ataque del sample del clap es
más lento que el del bombo, y un Haas ensancha el ataque—. Para medir −7 hay
que escribir −14. Se calibra en dos pasos, midiendo, no por fórmula.

**Cómo se aplica.** Ante "a destiempo", medir el feel relativo al bombo con el
mismo instrumento en los dos lados antes de tocar la grilla. Y leer los
números **relativos** al bombo: el absoluto depende de dónde el detector
puso el cero.

## En un breakdown los medios SUBEN; el que baja es el grave

**Qué pasó.** Cinco versiones de la misma sección, cada una rechazada:
"larguísimo y muy silencioso", "re brusco", "sigue muy brusco", "mucho
silencio", "se muere el drop". Cada vez se midió, cada vez se corrigió la
pendiente o el largo, y cada vez estuvo mal — porque se estaba midiendo la
variable equivocada.

Al medir Interlocutor compás por compás por **bandas** apareció el dato: en su
breakdown los graves caen 14 dB respecto del drop, y los medios **suben 1.2
dB** (−19.7 contra −20.9 dBFS). El breakdown es la sección con MÁS medios de
todo el tema. En el boceto los medios bajaban 4.4 dB. Esos 5.6 dB de
diferencia eran las cinco quejas.

**Por qué.** Un breakdown no es "lo mismo con menos". Es un cambio de
registro: se va el grave —que es lo que en el drop llena los medios, porque el
bombo tiene cuerpo— y la armonía tiene que ocupar ese lugar. Si no lo ocupa
nadie, el oído registra un agujero, y da igual cuántos compases dure o cuán
suave sea la pendiente.

**Cómo se aplica.** Medir las tres bandas por sección, no el nivel total, y
comparar cada sección contra el DROP del mismo tema (no contra el compás
anterior). En un breakdown: graves −14 dB, medios **+1**, agudos ±1. Y para
que los medios suban hace falta material nuevo que suene el 100% del tiempo —
golpes cortos de acorde cubren el 28% y no alcanzan; una tríada sostenida sí.

## Comparar contra la sección equivocada invalida todas las cifras

**Qué pasó.** Durante dos días los "números de referencia" de Interlocutor
salieron del segundo 283, que es el compás 146. Medida la estructura, el
compás 146 cae en un **groove**, no en el drop — el drop es 137-184 en la
medición por bandas, y 153-192 según el clasificador. Todas las comparaciones
de densidad, sidechain y ancho estaban contra la sección equivocada.

**Por qué.** El fragmento lo elegía `_mejor_momento`, que busca el pico de
energía. En un tema donde el groove está tan fuerte como el drop, ese pico no
distingue. Nadie lo verificó porque el número salía plausible.

**Cómo se aplica.** Antes de usar un fragmento como referencia, mirar en qué
sección cae: `estructura.py` o el mapa por bandas. Y anotar el compás junto al
segundo, que es lo que permite darse cuenta.

## La tensión no es silencio: se retira una sola cosa y el resto pide que vuelva

**Qué pasó.** Cuatro versiones de la misma sección en una tarde. Bajada de 32
compases sin bombo: "es larguísimo y muy silencioso". De 16, con la percusión
entrando después: "es re brusco, es silencio, y viene de una conga linda". De
8, con medios y agudos planos como en las referencias: "sigue muy brusco". Con
el bombo y el bajo desvaneciéndose en cuatro compases, pendiente idéntica a
Estigia: "mucho silencio". Y entonces la definición del DJ, que valía más que
las cuatro mediciones: *"el ambiente no lo sacaría, el groove lo mantendría,
haría tensión, y luego liberaría todo"*.

**Por qué.** Se estaba midiendo bien la forma equivocada. Las referencias de
Vuarambón peak —Stamina, Zenith, Prodiga— no tienen bajada después del drop;
Estigia hace un bajón de tres compases y vuelve. La sección que faltaba no era
una bajada bien hecha: era **tensión**. Y la tensión se hace reteniendo UNA
cosa que el cuerpo espera —el bajo— con todo lo demás sonando. Cuando se van
varias capas el oído no espera nada: no hay a qué volver, y eso se escucha
como silencio aunque los medidores digan que los agudos van planos.

**Cómo se aplica.** Después de un drop, antes de otro, no se vacía: se retira
el grupo de bajo con el bombo puesto, se suma el riser, y el redoble libera.
Medido en el render: total −4 dB (las referencias −5), graves −2.5, medios
−1.5, agudos planos y subiendo. Antes: −11 dB. Y una regla más general: cuando
el DJ describe lo que HARÍA con verbos —"mantendría", "haría", "liberaría"—
eso es la especificación; las mediciones son para verificarla, no para
reemplazarla.

## En la bajada se van los graves, no el tema

**Qué pasó.** "Es re brusco, es silencio, y viene de una conga linda". La
bajada apagaba todo salvo el pad: de doce capas a cuatro en un compás,
−92% de impacto. Medido en cuatro de los temas más tocados con
`transicion.py`: en la entrada a la bajada los **graves caen 20 dB y los
medios y agudos siguen planos a ±1 dB**. Minicube tarda dos compases.

**Por qué.** Lo que junta tensión no es el silencio: es un groove al que le
falta el bombo. Si se va todo, el oído no espera nada — no hay a qué volver.

**Cómo se aplica.** En una bajada se van el bombo y el grupo de bajo. La
percusión, los metales, la textura y la armonía siguen exactamente como en el
drop, sin rampa. Medido después en el render propio: medios −2 dB, agudos
−2.5, graves −9.

## Una pista armada graba, no reproduce

**Qué pasó.** La pista Hats, recién creada, con sus clips en el arreglo y su
cadena sonando cuando se le disparaba una nota desde sesión, daba −240 dBFS
al grabar el master. Se revisó enrutado, dispositivos, "Back to Arrangement",
el contenido de los clips, y se reconstruyó la pista entera: seguía muda. El
dato estaba impreso desde el principio y se pasó por encima: `arm: True`.

**Por qué.** Live arma sola la última pista creada. Y cuando el render prende
la grabación, Live graba en TODAS las pistas armadas: esa pista entra en
grabación, reproduce su entrada (nada) en vez de sus clips, y encima los pisa
—de ahí los clips partidos en 145/147—. No es un error de la pista: es Live
haciendo exactamente lo que se le pidió.

**Cómo se aplica.** Antes de cualquier toma, desarmar todas las pistas menos
la de render; `render.py` lo hace solo. Y una regla más general que ya se
pagó dos veces hoy: cuando un estado se imprime y se lee "irrelevante", volver
a mirarlo antes de reconstruir nada. Reconstruir es caro y no cambia el
estado que causó el problema.

## Un pad vacío no suena flojo: no suena

**Qué pasó.** Durante dos días la batería escribió shaker en la nota 70 y
congas en 63/64 —las del General MIDI— y los kits del proyecto (909 Core Kit,
707 Core Kit) no tienen pad ahí. Sobre ese silencio se razonó horas: el
"filtro de peine entre clap y shaker", la densidad de percusión, el redoble que
"acumula", la capa Repiques entera. Todo eso era MIDI a un pad vacío. Se
descubrió grabando la pista sola y midiendo pico 0.000.

**Por qué.** El MIDI en disco estaba perfecto, y todo lo que se medía era el
MIDI. Una capa muda no da ninguna señal de alarma en ese mundo: tiene sus
notas, su patrón, su humanización. La ausencia solo existe en el audio.

**Cómo se aplica.** Antes de razonar sobre una capa, verificar que suena:
`render.py --solo <pista>` y pico > 0. Y los pads de un kit se leen por
**nombre**, no se suponen: la lista de canales de enrutado de una pista
(`available_input_routing_channels` con la entrada puesta en esa pista) nombra
cada cadena del Drum Rack. El 909 Core Kit trae bombo, hats, clap, toms, rim,
snare, crash y ride; el 707 lo mismo más tamb y cowbell. Ninguno tiene congas
ni shaker.

## Sondar por tiempo es frágil; sondar por nombre o por contenido no

**Qué pasó.** Para saber qué notas responde un kit se grabó un clip con una
nota por corchea y se midió la energía por ranura. Dio mapas contradictorios
tres veces: la toma arranca en un lugar distinto cada vez y el clip de prueba
caía fuera de la ventana recortada o corrido una ranura. Se leyó que el clap
del 909 no sonaba, con el clap sonando.

**Por qué.** Una medición que depende de una alineación que no se controla
hereda todo el error de esa alineación, y lo hereda en silencio: el resultado
tiene la misma forma que uno correcto.

**Cómo se aplica.** Si existe una fuente determinista —un nombre, una lista,
un estado que Live reporta— se usa esa antes que cualquier medición por
tiempo. Y cuando la medición por tiempo es inevitable, poner una ancla
conocida al principio y al final de la prueba para medir el corrimiento
antes de leer el resto.

## Grabar no es exportar: el lazo se cierra sin licencia

**Qué pasó.** Todo lo que el proyecto medía era MIDI propio o audio ajeno. Del
audio del propio tema no había nada: Live no exporta por OSC y con la Trial no
exporta ni a mano. Eso dejaba ciego justo lo que el DJ describía —"suena a
ringtone" es timbre, capas, ancho: propiedades del audio— y hacía imposible
iterar solo: un bucle habría optimizado lo medible y se habría alejado de lo
que importa, con la confianza de estar mejorando.

**Por qué.** La restricción era "no se puede exportar", y se leyó como "no se
puede obtener audio". Son dos cosas distintas. Una pista de audio con entrada
Resampling recibe el master, y lo que Live graba lo escribe a disco como WAV
aunque el set no se pueda guardar. Deshacer la toma saca el clip del set, Live
suelta el archivo, y el WAV queda.

**Cómo se aplica.** Cuando una función está bloqueada, buscar qué otra función
produce el mismo artefacto por otro camino antes de aceptar el bloqueo. Y las
tres cosas que costaron encontrar: el transporte se arranca ANTES de mover el
cabezal, la grabación se prende recién con el cabezal en su lugar (moverlo
durante la toma la corta), y el archivo nuevo se identifica por diferencia de
conjunto y no por fecha, porque OneDrive mueve las fechas mientras Live cierra.

## Lo que se mide de uno mismo tiene que medirse igual que lo ajeno

**Qué pasó.** La primera medición simétrica —render propio y referencia por el
mismo `traducir.py`— encontró en diez segundos lo que tres tardes de escuchar
no habían nombrado: la mezcla era mono (ancho 0.01 contra 0.90 en la
referencia), el pump del bajo no llegaba (-2 dB contra -14) y las capas
melódicas sonaban el 100% del tiempo cuando la referencia respira al 77%.

Y también encontró un error de medición propio: el render de 8 compases se
midió como si fueran 16 y todas las densidades salieron a la mitad — "bombo
1.94 por compás" se leía como un bombo enterrado cuando era un divisor.

**Por qué.** Comparar dos cosas medidas con instrumentos distintos no compara
las cosas: compara los instrumentos. Y una medición sobre uno mismo tiene que
pasar por los MISMOS supuestos (largo, fragmento, separación) que la ajena.

**Cómo se aplica.** Un solo instrumento para los dos lados, siempre. Y cuando
un número propio sale absurdo, primero sospechar del divisor.

## La tensión es una rampa, no un evento

**Qué pasó.** Las dos subidas del tema eran dieciséis compases de los cuales
doce estaban planos: el impacto se quedaba entre 850 y 1000 del compás 65 al 76
y recién en el 77 arrancaba a moverse. La bajada era peor — treinta y dos
compases entre 250 y 470, con las seis capas sonando desde el primero. Escrito
parecía bien: había un redoble, había un breakdown, estaban los elementos.

**Por qué.** Tener el elemento no es tener la función. Un redoble en los últimos
cuatro compases no genera tensión, la *anuncia*: cuando aparece ya no hay tiempo
de que crezca nada, y lo que el oído registra es un susto. La tensión es la
sensación de que algo viene creciendo, y crecer lleva compases.

Y hay un caso peor que el plano, que es el que iba en contra: la segunda subida
empezaba más abajo de donde terminaba la bajada. El compás donde vuelve el bombo
—el momento más prometedor del tema— medía menos que el anterior.

**Cómo se aplica.** Medir cada sección por su primer cuarto contra su último
cuarto, no por su promedio. Toda sección tiene que terminar más fuerte de lo que
empieza, y ninguna puede empezar abajo de donde terminó la anterior salvo que
sea un breakdown declarado.

La herramienta es una rampa de velocidad a lo largo de la sección entera
(`_rampa` en `idea.py`), y es distinta del crescendo de fin de frase que ya
existía: ese se reinicia cada ocho compases, así que hace textura y no arco.

## La rampa no se le aplica al piso

**Qué pasó.** La primera versión de la rampa de la bajada la aplicaba a todas
las capas, incluida la atmósfera. El primer compás del breakdown quedó en el 7%
de la energía del compás anterior. Medido parecía un contraste enorme; lo que se
escucha con esos números no es que bajó, es que se cortó.

**Por qué.** En una sección hay dos clases de capa y hacen trabajos opuestos. Lo
que ENTRA es lo que construye la sensación de que algo crece, y ahí la rampa es
exactamente lo que se quiere. Lo que AGUANTA —el pad, los acordes, el sub— es lo
que sostiene el espacio para que la caída se lea como una caída y no como un
corte de señal. Bajarlo saca el piso justo cuando es lo único que queda.

**Cómo se aplica.** Marcar explícitamente qué capas son piso y eximirlas de
cualquier rampa. Lo que crece es lo que entra, no lo que aguanta. Con la
atmósfera, los acordes y el sub exentos, la misma bajada pasó de -93% a -77%: la
misma forma, y ahora se sostiene.

## Un sample no se estira desde el MIDI

**Qué pasó.** El riser antes del drop se escribió como una nota larga, con la
idea de que durara los cuatro compases que dura la subida. Un sample dura lo que
dura: la nota larga daba dos compases de barrido y después silencio, justo en
los dos compases donde más falta hacía.

**Por qué.** Un sintetizador sostiene mientras la nota esté abierta; un sampler
reproduce un archivo y termina. Son dos cosas distintas que se escriben igual en
MIDI, y por eso el error no se ve leyendo la partitura.

**Cómo se aplica.** Para cualquier elemento de un solo disparo cuya duración no
se controla —risers, barridos, reversas, impactos— se apilan varios disparos
escalonados y crecientes en vez de uno largo. Cuatro disparos arman una escalera
que llega arriba cualquiera sea el largo del archivo, y además funcionan si
mañana se cambia el sample por otro.

## El contraste no se hace restando

**Que paso.** El cierre eran dieciseis compases con una unica pista tocando. Se
probo con guitarra, sono mal; se cambio el instrumento, siguio sonando mal. La
primera correccion fue hacer que el final soltara una capa cada cuatro compases
en vez de todas juntas — y tambien estaba mal, por el mismo motivo de fondo.

Medido el arreglo entero compas por compas aparecio el cuadro real: del 17 al 60
el tema tenia SIEMPRE cuatro capas y un peso entre 1800 y 2500. Cuarenta y
cuatro compases sin que entre ni salga nada. El climax abria en 2328 cuando el
compas 16 ya estaba en 2065, o sea que el drop era 1.7 veces la intro. Y habia
un pozo de 218 en los compases 61-62 —una sola capa— puesto ahi a proposito
"para que el drop pegue".

**Por que.** Tres errores que son el mismo. El pozo antes del drop: vaciar
funciona cuando lo que se vacia estaba lleno, y en una planicie un agujero no se
escucha como tension sino como que se corto la luz. El cambio de capa en el
peak: se callaba el gancho para que entrara el arpegio, y el oido no escucha
"entro algo", escucha "se fue la melodia". Y el final que suelta: dedicar
dieciseis compases a desarmar lo que costo treinta y dos construir.

Un tema no crece porque las capas que ya estan toquen mas fuerte. Crece porque
ENTRA algo que antes no estaba.

**Como se aplica.** Contar capas activas por compas de punta a punta antes de
tocar cualquier otra cosa. La cuenta tiene que subir y no bajar nunca: 3, 5, 6,
6, 9, 9, 10. Si una seccion "nueva" tiene la misma cuenta que la anterior, no es
una seccion. Si algo entra y otra cosa se va en el mismo compas, eso es un
cambio de capa y no una suma, y en el drop es el error mas caro que hay.

Ojo tambien con el peso medido como suma de velocidades: un redoble de veinte
golpes flojos infla el numero sin sonar mas fuerte. Pesar la velocidad al
cuadrado, que castiga el adorno y premia el golpe, ordena distinto y ordena
mejor.

## Una capa sola no es una seccion

**Que paso.** El cierre eran dieciseis compases con una unica pista tocando. Se
probo con guitarra y sono mal, se cambio el instrumento y siguio sonando mal. El
problema nunca fue el timbre: era que despues de tres minutos con seis capas,
sacar cinco de golpe no se escucha como un final sino como que se corto algo. El
mismo error, invertido, estaba en el climax: se callaba el gancho cuando entraba
el arpegio, dejando la capa nueva sola justo en el peak.

**Por que.** Una seccion se define por su DENSIDAD RELATIVA a la anterior, no
por su material. Cambiar el instrumento de una capa solitaria no cambia que este
sola. Y un drop no es una capa nueva: es que este todo.

**Como se aplica.** Antes de cambiar el sonido de algo que no gusta, contar
cuantas capas suenan ahi. Si es una, el sonido no es el problema.

(Corregido: la primera version de esta entrada terminaba diciendo que un final
baja soltando una capa cada cuatro compases. Es falso, y esta desarrollado en
"El contraste no se hace restando", arriba.)

---

## Una medida que ordena de lejos no sirve para decidir de cerca

**Que paso.** En dos dias, tres numeros del proyecto eligieron un tema y el DJ lo
rechazo de oido:

- El **ataque de la capa melodica** eligio Moongazer --11.3, el mas alto medido--
  y lo rechazo. Despues eligio Ariana, y tambien. Y no explica "drop muy
  iglesia": Orb da 8.5, mas alto que Wakefeld (5.8), que si le gusta.
- La **densidad ritmica** eligio Karnaval --14.8, arriba de la mediana del set-- y
  dijo "pierde el groove". Peor: contra sus propios veredictos la densidad no
  separa nada. Ipanema "tiene el groove" 14.9 contra Karnaval "lo pierde" 14.8;
  Fogbows "tiene" 14.6 contra Pomelo "no me gusto" 14.6.
- El **piso de densidad** predijo por escrito que Sizer iba a cortar el groove
  (10.9 contra piso 14). Dijo "en mi oido sizer entra".

Las tres separan bien los extremos. Ninguna decide entre dos candidatos buenos.

**Por que.** Una medida que ordena bien el ranking completo puede ser inutil en
el rango estrecho donde se elige de verdad, porque ahi la diferencia entre los
candidatos es menor que el ruido de la medicion. Y porque casi siempre mide una
propiedad del audio que CORRELACIONA con lo que importa, no lo que importa.

**Como se aplica.** Usar las medidas para FILTRAR --sacar lo que claramente no
va-- y no para ELEGIR entre los que quedan. Para elegir, en este orden: lo que el
DJ dijo textual, lo que ya toco, y recien despues el numero. Cuando un numero se
cae, anotarlo: `estilo._ataque_melodico_degradado` existe para que no vuelva a
usarse como si nunca hubiera fallado.

---

## El promedio esconde la forma

**Que paso.** El piso de densidad de 14.0 sacaba a Sizer, que mide 10.9. Mirando
sus secciones: `[14.2, 6.2, 12.6, 6.5, 14.9]`. Donde groovea esta en 14-15, igual
que cualquier tema aprobado. El promedio le da 10.9 porque BAJA A 6 en los
breakdowns. El piso castigaba al tema por tener dinamica, que es lo contrario de
lo que se busca.

**Por que.** Promediar una serie que tiene estructura --un tema tiene drops y
breakdowns a proposito-- mezcla dos poblaciones distintas y devuelve un numero
que no describe a ninguna.

**Como se aplica.** Antes de usar un promedio para juzgar, mirar la serie. Si
tiene secciones con funcion distinta, el estadistico correcto es el de la seccion
que importa --la densidad de los drops, no la del tema-- o la forma entera.

---

## Un rechazo que no se escribe vuelve por la misma puerta

**Que paso.** El buscador propuso Ariana para el set 149. El DJ lo habia
rechazado doce horas antes y nunca quedo anotado. Lo mismo con Moongazer.

Una variante peor: entro "Low Era (Original Mix)" a un set. El DJ habia vetado
"Low Era (Kebin Van Reeken Remix)" con la nota "oscuro, baja energia". El filtro
compara ContentID, y otra version del mismo tema es otro ID.

**Por que.** La memoria del proyecto es el archivo, no la conversacion. Lo que no
se escribe no existe para la proxima corrida, y lo que se escribe atado a un ID
no cubre al mismo tema en otra version.

**Como se aplica.** Anotar el veredicto en `data/energia_percibida.json` en el
mismo momento en que se dice, textual. Y filtrar por TITULO BASE --sin el
parentesis del remix-- ademas de por ID.

---

## El alcance de un "no" es parte del dato

**Que paso.** El campo veto se definia como "el tema no le gusta, no entra
nunca". El DJ lo corrigio: "veto no entra en este set, solamente". Con la
definicion correcta, 22 de los 28 vetos anotados volvieron a estar disponibles.

**Por que.** "Oscuro", "poca energia" o "no sostiene el pico" son juicios sobre un
LUGAR, no sobre el tema. Guardarlos como definitivos pierde material bueno para
siempre, y el que lo pierde no se entera.

**Como se aplica.** Todo rechazo lleva alcance. Solo es global cuando el DJ
rechaza lo que el tema ES --"malisimo", "es todo lo que no quiero"-- o cuando sale
por categoria. Ante la duda, el alcance es el set: un tema que vuelve se puede
sacar otra vez, uno que se pierde no vuelve.

---

## Un ratio arriba de 100% no es un hallazgo, es un bug

**Que paso.** La medicion de voz dio 343.9% de peso en un tema. Un ratio de
energia de la voz sobre energia de la mezcla no puede pasar de 100%, asi que no
era un tema muy cantado.

La causa: el stem de voz salia del 45% del tema --donde corta Demucs-- y la
mezcla se cargaba del archivo original desde el segundo 5. Comparaba el
estribillo contra la intro.

**Por que.** Cuando dos series vienen de procesos distintos es facil que no sean
del mismo fragmento, y nada en el codigo avisa. El unico control fue que el
resultado era imposible.

**Como se aplica.** Cuando una medida tiene rango teorico --un ratio, un
porcentaje, una correlacion-- chequearlo en el codigo y gritar si se sale. Y al
comparar dos senales, derivarlas de la misma fuente: aca la mezcla se reconstruye
sumando los cuatro stems en vez de leer el archivo original.

---

## Antes de publicar, preguntar si la key entra

**Que paso.** Dos veces entro a un set un tema que cumplia todo --groove, color,
forma, energia-- y quedaba a cuatro o cinco pasos de rueda de sus vecinos. Una
vez porque el orden greedy se quedaba sin opciones al final; otra porque el
filtro miraba atributos del tema pero nunca si su tonalidad encajaba con las que
ya estaban.

**Por que.** Un filtro de atributos juzga al tema solo. Un set es una secuencia:
el valor de un tema depende de sus vecinos.

**Como se aplica.** Todo candidato pasa un chequeo de VECINDARIO --al menos dos
temas del set a un paso de rueda o menos-- y el orden se resuelve con beam search
y un costo prohibitivo para un salto mayor a 2. El greedy sirve para empezar y
falla sistematicamente en el ultimo tramo.

---

## Lo que el DJ saca ensena mas que lo que deja

**Que paso.** El 2026-10-01 el set 150 se armo en siete vueltas de escucha. El DJ
aprobo 17 temas y saco 14. Las reglas nuevas --`sonido_del_150`-- no salieron de
los aprobados: salieron de los descartes, porque cada uno vino con un motivo
distinto y entre todos dibujaron el criterio.

"Demasiado bajada" dio la medida de breakdown. "Muy oscuro" dio el piso de color.
"La baja" dio el piso de energia. "Cambia el groove" dio el piso de graves. Los
aprobados, en cambio, solo decian "bien".

**Por que.** Un si confirma que algo cae dentro del gusto pero no dice donde esta
el borde. Un no marca el borde exacto, y ademas viene explicado: el DJ no dice
"no" a secas, dice por que.

**Como se aplica.** Anotar los rechazos con la frase textual y el numero del tema
en ese momento. Despues, contrastar aprobados contra rechazados dimension por
dimension y quedarse con la que los separa. Una regla sacada de diez aprobados es
una descripcion; una sacada de diez rechazos es un limite.

---

## Mas condiciones no es mas precision

**Que paso.** Para explicar que temas dejaba el DJ en un set arme una regla de
cuatro condiciones: breakdown corto, pocas bajadas, densidad alta y color alto.
Acerto 9 de 16.

Probando cada condicion SOLA contra las mismas 16 decisiones:

    breakdown <= 35            14/16
    bajadas <= 22%             12/16
    graves <= 56               11/16
    densidad >= 12.5           10/16
    color >= p60               10/16
    las cuatro juntas           9/16

**Por que.** Cada condicion de mas agrega sus propios falsos negativos. Si una
sola explica el 87% y las otras tres estan correlacionadas con ella, sumarlas
solo agrega ruido.

**Como se aplica.** Antes de combinar criterios, medir cada uno por separado
contra los casos etiquetados. Si la combinacion no supera a la mejor condicion
sola, usar la sola. Es mas facil de explicar, mas facil de refutar y acierta mas.

---

## El alcance de un veto es por noche, no por bloque

**Que paso.** El DJ saco Dodonpachi del set 150. El veto quedo anotado con
alcance "el set 150". Despues, armando el 151 --que incluye bloques del 148, el
149 y el 150-- el tema volvio a entrar por el bloque del 149, porque formalmente
ese veto no lo cubria.

Peor: tambien volvio al PROPIO 150. Yo habia escrito el veto y despues, al buscar
un reemplazo, el filtro solo miraba si el tema ya estaba en la lista y nunca leyo
el veto que yo mismo habia escrito.

**Por que.** El alcance de un rechazo existe para que un tema sacado de una noche
siga disponible en OTRA noche. Dentro de la misma noche, aunque sea en otro
bloque u otra lista, el DJ lo va a volver a escuchar y va a ver que lo ignoraron.

**Como se aplica.** Un rechazo fresco --del dia-- se respeta en todo lo que se
arme ese dia, sin importar el alcance escrito. Y el chequeo de vetos se corre
SIEMPRE antes de proponer un candidato, no solo al armar desde cero: escribir el
rechazo no sirve de nada si el buscador no lo lee.

---

## Un tema puede ser un callejon sin salida

**Que paso.** Un set quedaba con un salto de rueda de 6 y no habia forma de
ordenarlo mejor. La causa era un solo tema: Mythical Creatures en 11B, cuyos
vecinos de rueda --11A, 12B, 10B-- no existian en ese bloque. El orden tenia que
saltar para salir de el.

Lo mismo paso antes con Artic White - Rosea en 2B y con un bloque de 11A separado
del nucleo de 6A.

**Por que.** Los filtros juzgan al tema SOLO: groove, color, forma, energia. Pero
el valor de un tema en un set depende de con quien puede ir. Un tema perfecto que
no conecta con nada obliga a romper la secuencia.

**Como se aplica.** Todo candidato pasa un chequeo de VECINDARIO: al menos un
tema del set a un paso de rueda. Y el orden se resuelve con beam search, no
greedy: elegir siempre el vecino mas cercano funciona hasta que quedan pocos y
entonces falla justo al final, donde ya no hay opciones.

---

## Toda iteracion termina en sync

**Que paso.** Varias veces en el mismo dia el DJ escucho una version vieja y
pregunto por que no veia los cambios. Yo habia armado el set en el repo y no lo
habia publicado. Una vez le quedo un target MAS VIEJO que la lista publicada,
porque el edito en Spotify y yo no baje esos cambios.

**Por que.** El trabajo no esta hecho cuando el archivo esta bien: esta hecho
cuando el DJ lo puede escuchar. Y cuando hay dos lugares donde vive la lista, el
que no se actualiza se vuelve una fuente de verdad falsa.

**Como se aplica.** Cada vuelta termina con las dos puntas sincronizadas y
verificadas: Spotify contra el target, y Rekordbox leido de djmdSongPlaylist
contra el mismo target. Si el DJ edito en Spotify, PRIMERO se baja su edicion al
repo y recien despues se publica.

## Un set aprobado entero esta cerrado

El DJ escucho el set 150 de punta a punta y dijo "Me encanta el set 150". Despues
aprobo cuatro temas sueltos por nombre, y yo los meti ADENTRO del 150. Su
respuesta: "me cambiaste el 150 volvelo a la version que yo queria... por dios,
era perfecta y lo dije".

**Que paso:** sume material bueno a un conjunto que ya estaba cerrado. Los cuatro
temas eran buenos y el los habia valorado; el error no fue elegirlos, fue donde
los puse. Un set aprobado entero no es una lista de temas aprobados: es una
secuencia aprobada. Agregarle uno cambia el arco, las transiciones y la duracion
de todo lo que viene despues.

**Por que:** la aprobacion de un set es la unica evidencia no circular que tiene
el proyecto de que algo funciona --el oido del DJ sobre el resultado completo-- y
se destruye en el momento en que se toca. Peor: se destruye silenciosamente,
porque la lista sigue teniendo solo temas que a el le gustan.

**Como se aplica:** cuando el DJ aprueba un set COMPLETO, ese target queda
congelado y el material nuevo va a otra lista. Si de verdad conviene que entre,
se pregunta antes y se dice que implica. Y la version aprobada se puede recuperar
siempre: `git log -- data/set_targets/set_NN.json` y el commit que dice que la
aprobo.

## La indicacion de ubicacion vale para el set donde se dijo

El DJ pidio cuatro temas "antes de los tres primeros" del 150. Al armar el 151
los quise poner tambien al frente, y no se podia: estan en 2A, 10A, 6A y 6A, no
encadenan entre si, y contra el 11A que abre costaban dos saltos de rueda de 4 en
un set que corre entero en 2.

**Por que:** "antes de los primeros" no describe al tema, describe su lugar en una
secuencia concreta. En otra lista, con otro primer tema, la misma frase pide algo
distinto o no pide nada. Lo que viaja de un set a otro es el juicio sobre el tema
--"es de construccion", "muy heroico"--, no la posicion.

**Como se aplica:** al mover un tema de un set a otro viaja su valoracion, no su
indice. La ubicacion se vuelve a calcular, y si la rueda la contradice, manda la
rueda y se dice por que.

## La retencion por antiguedad no sirve cuando el churn es del mismo dia

La regla de backups del proyecto dice: borrar los de mas de 60 dias si hay mas de
10 acumulados. Al correrla sobre la carpeta real --275 archivos, 4.41 GB-- iba a
liberar 0.01 GB. De las 46 copias de master.db, 31 son del 30 de septiembre y del
1 de octubre: una sola jornada larga de trabajo, copias de 105 MB hechas con
minutos de diferencia entre operacion y operacion.

**Por que:** la regla fue escrita pensando en backups mensuales, uno por sesion.
Con un pipeline que copia antes de cada escritura, el volumen no lo hace el paso
del tiempo sino la cantidad de operaciones de un mismo dia, y por antiguedad esas
copias son todas nuevas. El criterio medía la dimension equivocada.

**Como se aplica:** la retencion tiene que mirar tambien el eje del dia. Lo que de
verdad se querria conservar de una jornada es la PRIMERA copia --el estado con el
que se arranco-- y la ULTIMA --el estado con el que se cerro--; las doce del medio
solo tienen sentido mientras la jornada esta en curso. Y nunca se borra una
`pre_gig_*` ni la ultima de cada motivo. No se cambio la regla todavia: borrar
backups es destructivo y lo decide el DJ, pero `scripts/backup.py` ya reporta el
numero cada vez que corre para que la decision no dependa de acordarse.

## "Ya lo toco" no es un filtro, es un dato que tiene que estar a la vista

Le propuse Sinking Sky para el set 150 y contesto "me gusta la eleccion pero lo
he tocado". El dato estaba en `djmdHistory` --2 pasadas-- y la busqueda no lo
miraba: filtraba por el campo `gastado` de `energia_percibida.json`, que es lo que
el DJ dijo A MANO, no lo que la base ya sabia. Proponerle algo que el mismo toco
le gasta un turno.

La correccion obvia era descartar todo lo tocado. Se midio contra el set que el
llamo perfecto y lo refuta: **8 de los 18 temas del 150 ya los habia tocado**,
Amnesia hace 2 dias y The Silver Lily hace 2 dias --y The Silver Lily la pidio EL
por nombre, dos dias despues de tocarla--. Un filtro duro por "ya lo toco" habria
rechazado su propio set.

**Por que:** "lo he tocado" no describe al tema, describe lo que el DJ tiene ganas
de tocar esta vez, y eso cambia tema por tema y fecha por fecha. Cuando el lo
nombra, pisa cualquier conteo. Lo que fallaba no era la falta de un filtro: era
que yo no tenia el numero cuando proponia, y por eso no podia decirle "ojo, este
lo tocaste 2 veces".

**Como se aplica:** `src/plomo/tocados.py` devuelve veces, fecha de la ultima y
cuantos dias hace, cruzando por nombre normalizado porque los ContentID cambian.
`mejorar_sets.py` lo imprime al lado de cada tema que entra. Al proponer un
reemplazo se dice el numero y decide el. Dos pasadas hace dos años no es lo mismo
que dos la semana pasada, y por eso el dato es la recencia y no el conteo solo.

## El auditor se contradice con el set que el DJ llamo perfecto

El `audit_sets.py` marcaba al set 152 por dos cosas: "el pico llega temprano
(<55% del set)" y "53% sin mover la rueda, mas quieto que el 90% de los pros".
Las dos las hace EL 150, que el DJ escucho entero y aprobo: pica al 18% y tiene
el mismo 53% de rueda quieta, con 0% de vueltas.

**Por que:** los umbrales del auditor salieron de los setlists de los pros, que
es la referencia correcta para no caer en circularidad. Pero los pros medidos son
seis y tocan en otro contexto --festival, 8 a 22 temas--, y el 150 es un set de
2h de este DJ. Cuando la referencia externa y el oido del DJ se contradicen sobre
el MISMO rasgo, el auditor no puede seguir hablando como si el DJ estuviera
equivocado: lo que corresponde es que el aviso diga que el 150 hace lo mismo.

**Como se aplica:** antes de corregir un set por un aviso del auditor, medir ese
mismo rasgo en el 150. Si el 150 lo hace igual, el aviso no es un defecto del set
--es un umbral que todavia no se gano el derecho a opinar--. Me paso en vivo: le
ofreci al DJ "aflojar la monotonia" del 152 por el aviso de la rueda, y era una
mejora que lo habria alejado de su propio set aprobado. Los numeros que SI
distinguian al 150 eran otros: swing 0.88 contra 0.44 y pico al 18% contra el
100%. No se cambiaron los umbrales --eso necesita backtest y aprobacion-- pero
queda escrito cual es el chequeo.
