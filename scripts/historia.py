"""Vídeos largos con capítulos (canal de historia económica y canal de misterios): monta el vídeo largo
(horizontal) y sus Shorts a partir de un guion.

El canal sale del propio guion: «canal: misterios» usa canal_misterios.yaml; sin esa línea, canal_historia.yaml.

El guion es un archivo de guiones/ (por ejemplo guiones/corralito.yaml) con capítulos y escenas.
Cada escena tiene lo que dice la voz («voz») y lo que se ve («tipo» y sus datos).
Ver guiones/LEEME.md.

Genera en salida/:
    <guion>_largo.mp4          vídeo largo 1920x1080 para YouTube (calidad completa)
    <guion>_largo_movil.mp4    copia ligera para revisarlo en el móvil (Telegram)
    <guion>_largo.srt          subtítulos para subir a YouTube
    <guion>_descripcion.txt    título, descripción con capítulos (minutos), fuentes y créditos
    <guion>_miniatura_N.png    miniaturas 1280x720 (hasta 3, para la prueba A/B de YouTube)
    <guion>_titulos.txt        títulos a probar (hasta 3) y cómo poner la prueba en YouTube Studio
    <guion>_short_NN.mp4/.txt  un Short vertical por cada capítulo marcado con «short: true»
    <guion>_short_NN_portada.png  su portada vertical (su primer dibujo con el título enorme)

No publica nada.

Variables:
    GUION         nombre del guion (sin .yaml)
    QUE           todo | largo | shorts | miniaturas (solo miniaturas y títulos, sin voz)
                  | clips (solo la lista de clips que se pueden hacer; no gasta nada)
    MIS_CLIPS     si | no | solo: usar los clips animados propios (ver clips.py y CLIPS.md)
    SIN_VOZ=1     prueba rápida sin voz (tiempos calculados a ojo)
    SHORTS        capítulos cuyos Shorts se montan, p. ej. «1,4» (vacío = todos los marcados)
    VOZ_HISTORIA  voz de Gemini (vacío = la del archivo del canal)
"""
import hashlib
import math
import os
import random
import re
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import clips
import ilustraciones
import personajes
import imagenes
import sonido
from historia_visuales import FPS, ClipPropio, Contexto, _grano, alfa_capa, crear_pieza, duotono, envolver, pegar, recortar_a, rebote, suave

RAIZ = Path(__file__).resolve().parent.parent
GUIONES = RAIZ / "guiones"
SALIDA = Path("salida")
CACHE_VOZ = RAIZ / "cache_voz"

ANTES_VOZ = 0.35      # segundos de imagen antes de que hable la voz en cada escena
DESPUES_VOZ = 0.5     # y después
STING = 1.6           # cabecera del canal: un visto y no visto, para entrar en la historia cuanto antes
TARJETA_CAP = 2.8     # tarjeta de cada capítulo
FINAL_SHORT = 2.8     # pantalla final de cada Short
FUNDIDO = 0.35        # fundido entre escenas

HORIZONTAL = {"W": 1920, "H": 1080, "y_sub": 985, "ancho_sub": 1500}
VERTICAL = {"W": 1080, "H": 1920, "y_sub": 1500, "ancho_sub": 940}


# =====================================================================
#  Canal y guion
# =====================================================================

MINUSCULAS = {"de", "del", "la", "las", "el", "los", "y", "e", "o", "a", "al", "en", "con", "sin", "por", "para"}


def nombre_propio(marca):
    """«BITÁCORA DE LA TIERRA» → «Bitácora de la Tierra» (artículos y preposiciones en minúscula)."""
    palabras = str(marca).lower().split()
    return " ".join(p if (i and p in MINUSCULAS) else p[:1].upper() + p[1:] for i, p in enumerate(palabras))


def cargar_canal(nombre="historia"):
    ruta = RAIZ / f"canal_{nombre}.yaml"
    if not ruta.exists():
        hay = ", ".join(sorted(p.stem.replace("canal_", "") for p in RAIZ.glob("canal_*.yaml")))
        raise SystemExit(f"::error::No existe {ruta.name}. Canales que hay: {hay}")
    canal = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    canal["tema"] = {k: tuple(v) for k, v in canal["colores"].items()}
    return canal


def _lista(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def cargar_guion(nombre):
    ruta = GUIONES / f"{nombre}.yaml"
    if not ruta.exists():
        hay = ", ".join(sorted(p.stem for p in GUIONES.glob("*.yaml")))
        raise SystemExit(f"::error::No existe guiones/{nombre}.yaml. Hay: {hay}")
    g = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    errores = []
    titulos = [str(t).strip() for t in _lista(g.get("titulos")) if str(t).strip()]
    if titulos and not g.get("titulo"):
        g["titulo"] = titulos[0]
    if not g.get("titulo"):
        errores.append("falta «titulo» (o «titulos»)")
    if len(titulos) > 3:
        errores.append("«titulos»: YouTube solo deja probar 3")
    for t in titulos or [str(g.get("titulo") or "")]:
        if len(t) > 100:
            errores.append(f"el título «{t[:40]}…» pasa de 100 letras (el máximo de YouTube)")
    if len(_lista(g.get("miniaturas"))) > 3:
        errores.append("«miniaturas»: YouTube solo deja probar 3")
    if not g.get("capitulos"):
        errores.append("faltan «capitulos»")
    fuentes = {str(f["id"]): f for f in g.get("fuentes") or []}

    def revisar(escenas, donde):
        for i, e in enumerate(escenas or [], 1):
            if not str(e.get("voz") or "").strip():
                errores.append(f"{donde}, escena {i}: falta «voz»")
            for f in _lista(e.get("fuente")):
                if str(f) not in fuentes:
                    errores.append(f"{donde}, escena {i}: la fuente {f} no está en «fuentes»")
            if e.get("tipo") in ("foto", "boceto") and not (e.get("imagen") or e.get("buscar_imagen")):
                errores.append(f"{donde}, escena {i}: una escena «{e.get('tipo')}» necesita «imagen» o «buscar_imagen»")
            if e.get("tipo") == "ilustracion" and not e.get("escena"):
                errores.append(f"{donde}, escena {i}: una «ilustracion» necesita «escena» (qué se ve)")
            for n in _lista(e.get("personajes")):
                if str(n) != "presentador" and str(n) not in (g.get("personajes") or {}):
                    errores.append(f"{donde}, escena {i}: el personaje «{n}» no está en «personajes»")
            if e.get("tipo") == "presentador" and not e.get("texto"):
                errores.append(f"{donde}, escena {i}: una escena «presentador» necesita «texto»")

    revisar(g.get("gancho"), "gancho")
    for c, cap in enumerate(g.get("capitulos") or [], 1):
        if not cap.get("titulo"):
            errores.append(f"capítulo {c}: falta «titulo»")
        if not cap.get("escenas"):
            errores.append(f"capítulo {c}: no tiene escenas")
        revisar(cap.get("escenas"), f"capítulo {c}")
        revisar(_lista(cap.get("gancho_short")), f"capítulo {c} (gancho del Short)")
    revisar(g.get("cierre"), "cierre")
    if errores:
        raise SystemExit("::error::El guion tiene errores:\n  - " + "\n  - ".join(errores))
    g["_fuentes"] = fuentes
    g["_nombre"] = nombre
    return g


# =====================================================================
#  La historia en 5 momentos (antes, ruptura, escalada, giro, final)
# =====================================================================

ARCO = {
    "antes": "cómo eran las cosas (lo contrario de cómo acaba)",
    "ruptura": "lo que rompe la normalidad, en los 2 primeros segundos",
    "escalada": "cómo sube la tensión: cada paso cuesta más que el anterior",
    "giro": "el momento en que todo cambia (la respuesta, la revelación)",
    "final": "cómo queda todo después del giro: se acaba ahí, sin despedida",
}
# Arranques de enciclopedia en un Short: el contexto antes que la anomalía («En 1977…», «Corría el año…»).
_ARRANQUE_FLOJO = re.compile(
    r"^\W*(en\s+(el\s+año\s+)?\d{3,4}\b|en\s+(los\s+años|el\s+siglo)\b|corr[ií]a\s+el\s+año|hace\s+\d+\s+años|"
    r"en\s+este\s+v[ií]deo|hoy\s+(vamos|os|te)\b|bienvenid)", re.I)
# El índice del vídeo en el gancho («En este vídeo veremos…», «Hoy vamos a ver…»): ahí es donde más gente se va.
_INDICE = re.compile(r"\b(en\s+este\s+v[ií]deo|hoy\s+(vamos|os\s+cuento|te\s+cuento)|vamos\s+a\s+(ver|seguir|descubrir|repasar|contar))\b", re.I)


def _primera_frase(escenas):
    for e in escenas or []:
        voz = str(e.get("voz") or "").strip()
        if voz:
            return re.split(r"(?<=[.!?…])\s+", voz)[0]
    return ""


def revisar_arco(g):
    """Antes de gastar en voz e imágenes: el guion cuenta una historia con sus 5 momentos y engancha al empezar."""
    errores = []
    arco = g.get("arco") if isinstance(g.get("arco"), dict) else {}
    for clave, que_es in ARCO.items():
        texto = str(arco.get(clave) or "").strip()
        if not texto:
            errores.append(f"falta «arco: {clave}» ({que_es}), en una línea")
        elif len(texto.split()) > 30:
            errores.append(f"«arco: {clave}» tiene que caber en una línea (30 palabras como mucho)")

    def gancho(escenas, donde, maximo):
        frase = _primera_frase(escenas)
        if not frase:
            return
        n = len(frase.split())
        if n > maximo:
            errores.append(f"{donde}: la primera frase tiene {n} palabras; con {maximo} o menos llega en los primeros segundos")
        if _ARRANQUE_FLOJO.search(frase):
            errores.append(f"{donde}: empieza por el contexto («{' '.join(frase.split()[:5])}…»); empieza por la anomalía o el clímax")

    frase = _primera_frase(g.get("gancho"))
    if frase and len(frase.split()) > 20:
        errores.append(f"gancho del vídeo largo: la primera frase tiene {len(frase.split())} palabras; con 20 o menos engancha antes")
    for i, e in enumerate(g.get("gancho") or [], 1):
        m = _INDICE.search(str(e.get("voz") or ""))
        if m:
            errores.append(f"gancho del vídeo largo, escena {i}: «{m.group(0)}…» es un índice; plantea la pregunta y entra en la historia")
    for c, cap in enumerate(g.get("capitulos") or [], 1):
        if not cap.get("short"):
            continue
        if not _lista(cap.get("gancho_short")):
            errores.append(f"capítulo {c} (Short): falta «gancho_short», la frase que engancha en los 2 primeros segundos")
        else:
            gancho(_lista(cap.get("gancho_short")), f"capítulo {c} (gancho del Short)", 15)
    if errores:
        raise SystemExit("::error::El guion no pasa la revisión de la historia (guiones/LEEME.md, «La historia en 5 momentos»). "
                         "No se ha gastado nada:\n  - " + "\n  - ".join(errores))
    print("Historia en 5 momentos:\n" + "\n".join(f"  {k}: {str(arco[k]).strip()}" for k in ARCO))


def todas_las_escenas(g):
    """[(escena, capítulo o None)] en orden de lectura."""
    salida = [(e, None) for e in g.get("gancho") or []]
    for c, cap in enumerate(g["capitulos"]):
        salida += [(e, c) for e in _lista(cap.get("gancho_short"))]
        salida += [(e, c) for e in cap["escenas"]]
        if cap.get("_cta"):
            salida.append((cap["_cta"], c))
    salida += [(e, None) for e in g.get("cierre") or []]
    return salida


# =====================================================================
#  Clips animados propios
# =====================================================================

def escenas_numeradas(g):
    """[(nombre del clip, escena, capítulo o None)]: «gancho-01», «1.03», «short1-01», «cierre-01»."""
    salida = [(f"gancho-{i:02d}", e, None) for i, e in enumerate(g.get("gancho") or [], 1)]
    for c, cap in enumerate(g["capitulos"], 1):
        salida += [(f"short{c}-{i:02d}", e, c) for i, e in enumerate(_lista(cap.get("gancho_short")), 1)]
        salida += [(f"{c}.{i:02d}", e, c) for i, e in enumerate(cap["escenas"], 1)]
    return salida + [(f"cierre-{i:02d}", e, None) for i, e in enumerate(g.get("cierre") or [], 1)]


def capitulos_elegidos():
    """SHORTS="1,4": solo los Shorts de esos capítulos (vacío = todos los marcados con short: true)."""
    return {int(x) for x in (os.environ.get("SHORTS") or "").replace(" ", "").split(",") if x.isdigit()}


def se_montan(g, que):
    """Las escenas numeradas que pueden salir en lo que se va a montar."""
    elegidos = capitulos_elegidos()
    for nombre, e, c in escenas_numeradas(g):
        cap = g["capitulos"][c - 1] if c else None
        en_largo = que in ("todo", "largo") and not nombre.startswith("short")
        en_short = (que in ("todo", "shorts") and cap is not None and cap.get("short", True)
                    and (not elegidos or c in elegidos)
                    and (nombre.startswith("short") or e.get("en_short")
                         or not any(x.get("en_short") for x in cap["escenas"])))
        if en_largo or en_short:
            yield nombre, e


def asignar_clips(g, canal, que):
    """Pone a cada escena su clip, si lo hay. Dos dibujos con la misma «escena» comparten clip."""
    numeradas = escenas_numeradas(g)
    hay = clips.por_escena(clips.traer(g["_nombre"]), {clips.numero(n) for n, _, _ in numeradas})
    por_dibujo = {}
    for n, e, _ in numeradas:
        if clips.numero(n) in hay:
            e["_clip"] = hay[clips.numero(n)]
            if e.get("tipo") == "ilustracion":
                por_dibujo.setdefault(str(e["escena"]), e["_clip"])
    for _, e, _ in numeradas:
        if e.get("tipo") == "ilustracion" and "_clip" not in e and str(e["escena"]) in por_dibujo:
            e["_clip"] = por_dibujo[str(e["escena"])]
        if e.get("_clip"):
            e["_img"] = clips.fotograma(clips.elegir(e["_clip"], False))
            e["_credito"] = str((canal.get("ilustraciones") or {}).get("credito") or "Ilustración")
    if que != "miniaturas":
        clips.comprobar([f"{n}.mp4" for n, e in se_montan(g, que) if e.get("tipo") == "ilustracion" and not e.get("_clip")])


def lista_de_clips(g, canal):
    """El archivo con lo que hay que pegar en Gemini o Flow para cada dibujo del guion."""
    v = float(canal.get("velocidad_voz") or 1.0)
    estilo = str((canal.get("ilustraciones") or {}).get("estilo") or "")
    escenas, vistos = [], {}
    for n, e, _ in escenas_numeradas(g):
        if e.get("tipo") != "ilustracion":
            continue
        seg = len(str(e["voz"]).split()) / 2.5 / v + ANTES_VOZ + DESPUES_VOZ + float(e.get("pausa", 0) or 0)
        texto = str(e["escena"])
        if texto in vistos:
            escenas.append((n, seg, "", "", f"no hace falta: usa el mismo que {vistos[texto]}"))
            continue
        vistos[texto] = n
        quienes = [(g.get("personajes") or {}).get(str(p)) or {} for p in _lista(e.get("personajes")) if str(p) != "presentador"]
        rasgos = " ".join(f"{p.get('nombre')}: {p.get('rasgos')}." for p in quienes if p.get("rasgos"))
        escenas.append((n, seg, f"{texto} {rasgos}", estilo, ""))
    clips.escribir_lista(SALIDA / f"{g['_nombre']}_clips.txt", g["_nombre"], escenas, vertical=True)


# =====================================================================
#  Imágenes (Wikimedia Commons o carpeta propia)
# =====================================================================

def titulos(g):
    """Los títulos a probar (hasta 3). Sin «titulos», solo el «titulo» de siempre."""
    t = [str(x).strip() for x in _lista(g.get("titulos")) if str(x).strip()]
    return t[:3] or [str(g["titulo"])]


def variantes_miniatura(g):
    """Las miniaturas a probar (hasta 3). Sin «miniaturas», solo la «miniatura» de siempre."""
    return [m or {} for m in _lista(g.get("miniaturas"))][:3] or [g.get("miniatura") or {}]


def _monigote_miniatura(g, canal, m):
    """El monigote de la miniatura: el presentador del canal o, con «monigote: <personaje>», uno del guion.

    Con «monigote: no» no sale ninguno. La pose se paga una vez y se guarda en la caché.
    """
    quien = m.get("monigote", True)
    if quien is False or str(quien).strip().lower() in ("no", "false", "ninguno"):
        return None
    gesto = str(m.get("gesto") or personajes.GESTOS["miniatura"])
    if quien is True or str(quien).strip().lower() in ("", "presentador", "si", "sí", "true"):
        p = canal.get("presentador") or {}
        nombre, rasgos = str(p.get("nombre") or "Presentador"), str(p.get("rasgos") or "")
    else:
        p = (g.get("personajes") or {}).get(str(quien)) or {}
        nombre, rasgos = str(p.get("nombre") or quien), str(p.get("rasgos") or "")
    if not rasgos:
        return None
    return nombre, rasgos, personajes.ficha(nombre, rasgos, canal), gesto


# La miniatura se dibuja con el mismo estilo que los dibujos del vídeo (para que no desentone),
# solo con un poco más de contraste y la línea algo más marcada para que se lea en pequeño.
REFUERZO_CARTEL = (
    "Es la miniatura de YouTube del vídeo: mismo estilo de dibujo y misma paleta que el resto de ilustraciones, "
    "sin colores chillones ni saturados de más; solo un poco más de contraste, la línea de tinta algo más gruesa "
    "y el monigote muy expresivo, para que se entienda de un vistazo en pequeño. Si lleva algo en la mano, la mano "
    "lo agarra de verdad: ningún objeto flota en el aire. Fondo sencillo. Sin texto, "
    "sin letras, sin números, sin logotipos, sin marcas de agua.")


def _estilo_cartel(canal):
    propio = canal.get("miniatura_estilo")
    if propio and propio != "clasica":
        return " ".join(str(propio).split())
    estilo = " ".join(str((canal.get("ilustraciones") or {}).get("estilo", "")).split())
    return f"{estilo} {REFUERZO_CARTEL}"


def _cartel(g, canal, m):
    """La miniatura entera dibujada: el monigote grande en primer plano y la escena detrás, con hueco arriba para el título."""
    escena = str(m.get("escena") or "").strip()
    if not escena:
        escena = next((str(e["escena"]) for e, _ in todas_las_escenas(g) if e.get("tipo") == "ilustracion" and e.get("escena")),
                      str(g.get("titulo") or ""))
    quien = _monigote_miniatura(g, canal, m)
    lado = "derecho" if str(m.get("lado") or "").lower().startswith("der") else "izquierdo"
    otro = "derecho" if lado == "izquierdo" else "izquierdo"
    if quien:
        nombre, rasgos, ref, gesto = quien
        prota = (f"En primer plano, muy grande y ocupando el lado {lado} (casi la mitad de la imagen, de la cintura "
                 f"para arriba o de cuerpo entero muy cerca de la cámara), el personaje de la imagen de referencia, "
                 f"«{nombre}», exactamente igual (mismos rasgos: {rasgos}): {gesto}. Expresión exagerada, que se "
                 f"entienda de un vistazo. ")
    else:
        ref, prota = None, (f"En primer plano, muy grande y en el lado {lado}, un monigote protagonista con una expresión "
                            f"exagerada que encaje con la escena. ")
    texto = (f"{prota}Detrás, hacia el lado {otro}: {escena}\n\nComposición horizontal 16:9. Deja la franja de arriba "
             f"(la cuarta parte superior de la imagen) despejada, con cielo o fondo liso, para poner encima un título "
             f"grande.\n\nEstilo: {_estilo_cartel(canal)}")
    return ilustraciones.generar_imagen(texto, canal, [ref] if ref is not None else [], con_estilo=False,
                                        aviso=f"miniatura «{m.get('texto') or g.get('titulo')}»")


def preparar_miniaturas(g, canal):
    for m in variantes_miniatura(g):
        if not (m.get("imagen") or m.get("buscar_imagen")) and canal.get("miniatura_estilo") != "clasica":
            m["_cartel"] = _cartel(g, canal, m)
            if m["_cartel"] is not None:
                continue
        if m.get("escena"):  # ilustración propia para la miniatura, con el estilo del canal
            m["_img"], _ = ilustraciones.generar(m, canal)
        elif m.get("imagen") or m.get("buscar_imagen"):
            m["_img"], _ = imagenes.conseguir(m, GUIONES)


def preparar_primera_imagen(g, canal):
    """Solo la primera imagen del vídeo (para las miniaturas que no traen la suya)."""
    asignar_presentador(g, canal)
    for e, _ in todas_las_escenas(g):
        if e.get("_clip"):
            return  # su fotograma ya sirve de imagen
        if e.get("tipo") == "ilustracion" and e.get("personajes"):
            continue  # esta se dibuja con las fichas de los personajes como referencia: no se pide suelta
        if e.get("tipo") == "ilustracion":
            e["_img"], e["_credito"] = ilustraciones.generar({**e, "escena": _escena_para_pedir(e)}, canal)
        elif e.get("imagen") or e.get("buscar_imagen"):
            e["_img"], e["_credito"] = imagenes.conseguir(e, GUIONES)
        else:
            continue
        if e.get("_img") is not None:
            return


def _gesto(valor, defecto):
    if isinstance(valor, dict):
        return str(valor.get("gesto") or defecto), str(valor.get("lado") or "derecha")
    if isinstance(valor, str) and valor.strip():
        return valor.strip(), "derecha"
    return defecto, "derecha"


def asignar_presentador(g, canal):
    """Momentos clave del presentador: los que marque el guion y, si el canal lo pide, los automáticos.

    No gasta nada: solo marca las escenas. Se hace antes de pedir las ilustraciones, porque en las que
    sale el presentador se pide a Gemini que deje libre su lado del dibujo.
    """
    pres = canal.get("presentador") or {}
    if g.get("_asignado") or not pres.get("rasgos"):
        return
    g["_asignado"] = True
    if pres.get("auto", True) and g.get("presentador_auto", True):
        gancho = g.get("gancho") or []
        if gancho and "presentador" not in gancho[-1]:
            gancho[-1]["presentador"] = {"gesto": personajes.GESTOS["gancho"]}
        for c, cap in enumerate(g["capitulos"]):
            if cap["escenas"] and "presentador" not in cap["escenas"][0] and cap["escenas"][0].get("tipo") != "presentador":
                cap["escenas"][0]["presentador"] = {"gesto": personajes.GESTOS["capitulo"],
                                                    "lado": "izquierda" if c % 2 else "derecha"}
        for e in g.get("cierre") or []:
            if "presentador" not in e:
                e["presentador"] = {"gesto": personajes.GESTOS["cierre"]}


def _escena_para_pedir(e):
    """La descripción que se manda a Gemini. Si en esa ilustración sale el presentador, se pide un lado despejado."""
    texto = str(e.get("escena") or "")
    if e.get("tipo") == "ilustracion" and e.get("presentador") and e.get("diseno", "completa") == "completa":
        _, lado = _gesto(e["presentador"], "")
        texto += ("\n\nComposición: deja el tercio " + lado + " de la imagen despejado y tranquilo (cielo, pared lisa, "
                  "suelo, agua o niebla), sin personas, sin objetos importantes y sin detalles en ese tercio; "
                  "todo lo importante de la escena va en los otros dos tercios.")
    return texto


def preparar_personajes(g, canal):
    """Fichas del presentador del canal y de los personajes del guion; poses del presentador."""
    g["_fichas"] = {}
    pres = canal.get("presentador") or {}
    asignar_presentador(g, canal)
    if pres.get("rasgos"):
        ref = personajes.ficha(pres.get("nombre", "Presentador"), pres["rasgos"], canal)
        if ref is not None:
            g["_fichas"]["presentador"] = {"nombre": pres.get("nombre", "Presentador"), "rasgos": pres["rasgos"],
                                          "img": ref}
    for clave, p in (g.get("personajes") or {}).items():
        nombre, rasgos = str(p.get("nombre") or clave), str(p.get("rasgos") or "")
        ref = personajes.ficha(nombre, rasgos, canal)
        if ref is not None:
            g["_fichas"][str(clave)] = {"nombre": nombre, "rasgos": rasgos, "img": ref}
    print(f"Personajes con ficha: {', '.join(g['_fichas']) or 'ninguno'}")
    if "presentador" not in g["_fichas"]:
        return
    f = g["_fichas"]["presentador"]
    for e, _ in todas_las_escenas(g):
        valor = e.get("presentador")
        if e.get("tipo") == "presentador":
            gesto, lado = _gesto(valor, "habla al espectador con un brazo abierto, cercano y expresivo")
        elif valor:
            gesto, lado = _gesto(valor, personajes.GESTOS["capitulo"])
        else:
            continue
        rec = personajes.pose(f["nombre"], f["rasgos"], gesto, canal, f["img"])
        if rec is not None:
            e["_presentador"] = (rec, lado)
    g["_presentador_final"] = personajes.pose(f["nombre"], f["rasgos"], personajes.GESTOS["final_short"], canal, f["img"])


def preparar_imagenes(g, canal):
    hay = 0
    preparar_personajes(g, canal)
    for e, _ in todas_las_escenas(g):
        if e.get("_clip"):  # con un clip propio no se pide ninguna imagen
            hay += 1
            continue
        quienes = [str(n) for n in _lista(e.get("personajes")) if str(n) in g["_fichas"]]
        if e.get("tipo") == "ilustracion" and quienes:
            # Personajes que tienen que salir iguales: se manda su ficha como referencia
            texto = personajes.texto_con_personajes(_escena_para_pedir(e), quienes, g["_fichas"])
            e["_img"] = ilustraciones.generar_imagen(texto, canal, [g["_fichas"][n]["img"] for n in quienes],
                                                     aviso=str(e["escena"]))
            e["_credito"] = str((canal.get("ilustraciones") or {}).get("credito") or "Ilustración")
            if canal.get("ilustracion_vertical") == "encajar":
                e["encajar"] = True
            if canal.get("ilustracion_vertical") == "recorrer":
                e["recorrer"] = True  # en los Shorts, a pantalla completa con la cámara recorriéndolo
            hay += e["_img"] is not None
        elif e.get("tipo") == "ilustracion":
            e["_img"], e["_credito"] = ilustraciones.generar({**e, "escena": _escena_para_pedir(e)}, canal)
            if canal.get("ilustracion_vertical") == "encajar":
                e["encajar"] = True  # en los Shorts, el dibujo entero en vez de recortado
            if canal.get("ilustracion_vertical") == "recorrer":
                e["recorrer"] = True  # en los Shorts, a pantalla completa con la cámara recorriéndolo
            hay += e["_img"] is not None
        elif e.get("imagen") or e.get("buscar_imagen"):
            e["_img"], e["_credito"] = imagenes.conseguir(e, GUIONES)
            hay += e["_img"] is not None
    preparar_miniaturas(g, canal)
    print(f"Imágenes: {hay} listas")


def creditos_imagenes(g):
    vistos, salida = set(), []
    for e, _ in todas_las_escenas(g):
        info = e.get("_commons")
        if info and info["titulo"] not in vistos:
            vistos.add(info["titulo"])
            salida.append(f"{info['titulo'].replace('File:', '')} — {info['autor']} ({info['licencia']}) — {info['pagina']}")
        elif e.get("_img") is not None and e.get("credito") and e["credito"] not in vistos:
            vistos.add(e["credito"])
            salida.append(str(e["credito"]))
    return salida


# =====================================================================
#  Voz (con caché: si el texto no cambia, no se vuelve a pedir)
# =====================================================================

def _recortar_voz(wav, sr):
    """Quita el silencio del principio y del final de una frase."""
    env = np.abs(wav)
    activo = np.where(env > 0.02 * (env.max() or 1))[0]
    if len(activo):
        wav = wav[max(0, activo[0] - int(0.03 * sr)): activo[-1] + int(0.08 * sr)]
    return wav.astype(np.float32)


def _tanda_cuadra(audios, textos):
    """Comprueba que cada trozo dura más o menos lo que le toca por su número de letras."""
    letras = [max(1, len(t)) for t in textos]
    largos = [len(a) for a in audios]
    if min(largos) == 0:
        return False
    total_l, total_a = sum(letras), sum(largos)
    for l, a in zip(letras, largos):
        proporcion = (a / total_a) / (l / total_l)
        if not 0.5 <= proporcion <= 2.0:
            return False
    return True


def frase_cierre_short(cap, canal):
    return str(cap.get("cierre_short") or canal.get("cierre_short") or "¿Y qué pasó después? La historia completa, en el canal")


def preparar_cta(g, canal):
    """Cada Short termina con la voz invitando al vídeo largo (la frase de su pantalla final)."""
    if not canal.get("cierre_short_voz", True):
        return
    for cap in g["capitulos"]:
        if cap.get("short"):
            cap["_cta"] = {"voz": frase_cierre_short(cap, canal), "tipo": "cta"}


def generar_voces(g, canal):
    preparar_cta(g, canal)
    escenas = [e for e, _ in todas_las_escenas(g)]
    if (os.environ.get("SIN_VOZ") or "").strip() == "1":
        sr = 24000
        print("Prueba SIN VOZ: tiempos calculados a ojo")
        for e in escenas:
            e["_audio"] = np.zeros(int(sr * max(2.0, len(str(e["voz"]).split()) / 2.5)), dtype=np.float32)
        return sr

    os.environ["GEMINI_VOZ"] = (os.environ.get("VOZ_HISTORIA") or "").strip() or canal["voz"]
    os.environ["GEMINI_ESTILO"] = canal["estilo_voz"]
    os.environ.setdefault("VOZ_MOTOR", "gemini")
    from motor_voz import crear_motor
    from voz_tandas import cortar_tanda
    motor = crear_motor()
    sr = motor.sr
    CACHE_VOZ.mkdir(exist_ok=True)
    firma = f"{type(motor).__name__}|{getattr(motor, 'modelo', '')}|{getattr(motor, 'voz', '')}|{getattr(motor, 'estilo', '')}"
    pendientes = []
    for e in escenas:
        texto = str(e.get("pronunciar") or e["voz"]).strip()
        clave = hashlib.sha1(f"{firma}|{texto}".encode("utf-8")).hexdigest()[:20]
        ruta = CACHE_VOZ / f"{clave}.wav"
        if ruta.exists():
            e["_audio"], _ = sf.read(ruta, dtype="float32")
        else:
            pendientes.append((e, texto, ruta))
    # Varias frases por petición para gastar menos cupo de Gemini (100 peticiones al día)
    por_peticion = int(os.environ.get("VOZ_POR_PETICION") or 6)
    try:
        import faster_whisper  # noqa: F401  (hace falta para cortar las tandas en frases)
    except ImportError:
        print("::warning::Falta faster-whisper: pido las frases una a una")
        por_peticion = 1
    tandas, tanda = [], []
    for p in pendientes:
        if tanda and (len(tanda) >= por_peticion or sum(len(x[1].split()) for x in tanda + [p]) > 110):
            tandas.append(tanda)
            tanda = []
        tanda.append(p)
    if tanda:
        tandas.append(tanda)
    if pendientes:
        print(f"Voces por pedir: {len(pendientes)} frases en {len(tandas)} peticiones")
    peticiones = 0
    for k, tanda in enumerate(tandas, 1):
        print(f"Voz: petición {k}/{len(tandas)} ({len(tanda)} frases)")
        audios = None
        if len(tanda) > 1 and hasattr(motor, "decir_seguido"):
            textos = [t for _, t, _ in tanda]
            wav, dichos = motor.decir_seguido(textos)
            peticiones += 1
            cortes = cortar_tanda(wav, sr, dichos)
            if cortes:
                audios = [_recortar_voz(wav[a:b], sr) for a, b in cortes]
                if not _tanda_cuadra(audios, dichos):
                    audios = None
            if audios is None:
                print("  ::warning::No se pudo cortar bien esta tanda: pido sus frases una a una")
        if audios is None:
            audios = []
            for _, t, _ in tanda:
                audios.append(motor.decir(t))
                peticiones += 1
        for (e, _, ruta), audio in zip(tanda, audios):
            sf.write(ruta, audio, sr)  # se guarda enseguida: si se corta, mañana sigue por aquí
            e["_audio"] = audio
    nuevas = len(pendientes)
    if pendientes:
        print(f"Peticiones de voz gastadas: {peticiones}")
    print(f"Voces: {len(escenas)} escenas · {nuevas} nuevas · {len(escenas) - nuevas} de la caché")
    acelerar_voces(escenas, sr, canal)
    return sr


def acelerar_voces(escenas, sr, canal):
    """Velocidad de la voz (canal: velocidad_voz). Se aplica al montar, sobre las voces ya guardadas:
    cambiarla no gasta peticiones de Gemini ni vuelve a pedir ninguna frase. No cambia el tono."""
    v = float(os.environ.get("VELOCIDAD_VOZ") or canal.get("velocidad_voz") or 1.0)
    if abs(v - 1.0) < 0.01:
        return
    v = min(max(v, 0.8), 1.3)
    print(f"Velocidad de la voz: x{v:.2f}")
    with tempfile.TemporaryDirectory() as tmp:
        ent, sal = Path(tmp) / "e.wav", Path(tmp) / "s.wav"
        for e in escenas:
            sf.write(ent, e["_audio"], sr)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(ent), "-filter:a", f"atempo={v:.3f}",
                            "-ar", str(sr), "-ac", "1", str(sal)], check=True)
            e["_audio"], _ = sf.read(sal, dtype="float32")


# =====================================================================
#  Bloques: la línea de tiempo del vídeo
# =====================================================================

def _fuente_corta(g, e):
    ids = _lista(e.get("fuente"))
    if not ids:
        return ""
    return "Fuente: " + " · ".join(str(g["_fuentes"][str(i)].get("corta") or g["_fuentes"][str(i)].get("cita", ""))
                                   for i in ids)


def _bloque_escena(g, e, cap, sr, t, antes=ANTES_VOZ):
    dur_voz = len(e["_audio"]) / sr
    extra = float(e.get("pausa", 0) or 0)  # segundos de más para que la imagen respire
    return {"tipo": "escena", "escena": e, "cap": cap, "ini": t, "fin": t + antes + dur_voz + DESPUES_VOZ + extra,
            "voz_ini": t + antes, "dur_voz": dur_voz, "fuente": _fuente_corta(g, e)}


def bloques_largo(g, sr, canal):
    bloques, t = [], 0.0
    for e in g.get("gancho") or []:
        b = _bloque_escena(g, e, None, sr, t)
        bloques.append(b)
        t = b["fin"]
    bloques.append({"tipo": "sting", "ini": t, "fin": t + STING, "cap": None})
    t += STING
    for c, cap in enumerate(g["capitulos"]):
        bloques.append({"tipo": "capitulo", "ini": t, "fin": t + TARJETA_CAP, "cap": c})
        t += TARJETA_CAP
        for e in cap["escenas"]:
            b = _bloque_escena(g, e, c, sr, t)
            bloques.append(b)
            t = b["fin"]
    for e in g.get("cierre") or []:
        b = _bloque_escena(g, e, None, sr, t)
        bloques.append(b)
        t = b["fin"]
    bloques.append({"tipo": "final", "ini": t, "fin": t + float(canal.get("pantalla_final", 12)), "cap": None})
    return bloques


def escenas_short(cap, sr, canal=None):
    """Las escenas que entran en el Short: el gancho y lo más fuerte del capítulo, no el capítulo entero.
    Si el guion marca escenas con «en_short: true», van esas. Si no, las primeras hasta llenar unos
    «short_segundos» de voz (40 por defecto; 0 = el capítulo entero, como antes)."""
    gancho = _lista(cap.get("gancho_short"))
    marcadas = [e for e in cap["escenas"] if e.get("en_short")]
    if marcadas:
        return gancho + marcadas
    tope = float((canal or {}).get("short_segundos", 40) or 0)
    if tope <= 0:
        return gancho + cap["escenas"]
    elegidas, total = [], sum(len(e["_audio"]) / sr for e in gancho)
    for e in cap["escenas"]:
        dur = len(e["_audio"]) / sr + ANTES_VOZ + DESPUES_VOZ
        if len(elegidas) >= 2 and total + dur > tope:
            break
        elegidas.append(e)
        total += dur
    return gancho + elegidas


def bloques_short(g, sr, c, canal=None):
    """Short de un capítulo: su gancho propio (si lo tiene) + sus mejores escenas + pantalla final."""
    bloques, t = [], 0.0
    cap = g["capitulos"][c]
    for k, e in enumerate(escenas_short(cap, sr, canal)):
        # La primera frase del Short arranca casi al instante: el gancho tiene que estar en los 2 primeros segundos
        b = _bloque_escena(g, e, c, sr, t, antes=0.05 if k == 0 else ANTES_VOZ)
        bloques.append(b)
        t = b["fin"]
    fin = {"tipo": "final_short", "ini": t, "fin": t + FINAL_SHORT, "cap": c}
    cta = cap.get("_cta")
    if cta is not None and cta.get("_audio") is not None:  # la voz lee la invitación al vídeo largo
        dur = len(cta["_audio"]) / sr
        fin.update(escena=cta, voz_ini=t + 0.25, dur_voz=dur, fin=t + max(FINAL_SHORT, 0.25 + dur + 0.6))
    bloques.append(fin)
    return bloques


# =====================================================================
#  Subtítulos
# =====================================================================

def trozos_subtitulos(bloques, max_palabras, max_letras):
    """[(inicio, fin, texto)] repartiendo cada frase por letras dentro de su voz."""
    trozos = []
    for b in bloques:
        if b["tipo"] != "escena" or b["dur_voz"] <= 0:
            continue
        palabras = str(b["escena"]["voz"]).split()
        grupos, actual = [], []
        for p in palabras:
            if actual and (len(actual) >= max_palabras or len(" ".join(actual + [p])) > max_letras):
                grupos.append(actual)
                actual = []
            actual.append(p)
            if p[-1] in ".:;?!":
                grupos.append(actual)
                actual = []
        if actual:
            grupos.append(actual)
        letras = sum(len(" ".join(x)) + 1 for x in grupos) or 1
        t = b["voz_ini"]
        for x in grupos:
            texto = " ".join(x)
            d = b["dur_voz"] * (len(texto) + 1) / letras
            trozos.append((t, t + d, texto))
            t += d
    return trozos


def trozos_palabras(bloques, sr, max_palabras=4, max_letras=24):
    """[(inicio, fin, texto, [(palabra, ini, fin)])]: grupos cortos con el momento de cada palabra."""
    import tiempos_palabras
    trozos = []
    for b in bloques:
        if b["tipo"] != "escena" or b["dur_voz"] <= 0:
            continue
        e = b["escena"]
        if "_palabras" not in e:
            e["_palabras"] = tiempos_palabras.de_frase(e["_audio"], sr, str(e["voz"]))
        palabras = [(w, b["voz_ini"] + a, b["voz_ini"] + z) for w, a, z in e["_palabras"]]
        grupo = []
        for w in palabras:
            if grupo and (len(grupo) >= max_palabras or len(" ".join(x[0] for x in grupo + [w])) > max_letras):
                trozos.append(grupo)
                grupo = []
            grupo.append(w)
            if w[0][-1] in ".:;?!":
                trozos.append(grupo)
                grupo = []
        if grupo:
            trozos.append(grupo)
    salida = []
    for i, grupo in enumerate(trozos):
        ini = grupo[0][1]
        fin = grupo[-1][2] + 0.25
        if i + 1 < len(trozos):
            fin = min(fin, trozos[i + 1][0][1])
        salida.append((ini, max(fin, ini + 0.2), " ".join(w for w, _, _ in grupo), grupo))
    return salida


def escribir_srt(trozos, ruta):
    def hora(s):
        ms = int(round(s * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    lineas = []
    for i, (a, b, txt, *_) in enumerate(trozos, 1):
        lineas += [str(i), f"{hora(a)} --> {hora(b)}", txt, ""]
    Path(ruta).write_text("\n".join(lineas), encoding="utf-8")


class Subtitulos:
    def __init__(self, trozos, geo, ctx):
        self.trozos, self.geo, self.ctx = trozos, geo, ctx
        self.f = ctx.f("txt_b", 60 if ctx.vertical else 42)
        self.cache = {}
        self.i = 0

    def capa_palabras(self, grupo, activa):
        """Grupo de palabras con la que está sonando resaltada (estilo karaoke)."""
        clave = (tuple(w for w, _, _ in grupo), activa)
        if clave not in self.cache:
            f = self.f
            esp = f.getlength(" ")
            texto = " ".join(w for w, _, _ in grupo)
            lineas = envolver(texto, f, self.geo["ancho_sub"] - 60)
            alto_l = int(f.size * 1.25)
            w = int(max(f.getlength(l) for l in lineas)) + 56
            h = alto_l * len(lineas) + 26
            capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(capa)
            d.rectangle((0, 0, w - 1, h - 1), fill=self.ctx.c("fondo", 215))
            k = 0
            for n, l in enumerate(lineas):
                x = (w - f.getlength(l)) / 2
                for palabra in l.split():
                    if k == activa:
                        pw = f.getlength(palabra)
                        d.rectangle((x - 8, 8 + n * alto_l, x + pw + 8, 8 + n * alto_l + alto_l + 2),
                                    fill=self.ctx.c("acento"))
                    d.text((x, 10 + n * alto_l), palabra, font=f, fill=self.ctx.c("texto"))
                    x += f.getlength(palabra) + esp
                    k += 1
            self.cache[clave] = capa
        return self.cache[clave]

    def capa(self, texto):
        if texto not in self.cache:
            lineas = envolver(texto, self.f, self.geo["ancho_sub"] - 60)
            alto_l = int(self.f.size * 1.25)
            w = int(max(self.f.getlength(l) for l in lineas)) + 56
            h = alto_l * len(lineas) + 26
            capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(capa)
            d.rectangle((0, 0, w - 1, h - 1), fill=self.ctx.c("fondo", 215))
            for k, l in enumerate(lineas):
                d.text(((w - self.f.getlength(l)) / 2, 10 + k * alto_l), l, font=self.f, fill=self.ctx.c("texto"))
            self.cache[texto] = capa
        return self.cache[texto]

    def dibujar(self, lienzo, t):
        while self.i < len(self.trozos) and self.trozos[self.i][1] <= t:
            self.i += 1
        if self.i < len(self.trozos):
            a, b, txt, *resto = self.trozos[self.i]
            if a <= t < b:
                if resto:
                    grupo = resto[0]
                    activa = max([k for k, (_, ini, _) in enumerate(grupo) if ini <= t] or [0])
                    pegar(lienzo, self.capa_palabras(grupo, activa), self.geo["W"] / 2, self.geo["y_sub"])
                else:
                    pegar(lienzo, self.capa(txt), self.geo["W"] / 2, self.geo["y_sub"])


# =====================================================================
#  Fondo, grano y pantallas fijas (cabecera, capítulo, final)
# =====================================================================

def fondo_base(ctx, semilla=0):
    W, H, tema = ctx.W, ctx.H, ctx.tema
    y = np.linspace(0, 1, H)[:, None, None]
    x = np.linspace(-1, 1, W)[None, :, None]
    c1, c2 = np.array(tema["fondo2"], np.float32), np.array(tema["fondo"], np.float32)
    col = np.broadcast_to(c1 * (1 - y) + c2 * y, (H, W, 3)).copy()
    col *= 1 - 0.2 * (x ** 2 + (y - 0.5) ** 2 * 1.4)
    col += _grano(W, H, 8, semilla)[..., None]
    return Image.fromarray(col.clip(0, 255).astype(np.uint8)).convert("RGBA")


class Grano:
    """Grano de película suave que cambia 6 veces por segundo (da textura sin inflar el archivo)."""

    def __init__(self, W, H, n=4, fuerza=9):
        self.capas = []
        for k in range(n):
            g = _grano(W, H, 1.0, 100 + k)
            a = (np.abs(g) * fuerza * 2).clip(0, 255).astype(np.uint8)
            claro = (g > 0)
            rgb = np.where(claro[..., None], 255, 0).astype(np.uint8)
            capa = Image.fromarray(np.dstack([np.broadcast_to(rgb, (H, W, 3)), a]), "RGBA")
            self.capas.append(capa)

    def en(self, t):
        return self.capas[int(t * 6) % len(self.capas)]


class Pantallas:
    """Cabecera del canal, tarjeta de capítulo y pantallas finales."""

    def __init__(self, ctx, canal, g):
        self.ctx, self.canal, self.g = ctx, canal, g
        self.W, self.H = ctx.W, ctx.H

    def sting(self, base, t, dur):
        ctx = self.ctx
        img = base.copy()
        d = ImageDraw.Draw(img)
        W, H = self.W, self.H
        f, lineas, tam = ctx.ajustar(nombre_propio(self.canal["marca"]),
                                     "tit", 150 if not ctx.vertical else 130, W - 2 * ctx.m, 3, 50)
        alto = tam * 1.05 * len(lineas)
        y0 = H / 2 - alto / 2 - 30
        salida = suave((t - (dur - 0.4)) / 0.4)
        t = t * 3.2 / max(dur, 0.1)  # la animación de entrada se adapta a lo que dure la cabecera
        for k, l in enumerate(lineas):
            a = suave((t - 0.15 - 0.15 * k) / 0.6)
            d.text((W / 2, y0 + k * tam * 1.05 + 30 * (1 - a)), l, font=f, fill=ctx.c("texto", int(255 * a)), anchor="ma")
        r = suave((t - 0.6) / 0.8)
        yb = d.textbbox((W / 2, y0 + (len(lineas) - 1) * tam * 1.05), lineas[-1], font=f, anchor="ma")[3] + 40
        d.rectangle((W / 2 - 160 * r, yb, W / 2 + 160 * r, yb + 6), fill=ctx.c("acento"))
        b = suave((t - 1.0) / 0.5)
        d.text((W / 2, yb + 40), str(self.canal.get("lema", "")).upper(), font=ctx.f("txt_b", 30),
               fill=ctx.c("acento2", int(255 * b)), anchor="ma")
        if salida > 0:
            img = Image.blend(img, base, salida)
        return img

    def capitulo(self, base, t, dur, c):
        ctx = self.ctx
        img = base.copy()
        d = ImageDraw.Draw(img)
        W, H = self.W, self.H
        a = suave(t / 0.5)
        num = f"{c + 1:02d}"
        fn = ctx.f("num", 420 if ctx.vertical else 400)
        if ctx.vertical:
            d.text((W / 2, H * 0.38 + 40 * (1 - a)), num, font=fn, fill=ctx.c("acento", int(255 * a)), anchor="mm")
            x0, ancho, y0 = ctx.m, W - 2 * ctx.m, H * 0.52
            centro = True
        else:
            d.text((W * 0.30 - 40 * (1 - a), H / 2), num, font=fn, fill=ctx.c("acento", int(255 * a)), anchor="rm")
            x0, ancho, y0 = W * 0.36, W * 0.54, None
            centro = False
            d.line((W * 0.33, H * 0.3, W * 0.33, H * 0.3 + H * 0.4 * suave((t - 0.1) / 0.6)), fill=ctx.c("linea"), width=3)
        f, lineas, tam = ctx.ajustar(str(self.g["capitulos"][c]["titulo"]), "tit", 104, ancho, 3, 44)
        alto = tam * 1.08 * len(lineas)
        if y0 is None:
            y0 = H / 2 - alto / 2 + 20
        b = suave((t - 0.25) / 0.5)
        kick = f"CAPÍTULO {c + 1}"
        fk = ctx.f("txt_b", 28)
        if centro:
            d.text((W / 2, y0 - 60), kick, font=fk, fill=ctx.c("acento2", int(255 * b)), anchor="ma")
        else:
            d.text((x0, y0 - 60), kick, font=fk, fill=ctx.c("acento2", int(255 * b)))
        for k, l in enumerate(lineas):
            q = suave((t - 0.3 - 0.1 * k) / 0.5)
            if centro:
                d.text((W / 2, y0 + k * tam * 1.08 + 20 * (1 - q)), l, font=f, fill=ctx.c("texto", int(255 * q)), anchor="ma")
            else:
                d.text((x0 + 30 * (1 - q), y0 + k * tam * 1.08), l, font=f, fill=ctx.c("texto", int(255 * q)))
        return img

    def final(self, base, t, dur):
        ctx = self.ctx
        img = base.copy()
        d = ImageDraw.Draw(img)
        W, H = self.W, self.H
        a = suave(t / 0.6)
        d.text((W / 2, H * 0.11 + 20 * (1 - a)), "Gracias por ver", font=ctx.f("tit", 88), fill=ctx.c("texto", int(255 * a)), anchor="ma")
        b = suave((t - 0.3) / 0.5)
        d.text((W / 2, H * 0.11 + 130), "FUENTES, DATOS Y CRÉDITOS EN LA DESCRIPCIÓN", font=ctx.f("txt_b", 28),
               fill=ctx.c("acento2", int(255 * b)), anchor="ma")
        q = suave((t - 0.6) / 0.6)
        for x in (W * 0.27, W * 0.73):  # huecos para los vídeos de la pantalla final de YouTube
            d.rectangle((x - 400, H * 0.40, x + 400, H * 0.40 + 450), outline=ctx.c("linea", int(255 * q)), width=3)
        d.text((W / 2, H - 70), self.canal["marca"], font=ctx.f("txt_b", 28), fill=ctx.c("suave", int(255 * a)), anchor="mm")
        return img

    def final_short(self, base, t, dur):
        ctx = self.ctx
        img = base.copy()
        d = ImageDraw.Draw(img)
        W, H = self.W, self.H
        a = rebote(min(1, t / 0.5))
        cap = self.g["capitulos"][self.c_final] if getattr(self, "c_final", None) is not None else {}
        frase = frase_cierre_short(cap, self.canal)
        f, lineas, tam = ctx.ajustar(frase, "tit", 104, W - 2 * ctx.m, 4, 50)
        y0 = H * 0.22
        for k, l in enumerate(lineas):
            d.text((W / 2, y0 + k * tam * 1.08), l, font=f, fill=ctx.c("texto", int(255 * min(1, a))), anchor="ma")
        yb = d.textbbox((W / 2, y0 + (len(lineas) - 1) * tam * 1.08), lineas[-1], font=f, anchor="ma")[3] + 46
        d.rectangle((W / 2 - 120, yb, W / 2 + 120, yb + 6), fill=ctx.c("acento"))
        d.text((W / 2, yb + 50), self.canal["marca"], font=ctx.f("txt_b", 36), fill=ctx.c("acento2", int(255 * min(1, a))), anchor="ma")
        return img


# =====================================================================
#  Audio
# =====================================================================

def _a_48k(x, sr):
    if sr == sonido.SR:
        return x.astype(np.float32)
    n = int(len(x) * sonido.SR / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def colocar_presentador(bloques, vertical=False):
    """Decide en qué bloques sale el presentador: b["pres"] = ((recorte, lado), junto_al_dibujo).

    Encima de un dibujo solo sale si ese lado del dibujo está despejado; si no, espera al siguiente
    gráfico (titular, cifra, mapa…) del mismo capítulo, donde nunca tapa nada.
    """
    pendiente = None
    for b in bloques:
        if b["tipo"] != "escena":
            if b["tipo"] == "capitulo":
                pendiente = None
            continue
        e = b["escena"]
        quien = e.get("_presentador")
        es_dibujo = (e.get("tipo") in ("ilustracion", "foto") or bool(e.get("imagen") or e.get("buscar_imagen"))
                     or bool(e.get("_clip")))
        junto = False
        if quien and es_dibujo:
            junto = (e.get("tipo") == "ilustracion" and e.get("diseno", "completa") == "completa"
                     and e.get("_img") is not None and not e.get("_clip") and not (vertical and e.get("recorrer"))
                     and personajes.lado_despejado(e["_img"], quien[1]))
            if not junto:
                print(f"   El presentador no cabe en «{str(e.get('voz'))[:45]}…»: sale en el siguiente gráfico")
                pendiente, quien = quien, None
        elif not quien and pendiente and not es_dibujo and e.get("tipo") != "presentador":
            quien = pendiente
        if quien:
            pendiente = None
        b["pres"] = (quien, junto) if quien else None


def mezclar_audio(bloques, sr, duracion, carpeta, canal=None):
    n = int(duracion * sonido.SR) + sonido.SR
    voz = np.zeros(n, np.float32)
    fx = np.zeros(n, np.float32)
    woosh = [sonido.whoosh(dur=0.5, semilla=k) * 0.4 for k in range(4)]

    def poner(pista, seg, s):
        a = int(seg * sonido.SR)
        b = min(n, a + len(s))
        if 0 <= a < n:
            pista[a:b] += s[: b - a]

    for i, b in enumerate(bloques):
        if b["tipo"] == "escena" or (b["tipo"] == "final_short" and b.get("escena")):
            poner(voz, b["voz_ini"], _a_48k(b["escena"]["_audio"], sr))
            if b["escena"].get("tipo") == "cifra":
                poner(fx, b["ini"] + 0.1, sonido.pop() * 0.5)
            if b.get("pres"):
                poner(fx, b["ini"] + 0.15, sonido.pop(frec=620, dur=0.1) * 0.35)
            efecto = str(b["escena"].get("sonido") or "").strip()
            if efecto and hasattr(sonido, efecto):
                poner(fx, b["ini"] + float(b["escena"].get("sonido_seg", 0.1) or 0.1), getattr(sonido, efecto)() * 0.7)
        if b["tipo"] in ("sting", "capitulo"):
            poner(fx, b["ini"], sonido.golpe() * 0.7)
        if i > 0:
            poner(fx, max(0, b["ini"] - 0.2), woosh[i % 4])
    if bloques and bloques[-1]["tipo"] == "final_short":
        poner(fx, 0.0, sonido.golpe() * 0.6)  # golpe al arrancar el Short: llama la atención desde el primer instante
    m = (canal or {}).get("musica") or {}
    musica = sonido.musica(n / sonido.SR, str(m.get("estilo") or "datos"), bpm=int(m.get("bpm") or 80))[:n]
    if len(musica) < n:  # por redondeo puede quedarse una muestra corta
        musica = np.pad(musica, (0, n - len(musica)))
    v = np.abs(voz)
    ventana = int(0.4 * sonido.SR)
    cs = np.cumsum(np.concatenate([[0.0], v]))
    env = (cs[ventana:] - cs[:-ventana]) / ventana
    env = np.concatenate([env, np.full(len(v) - len(env), env[-1] if len(env) else 0)])
    env = env / (env.max() + 1e-9)
    musica = musica * 0.28 * (1 - 0.7 * np.clip(env * 4, 0, 1))
    mezcla = (voz + fx * 0.5 + musica)[: int(duracion * sonido.SR)]
    mezcla = mezcla / max(1.0, float(np.abs(mezcla).max()) / 0.95)
    bruto, final = carpeta / "mezcla.wav", carpeta / "mezcla_norm.wav"
    sf.write(bruto, mezcla.astype(np.float32), sonido.SR)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(bruto), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ar", "48000", "-ac", "2", str(final)], check=True)
    return final


# =====================================================================
#  Montaje
# =====================================================================

def montar(g, canal, bloques, sr, geo, salida, subtitulos=False):
    """Monta un vídeo (largo o Short) a partir de sus bloques."""
    from pexels import buscar_clip

    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    carpeta = Path(tempfile.mkdtemp())
    W, H = geo["W"], geo["H"]
    ctx = Contexto(W, H, canal["tema"], canal["fuentes"], semilla=g["_nombre"])
    vertical = ctx.vertical
    duracion = bloques[-1]["fin"]
    n_frames = int(math.ceil(duracion * FPS))
    colocar_presentador(bloques, vertical)
    audio = mezclar_audio(bloques, sr, duracion, carpeta, canal)
    es_short = bloques[-1]["tipo"] == "final_short"

    base = fondo_base(ctx, semilla=len(g["titulo"]))
    grano = Grano(W, H)
    pantallas = Pantallas(ctx, canal, g)
    trozos = trozos_subtitulos(bloques, 5 if vertical else 9, 30 if vertical else 60)
    if subtitulos and es_short and canal.get("subtitulos_palabra", True):
        try:
            trozos = trozos_palabras(bloques, sr)
        except Exception as e:  # sin reconocedor de voz: subtítulos por frases, como antes
            print(f"::warning::Subtítulos palabra a palabra no disponibles ({type(e).__name__}): van por frases")
    subs = Subtitulos(trozos, geo, ctx) if subtitulos else None
    pantallas.c_final = bloques[-1]["cap"] if es_short else None

    marca_f = ctx.f("txt_b", 34 if vertical else 30)
    caps_cache, fuente_cache = {}, {}
    f_fuente = ctx.f("txt", 24 if vertical else 21)

    def etiqueta_cap(c):
        if c not in caps_cache:
            if vertical:
                f, lineas, tam = ctx.ajustar(str(g["capitulos"][c]["titulo"]), "tit", 58, W - 2 * ctx.m, 2, 34)
                capa = Image.new("RGBA", (W, int(tam * 1.15 * len(lineas)) + 20), (0, 0, 0, 0))
                dd = ImageDraw.Draw(capa)
                for k, l in enumerate(lineas):
                    dd.text((W / 2, k * tam * 1.15), l, font=f, fill=ctx.c("acento2"), anchor="ma")
            else:
                texto = f"{c + 1:02d} · {str(g['capitulos'][c]['titulo']).upper()}"
                f = ctx.f("txt", 26)
                capa = Image.new("RGBA", (int(f.getlength(texto)) + 4, 42), (0, 0, 0, 0))
                ImageDraw.Draw(capa).text((0, 4), texto, font=f, fill=ctx.c("suave"))
            caps_cache[c] = capa
        return caps_cache[c]

    def etiqueta_fuente(txt):
        if txt not in fuente_cache:
            lineas = envolver(txt, f_fuente, W - 2 * ctx.m)
            capa = Image.new("RGBA", (W, int(f_fuente.size * 1.3 * len(lineas)) + 8), (0, 0, 0, 0))
            dd = ImageDraw.Draw(capa)
            for k, l in enumerate(lineas):
                if vertical:
                    dd.text((W / 2, k * f_fuente.size * 1.3), l, font=f_fuente, fill=ctx.c("suave", 220), anchor="ma")
                else:
                    dd.text((72, k * f_fuente.size * 1.3), l, font=f_fuente, fill=ctx.c("suave", 220))
            fuente_cache[txt] = capa
        return fuente_cache[txt]

    inicios_cap = [b["ini"] for b in bloques if b["tipo"] == "capitulo"]

    ffmpeg = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", str(audio),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-t", f"{n_frames / FPS:.3f}", "-movflags", "+faststart", str(salida)],
        stdin=subprocess.PIPE,
    )

    bi, pieza, anterior, ultimo, capa_pres, apartar = -1, None, None, None, None, None
    clips_usados = []
    inicio = time.time()
    for nf in range(n_frames):
        t = nf / FPS
        while bi + 1 < len(bloques) and t >= bloques[bi + 1]["ini"]:
            bi += 1
            if pieza:
                pieza.cerrar()
            pieza = None
            anterior = ultimo
            b = bloques[bi]
            if b["tipo"] == "escena":
                e = b["escena"]
                clip = None
                if e.get("tipo") == "archivo" and e.get("buscar") and not e.get("_clip"):
                    clip = buscar_clip(str(e["buscar"]), semilla=f"{g['_nombre']}-{bi}", minimo_seg=4,
                                       orientacion="portrait" if vertical else "landscape")
                    if clip:
                        clips_usados.append(clip)
                ctx.semilla = f"{g['_nombre']}-{bi}"
                quien, junto = b.get("pres") or (None, False)
                e["_hueco"] = quien[1] if junto else None
                if e.get("_clip"):
                    pieza = ClipPropio(e, ctx, b["fin"] - b["ini"], clips.elegir(e["_clip"], vertical), e["_img"],
                                       e.get("_credito", ""))
                else:
                    pieza = crear_pieza(e, ctx, b["fin"] - b["ini"], imagen=e.get("_img"), credito=e.get("_credito", ""),
                                        clip=clip)
                capa_pres = None
                apartar = None
                if quien:
                    rec, lado = quien
                    capa_pres = personajes.CapaPresentador(rec, W, H, vertical, lado=lado,
                                                           grande=e.get("tipo") == "presentador", audio=e.get("_audio"),
                                                           sr=sr, fps=FPS, voz_ini=b["voz_ini"] - b["ini"],
                                                           junto_al_dibujo=junto)
                    # En el vídeo horizontal, los gráficos (titulares, cifras, mapas…) se encogen y se apartan
                    if not junto and not vertical and e.get("tipo") not in ("presentador", "foto", "ilustracion"):
                        apartar = lado
            elif b["tipo"] == "final_short" and g.get("_presentador_final") is not None:
                apartar = None
                capa_pres = personajes.CapaPresentador(g["_presentador_final"], W, H, vertical, grande=False)
                capa_pres.x = (W - capa_pres.img.width) // 2
                capa_pres.base_y = int(H * 0.93)
            else:
                capa_pres, apartar = None, None
        b = bloques[bi]
        tl, dur = t - b["ini"], b["fin"] - b["ini"]

        if b["tipo"] == "sting":
            lienzo = pantallas.sting(base, tl, dur)
        elif b["tipo"] == "capitulo":
            lienzo = pantallas.capitulo(base, tl, dur, b["cap"])
        elif b["tipo"] == "final":
            lienzo = pantallas.final(base, tl, dur)
        elif b["tipo"] == "final_short":
            lienzo = pantallas.final_short(base, tl, dur)
        else:
            # En el Short, la primera escena sale ya montada: nada de esperar a que entre el texto
            capa = pieza.cuadro(tl + (pieza.fin_animacion() if es_short and bi == 0 else 0))
            if apartar:
                peque = capa.resize((int(W * 0.76), int(H * 0.76)), Image.BILINEAR)
                capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                capa.alpha_composite(peque, (int(W * 0.03) if apartar == "derecha" else int(W * 0.21), int(H * 0.12)))
            if pieza.opaca and not apartar:
                lienzo = capa.copy()
            else:
                lienzo = base.copy()
                lienzo.alpha_composite(capa)
            if b["fuente"]:
                capa_f = etiqueta_fuente(b["fuente"])
                lienzo.alpha_composite(capa_f, (0, int((H - 120 if vertical else H - 46) - capa_f.height / 2)))

        if capa_pres is not None:
            capa_pres.dibujar(lienzo, tl)

        # Cabecera fija: marca y capítulo
        d = ImageDraw.Draw(lienzo)
        if b["tipo"] not in ("sting", "final", "final_short"):
            if vertical:
                tw = marca_f.getlength(canal["marca"])
                d.rectangle((W / 2 - tw / 2 - 28, 104, W / 2 - tw / 2 - 14, 136), fill=ctx.c("acento"))
                d.text((W / 2 + 0, 120), canal["marca"], font=marca_f, fill=ctx.c("texto"), anchor="mm")
                if b.get("cap") is not None and b["tipo"] != "capitulo":
                    lienzo.alpha_composite(etiqueta_cap(b["cap"]), (0, 186))
            else:
                d.rectangle((72, 56, 86, 88), fill=ctx.c("acento"))
                d.text((104, 72), canal["marca"], font=marca_f, fill=ctx.c("texto"), anchor="lm")
                if b.get("cap") is not None and b["tipo"] != "capitulo":
                    capa_c = etiqueta_cap(b["cap"])
                    lienzo.alpha_composite(capa_c, (W - 72 - capa_c.width, 52))
        if subs:
            subs.dibujar(lienzo, t)

        # Barra de progreso (en el largo, con las marcas de los capítulos)
        if vertical:
            d.rectangle((0, 0, int(W * t / duracion), 8), fill=ctx.c("acento"))
        else:
            d.rectangle((0, H - 5, W, H), fill=ctx.c("panel"))
            d.rectangle((0, H - 5, int(W * t / duracion), H), fill=ctx.c("acento"))
            for x in inicios_cap:
                xx = int(W * x / duracion)
                d.rectangle((xx - 2, H - 5, xx + 2, H), fill=ctx.c("fondo"))

        # Fundido corto con la escena anterior
        if anterior is not None and tl < FUNDIDO and bi > 0:
            lienzo = Image.blend(anterior, lienzo, suave(tl / FUNDIDO))
        ultimo = lienzo
        salida_img = lienzo.copy()
        salida_img.alpha_composite(grano.en(t))
        ffmpeg.stdin.write(salida_img.convert("RGB").tobytes())
        if nf % (FPS * 30) == 0:
            print(f"  {salida.name}: {t:.0f}/{duracion:.0f} s de vídeo ({time.time() - inicio:.0f} s montando)")

    if pieza:
        pieza.cerrar()
    ffmpeg.stdin.close()
    if ffmpeg.wait() != 0:
        raise SystemExit("::error::ffmpeg no pudo montar el vídeo")
    print(f"Vídeo listo: {salida} ({duracion:.1f} s) en {time.time() - inicio:.0f} s")
    return {"duracion": duracion, "trozos": trozos, "clips": clips_usados}


# =====================================================================
#  Textos de publicación, miniatura y copia ligera
# =====================================================================

def minutos(s):
    s = int(s)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def descripcion(g, bloques, clips):
    lineas = [str(g["titulo"]), ""]
    if g.get("descripcion"):
        lineas += [str(g["descripcion"]).strip(), ""]
    lineas.append("Capítulos:")
    caps = [b for b in bloques if b["tipo"] == "capitulo"]
    hay_intro = caps and caps[0]["ini"] >= 10
    if hay_intro:
        lineas.append("0:00 Introducción")
    for k, b in enumerate(caps):
        t = 0 if (k == 0 and not hay_intro) else b["ini"]
        lineas.append(f"{minutos(t)} {g['capitulos'][b['cap']]['titulo']}")
    lineas.append("")
    if g["_fuentes"]:
        lineas.append("Fuentes:")
        for f in g["_fuentes"].values():
            linea = f"[{f['id']}] {f.get('cita') or f.get('corta')}"
            if f.get("url"):
                linea += f" — {f['url']}"
            lineas.append(linea)
        lineas.append("")
    creditos = creditos_imagenes(g)
    if creditos:
        lineas.append("Imágenes:")
        lineas += creditos
        lineas.append("")
    if any((e.get("tipo") == "ilustracion" or e.get("_clip")) and e.get("_img") is not None for e, _ in todas_las_escenas(g)):
        lineas.append("Las ilustraciones son recreaciones generadas con inteligencia artificial, no imágenes de la época.")
    if clips:
        lineas.append("Clips de archivo de Pixabay / Pexels (licencia libre).")
    lineas.append("Gráficos, mapas (datos de Natural Earth) y música: originales del canal.")
    lineas.append("")
    if g.get("hashtags"):
        lineas.append(str(g["hashtags"]))
    return "\n".join(lineas)


def _primera_imagen(g, m):
    if m.get("_img") is not None:
        return m["_img"]
    for e, _ in todas_las_escenas(g):
        if e.get("_img") is not None:
            return e["_img"]
    return None


def miniatura_cartel(g, canal, ruta, mi):
    """Miniatura a toda imagen (el dibujo entero) con el título enorme arriba: amarillo con borde negro."""
    img = recortar_a(mi["_cartel"].convert("RGBA"), 1280, 720, (0.5, 0.5))
    d = ImageDraw.Draw(img)
    texto = str(mi.get("texto") or g["titulo"]).upper()
    resaltar = {p.strip(".,:;¿?¡!«»").lower() for p in str(mi.get("resaltar") or "").upper().split()}
    color = tuple(canal.get("miniatura_texto") or (255, 222, 0)) + (255,)
    ruta_f = str(RAIZ / "fuentes" / str(canal.get("fuente_miniatura") or "Anton.ttf"))
    # La letra más grande que quepa: en una línea si se puede, si no en dos
    for lineas_max, tam in [(1, t) for t in range(150, 104, -6)] + [(2, t) for t in range(132, 60, -6)]:
        f = ImageFont.truetype(ruta_f, tam)
        lineas = envolver(texto, f, 1180)
        if len(lineas) <= lineas_max and all(f.getlength(l) <= 1180 for l in lineas):
            break
    borde = max(6, int(tam * 0.085))
    y = 24
    for l in lineas:
        x = (1280 - f.getlength(l)) / 2
        for p in l.split():
            col = (255, 255, 255, 255) if p.strip(".,:;¿?¡!«»").lower() in resaltar else color
            d.text((x + 6, y + 8), p, font=f, fill=(0, 0, 0, 160), stroke_width=borde, stroke_fill=(0, 0, 0, 160))
            d.text((x, y), p, font=f, fill=col, stroke_width=borde, stroke_fill=(0, 0, 0, 255))
            x += f.getlength(p + " ")
        y += tam * 1.06
    if mi.get("cifra"):  # cifra en una etiqueta roja, abajo, en el lado contrario al monigote
        fc = ImageFont.truetype(ruta_f, 84)
        c = str(mi["cifra"])
        w = fc.getlength(c) + 44
        x0 = 40 if str(mi.get("lado") or "").lower().startswith("der") else 1280 - 150 - w  # deja libre la duración
        d.rectangle((x0, 560, x0 + w, 680), fill=(206, 32, 41, 255), outline=(0, 0, 0, 255), width=6)
        d.text((x0 + w / 2, 620), c, font=fc, fill=(255, 255, 255, 255), anchor="mm")
    img.convert("RGB").save(ruta)


def portada_short(g, canal, cap, ruta):
    """Portada vertical 1080x1920 de un Short (gratis): su primer dibujo a toda pantalla y el título enorme
    en amarillo con borde negro, como las miniaturas del vídeo largo."""
    escenas = _lista(cap.get("gancho_short")) + cap["escenas"]
    foto = next((e["_img"] for e in escenas if e.get("tipo") == "ilustracion" and e.get("_img") is not None), None)
    if foto is None:
        foto = next((e["_img"] for e in escenas if e.get("_img") is not None), None)
    if foto is None:
        return False
    W, H = 1080, 1920
    img = recortar_a(foto.convert("RGBA"), W, H, (0.5, 0.5))
    # Un poco más oscuro arriba para que el título destaque
    a = np.clip((0.55 - np.linspace(0, 1, H)) / 0.55, 0, 1) ** 1.5 * 150
    velo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    velo.putalpha(Image.fromarray(np.broadcast_to(a[:, None], (H, W)).astype(np.uint8)))
    img.alpha_composite(velo)
    d = ImageDraw.Draw(img)
    texto = str(cap.get("titulo_short") or cap["titulo"]).upper()
    color = tuple(canal.get("miniatura_texto") or (255, 222, 0)) + (255,)
    ruta_f = str(RAIZ / "fuentes" / str(canal.get("fuente_miniatura") or "Anton.ttf"))
    for tam in range(190, 70, -6):  # la letra más grande que quepa en 4 líneas
        f = ImageFont.truetype(ruta_f, tam)
        lineas = envolver(texto, f, W - 120)
        if len(lineas) <= 4 and all(f.getlength(l) <= W - 120 for l in lineas):
            break
    borde = max(6, int(tam * 0.085))
    y = 300  # por debajo de la zona que tapan los botones de arriba en el móvil
    for l in lineas:
        x = (W - f.getlength(l)) / 2
        d.text((x + 7, y + 9), l, font=f, fill=(0, 0, 0, 160), stroke_width=borde, stroke_fill=(0, 0, 0, 160))
        d.text((x, y), l, font=f, fill=color, stroke_width=borde, stroke_fill=(0, 0, 0, 255))
        y += tam * 1.06
    img.convert("RGB").save(ruta)
    return True


def miniatura(g, canal, ruta, mi=None):
    """Una miniatura 1280x720. «mi» es una de las variantes (texto, resaltar, cifra, imagen, lado)."""
    mi = mi if mi is not None else variantes_miniatura(g)[0]
    if mi.get("_cartel") is not None:
        return miniatura_cartel(g, canal, ruta, mi)
    ctx = Contexto(1280, 720, canal["tema"], canal["fuentes"])
    img = fondo_base(ctx, semilla=3)
    foto = _primera_imagen(g, mi)
    izquierda = str(mi.get("lado") or "").lower().startswith("izq")  # foto a la izquierda y texto a la derecha
    x_txt = 560 if (izquierda and foto is not None) else 56
    if foto is not None:
        tratada = foto.convert("RGBA") if canal.get("miniatura_color") else duotono(foto, canal["tema"], contraste=1.3, grano=10)
        f = recortar_a(tratada, 760, 720, (0.5, 0.3))
        m = np.ones((720, 760), np.float32)
        r = np.linspace(0, 1, 340) ** 1.4
        if izquierda:
            m[:, -340:] *= r[::-1][None, :]
        else:
            m[:, :340] *= r[None, :]
        f.putalpha(Image.fromarray((m * 255).astype(np.uint8)))
        img.alpha_composite(f, (0 if izquierda else 520, 0))
    d = ImageDraw.Draw(img)
    texto = str(mi.get("texto") or g["titulo"])
    resaltar = {p.strip(".,:;¿?¡!").lower() for p in str(mi.get("resaltar") or "").split()}
    f, lineas, tam = ctx.ajustar(texto, "tit", 120, 700 if foto is not None else 1100, 3, 50)
    alto_l = tam * 1.02
    y0 = 360 - alto_l * len(lineas) / 2 - (30 if mi.get("cifra") else 0)
    for k, l in enumerate(lineas):
        x = x_txt
        for p in l.split():
            col = ctx.c("acento2") if p.strip(".,:;¿?¡!").lower() in resaltar else ctx.c("texto")
            d.text((x, y0 + k * alto_l), p, font=f, fill=col, stroke_width=3, stroke_fill=ctx.c("fondo"))
            x += f.getlength(p + " ")
    if mi.get("cifra"):
        fc = ctx.f("num", 110)
        yc = y0 + len(lineas) * alto_l + 10
        d.rectangle((x_txt, yc, x_txt + fc.getlength(str(mi["cifra"])) + 40, yc + 130), fill=ctx.c("acento"))
        d.text((x_txt + 20, yc + 65), str(mi["cifra"]), font=fc, fill=ctx.c("cifra_texto" if "cifra_texto" in ctx.tema else "texto"), anchor="lm")
    d.rectangle((x_txt, 50, x_txt + 10, 72), fill=ctx.c("acento"))
    d.text((x_txt + 24, 61), canal["marca"], font=ctx.f("txt_b", 22), fill=ctx.c("texto"), anchor="lm")
    img.convert("RGB").save(ruta)


def miniaturas_y_titulos(g, canal, nombre):
    """Las miniaturas (1, 2 o 3) y el archivo con los títulos para la prueba A/B de YouTube."""
    variantes = variantes_miniatura(g)
    for k, mi in enumerate(variantes, 1):
        miniatura(g, canal, SALIDA / f"{nombre}_miniatura_{k}.png", mi)
    ts = titulos(g)
    lineas = ["TÍTULOS PARA PROBAR", ""]
    lineas += [f"{k}. {t}   ({len(t)} letras)" for k, t in enumerate(ts, 1)]
    lineas += ["", f"Miniaturas: {len(variantes)} (los archivos _miniatura_1, _2 y _3)", ""]
    if len(ts) > 1 or len(variantes) > 1:
        lineas += [
            "CÓMO PONER LA PRUEBA EN YOUTUBE (desde el ordenador):",
            "1. Sube el vídeo con el título 1 y la miniatura 1, y hazlo público.",
            "2. YouTube Studio → Contenido → el vídeo → Detalles.",
            "3. Junto al título o a la miniatura, pulsa «Prueba A/B» (Probar y comparar).",
            "4. Añade los otros títulos y miniaturas, y guarda.",
            "YouTube los enseña por igual durante hasta 2 semanas y deja el que más tiempo de visualización consigue.",
            "Necesita tener activadas las funciones avanzadas del canal (verificación con el teléfono).",
            "No funciona en Shorts ni en vídeos privados o para mayores de 18.",
        ]
    (SALIDA / f"{nombre}_titulos.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def copia_ligera(entrada, salida, duracion, max_mb=45, escala="1280:720"):
    """Copia que cabe en Telegram (límite de 50 MB para bots)."""
    if Path(entrada).stat().st_size < max_mb * 1024 * 1024:  # ya cabe: se manda tal cual
        import shutil
        shutil.copyfile(entrada, salida)
        return True
    total = max_mb * 8192 / max(duracion, 1)
    video = int(total - 96)
    if video < 180:
        print("::warning::El vídeo es demasiado largo para mandarlo por Telegram: descárgalo de GitHub (Artifacts)")
        return False
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(entrada), "-vf", f"scale={escala}",
                    "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{video}k", "-maxrate", f"{int(video * 1.4)}k",
                    "-bufsize", f"{video * 2}k", "-c:a", "aac", "-b:a", "80k", "-movflags", "+faststart", str(salida)],
                   check=True)
    mb = Path(salida).stat().st_size / 1024 / 1024
    print(f"Copia ligera: {salida} ({mb:.1f} MB)")
    return mb < 49


# =====================================================================
#  Principal
# =====================================================================

def main():
    nombre = (os.environ.get("GUION") or "ejemplo").strip()
    que = (os.environ.get("QUE") or "todo").strip()
    g = cargar_guion(nombre)
    if g.get("publicado") and que not in ("miniaturas", "clips") and (os.environ.get("REMONTAR") or "").strip() != "1":
        raise SystemExit(
            f"::error::El guion «{nombre}» tiene «publicado: true»: ese vídeo ya está en YouTube y no se vuelve a montar "
            "(evita gastar en imágenes y voz por error). Si de verdad quieres rehacerlo, lanza el robot otra vez "
            "marcando «Volver a montar un vídeo ya publicado».")
    if que != "miniaturas" and not g.get("publicado") and not nombre.startswith(("prueba", "ejemplo")):
        revisar_arco(g)  # antes de gastar nada; las pruebas y los vídeos ya publicados no la pasan
    canal = cargar_canal(str(g.get("canal") or "historia").strip())
    print(f"Canal: {canal['marca']}")
    SALIDA.mkdir(exist_ok=True)
    inicio = time.time()
    if que == "clips":
        return lista_de_clips(g, canal)
    asignar_clips(g, canal, que)
    if que == "miniaturas":  # solo miniaturas y títulos: sin voz y sin montar vídeo (casi gratis)
        preparar_miniaturas(g, canal)
        if any(m.get("_img") is None and m.get("_cartel") is None for m in variantes_miniatura(g)):
            preparar_primera_imagen(g, canal)
        miniaturas_y_titulos(g, canal, nombre)
        print(f"Miniaturas y títulos listos en {(time.time() - inicio) / 60:.1f} minutos")
        return
    preparar_imagenes(g, canal)
    sr = generar_voces(g, canal)

    if que in ("todo", "largo"):
        bloques = bloques_largo(g, sr, canal)
        print(f"Vídeo largo: {len(bloques)} bloques, {bloques[-1]['fin'] / 60:.1f} minutos")
        r = montar(g, canal, bloques, sr, HORIZONTAL, SALIDA / f"{nombre}_largo.mp4",
                   subtitulos=bool(canal.get("subtitulos_largo")))
        escribir_srt(r["trozos"], SALIDA / f"{nombre}_largo.srt")
        (SALIDA / f"{nombre}_descripcion.txt").write_text(descripcion(g, bloques, r["clips"]), encoding="utf-8")
        miniaturas_y_titulos(g, canal, nombre)
        copia_ligera(SALIDA / f"{nombre}_largo.mp4", SALIDA / f"{nombre}_largo_movil.mp4", r["duracion"])

    if que in ("todo", "shorts"):
        elegidos = capitulos_elegidos()
        for c, cap in enumerate(g["capitulos"]):
            if not cap.get("short", True) or (elegidos and c + 1 not in elegidos):
                continue
            bloques = bloques_short(g, sr, c, canal)
            base = SALIDA / f"{nombre}_short_{c + 1:02d}"
            r = montar(g, canal, bloques, sr, VERTICAL, base.with_suffix(".mp4"),
                       subtitulos=bool(canal.get("subtitulos_shorts", True)))
            dur = r["duracion"]
            portada_short(g, canal, cap, base.parent / f"{base.name}_portada.png")
            # Copia que cabe en Telegram (los bots no pueden mandar más de 50 MB); el original queda en Artifacts
            copia_ligera(base.with_suffix(".mp4"), base.parent / f"{base.name}_movil.mp4", dur, escala="1080:1920")
            notas = ["✅ Más de 1 minuto: vale para el programa de pagos de TikTok" if dur > 61
                     else "⚠️ Menos de 1 minuto: TikTok no lo paga (alarga el capítulo si quieres cobrar allí)",
                     "✅ Vale para YouTube Shorts (hasta 3 minutos)" if dur <= 180
                     else "⚠️ Pasa de 3 minutos: YouTube no lo trataría como Short"]
            titulo = str(cap.get("titulo_short") or cap["titulo"])
            notas.append("👉 Al subirlo a YouTube, en «Vídeo relacionado» elige el vídeo largo: así el Short le manda visitas")
            texto = f"{titulo}\n\nLa historia completa, en el canal.\n\n{g.get('hashtags', '')}\n\n— Dura {dur:.0f} s\n" + "\n".join(notas)
            base.with_suffix(".txt").write_text(texto, encoding="utf-8")
    print(f"Todo listo en {(time.time() - inicio) / 60:.1f} minutos")


if __name__ == "__main__":
    main()
