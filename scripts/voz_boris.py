"""Graba la voz de un Short para la skill de animación «Boris 3D», con la voz de Gemini de cada canal.

Pegas el guion y eliges el canal; el robot devuelve una carpeta lista para copiar dentro del proyecto de Boris:
    salida/<nombre>/audio/voice.wav   la voz, ya con la velocidad del canal
    salida/<nombre>/script.txt        el guion, una frase por línea
    salida/<nombre>/words.json        el momento de cada palabra (para subtítulos y para mover los planos)

Así el ordenador de Marcos no necesita instalar ningún reconocedor de voz: los tiempos salen de aquí.

Variables:
    CANAL           historia | medioambiente | historia_alternativa | misterios
                    (en inglés: historia_alternativa_en | misterios_en)
                    serie tétrica «El Otro Futuro» del mismo canal: otro_futuro | otro_futuro_en
    TITULO          título del vídeo (solo para el nombre de la carpeta)
    GUION           texto del guion
    VELOCIDAD       vacío o «canal» = la del canal; si no, un número (1.1 = un 10 % más rápida)
    TOMA            vacío = el guion dirigido entero en UNA petición (gasta 1 del cupo diario);
                    «frases» = una petición por frase, como antes (gasta tantas como frases)
    GEMINI_API_KEY  clave de la API de Gemini
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from voz_guion import ESTILO as ESTILO_2D, PAUSA, nombre_archivo, tandas

RAIZ = Path(__file__).resolve().parent.parent

# Lo que cada canal pide a la voz. «historia_alternativa» es el canal «¿Qué habría pasado si…?»,
# que ya usaba Orus con el robot «Voz para vídeo animado 2D».
ESTILO_EN_2D = ("Narrator of animated history videos in natural American English: warm, cinematic and suspenseful, "
                "with clear pauses between sentences and energy on the key facts.")
ESTILO_EN_MISTERIO = ("Narrator of a true crime and mystery documentary in natural American English: deep, close and calm voice, "
                      "unhurried pace, a little suspense on the key facts, never theatrical.")
# Serie «El Otro Futuro» (dentro de El Otro Pasado): misma voz Orus, pero oscura y pausada, de historia de miedo.
ESTILO_OSCURO = ("Narrador de historias de miedo en español de España: voz grave, baja y cercana, como si contara un secreto de noche. "
                 "Ritmo pausado, silencios breves antes de lo inquietante y la primera frase dicha despacio, con tensión. Nunca exagerado.")
ESTILO_EN_OSCURO = ("Narrator of a dark sci-fi horror story in natural American English: low, close and quiet voice, as if telling a secret at night. "
                    "Unhurried pace, short silences before the unsettling parts, and the first sentence said slowly, with tension. Never theatrical.")
# Serie «En este pueblo…» (dentro de El Otro Pasado): la cuenta Leo. La voz está creada a medida en Google AI Studio, así que
# el carácter ya va en ella; aquí solo lo que no lleve indicación propia (ver «Guion dirigido»).
ESTILO_PUEBLO = "lively and playful, telling an unbelievable secret to friends. Native Castilian Spanish from Spain"
CANALES = {
    "en_este_pueblo": {"voz": "voice_5mbimhceqpq6", "estilo": ESTILO_PUEBLO, "velocidad": 1.08},
    "en_este_pueblo_en": {"voz": "voice_5mbimhceqpq6", "estilo": "lively and playful, telling an unbelievable secret to friends, natural American English",
                          "velocidad": 1.08, "idioma": "en"},
    # Serie «Soy…»: los objetos hablan (cada frase lleva su voz) y Cerrojo los presenta con Algieba.
    # Los tres de siempre: Cerrojo (Algieba), Tiza (Fenrir) y Gea (Sulafat), cada frase con su voz.
    "trio": {"voz": "Algieba", "estilo": "calm and close. Native Castilian Spanish from Spain", "velocidad": 1.1},
    "soy": {"voz": "Algieba", "estilo": "very calm, low and close. Native Castilian Spanish from Spain", "velocidad": 1.1},
    "dinero": {"voz": "Puck", "estilo": "lively, curious and close, a bit ironic. Native Castilian Spanish from Spain", "velocidad": 1.1},
    # Combo: el niño pelirrojo de los videojuegos.
    "combo": {"voz": "Puck", "estilo": "a cheeky, hyperactive twelve-year-old gamer, bright youthful voice, fast and funny. Native Castilian Spanish from Spain", "velocidad": 1.12},
    "historia": {"yaml": "canal_historia.yaml", "velocidad": 1.1},
    "medioambiente": {"yaml": "canal_medioambiente.yaml", "velocidad": 1.1},
    "misterios": {"yaml": "canal_misterios.yaml", "velocidad": 1.1},
    "historia_alternativa": {"voz": "Orus", "estilo": ESTILO_2D, "velocidad": 1.15},
    # Versiones en inglés (canales aparte). La voz lee el texto tal cual: las cifras no se pasan a palabras en español.
    "historia_alternativa_en": {"voz": "Orus", "estilo": ESTILO_EN_2D, "velocidad": 1.15, "idioma": "en"},
    "misterios_en": {"voz": "Orus", "estilo": ESTILO_EN_MISTERIO, "velocidad": 1.1, "idioma": "en"},
    "otro_futuro": {"voz": "Orus", "estilo": ESTILO_OSCURO, "velocidad": 1.1},
    "otro_futuro_en": {"voz": "Orus", "estilo": ESTILO_EN_OSCURO, "velocidad": 1.1, "idioma": "en"},
}
PALABRAS_POR_SEGUNDO_AVISO = 3.3   # más rápido que esto se entiende mal en un Short


def ajustes_canal(canal: str) -> dict:
    if canal not in CANALES:
        raise SystemExit(f"::error::Canal desconocido: {canal}. Usa uno de: {', '.join(CANALES)}")
    base = dict(CANALES[canal])
    if "yaml" in base:
        datos = yaml.safe_load((RAIZ / base["yaml"]).read_text(encoding="utf-8")) or {}
        base["voz"] = datos.get("voz") or "Charon"
        base["estilo"] = " ".join(str(datos.get("estilo_voz") or "").split())
        if datos.get("velocidad_voz"):
            base["velocidad"] = float(datos["velocidad_voz"])
    return base


def guion_dirigido(guion: str) -> list[tuple[str, str, float]]:
    """Guion dirigido: cada trozo lleva delante cómo se dice, y detrás (opcional) el silencio en segundos.

        [asombrado, como un secreto] ¡En este pueblo, si mientes... flotas! {0.3} [divertido] Una mentira pequeña...

    Con varios personajes, el nombre de la voz de Gemini va delante de una barra: [Algieba | tranquilo] Habla.
    Devuelve [(cómo, texto, silencio)]. Lista vacía si el guion es normal, sin indicaciones.
    """
    trozos = []
    for como, resto in re.findall(r"\[([^\]]+)\]\s*([^\[]+)", guion):
        pausa = re.search(r"\{\s*([\d.,]+)\s*\}", resto)
        texto = re.sub(r"\{[^}]*\}", "", resto).strip()
        if texto:
            trozos.append((como.strip(), texto, float(pausa.group(1).replace(",", ".")) if pausa else PAUSA))
    return trozos


def voz_y_estilo(como: str, voz_canal: str) -> tuple[str, str]:
    """«Algieba | tranquilo» → ("Algieba", "tranquilo"). Sin barra, la voz es la del canal."""
    voz, barra, estilo = como.partition("|")
    return (voz.strip() or voz_canal, estilo.strip()) if barra else (voz_canal, como.strip())


def tomas(turnos: list) -> list[list[int]]:
    """Gemini mezcla como mucho dos voces por petición. Agrupa las voces de dos en dos (las creadas a medida, solas) y devuelve
    qué frases van en cada toma: con tres personajes salen dos peticiones, y luego se vuelven a poner en orden."""
    sola = lambda v: v.startswith(("voice_", "voicekey_"))
    voces = list(dict.fromkeys(v for v, _, _ in turnos))
    catalogo = [v for v in voces if not sola(v)]
    grupos = [catalogo[i:i + 2] for i in range(0, len(catalogo), 2)] + [[v] for v in voces if sola(v)]
    return [[i for i, (v, _, _) in enumerate(turnos) if v in g] for g in grupos]


def cortar_toma(wav: np.ndarray, sr: int, palabras: list, dirigido: list) -> list[np.ndarray]:
    """Parte una toma seguida en frases, por el punto más callado entre la última palabra de una y la primera de la siguiente,
    y pone entre ellas el silencio que pide el guion."""
    v = max(1, int(0.02 * sr))
    nivel = np.convolve(np.abs(wav), np.ones(v) / v, mode="same")
    limites, k = [0], 0
    for _, texto, _ in dirigido[:-1]:
        k += len(texto.split())
        if k >= len(palabras):
            raise ValueError("no cuadran las palabras")
        # margen: el reconocedor puede desviarse un poco
        a = max(limites[-1] + int(0.1 * sr), int((palabras[k - 1][2] - 0.15) * sr))
        b = min(len(wav) - 1, max(a + int(0.05 * sr), int((palabras[k][1] + 0.15) * sr)))
        limites.append(a + int(np.argmin(nivel[a:b])))
    limites.append(len(wav))
    trozos, umbral = [], 0.02 * float(nivel.max() or 1)
    for (_, _, pausa), a, b in zip(dirigido, limites, limites[1:]):
        t = wav[a:b]
        suena = np.where(np.abs(t) > umbral)[0]
        if len(suena):
            t = t[max(0, suena[0] - int(0.03 * sr)): suena[-1] + int(0.08 * sr)]
        trozos += [t.astype(np.float32), np.zeros(int(pausa * sr), dtype=np.float32)]
    return trozos


def frases_por_linea(guion: str) -> str:
    """Una frase por línea, como la escribe la skill en script.txt."""
    frases = re.findall(r"[^.!?…]+(?:\.\.\.|[.!?…]+)?[\"'»”]?", guion)
    return "\n".join(f.strip() for f in frases if f.strip()) + "\n"


def acelerar(entrada: Path, salida: Path, velocidad: float):
    filtro = [] if abs(velocidad - 1.0) < 1e-3 else ["-filter:a", f"atempo={velocidad:.3f}"]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(entrada), *filtro,
                    "-ar", "48000", "-ac", "1", str(salida)], check=True)


def main():
    canal = (os.environ.get("CANAL") or "").strip()
    titulo = (os.environ.get("TITULO") or "").strip()
    guion = re.sub(r"\s+", " ", os.environ.get("GUION") or "").strip()
    if not titulo or not guion:
        raise SystemExit("::error::Falta el título o el guion.")

    ajustes = ajustes_canal(canal)
    pedida = (os.environ.get("VELOCIDAD") or "").strip().lower()
    velocidad = ajustes["velocidad"] if pedida in ("", "canal") else float(pedida.replace(",", "."))
    if not 0.8 <= velocidad <= 1.3:
        raise SystemExit("::error::La velocidad tiene que estar entre 0.8 y 1.3.")

    os.environ["IDIOMA"] = ajustes.get("idioma", "es")
    os.environ["GEMINI_VOZ"] = ajustes["voz"]
    if ajustes.get("estilo"):
        os.environ["GEMINI_ESTILO"] = ajustes["estilo"]
    from motor_gemini import MotorVozGemini
    voz = MotorVozGemini()

    nombre = nombre_archivo(titulo)
    carpeta = Path("salida") / nombre
    (carpeta / "audio").mkdir(parents=True, exist_ok=True)

    # 1. La voz: trozo a trozo si el guion va dirigido; si no, en tandas cortadas al final de una frase
    dirigido = guion_dirigido(guion)
    if dirigido:
        guion = " ".join(t for _, t, _ in dirigido)     # sin indicaciones, para los subtítulos y los tiempos
    partes = [] if dirigido else tandas(guion)
    print(f"Canal: {canal} · voz {ajustes['voz']} · velocidad {velocidad} · {len(guion.split())} palabras")
    silencio = np.zeros(int(PAUSA * voz.sr), dtype=np.float32)
    trozos = []
    if dirigido and (os.environ.get("TOMA") or "").strip().lower() != "frases":
        acento = "" if ajustes.get("idioma") == "en" else ". Native Castilian Spanish from Spain"
        turnos = [(v, e + acento, t) for (v, e), t in ((voz_y_estilo(c, ajustes["voz"]), t) for c, t, _ in dirigido)]
        from tiempos_palabras import de_frase
        partes_toma = tomas(turnos)
        print(f"{len(partes_toma)} petición(es) para {len(turnos)} frases")
        por_frase = {}
        for n, frases in enumerate(partes_toma, 1):
            suyas = [dirigido[i] for i in frases]
            toma = voz.decir_dirigido([turnos[i] for i in frases])
            sf.write(carpeta / "audio" / f"toma_{n}.wav", toma, voz.sr)      # por si hay que cortarla a mano
            try:
                partidos = cortar_toma(toma, voz.sr, de_frase(toma, voz.sr, " ".join(t for _, t, _ in suyas)), suyas)
                for k, i in enumerate(frases):
                    por_frase[i] = partidos[2 * k:2 * k + 2]
            except ValueError as e:
                if len(partes_toma) > 1:
                    raise SystemExit(f"::error::No he podido cortar la toma {n} por frases ({e}). Vuelve a lanzarlo.")
                print(f"::warning::No he podido cortar la toma por frases ({e}): va seguida, con sus pausas naturales.")
                por_frase[0] = [toma, silencio]
        trozos = [x for i in sorted(por_frase) for x in por_frase[i]]
        dirigido = []
    for como, texto, pausa in dirigido:
        voz.voz, como = voz_y_estilo(como, ajustes["voz"])
        voz.estilo = como if ajustes.get("idioma") == "en" else f"{como}. Native Castilian Spanish from Spain"
        trozos += [voz.decir(texto), np.zeros(int(pausa * voz.sr), dtype=np.float32)]
    for i, p in enumerate(partes, 1):
        print(f"Tanda {i}/{len(partes)}")
        trozos += [voz.decir(p), silencio]
    cruda = carpeta / "audio" / "voz_cruda.wav"
    sf.write(cruda, np.concatenate(trozos[:-1]), voz.sr)

    # 2. La velocidad del canal (atempo no cambia el tono)
    final = carpeta / "audio" / "voice.wav"
    acelerar(cruda, final, velocidad)
    cruda.unlink()

    # 3. El momento de cada palabra, con el reconocedor de voz local (faster-whisper)
    from tiempos_palabras import de_frase
    wav, sr = sf.read(final, dtype="float32")
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    palabras = de_frase(wav, sr, guion)
    (carpeta / "words.json").write_text(
        json.dumps([{"w": w, "s": s, "e": e} for w, s, e in palabras], ensure_ascii=False) + "\n", encoding="utf-8")
    (carpeta / "script.txt").write_text(frases_por_linea(guion), encoding="utf-8")

    dur = len(wav) / sr
    ritmo = len(palabras) / dur if dur else 0
    print(f"Listo: {nombre} · {dur:.1f} s · {ritmo:.1f} palabras por segundo")
    if ritmo > PALABRAS_POR_SEGUNDO_AVISO:
        print(f"::warning::La voz va muy deprisa ({ritmo:.1f} palabras/s). Baja la velocidad o recorta el guion.")
    if dur > 60:
        print(f"::warning::Dura {dur:.0f} s: más de un minuto. Para un Short conviene recortar el guion.")
    Path("nombre.txt").write_text(nombre, encoding="utf-8")
    Path("duracion.txt").write_text(f"{dur:.1f}", encoding="utf-8")


if __name__ == "__main__":
    main()
