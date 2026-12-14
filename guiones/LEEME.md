# Guiones de los vídeos largos (historia económica y misterios)

Esta carpeta sirve para los tres canales. Lo que cambia de uno a otro (nombre, voz, velocidad de la voz,
colores, fuentes y estilo de las ilustraciones) está en su archivo `canal_<nombre>.yaml`:

| Canal | Archivo | Línea en el guion | Aspecto |
|---|---|---|---|
| Historia económica | `canal_historia.yaml` | (ninguna) | fondo oscuro, Fraunces y Space Grotesk, voz Charon |
| Misterios (Casos a trazos) | `canal_misterios.yaml` | `canal: misterios` | papel sepia, letra rotulada a mano, muñecos de palo, voz Orus |
| Ciencias medioambientales (Bitácora de la Tierra) | `canal_medioambiente.yaml` | `canal: medioambiente` | papel frío de cuaderno, Bricolage Grotesque, láminas de naturalista, voz Sulafat |

Sin la línea `canal:`, el robot usa el de historia. `prueba_medioambiente.yaml` es una prueba del aspecto
del canal de medio ambiente: no es para publicar.

### Canal de ciencias medioambientales

- Cada vídeo explica un **fenómeno** a fondo usando un **caso real** como hilo (temario: Geología, Riesgos
  naturales, Residuos sólidos y Economía del medio ambiente). Secciones que se turnan: *El suceso*,
  *Cómo funciona* y *El debate, con datos*.
- Fuentes de primera mano (IGN, AEMET, Copernicus, IPCC, NASA, NOAA, artículos revisados). La prensa solo
  para hechos que no publica ningún organismo, y siempre citada.
- Los debates se cuentan con sus dos posturas, sin alarmismo y sin consignas.
- Las fuentes de los canales no tienen subíndices ni flechas: escribe `CO2` (no `CO₂`) y `=` o `·` en vez de `→`
  (saldría un cuadrado). En las cifras del canal de medio ambiente, tampoco `≈`.
- Las ilustraciones son láminas de naturalista: cortes del terreno, paisajes y figuras humanas diminutas
  sin rasgos, solo para dar la escala.

En el canal de misterios casi todas las imágenes son `ilustracion` (muñecos de palo con fondos de
acuarela). Para gastar menos, repite fondos: si dos escenas tienen exactamente la misma `escena`,
la imagen se genera una vez y se reutiliza gratis (en el YAML se marca con `&nombre` la primera vez
y con `*nombre` las siguientes; mira `los_rodeos.yaml`). La miniatura también puede ser una
ilustración: `miniatura: {texto: ..., escena: "qué se ve"}`.

Cada vídeo es un archivo `.yaml` de esta carpeta. El robot **Vídeo de historia** lo convierte en:

- un vídeo largo horizontal (1920x1080) con cabecera del canal, capítulos y pantalla final;
- un Short vertical por cada capítulo marcado con `short: true`;
- la descripción para YouTube con los capítulos (minutos), las fuentes y los créditos de las imágenes;
- los subtítulos (`.srt`) y la miniatura.

`ejemplo.yaml` enseña todos los tipos de escena. Es solo una prueba: no es para publicar.

## La historia en 5 momentos (obligatorio)

Antes de escribir las escenas, se apunta la historia en 5 líneas, una por momento. Si un momento no se puede
escribir en una línea, ahí es donde la gente deja de ver el vídeo: se arregla la historia antes de seguir.

```yaml
arco:
  antes: "cómo eran las cosas: lo contrario de cómo acaba"
  ruptura: "lo que rompe la normalidad; abre el gancho"
  escalada: "cada paso cuesta más que el anterior, nunca datos al mismo nivel"
  giro: "el momento en que todo cambia: la respuesta, la revelación"
  final: "cómo queda todo después del giro; se acaba ahí, sin despedida larga"
```

- **Primero el final, luego el principio:** el `antes` es lo contrario del `final` (confiaban en su banco / no pueden
  sacar su dinero).
- **La ruptura va en el gancho:** en el vídeo largo, en las primeras frases y sin índice («En este vídeo…»,
  «Hoy vamos a ver…»); en cada Short, en los 2 primeros segundos (`gancho_short`).
- **El giro es lo que se recuerda**, con el final (regla del pico y el final de Kahneman): que esté claro y que llegue
  tarde, cuando la tensión está arriba.
- **Acabar en lo más alto:** después del giro, lo justo para cerrar. El cierre del canal, corto.

El robot lo comprueba antes de gastar nada en voz o imágenes, y se niega a montar si:

- falta alguno de los 5 momentos de `arco` o no cabe en una línea (30 palabras como mucho);
- la primera frase del gancho del vídeo largo pasa de 20 palabras, o el gancho tiene un índice;
- un capítulo con `short: true` no tiene `gancho_short`, su primera frase pasa de 15 palabras o empieza por el contexto
  («En 1991…», «Corría el año…», «Hace 50 años…»).

No se comprueba en los guiones de prueba (`prueba_*`, `ejemplo`), en los ya publicados ni al hacer solo miniaturas.

## El arranque del vídeo largo

Los primeros 30 segundos son donde más gente se va. El `gancho` son 2 o 3 escenas que plantean la gran pregunta
y entran ya en la historia: **sin lista de «En este vídeo veremos…»** ni presentaciones. La cabecera del canal
dura un segundo y medio.

## Tres títulos y tres miniaturas (prueba A/B)

YouTube deja probar hasta **3 títulos y 3 miniaturas** en cada vídeo largo («Prueba A/B», en YouTube Studio)
y se queda con el que más tiempo de visualización consigue. Por eso cada guion lleva `titulos` y `miniaturas`:

- **Con tensión, no de enciclopedia:** que el título plantee una pregunta o una anomalía que obligue a hacer clic
  («Por qué salieron de la tienda sin zapatos a −30 °C»), no una descripción («El paso Diátlov (1959)»).
- **Que sean de verdad distintos**, no la misma frase cambiando una palabra: si se parecen mucho, la prueba
  tarda más y no aclara nada. Un enfoque por título: la cifra, el misterio, la pregunta.
- **Una idea por miniatura, 3 palabras como mucho**, que planteen una duda y **no repitan el título**
  («¿Sin zapatos a −30 °C?», no «El paso Diátlov»). Pocos elementos: monigote, un objeto clave y el texto.
  La `cifra` (etiqueta roja) solo si la cifra ES la duda; si no, mejor sin ella. Con su propia imagen (`escena`, `imagen` o `buscar_imagen`).
  Si no trae imagen, usa la primera del vídeo. Con `lado: izquierda`, la imagen va a la izquierda y el texto
  a la derecha, para que se distinga más.
- Los títulos, como mucho 100 letras (el robot avisa si alguno pasa).
- **Solo miniaturas y títulos:** al lanzar el robot, en «Qué montar» elige `miniaturas`. No gasta voz ni
  monta vídeo: solo las ilustraciones nuevas de las miniaturas (unos céntimos). Sirve para vídeos ya subidos.

Siguen valiendo `titulo` y `miniatura` (una sola) en los guiones antiguos.

**Cómo son las miniaturas:** un dibujo a toda la imagen, con el mismo estilo que los del vídeo, con un monigote grande en primer
plano y cara exagerada, la escena detrás y el título enorme arriba, en amarillo con borde negro (las palabras de
`resaltar`, en blanco; la `cifra`, en una etiqueta roja abajo). El monigote es el presentador del canal; para poner
a un personaje del guion: `monigote: sospechoso`. Su cara o postura: `gesto: "se tapa la boca con cara de miedo"`.
Para ponerlo a la derecha: `lado: derecha`. Si la miniatura no trae `escena`, se usa la del primer dibujo del vídeo.
Cada miniatura es una imagen nueva (unos 3 céntimos). Con `imagen` o `buscar_imagen` (una foto real) se hace como antes.

## Vídeos ya publicados

Cuando un vídeo se sube a YouTube, se añade al principio de su guion la línea `publicado: true`.
Así el robot se niega a montarlo otra vez por error (se volverían a pagar imágenes y voz). Rehacer solo
las miniaturas y títulos sí se puede. Si de verdad hay que rehacer el vídeo, se lanza el robot marcando
«Volver a montar un vídeo ya publicado».

## Estructura

```yaml
titulos:                      # hasta 3, para la prueba A/B de YouTube (el 1.º es el que se sube)
  - "Título principal"
  - "Otro enfoque"
  - "Otro más"
descripcion: "Texto para la descripción de YouTube"
hashtags: "#historia #economía"
miniaturas:                   # hasta 3; cada una con su texto, cifra e imagen
  - {texto: "Adiós a la peseta", resaltar: "peseta", cifra: "166,386", buscar_imagen: "peseta 1869"}
  - {texto: "Otra idea", resaltar: "idea", cifra: "2002", lado: izquierda}

fuentes:                      # cada dato del guion apunta a una de estas
  - id: 1
    corta: "Banco de España (2002)"          # lo que se ve abajo en pantalla
    cita: "Autor (año). Título. Publicación." # lo que va en la descripción
    url: "https://..."

arco: {antes, ruptura, escalada, giro, final}   # obligatorio: la historia en 5 líneas (ver arriba)
gancho: [escenas]             # lo primero que se oye, antes de la cabecera: 2 o 3 escenas, sin índice («En este vídeo…»)
capitulos:
  - titulo: "Nombre del capítulo"
    short: true               # true = sacar un Short de este capítulo
    gancho_short: [escenas]   # opcional: frase-gancho que solo sale en el Short
    escenas: [escenas]
cierre: [escenas]             # opcional: despedida
```

## Presentador del canal

Cada canal tiene un presentador fijo (`presentador:` en su `canal_*.yaml`): Inspector Trazos en Casos a trazos,
La geóloga en Bitácora de la Tierra y El Cronista en El Precio de la Historia. Se dibuja una vez y sale igual en
todos los vídeos, recortado y animado encima de la escena (entra rebotando y se mueve al hablar la voz).

- **Solo**, sin tocar nada: aparece en el gancho, al empezar cada capítulo, en el cierre y en el final de los Shorts.
  Para quitarlo en un guion: `presentador_auto: false`.
- **En una escena concreta**: `presentador: "señala el mapa con cara de sorpresa"` (o
  `presentador: {gesto: "...", lado: izquierda}`). Cada gesto nuevo es una imagen (unos céntimos, una sola vez).
- **Hablando a cámara**: `tipo: presentador` con `texto` (y `kicker`, `resaltar`): él grande a un lado y su frase al otro.
- **Nunca tapa el dibujo**: en las ilustraciones donde sale, se pide a Gemini que deje despejado su lado (cielo,
  pared, suelo…) y el robot comprueba que de verdad está despejado. Si no lo está, el presentador no sale en ese
  dibujo y aparece en el siguiente gráfico (titular, cifra, mapa…) del mismo capítulo.

## Personajes que salen siempre iguales

Para casos con protagonistas (el sospechoso, la testigo, el piloto…) se describen una vez al principio del guion:

```yaml
personajes:
  sospechoso:
    nombre: "El hombre del sombrero negro"
    rasgos: "bigote negro poblado, sombrero negro de ala ancha, bufanda roja larga, abrigo gris oscuro"
```

y en cada ilustración donde salen: `personajes: [sospechoso]` (o varios: `[testigo, sospechoso]`). El robot dibuja
su ficha una vez y la manda como referencia en cada escena, para que sea siempre el mismo. Los rasgos tienen que ser
muy visibles (ropa, sombrero, gafas, colores), porque los muñecos no tienen cara detallada. Nunca se dibuja a una
persona real reconocible: el personaje se distingue por sus rasgos, no por parecerse a nadie.

## Movimiento de las imágenes

Cada foto o ilustración se mueve de una forma distinta, sin repetir siempre el mismo zoom: `acercar`, `alejar`,
`barrido` (de lado a lado), `vertical`, `deriva` (cámara en mano) o `golpe` (acercamiento rápido al empezar).
El robot elige uno distinto en cada escena; para forzar uno: `camara: barrido`. Cuando sale el presentador, el
dibujo se aparta al otro lado y casi no se mueve, para que él no tape nada.

Ambiente dibujado por código encima de la imagen (gratis): `ambiente: niebla`, `lluvia`, `nieve`, `polvo`,
`ceniza` o `chispas`.

## Sonido

Cada canal tiene su música (`musica:` en el `canal_*.yaml`: misterio, naturaleza o datos). En una escena se puede
pedir un efecto con `sonido: viento`, `latido`, `golpe`, `pop` o `whoosh`.

## Shorts

- La primera frase arranca al instante y la escena sale ya montada: el gancho está en los 2 primeros segundos.
- Subtítulos palabra a palabra, con la palabra que suena resaltada.
- Pantalla final con una frase que invita a ver el vídeo completo: la del canal (`cierre_short`) o la de cada
  capítulo (`cierre_short:` dentro del capítulo). **La voz también la lee**, para llevar al vídeo largo.
  Lo ideal es que cierre la intriga del Short pero deje abierta la gran pregunta del vídeo largo:
  `cierre_short: "Tardaron años en saber por qué. Lo cuento entero en el vídeo del canal"`.

**Los Shorts duran 30–45 segundos**, no el capítulo entero: el gancho, lo más fuerte y el cierre que manda al
vídeo largo. Así se ven hasta el final (YouTube los enseña más) y dejan con ganas del vídeo completo.
- Marca con `en_short: true` las 3 o 4 escenas del capítulo que entran en el Short (unas 80–100 palabras con el
  gancho). Tienen que entenderse seguidas sin las demás, y es mejor que no resuelvan del todo la historia.
- Si no marcas ninguna, el robot coge las primeras hasta unos 40 segundos (`short_segundos` en el canal; 0 = entero).

**El gancho del Short (`gancho_short`) decide si la gente se queda (los 2–3 primeros segundos):**
- Empieza por la anomalía o el clímax, nunca por el contexto: «Un solo mensaje mal entendido provocó el peor
  choque de la aviación», no «En 1977, en Tenerife…».
- Una frase corta (menos de 15 palabras) y, en pantalla desde el primer fotograma, un texto grande que la refuerce
  (`titulo` o `cifra`).

## Escenas

Todas llevan `voz` (lo que dice el narrador) y pueden llevar `fuente: 1` (o `[1, 2]`).
Si una palabra se pronuncia mal, se añade `pronunciar: "texto tal y como debe sonar"`.
Con `pausa: 2` la imagen se queda 2 segundos más en pantalla.

| tipo | qué se ve | datos |
|---|---|---|
| `titulo` | titular grande | `texto`, `resaltar` (palabras en color y subrayadas), `kicker` |
| `cifra` | número que cuenta | `valor`, `decimales`, `prefijo`, `sufijo`, `etiqueta`, `color` |
| `comparar` | dos barras | `titulo`, `izquierda: {etiqueta, valor, texto}`, `derecha: {...}` |
| `linea` | gráfico de línea | `titulo`, `subtitulo`, `valores`, `etiquetas`, `decimales`, `sufijo`, `marcas: [{indice, texto}]` |
| `barras` | gráfico de barras | `titulo`, `valores`, `etiquetas`, `destacar: [índices]` |
| `fecha` | fecha sobre línea de tiempo | `fecha`, `lugar` |
| `cita` | cita textual | `texto`, `autor`, `fecha` |
| `lista` | puntos uno a uno | `titulo`, `puntos` |
| `foto` | foto de época en sepia con zoom lento | imagen (ver abajo), `diseno` (`sangre`, `completa`, `marco`), `kicker`, `texto`, `sub`, `foco: [x, y]` |
| `boceto` | la figura se dibuja a trazos | imagen (ver abajo), `nombre`, `kicker`, `sub`, `detalle` (`bajo`, `medio`, `alto`), `revelar: true` (al final aparece la foto) |
| `mapa` | mapa con zoom y países que se colorean | `region` (`europa`, `espana`, `latinoamerica`, `america_sur`, `centroamerica`, `mundo`…) o `caja: [lon_min, lon_max, lat_min, lat_max]`, `titulo`, `grupos: [{paises, color, leyenda}]`, `etiquetas: [{pais, texto}]` |
| `esquema` | cajas y flechas | `modo` (`cadena` o `causas`), `titulo`, `nodos: [{etiqueta, texto, destacar}]`, `flechas` (textos), `resultado` (en `causas`), `nota` |
| `ilustracion` | ilustración generada con IA, con el estilo del canal y zoom lento | `escena` (qué se ve: lugar, época, gente, luz), `diseno` (`completa`, `sangre`, `marco`), `kicker`, `texto`, `sub` |
| `presentador` | el presentador habla a cámara | `texto`, `kicker`, `resaltar`, `presentador: {gesto, lado}` |
| `archivo` | clip de vídeo de archivo | `buscar` (en inglés funciona mejor), `texto`, `sub` |

### Imágenes (para `foto`, `boceto` y la miniatura)

- `imagen: "File:Nombre exacto.jpg"` → archivo concreto de Wikimedia Commons (lo más seguro).
- `buscar_imagen: "Laureano Figuerola"` → busca en Commons y coge la primera con licencia libre.
- `imagen: "imagenes/mi_foto.jpg"` → archivo propio dentro de `guiones/` (añade `credito: "..."`).

Solo se usan imágenes de dominio público, CC0, CC BY o CC BY-SA. El autor y la licencia
salen en pequeño en pantalla y en la descripción del vídeo.

Para los bocetos funcionan mejor los retratos y edificios con buen contraste y fondo sencillo.

### Ilustraciones con IA

Sirven para **ambientar** (una calle de 1868, una cola ante un banco en 1929) cuando no hay fotos.
No se usan para retratar a personas reales ni para «demostrar» un hecho: para eso, fotos de archivo o bocetos.
En pantalla llevan la marca «Ilustración» y la descripción del vídeo avisa de que están hechas con IA.
Cuanto más concreta sea la `escena` (época, ropa, edificios, luz), mejor sale. Cuestan unos céntimos cada una
y se guardan: si no cambias la descripción, no se vuelven a pagar. El estilo común está en `canal_historia.yaml`.

Colores que se pueden usar: `acento` (rojo anaranjado), `acento2` (dorado), `texto`, `suave`, `sube`, `baja`.

### Clips animados propios

En vez de generar las imágenes con la API, el robot puede usar clips hechos por ti, en el largo y en los Shorts. Paso a
paso en [CLIPS.md](../CLIPS.md). Si ya has subido clips, no cambies el orden de las escenas: van por número.

### Montar solo algunos Shorts

Al lanzar el robot, en «Solo estos Shorts» escribe los números de capítulo separados por comas (por
ejemplo `1,4,6`) para montar solo esos. Vacío = todos los capítulos marcados con `short: true`.

### Copia en Google Drive

Si está el secreto `GDRIVE_REFRESH`, cada ejecución copia lo generado a Google Drive, con nombres claros:
`Vídeos/<canal>/<carpeta del guion>/` con `Largo - <título>.mp4`, `Short 1 - <título del Short>.mp4`,
`Miniatura 1.png`, `Títulos.txt`, `Descripción.txt` y `Subtítulos.srt`. El nombre de la carpeta del vídeo
sale de la línea `carpeta:` del guion (por ejemplo `carpeta: "La Palma (2021)"`). Si relanzas un vídeo, los
archivos con el mismo nombre se sustituyen. Las copias ligeras de Telegram no se suben.

El robot solo ve en Drive lo que crea él (permiso `drive.file`): no puede leer ni tocar tus otros archivos.

### Velocidad de la voz

En el archivo del canal, `velocidad_voz: 1.1` hace la voz un 10 % más rápida (de 0.8 a 1.3). Se aplica al
montar, sobre las voces ya guardadas: cambiarla no gasta cupo de Gemini ni cambia el tono. Para probar otra
velocidad sin tocar el archivo, elige «Velocidad de la voz» al lanzar el robot.

## Reglas del canal

- Cada dato con su fuente; si un dato no tiene fuente, no entra.
- Las citas, cortas y siempre con autor y fecha.
- Variar los tipos de escena: nada de cinco titulares seguidos; meter fotos, mapas y esquemas.
- Para que un Short cobre en TikTok tiene que pasar de 1 minuto; el robot lo avisa en el texto de cada Short.
