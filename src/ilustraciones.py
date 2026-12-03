"""El dibujo chico debajo de la frase: una ilustración minimalista por frase,
generada con IA y guardada en disco para no volver a pagarla.

Por qué con semilla NO alcanza (al contrario que el papel o el subrayado a
mano): un modelo de imágenes no es una función pura de un número, así que la
única forma de que «el flyer que se aprueba y el que se publica sean el mismo
archivo» es generarla UNA vez y guardarla. De ahí que todo este módulo gire
alrededor de la caché y no de la llamada: `ilustracion_de` primero mira el
disco, y solo pide una nueva si no hay nada guardado con ese nombre.

Es por frase y no por capítulo -244 llamadas en vez de 29- porque así lo
pidió el usuario, visto el costo: unos $5 a $10 en total, pagados una sola
vez por frase.
"""
from __future__ import annotations

import base64
import io
import os
from pathlib import Path
from typing import Callable, Optional

from PIL import Image, ImageChops

from .frases import Frase, Tema

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "ilustraciones"

API = "https://api.openai.com/v1/images/generations"
MODELO = "gpt-image-2"
# "medium" y no "high": es un dibujo chico y decorativo, no la pieza central
# del flyer -eso lo sigue siendo la frase-. A tamaño chico la diferencia con
# "high" no se nota y "high" cuesta entre 4 y 15 veces más por imagen.
CALIDAD = "medium"
TAMANO = "1536x1024"

# La escena cambia con la frase. La paleta y la composición se mantienen
# para que las ilustraciones de Josdelcarpio formen una serie.
#
# SIEMPRE una o dos personas, nunca un objeto solo (un banco vacío, una
# puerta): lo pidió el usuario el 2026-11-30, con la misma foto de
# referencia del principio (una pareja sentada) para aclarar que ese es el
# tipo de escena que quiere. `fam-04.png`, la primera que salió (antes de
# este pedido, una puerta con huellas), queda así: la frase ya se publicó y
# el banco no repite ninguna.
#
# `gpt-image-2` no tiene `background: "transparent"` -eso era de `gpt-image-1`,
# retirado el 2026-10-23, y pedirlo hace que la API conteste 400-: se verificó
# en el servidor, con el turno real de las 16h del 2026-11-28, que publicó la
# frase pero sin el dibujo por este motivo. En su lugar se pide un fondo BLANCO
# PURO y se recorta a transparencia después, en `_recortar_blanco`: SOLO lo
# blanco se vuelve transparente, así que cualquier otra cosa que el modelo
# pinte alrededor de la gente -un halo, un color de fondo, una mancha
# ambiental- queda pegada para siempre y nunca se puede sacar.
#
# Por eso la versión anterior (2026-11-30, "a few grounded details such as a
# bench or leaves where appropriate") se sacó el 2026-12-03: la referencia
# del usuario (la pareja sentada) no tiene NADA detrás, ni un color ni una
# forma, solo la gente flotando en el papel del flyer. Pedir "detalles
# ambientados" terminaba pintando un halo oliva/ocre detrás de la escena -se
# vio en el flyer real de per-04, publicado el 2026-12-02- que `_recortar_blanco`
# no podía quitar por no ser blanco, y quedaba una mancha de color en vez del
# papel de la página.
ESTILO = (
    "A warm hand-painted editorial illustration of ONLY one or two simple "
    "human figures (people), with softly layered shapes, subtle print "
    "texture, and expressive natural gestures, in muted olive, terracotta, "
    "ochre, warm brown and oatmeal tones -never a plain object, place or "
    "symbol with no person in it, such as an empty bench or a door on its "
    "own-. The figures are isolated: nothing else is painted around or "
    "behind them -no background wash, no color halo, no vignette shape, no "
    "scenery, no ground, no floor line, no shadow cast outside the figures "
    "themselves-. Every part of the canvas that is not the figures "
    "themselves is plain, flat, pure white (#FFFFFF), so after the white is "
    "removed the people are left floating on their own, like a sticker, "
    "with nothing but empty space around them. Wide composition, the "
    "figures small and centered with generous white margins on every side. "
    "The subject should read at phone size. Keep all artwork inside the "
    "frame. No typography, letters, logos or panels."
)

# Por debajo de BLANCO_FONDO (en el canal más bajo de r,g,b) es el dibujo;
# por encima de BLANCO_SUJETO es el fondo que se pidió blanco; entre los dos,
# una rampa lineal para que el borde no quede dentado. Una ilustración que de
# verdad use "warm cream" como color propio pierde un poco de opacidad ahí,
# pero ese tono es casi el mismo que el papel del flyer, así que no se nota.
BLANCO_FONDO = 250
BLANCO_SUJETO = 225


def _recortar_blanco(crudo: bytes) -> bytes:
    """El PNG que mandó OpenAI (opaco, fondo blanco) con transparencia en vez
    de blanco, para poder pegarlo sin que se note el cuadrado."""
    img = Image.open(io.BytesIO(crudo)).convert("RGB")
    r, g, b = img.split()
    minimo = ImageChops.darker(ImageChops.darker(r, g), b)

    def _mapa(v):
        if v >= BLANCO_FONDO:
            return 0
        if v <= BLANCO_SUJETO:
            return 255
        return round(255 * (BLANCO_FONDO - v) / (BLANCO_FONDO - BLANCO_SUJETO))

    alfa = minimo.point(_mapa)
    rgba = img.convert("RGBA")
    rgba.putalpha(alfa)
    salida = io.BytesIO()
    rgba.save(salida, format="PNG")
    return salida.getvalue()


class IlustracionError(RuntimeError):
    pass


def _archivo(frase_id: str, cache: Optional[Path] = None) -> Path:
    return Path(cache or CACHE) / f"{frase_id}-vineta.png"


def guardada(frase_id: str, cache: Optional[Path] = None) -> Optional[Path]:
    """La ilustración ya generada de esa frase, o None si no hay ninguna.

    Un archivo de 0 bytes -el que deja una escritura cortada a mitad de
    camino- no cuenta como guardado: `_archivo` lo volvería a usar, y un PNG
    vacío no se pega en ningún lado.
    """
    archivo = _archivo(frase_id, cache)
    if archivo.exists() and archivo.stat().st_size > 0:
        return archivo
    return None


def _escena(frase: Frase, tema: Tema) -> str:
    """Lo único que cambia entre una ilustración y otra: de qué habla ESTA
    frase, no cómo se dibuja -eso es `ESTILO`, y es el mismo para las 243-.

    La frase, el capítulo y las palabras destacadas orientan la escena.

    SIEMPRE personas, nunca un objeto solo: lo pidió el usuario el
    2026-11-30, con la misma referencia del principio (una pareja sentada),
    así que a diferencia de una versión anterior de este párrafo -que dejaba
    "usar un objeto significativo cuando quede mejor"- esa puerta ya no es
    una opción.
    """
    pistas = ", ".join(frase.destacar) or tema.titulo
    return (
        "Illustrate the idea of this quote through an original human scene: "
        f"{frase.texto!r}. Chapter: {tema.titulo!r}. Emphasis: {pistas!r}. "
        "A couple may fit a relationship quote; otherwise use one person, "
        "or friends, whatever best fits the subject -but always one or two "
        "people, never a plain object or symbol on its own. Use distinct "
        "poses and settings for different quotes. Never draw the quote itself. "
        + ESTILO
    )


def _pedir(clave: str, cuerpo: dict) -> bytes:
    import requests
    try:
        r = requests.post(API, json=cuerpo, timeout=120,
                          headers={"Authorization": "Bearer %s" % clave})
    except requests.RequestException as e:
        raise IlustracionError("no se pudo llegar a OpenAI: %s" % e)
    if r.status_code != 200:
        raise IlustracionError("OpenAI contestó %d: %s" % (r.status_code, r.text[:300]))
    try:
        b64 = r.json()["data"][0]["b64_json"]
    except (KeyError, IndexError, ValueError) as e:
        raise IlustracionError("no entendí la respuesta de OpenAI: %s" % e)
    try:
        return base64.b64decode(b64)
    except (ValueError, TypeError) as e:
        raise IlustracionError("la imagen que mandó OpenAI no se pudo leer: %s" % e)


def ilustracion_de(frase: Frase, tema: Tema, cache: Optional[Path] = None,
                   pedir: Optional[Callable] = None) -> Path:
    """La ilustración de esa frase: la del disco si ya existe, o una nueva.

    Levanta `IlustracionError` si no hay clave o si OpenAI falla. Quien llama
    y no quiere perder un turno por eso usa `para()`, más abajo, que la
    atrapa.
    """
    ya = guardada(frase.id, cache)
    if ya is not None:
        return ya
    clave = os.environ.get("OPENAI_API_KEY")
    if not clave:
        raise IlustracionError("falta OPENAI_API_KEY en el .env")
    pedir = pedir or _pedir
    crudo = pedir(clave, {
        "model": MODELO,
        "prompt": _escena(frase, tema),
        "size": TAMANO,
        "quality": CALIDAD,
    })
    archivo = _archivo(frase.id, cache)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    tmp = archivo.with_suffix(".parcial")
    tmp.write_bytes(_recortar_blanco(crudo))
    tmp.replace(archivo)
    return archivo


def para(pagina, frase: Frase, tema: Tema, cache: Optional[Path] = None,
        pedir: Optional[Callable] = None) -> Optional[Path]:
    """La ilustración de este turno, o None si la página no las lleva o si
    algo falló al pedirla.

    Es la que usan `bot.py` y `publicar_turno.py`, y no `ilustracion_de`
    directo: un problema con OpenAI -la clave vencida, la API caída- no puede
    costar el turno. Publicar sin el dibujo chico es mucho mejor que no
    publicar nada, que es la misma razón por la que `historias.del_flyer`
    nunca levanta error.
    """
    if not getattr(pagina, "ilustraciones", False):
        return None
    try:
        return ilustracion_de(frase, tema, cache, pedir)
    except IlustracionError as e:
        print("No se pudo conseguir la ilustración de %s: %s" % (frase.id, e))
        return None
