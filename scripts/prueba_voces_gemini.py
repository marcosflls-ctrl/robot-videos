"""Prueba de voces de Gemini para la serie «En este pueblo…»: crea voces a medida y las compara con las de catálogo.

Cada voz lee el mismo trozo de guion, con el estilo cambiando frase a frase (entusiasmo, broma, misterio, susurro).
Las voces a medida se diseñan describiéndolas (POST /v1beta/voices) y se quedan guardadas en el proyecto de Gemini: su
identificador (voice_...) sale en el nombre del aviso, y es lo que luego se pone en voz_boris.py.

Variables:
    GEMINI_API_KEY  clave de la API de Gemini
    VOCES           voces de catálogo, separadas por comas (por defecto Puck,Leda,Fenrir; «no» = ninguna)
    DISENAR         si | no: crear también las voces a medida (por defecto, si)
Deja un .wav por voz en salida/ y salida/voces.txt con el identificador de cada una.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))

from motor_gemini import MotorVozGemini
from voz_boris import acelerar

URL_VOCES = "https://generativelanguage.googleapis.com/v1beta/voices"
MODELO = "gemini-3.8-flash-tts"
VELOCIDAD = 1.08

# (nombre, género, descripción). Se describen en inglés, como en la guía de Google; hablan español de España.
A_MEDIDA = [
    ("Leo travieso", "male", "The mischievous boy hero of an animated film, performed by an adult dubbing actress: bright, slightly raspy "
                             "timbre, quick and full of wonder. Native Castilian Spanish accent from Madrid."),
    ("Amigo que flipa", "male", "A playful man in his early twenties telling his friends an unbelievable secret: light, agile voice with big "
                                "pitch swings and a grin you can hear. Native Castilian Spanish accent from Madrid."),
    ("Cuentacuentos", "male", "An eccentric theatrical storyteller in his thirties with an elastic, expressive voice and perfect comic timing, "
                              "never like an announcer. Native Castilian Spanish accent from Madrid."),
]

# (frase, cómo se dice, silencio después en segundos)
FRASES = [
    ("¡En este pueblo, si mientes... flotas!", "amazed and thrilled, like revealing a crazy secret", .22),
    ("Una mentira pequeña te levanta un palmo. ¿Una grande? ¡Ya no bajas!", "fast, amused, holding back a laugh", .35),
    ("Y el alcalde lleva botas de hierro. Nadie pregunta por qué.", "deadpan and conspiratorial, very dry on the last sentence", .5),
    ("Pero una noche pregunté: mamá... ¿dónde está papá?", "suddenly serious, small and vulnerable", .3),
    ("De viaje, cariño. Vuelve pronto.", "imitating a mother who smiles too much", .55),
    ("Y entonces... le miré los pies.", "almost a whisper, slow, with dread", .1),
]


def crear_voz(nombre: str, genero: str, descripcion: str) -> str | None:
    cuerpo = {"store": True, "voice": {"model": MODELO, "type": "prompted", "display_name": f"En este pueblo - {nombre}", "gender": genero,
                                       "language_code": "es-ES", "prompted": {"input": descripcion}}}
    req = urllib.request.Request(URL_VOCES, data=json.dumps(cuerpo).encode("utf-8"), method="POST", headers={
        "x-goog-api-key": os.environ["GEMINI_API_KEY"].strip(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            datos = json.loads(r.read().decode("utf-8"))
        return datos.get("id") or (datos.get("voice") or {}).get("id")
    except urllib.error.HTTPError as e:
        print(f"::warning::No se pudo crear la voz «{nombre}» ({e.code}): {e.read().decode('utf-8', 'replace')[:300]}")
    except urllib.error.URLError as e:
        print(f"::warning::No se pudo conectar para crear la voz «{nombre}»: {e}")
    return None


def leer(voz: str) -> tuple[np.ndarray, int]:
    os.environ["GEMINI_VOZ"] = voz
    motor = MotorVozGemini()
    trozos = []
    for frase, estilo, pausa in FRASES:
        motor.estilo = estilo + ". Native Castilian Spanish from Spain."
        trozos += [motor.decir(frase), np.zeros(int(pausa * motor.sr), dtype=np.float32)]
    return np.concatenate(trozos), motor.sr


def main():
    salida = Path("salida")
    salida.mkdir(exist_ok=True)
    lista = []
    if (os.environ.get("DISENAR") or "si").strip().lower() != "no":
        lista += [(n, v) for n, g, d in A_MEDIDA if (v := crear_voz(n, g, d))]
    catalogo = (os.environ.get("VOCES") or "Puck,Leda,Fenrir").strip()
    if catalogo.lower() != "no":
        lista += [(v.strip(), v.strip()) for v in catalogo.split(",") if v.strip()]
    if not lista:
        raise SystemExit("::error::No hay ninguna voz que probar.")
    apuntes = []
    for i, (nombre, voz) in enumerate(lista, 1):
        archivo = f"{i}-{nombre.replace(' ', '_')}"
        wav, sr = leer(voz)
        cruda = salida / "cruda.wav"
        sf.write(cruda, wav, sr)
        acelerar(cruda, salida / f"{archivo}.wav", VELOCIDAD)
        cruda.unlink()
        apuntes.append(f"{archivo}\t{voz}")
        (salida / "voces.txt").write_text("\n".join(apuntes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
