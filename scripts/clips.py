"""Clips animados propios de Marcos (hechos con Gemini, Flow...) en vez de imágenes generadas con la API.

Dónde están: en el repositorio PRIVADO videos-cortos, apartado Releases. Cada vídeo tiene la suya, con su nombre:
    mary_celeste       un vídeo largo y sus Shorts (el nombre del guion)
    deporte_01         un quiz (el nombre del quiz)
    zonaleonida, alfinaldemes, dineroenclaro     los Shorts diarios de cada web

Cómo se llaman los archivos (ver CLIPS.md):
    1.03.mp4            capítulo 1, escena 3 (en un quiz, 3.mp4 = pregunta 3)
    1.03b.mp4           segunda parte de esa escena, si con un clip no basta (a, b, c...)
    1.03_vertical.mp4   versión vertical, para los Shorts
    gancho-01, short1-01, cierre-01     gancho del vídeo, gancho del Short 1 y cierre

Variables:
    MIS_CLIPS     si (por defecto: se usan los que haya) | no | solo (nunca se generan imágenes)
    DATOS_TOKEN   lectura del repositorio videos-cortos

Los clips se usan siempre sin su sonido.
"""
import io
import json
import os
import random
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "clips_propios"
REPO = "marcosflls-ctrl/videos-cortos"
EXT = (".mp4", ".mov", ".webm", ".m4v")
FPS = 30
LENTO = 0.7  # si la voz dura más que el clip, se ralentiza como mucho hasta esta velocidad


def modo():
    """«si», «no» o «solo». En las opciones de los robots el texto es más largo: cuenta la primera palabra."""
    m = (os.environ.get("MIS_CLIPS") or "si").strip().lower().replace("í", "i").split()
    return m[0] if m and m[0] in ("si", "no", "solo") else "si"


def solo():
    return modo() == "solo"


# =====================================================================
#  Traer los clips de GitHub
# =====================================================================

def _abrir(url, token, acepta, timeout=60):
    req = urllib.request.Request(url, headers={"Accept": acepta, "User-Agent": "robot-videos"})
    # «unredirected»: la clave solo se manda a GitHub, no al almacén al que redirige la descarga
    req.add_unredirected_header("Authorization", f"Bearer {token}")
    return urllib.request.urlopen(req, timeout=timeout)


def _descargar(nombre, destino, token):
    api = f"https://api.github.com/repos/{REPO}/releases"
    with _abrir(f"{api}/tags/{urllib.parse.quote(nombre, safe='')}", token, "application/vnd.github+json") as r:
        ident = json.loads(r.read())["id"]
    pagina, n = 1, 0
    while True:
        with _abrir(f"{api}/{ident}/assets?per_page=100&page={pagina}", token, "application/vnd.github+json") as r:
            archivos = json.loads(r.read())
        for a in archivos:
            ruta = destino / Path(a["name"]).name
            if ruta.suffix.lower() not in EXT:
                continue
            destino.mkdir(parents=True, exist_ok=True)
            with _abrir(a["url"], token, "application/octet-stream", timeout=600) as r, open(ruta, "wb") as f:
                while trozo := r.read(1 << 20):
                    f.write(trozo)
            n += 1
        if len(archivos) < 100:
            return n
        pagina += 1


def traer(nombre):
    """Rutas de los clips de ese vídeo ([] si no hay o si se ha pedido no usarlos)."""
    if modo() == "no":
        print("Clips propios: no se usan (así se ha pedido)")
        return []
    destino = CARPETA / nombre
    token = (os.environ.get("DATOS_TOKEN") or "").strip()
    if token:
        try:
            print(f"Clips propios: {_descargar(nombre, destino, token)} descargados de «{nombre}»")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                _fallo(f"GitHub respondió {e.code} al pedir los clips de «{nombre}»")
            else:
                print(f"Clips propios: no hay ninguno para «{nombre}»")
        except Exception as e:
            _fallo(f"no se pudieron traer los clips de «{nombre}»: {type(e).__name__}: {str(e)[:200]}")
    if not destino.is_dir():
        return []
    return sorted(p for p in destino.iterdir() if p.suffix.lower() in EXT)


def _fallo(texto):
    """Con «solo mis clips» se para; si no, se avisa y el vídeo se monta como siempre."""
    if solo():
        raise SystemExit(f"::error::{texto}")
    print(f"::warning::{texto}. Sigo sin los que falten.")


# =====================================================================
#  Nombres de archivo -> escenas
# =====================================================================

def numero(texto):
    """«1.03», «1-3» y «1_03» son la misma escena: (1, 3). «gancho-01» -> ("gancho", 1)."""
    return tuple(int(x) if x.isdigit() else x for x in re.findall(r"[a-z]+|\d+", str(texto).lower()))


def _leer_nombre(ruta):
    """(número de escena, parte, es vertical)."""
    n = list(numero(ruta.stem))
    vertical = bool(n) and n[-1] in ("vertical", "v")
    if vertical:
        n.pop()
    parte = n.pop() if len(n) > 1 and isinstance(n[-1], str) and len(n[-1]) == 1 else "a"
    return tuple(n), parte, vertical


def duracion(ruta):
    """Segundos del clip, o 0 si no es un vídeo válido (en GitHub no hay ffprobe: se lee de ffmpeg)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(ruta)], capture_output=True)
    texto = r.stderr.decode("utf-8", "replace")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", texto)
    if not m or "Video:" not in texto:
        return 0.0
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


def _clip(rutas):
    return {"partes": [str(r) for r in rutas], "duracion": sum(duracion(r) for r in rutas)}


def por_escena(rutas, validos):
    """{número: {"horizontal": clip, "vertical": clip}}. «validos»: los números de escena que existen."""
    grupos = {}
    for r in rutas:
        n, parte, vertical = _leer_nombre(r)
        if n not in validos:
            print(f"::warning::El clip «{r.name}» no corresponde a ninguna escena: no se usa. Mira CLIPS.md")
        elif not duracion(r):
            print(f"::warning::El clip «{r.name}» está dañado o no es un vídeo: no se usa")
        else:
            grupos.setdefault(n, {}).setdefault("vertical" if vertical else "horizontal", []).append((parte, r))
    return {n: {k: _clip([r for _, r in sorted(v)]) for k, v in g.items()} for n, g in grupos.items()}


def elegir(opciones, vertical):
    """La versión que mejor va con el formato del vídeo; si solo hay una, esa."""
    primero, segundo = ("vertical", "horizontal") if vertical else ("horizontal", "vertical")
    return opciones.get(primero) or opciones.get(segundo)


def para_web(nombre, tema, temas, semilla):
    """Clips para el Short diario de una web, en orden distinto cada día.

    Si el nombre del archivo empieza por un tema («luz_1.mp4»), solo sale en los vídeos de ese tema.
    Los del tema de hoy van primero.
    """
    propios, generales = [], []
    for r in traer(nombre):
        palabra = re.split(r"[^a-z]", r.stem.lower())[0]
        if palabra in temas and palabra != tema:
            continue
        if not duracion(r):
            print(f"::warning::El clip «{r.name}» está dañado o no es un vídeo: no se usa")
            continue
        (propios if palabra == tema else generales).append(_clip([r]))
    rnd = random.Random(semilla)
    rnd.shuffle(propios)
    rnd.shuffle(generales)
    if solo() and not propios + generales:
        raise SystemExit(f"::error::Has pedido «solo mis clips», pero no hay ninguno para «{nombre}» ({tema}).")
    return propios + generales


def comprobar(faltan):
    """Con «solo mis clips», se para antes de gastar nada si falta alguno."""
    if solo() and faltan:
        raise SystemExit("::error::Has pedido «solo mis clips» y faltan estos. No se ha gastado nada: " + ", ".join(faltan))


# =====================================================================
#  Leer los fotogramas
# =====================================================================

def fotograma(clip):
    """Una imagen del clip, para las miniaturas y las portadas."""
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{duracion(clip['partes'][0]) * 0.4:.2f}", "-i", clip["partes"][0],
                        "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True)
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


class Lector:
    """Da los fotogramas de un clip uno a uno, recortados a W x H, desde el principio y con sus colores.

    Si la escena dura más que el clip, lo ralentiza un poco y deja quieto el último fotograma.
    Con «bucle», en cambio, lo repite. «foco» (0–1): qué parte se conserva al recortar a lo ancho.
    """

    def __init__(self, clip, W, H, dur, bucle=False, foco=0.5):
        self.clip, self.W, self.H, self.bucle, self.foco = clip, W, H, bucle, foco
        self.velocidad = 1.0 if bucle else min(1.0, max(LENTO, clip["duracion"] / max(dur, 0.1)))
        self.ultimo = None
        self._lanzar()

    def _lanzar(self):
        W, H, cmd, ramas = self.W, self.H, ["ffmpeg", "-loglevel", "error"], []
        for k, ruta in enumerate(self.clip["partes"]):
            cmd += ["-threads", "2", "-i", ruta]
            ramas.append(f"[{k}:v:0]scale={W}:{H}:force_original_aspect_ratio=increase,"
                         f"crop={W}:{H}:x='clip(in_w*{self.foco:.3f}-out_w/2,0,in_w-out_w)':y='(in_h-out_h)/2',"
                         f"setsar=1,format=rgb24,setpts=PTS-STARTPTS[v{k}]")
        n = len(ramas)
        filtro = (";".join(ramas) + ";" + "".join(f"[v{k}]" for k in range(n)) +
                  f"concat=n={n}:v=1:a=0,setpts=PTS/{self.velocidad:.4f},fps={FPS}[s]")
        self.proc = subprocess.Popen(cmd + ["-filter_complex", filtro, "-map", "[s]", "-f", "rawvideo",
                                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def _leer(self):
        datos = self.proc.stdout.read(self.W * self.H * 3)
        if len(datos) < self.W * self.H * 3:
            return False
        self.ultimo = Image.frombytes("RGB", (self.W, self.H), datos)
        return True

    def siguiente(self):
        if self.proc and not self._leer():
            self.cerrar()
            if self.bucle and self.ultimo is not None:
                self._lanzar()
                self._leer()
        if self.ultimo is None:
            raise SystemExit(f"::error::No se pudo leer el clip {Path(self.clip['partes'][0]).name}")
        return self.ultimo.copy()

    def cerrar(self):
        if self.proc:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait()
            self.proc = None


# =====================================================================
#  La lista de clips que se pueden hacer
# =====================================================================

MOVIMIENTO = ("Plano de vídeo animado con movimiento suave y continuo, en una sola toma, sin cortes. "
              "Sin texto, sin letras, sin voz y sin música.")


def escribir_lista(ruta, nombre, escenas, vertical=False):
    """«escenas»: [(número, segundos, descripción, estilo, nota)]. No gasta nada."""
    n = escenas[0][0] if escenas else "1.01"
    lineas = [f"CLIPS PARA «{nombre}»", "",
              "1. Copia cada texto en Gemini o Flow y crea el clip (horizontal, 16:9).",
              f"2. Guarda cada clip con su número: {n}.mp4. Si con uno no llega a los segundos, haz {n}a.mp4 y {n}b.mp4.",
              *([f"   Versión vertical para los Shorts (opcional): {n}_vertical.mp4."] if vertical else []),
              "3. Súbelos todos aquí y pulsa «Publish release» (es un sitio privado):",
              f"   https://github.com/{REPO}/releases/new?tag={nombre}&title={nombre}",
              "   Si ya lo habías creado, edítalo y añade los que falten:",
              f"   https://github.com/{REPO}/releases/tag/{nombre}", "",
              "No hace falta hacerlos todos. Los segundos son aproximados.", ""]
    for num, seg, descripcion, estilo, nota in escenas:
        lineas += ["-" * 60, f"{num}.mp4   ·   unos {seg:.0f} segundos" + (f"   ·   {nota}" if nota else ""), ""]
        if descripcion:
            lineas += [" ".join(descripcion.split()), "", f"Estilo: {' '.join(estilo.split())}", "", MOVIMIENTO, ""]
    Path(ruta).write_text("\n".join(lineas), encoding="utf-8")
    print(f"Lista de clips: {len(escenas)} escenas en {ruta}")
