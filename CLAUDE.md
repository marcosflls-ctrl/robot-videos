# Robot de vídeos: guía para Claude

## Qué es

Robots que montan vídeos solos (guion, voz, imágenes, música y subtítulos) y se los mandan a Marcos por
Telegram para que los revise. Todo se ejecuta en GitHub Actions; no hay servidor ni hace falta instalar nada.

Da servicio a dos grupos de vídeos:

- **Webs** (Shorts verticales): Zona Leonida (GTA VI), Al Final de Mes y Dinero en Claro.
- **Canales de YouTube**: El Precio de la Historia, Casos a trazos, Bitácora de la Tierra y Dale al Coco (quiz).
  Además, hay robots que solo graban la voz: para los vídeos animados 2D de historia alternativa y para los Shorts
  animados con la skill Boris 3D, que se renderizan en el ordenador de Marcos.

## Normas para trabajar con Marcos

- Marcos no es técnico: explícale las cosas en español, paso a paso y con enlaces directos.
- **Todo cambio va en una rama y una PR.** Nunca directo a `main`, y la PR la acepta Marcos.
- **Claves y contraseñas**: las pega Marcos en GitHub (Settings → Secrets and variables → Actions). Nunca pedirlas
  en el chat ni escribirlas en un archivo.
- **Pedir confirmación antes de**: publicar o subir algo, borrar, o lanzar un robot que gaste API (voz o imágenes).
- **Este repositorio es público.** No subir aquí la grabación de voz, imágenes de Rockstar, clips sin publicar ni
  datos personales. Lo privado va en el repositorio `videos-cortos`.
- Si falta contexto, preguntar. No inventar.

## Los robots (`.github/workflows/`)

| Robot (nombre en Actions) | Archivo | Cuándo | Script principal | Adónde va el resultado |
|---|---|---|---|---|
| Vídeos de las tres webs | `video-webs.yml` | cada día, 03:13 UTC | `video_webs.py` | Telegram y YouTube **en privado** |
| Vídeos de los artículos | `video-articulos.yml` | cada día, 16:07 UTC | `video_articulos.py` | Telegram y YouTube **en privado** |
| Vídeo de quiz | `video-quiz.yml` | cada día, 16:37 UTC | `quiz.py`, `quiz_largo.py` | Telegram y Drive |
| Vídeo largo (historia y misterios) | `video-historia.yml` | a mano | `historia.py` | Telegram y Drive |
| Voz para vídeo animado 2D | `voz-guion.yml` | a mano | `voz_guion.py` | Telegram |
| Voz para Short de Boris 3D | `voz-boris.yml` | a mano | `voz_boris.py` | Telegram (.zip para la skill Boris 3D) |
| Voces de personajes | `voz-personajes.yml` | a mano | `voz_personajes.py` (frases en `voces/`) | Telegram (.zip con una frase por archivo) |
| Vídeo GTA (motor nuevo) | `video-gta-lienzo.yml` | a mano | `video_lienzo.py` + `remotion/` | Telegram |
| Vídeo GTA (prueba) | `video-gta.yml` | a mano | `video_gta.py` | Telegram |
| Vídeo de física (prueba) | `video-fisica.yml` | a mano | `video_fisica.py` | Telegram |
| Prueba de voces de Gemini | `prueba-voces-gemini.yml` | a mano | `prueba_voces_gemini.py` (crea voces a medida) | Telegram |
| Prueba de voces | `prueba-voces.yml` | a mano | `voz_kokoro.py`, `voz_chatterbox.py` | Telegram |

- GitHub puede retrasar varias horas los robots programados.
- **En pausa desde noviembre de 2026:** las tandas automáticas de webs y artículos solo hacen Zona Leonida. Cómo
  reactivar las otras dos está explicado al principio de cada workflow.
- Los resultados también quedan unos días en la ejecución, apartado **Artifacts**.

## Cómo está organizado

- `scripts/`: todo el código Python.
  - **Vídeo largo:** `historia.py` (guion, línea de tiempo, montaje), `historia_visuales.py` (cómo se dibuja cada tipo
    de escena), `ilustraciones.py` (imágenes con Gemini), `personajes.py` (presentador y personajes),
    `imagenes.py` (Wikimedia Commons o imágenes propias).
  - **Webs:** `guion_gta.py` y `guiones_webs.py` (guiones), `articulos.py` (resume el último artículo),
    `montaje.py` (montaje por escenas), `video.py` y `video_datos.py` (montaje clásico).
  - **Comunes:** `motor_voz.py`, `motor_gemini.py`, `voz_tandas.py` (voz), `sonido.py` (música y efectos por código),
    `pexels.py` (clips de Pexels o Pixabay), `clips.py` (clips animados propios de Marcos, ver `CLIPS.md`), `tiempos_palabras.py` (subtítulos), `numeros.py` (cifras a palabras).
  - **Entrega:** `subir_youtube.py` (siempre en privado), `subir_drive.py`.
- `canal_*.yaml`: identidad de cada canal (nombre, voz, colores, fuentes, estilo de las ilustraciones, presentador).
- `guiones/`: un `.yaml` por vídeo largo. **Antes de escribir o cambiar uno, leer `guiones/LEEME.md`.**
- `quizzes/`: un `.yaml` por quiz. **Antes de escribir uno, leer `quizzes/LEEME.md`.**
- `remotion/`: motor de vídeo en React/TypeScript que usa «Vídeo GTA (motor nuevo)».
- `fuentes/`, `mapas/`: letras con licencia libre y mapa de países.
- `glosario.txt`, `glosario_gemini.txt`: cómo se pronuncian siglas y nombres.

## Cómo se ejecuta

**Lo normal:** pestaña [Actions](https://github.com/marcosflls-ctrl/robot-videos/actions) → elegir el robot →
**Run workflow**. En «Vídeo largo» se escribe el nombre del guion sin `.yaml` (por ejemplo `mary_celeste`).

**En un ordenador** (para probar cambios): Python 3.11 y `ffmpeg`. Los scripts se lanzan desde `scripts/`, se
configuran con variables de entorno y dejan el resultado en `scripts/salida/`. Las librerías de cada robot están en
el paso «Instalar librerías» de su workflow (no hay `requirements.txt`). No hay pruebas automáticas.

Prueba gratis del vídeo largo, sin ninguna clave puesta (PowerShell):

```powershell
cd scripts; $env:GUION = "prueba_medioambiente"; $env:SIN_VOZ = "1"; python historia.py
```

## Cómo se publica

- **El código** empieza a usarse en cuanto Marcos acepta la PR: los robots ejecutan lo que hay en `main`.
- **Los vídeos no se hacen públicos solos.** Los de las webs se suben a YouTube en privado y Marcos decide. Los de
  los canales los sube Marcos a mano.
- Al publicar un vídeo largo o un quiz, se pone `publicado: true` en su `.yaml`, para que no se vuelva a montar (y a pagar).

## Claves y servicios externos

Solo los nombres. Los valores están en los secretos de GitHub.

| Secreto | Servicio | Para qué |
|---|---|---|
| `GEMINI_API_KEY` | Google Gemini | voz, ilustraciones y textos (las imágenes necesitan facturación activada) |
| `GEMINI_VOICE_ID` (opcional) | Google Gemini | voz clonada de Marcos |
| `PIXABAY_API_KEY`, `PEXELS_API_KEY` (basta una) | Pixabay, Pexels | clips de archivo |
| `DATOS_TOKEN` | GitHub | leer `videos-cortos`, `al-final-de-mes` y `dinero-en-claro` (solo lectura) |
| `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` | Telegram | enviar los resultados |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` | YouTube | permiso de la app |
| `YOUTUBE_REFRESH_GTA`, `_AFDM`, `_DEC` | YouTube | permiso de cada canal; si falta, ese canal se salta |
| `GDRIVE_CLIENT_ID`, `GDRIVE_CLIENT_SECRET`, `GDRIVE_REFRESH` | Google Drive | copiar los resultados |

Sin clave también se usan Wikimedia Commons (fotos con licencia libre) y el RSS público de las webs.

## Cosas que conviene saber

- **Clips propios** (`CLIPS.md`): Marcos los sube a las Releases de `videos-cortos`, una por vídeo y con su nombre. Sirven
  para largos, Shorts, quiz y webs. `MIS_CLIPS` = `si` (los que haya), `no` o `solo` (no genera ninguna imagen).
  El nombre del archivo es el número de la escena: si se añaden o mueven escenas en un guion, los números cambian.
- **«Prueba rápida sin voz» no siempre es gratis en el vídeo largo:** quita la voz, pero las ilustraciones, el
  presentador y las miniaturas que no estén en la caché se generan y se pagan. En el quiz sí es gratis.
- **La caché ahorra dinero.** La clave de cada imagen sale de su descripción, el estilo del canal, el modelo y el tamaño.
  Cambiar cualquiera de ellos (por ejemplo el `estilo` de un canal) obliga a volver a pagar las imágenes.
- **Drive solo ve lo que crea el robot** (permiso `drive.file`): no puede leer archivos que suba Marcos a mano.
- Un fallo en una imagen, un clip o Drive no debe romper el vídeo: se avisa con `::warning::` y se sigue.
- Los mensajes, nombres y comentarios del código están en español. Mantenerlo así.
- El `README.md` cuenta la historia del proyecto por pasos y tiene partes antiguas. Si no coincide con el código,
  manda el código.
