# Usar tus propios clips animados

El robot puede usar clips que hagas tú (con Gemini, Flow u otro programa) en vez de generar las imágenes con la API.
Vale para los vídeos largos, **para todos sus Shorts**, para los quiz y para los Shorts diarios de las webs.

Es siempre opcional: si no subes clips, todo funciona como antes.

## Paso a paso (vídeo largo, sus Shorts y quiz)

1. **Pide la lista de clips** (gratis).
   - Vídeo largo y sus Shorts: [abre el robot](https://github.com/marcosflls-ctrl/robot-videos/actions/workflows/video-historia.yml)
     → **Run workflow** → escribe el guion → en «Qué montar» elige **clips**.
   - Quiz: [abre el robot](https://github.com/marcosflls-ctrl/robot-videos/actions/workflows/video-quiz.yml)
     → **Run workflow** → escribe el quiz → marca **Solo la lista de clips**.

   Te llega por Telegram un archivo con el número de cada escena, los segundos que dura y el texto para pegar.
2. **Haz los clips** en Gemini o Flow. No hace falta hacerlos todos.
3. **Ponles el número de la lista** como nombre: `1.03.mp4` (en un quiz, `1.mp4`, `2.mp4`…).
4. **Súbelos.** La lista trae el enlace: arrastra los archivos al recuadro de abajo («Attach binaries…»), espera a que
   terminen de subir y pulsa **Publish release**. Es tu repositorio privado `videos-cortos`: no lo ve nadie más.
5. **Lanza el robot como siempre**, con la opción «Mis clips animados» que quieras.

## La opción «Mis clips animados»

| Opción | Qué hace |
|---|---|
| **si, los que haya** (la normal) | Usa tus clips y genera con la API solo las imágenes que falten. |
| **no** | No usa tus clips aunque estén subidos. |
| **solo mis clips** | No genera ninguna imagen. Si falta algún clip, se para antes de gastar y te dice cuáles. |

Con «solo mis clips», en los Shorts de las webs basta con que haya un clip: el resto de escenas lleva el fondo de siempre.
La voz sigue gastando API en todos los casos.

## Nombres de los archivos

| Nombre | Para qué |
|---|---|
| `1.03.mp4` | Capítulo 1, escena 3. Sale en el vídeo largo y en su Short. |
| `1.03_vertical.mp4` | Versión vertical de esa escena, para los Shorts. Si no la hay, se recorta la horizontal. |
| `1.03a.mp4`, `1.03b.mp4` | Dos clips seguidos para una escena larga. |
| `gancho-01.mp4`, `cierre-01.mp4` | Principio y final del vídeo largo. |
| `short1-01.mp4` | Gancho del Short del capítulo 1. |
| `3.mp4` | En un quiz, la pregunta 3. |

Valen `.mp4`, `.mov`, `.webm` y `.m4v`.

## Shorts diarios de las webs

Estos cambian cada día, así que no llevan número de escena: subes unos cuantos clips una vez y el robot los va repartiendo,
en orden distinto cada día. Mejor **verticales (9:16)**.

Súbelos con uno de estos enlaces, arrastrando los archivos y pulsando **Publish release**:
[Zona Leonida](https://github.com/marcosflls-ctrl/videos-cortos/releases/new?tag=zonaleonida&title=zonaleonida) ·
[Al Final de Mes](https://github.com/marcosflls-ctrl/videos-cortos/releases/new?tag=alfinaldemes&title=alfinaldemes) ·
[Dinero en Claro](https://github.com/marcosflls-ctrl/videos-cortos/releases/new?tag=dineroenclaro&title=dineroenclaro)

- Con cualquier nombre (`playa.mp4`), el clip puede salir en todos los vídeos de esa web.
- Si el nombre empieza por un tema (`luz_1.mp4`), solo sale en los vídeos de ese tema. Temas: `cuenta` (cuenta atrás de
  GTA), `articulo`, `luz`, `carburantes`, `ipc`, `euribor`, `mercados`, `aportaciones`, `ahorro`, `cripto`.
- **Ojo:** los robots que se lanzan solos también los usan desde que los subes. Para que dejen de salir, bórralos de ahí.

Solo valen para el montaje por escenas, no para el «clasico» ni para «Vídeo GTA (motor nuevo)».

## Cómo se ven

- Empiezan desde el principio, con sus colores y **sin su sonido**.
- Si la voz dura más que el clip, se ralentiza un poco y se queda quieto el último fotograma. En los quiz, se repite.
- Un clip dañado o con un número que no existe no se usa, y queda un aviso en la ejecución.

## Si el robot dice que no puede traer los clips

Los lee con el secreto `DATOS_TOKEN`, que necesita permiso de lectura (Contents: Read) sobre `videos-cortos`.
