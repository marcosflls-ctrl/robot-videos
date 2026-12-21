"""Lee el mismo texto con varias voces de Gemini para elegir la de la serie «En este pueblo…».

Variables:
    GEMINI_API_KEY  clave de la API de Gemini
    VOCES           nombres separados por comas (por defecto, seis voces con energía)
    TEXTO           vacío = las frases de prueba de la serie
    VELOCIDAD       1.12 = un 12 % más rápida
Deja un .wav por voz en salida/. Una petición por voz.
"""
import os
import sys
from pathlib import Path

import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))

from motor_gemini import MotorVozGemini
from voz_boris import CANALES, acelerar

VOCES = "Puck,Fenrir,Sadachbia,Laomedeia,Zephyr,Leda"
TEXTO = ("¡En este pueblo, si mientes... flotas! Una mentira pequeña te levanta un palmo. ¿Una grande? ¡Ya no bajas! "
         "Y el alcalde lleva botas de hierro. Nadie pregunta por qué. "
         "Pero una noche pregunté: mamá... ¿dónde está papá? De viaje, cariño. Vuelve pronto. "
         "Y entonces... le miré los pies.")


def main():
    texto = (os.environ.get("TEXTO") or "").strip() or TEXTO
    velocidad = float((os.environ.get("VELOCIDAD") or "1.12").replace(",", "."))
    os.environ["GEMINI_ESTILO"] = CANALES["en_este_pueblo"]["estilo"]
    salida = Path("salida")
    salida.mkdir(exist_ok=True)
    voces = [v.strip() for v in (os.environ.get("VOCES") or VOCES).split(",") if v.strip()]
    for i, nombre in enumerate(voces, 1):
        os.environ["GEMINI_VOZ"] = nombre
        motor = MotorVozGemini()
        cruda = salida / "cruda.wav"
        sf.write(cruda, motor.decir(texto), motor.sr)
        acelerar(cruda, salida / f"{i}-{nombre}.wav", velocidad)
        cruda.unlink()


if __name__ == "__main__":
    main()
