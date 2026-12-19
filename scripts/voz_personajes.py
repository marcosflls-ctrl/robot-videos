"""Graba las frases cortas de los personajes de un vídeo, cada una con su voz de Gemini.

Lee voces/<ARCHIVO>.yaml (lista de frases con su personaje, voz y cómo deben sonar) y deja:
    salida/<nombre>/NN_personaje_voz.wav   una frase por archivo, a 48 kHz
    salida/<nombre>/lineas.json            qué hay en cada archivo y cuánto dura

Variables:
    ARCHIVO         nombre del .yaml de la carpeta voces/ (sin .yaml)
    MODO            «muestra» = solo la primera frase de cada voz (para escucharlas antes) · «todas»
    GEMINI_API_KEY  clave de la API de Gemini
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voz_guion import nombre_archivo

RAIZ = Path(__file__).resolve().parent.parent
ESTILO = ("Personaje de una serie de dibujos animados en español de España. Interpreta con naturalidad y "
          "con mucha expresión, sin exagerar: {como}.")


def main():
    archivo = (os.environ.get("ARCHIVO") or "").strip()
    modo = (os.environ.get("MODO") or "muestra").strip()
    ruta = RAIZ / "voces" / f"{archivo}.yaml"
    if not ruta.exists():
        raise SystemExit(f"::error::No existe voces/{archivo}.yaml")
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    nombre = nombre_archivo(datos.get("titulo") or archivo) + ("_muestra" if modo == "muestra" else "")
    carpeta = Path("salida") / nombre
    carpeta.mkdir(parents=True, exist_ok=True)

    trabajos, vistas = [], set()
    for i, l in enumerate(datos.get("lineas") or [], 1):
        voces = l["voz"] if isinstance(l["voz"], list) else [l["voz"]]
        for v in voces:
            if modo == "muestra" and v in vistas:
                continue
            vistas.add(v)
            trabajos.append((i, l, v))
    print(f"{len(trabajos)} grabaciones ({modo})")

    from motor_gemini import MotorVozGemini
    resumen = []
    for i, l, v in trabajos:
        os.environ["GEMINI_VOZ"] = v
        os.environ["GEMINI_ESTILO"] = ESTILO.format(como=l.get("como") or "natural")
        voz = MotorVozGemini()
        wav = voz.decir(l["texto"]).astype(np.float32)
        destino = carpeta / f"{i:02d}_{l['personaje']}_{v}.wav"
        # a 48 kHz, como la voz del narrador
        import subprocess, tempfile
        with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
            sf.write(tmp.name, wav, voz.sr)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp.name, "-ar", "48000", "-ac", "1", str(destino)], check=True)
        dur = len(wav) / voz.sr
        resumen.append({"archivo": destino.name, "toma": l.get("toma"), "personaje": l["personaje"], "voz": v,
                        "texto": l["texto"], "duracion": round(dur, 2)})
        print(f"  {destino.name} · {dur:.1f} s")
    (carpeta / "lineas.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    Path("nombre.txt").write_text(nombre, encoding="utf-8")
    Path("cuantas.txt").write_text(str(len(resumen)), encoding="utf-8")


if __name__ == "__main__":
    main()
