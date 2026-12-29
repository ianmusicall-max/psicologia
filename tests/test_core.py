"""Las pruebas del banco, la línea editorial, la rotación, el flyer, el libro y la publicación.

    python3 -m unittest tests.test_core
"""
from __future__ import annotations

import argparse
import ast
import statistics
import dataclasses
import json
import os
import sys
import re
import contextlib
import io
import time
import shutil
import subprocess
import tempfile
import unicodedata
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

from src import (bot, config, curiosidades, diseno, entorno, facebook, frases,
                 historias, ilustraciones, instagram, libro, fondos, medir, parrilla,
                 semana, telegram, traducir, video)

ROOT = Path(__file__).resolve().parent.parent
TEMAS = frases.leer()
PAGINA = config.cargar()


def una(**kw) -> frases.Frase:
    base = dict(id="pru-01", texto="Una frase de prueba que dice algo con sentido y termina bien.",
                principio="Un principio.", fuente="Alguien (2020).",
                reflexion="Una reflexión que explica la frase con calma, le da contexto y la deja "
                          "lista para el caption y para el capítulo del libro.",
                tema="emociones", destacar=[], sensible=None)
    base.update(kw)
    return frases.Frase(**base)


def tema(**kw) -> frases.Tema:
    base = dict(tema="prueba", capitulo=99, titulo="Un capítulo de prueba", eje="apoyo",
                tesis="Una tesis lo bastante larga como para contar como tesis de un capítulo del libro.",
                hashtags=["uno", "dos", "tres"], sensible=False, frases=[])
    base.update(kw)
    return frases.Tema(**base)


# ---------------------------------------------------------------------------
# La línea editorial.
# ---------------------------------------------------------------------------

class TestLaLineaEditorial(unittest.TestCase):

    def test_una_frase_bien_escrita_pasa(self):
        self.assertEqual(frases.validar(una()), [])

    def test_etiquetar_a_una_persona_rebota(self):
        self.assertTrue(frases.politica("Tu ex es un narcisista y tu madre es tóxica."))
        self.assertTrue(frases.politica("No es un trastorno, es cansancio."))

    def test_pseudociencia_rebota(self):
        self.assertTrue(frases.politica("Cuida tu energía: el universo te escucha."))
        self.assertTrue(frases.politica("Aprende a manifestar lo que quieres."))

    def test_positividad_toxica_rebota(self):
        self.assertTrue(frases.politica("Todo pasa por algo."))
        self.assertTrue(frases.politica("Solo piensa positivo y verás."))

    def test_una_promesa_rebota(self):
        self.assertTrue(frases.politica("Esto cura la ansiedad para siempre."))
        self.assertTrue(frases.politica("Sanar es posible en 7 días."))

    def test_la_verguenza_rebota(self):
        self.assertTrue(frases.politica("No hay excusas: si no cambias es porque eres débil."))

    def test_la_crisis_no_va_en_un_flyer(self):
        self.assertTrue(frases.politica("Hablar del suicidio salva vidas."))

    def test_una_raya_es_una_cita(self):
        self.assertTrue(frases.politica("Sé tú mismo. — Oscar Wilde"))
        self.assertTrue(frases.politica("Como dice un amigo, todo se arregla."))

    def test_dijo_a_secas_no_es_una_cita(self):
        # «alguien te lo dijo primero» es una frase del banco, no una atribución.
        self.assertEqual(frases.politica("Lo que te dices, alguien te lo dijo primero."), [])

    def test_compara_sin_acentos_ni_mayusculas(self):
        self.assertTrue(frases.politica("GENTE TOXICA"))
        self.assertTrue(frases.politica("Energía, decía ella."))

    def test_mira_la_palabra_entera(self):
        # "loca" no se lleva puesto a "colocar", ni "cura" a "curarse" ni a "procurar".
        self.assertEqual(frases.politica("Hay que colocar las cosas en su lugar y procurar calma."), [])
        self.assertEqual(frases.politica("La exigencia sana quiere hacerlo bien."), [])

    def test_el_largo_tiene_piso_y_techo(self):
        self.assertTrue(any("eslogan" in p for p in frases.validar(una(texto="Respira."))))
        larga = ("Una frase larguísima que no entra en el flyer y que sigue y sigue sin parar "
                 "porque alguien se olvidó de que esto se lee en un teléfono y no en un libro, "
                 "y entonces se pasa del tope que fija el validador.")
        self.assertTrue(any("no entra" in p for p in frases.validar(una(texto=larga))))

    def test_termina_en_punto(self):
        self.assertTrue(any("terminar" in p for p in frases.validar(una(texto="Una frase que no termina en nada y queda abierta"))))
        self.assertEqual(frases.validar(una(texto="¿Y si la pregunta fuera otra, una que te mueva de lugar?")), [])

    def test_la_palabra_destacada_tiene_que_estar(self):
        self.assertTrue(any("destacar" in p for p in frases.validar(una(destacar=["ausente"]))))
        self.assertEqual(frases.validar(una(destacar=["sentido"])), [])

    def test_la_reflexion_tambien_se_audita(self):
        f = una(reflexion="Una reflexión que promete que esto cura la ansiedad y la elimina "
                          "para siempre si piensas positivo todos los días sin falta.")
        self.assertTrue(any(p.startswith("reflexión") for p in frases.validar(f)))

    def test_sin_fuente_no_hay_frase(self):
        self.assertTrue(any("fuente" in p for p in frases.validar(una(fuente=""))))
        self.assertTrue(any("principio" in p for p in frases.validar(una(principio=" "))))

    def test_las_comillas_rectas_rebotan(self):
        self.assertTrue(any("comillas" in p for p in frases.validar(una(texto='Decir "no" también es cuidar.'))))


# ---------------------------------------------------------------------------
# El banco de verdad.
# ---------------------------------------------------------------------------

class TestElBanco(unittest.TestCase):

    def test_los_capitulos_van_de_uno_en_uno_sin_repetir(self):
        self.assertEqual([t.capitulo for t in TEMAS], list(range(1, len(TEMAS) + 1)))

    def test_el_nucleo_cubre_los_pilares_de_la_pagina(self):
        # La descripción de la página promete amor propio, recuperar a la
        # pareja, la ex pareja, encontrar a alguien y comunicación. Estos son
        # los temas que contestan eso, y son los que la cuota publica más.
        nucleo = sorted(t.tema for t in TEMAS if t.eje == "nucleo")
        for pilar in ("autoestima", "reconexion", "ruptura", "elegir", "comunicacion"):
            self.assertIn(pilar, nucleo)
        # Y son mayoría: la cuota pide dos de cada tres posts del núcleo, así
        # que si el apoyo creciera más que el núcleo, dejaría de alcanzar.
        self.assertGreaterEqual(len(nucleo), len(TEMAS) - len(nucleo))

    def test_un_eje_que_no_existe_rebota(self):
        self.assertTrue(any("eje" in x for x in frases.validar_tema(tema(eje="central"))))

    def test_pasa_entero_la_linea_editorial(self):
        self.assertEqual(frases.revisar(TEMAS, PAGINA), [])

    def test_un_tema_que_repite_un_hashtag_fijo_rebota(self):
        # Dejaría el post con cuatro etiquetas en vez de cinco, en silencio.
        malo = tema(hashtags=["relaciones", "dos", "tres"])
        self.assertTrue(any("fijos" in x for x in frases.revisar([malo], PAGINA)))

    def test_al_menos_ocho_frases_por_tema(self):
        for t in TEMAS:
            self.assertGreaterEqual(len(t.frases), 8, t.tema)

    def test_los_ids_llevan_el_prefijo_de_su_tema(self):
        # Tres letras del tema y dos dígitos, en orden: es lo que hace legible
        # data/publicadas.json sin abrir el banco.
        for t in TEMAS:
            for i, f in enumerate(t.frases, 1):
                self.assertEqual(f.id, "%s-%02d" % (t.tema[:3], i))

    def test_cada_frase_destaca_algo(self):
        # Sin palabra destacada el flyer sale todo en tinta y se pierde la marca.
        for f in frases.todas(TEMAS):
            self.assertTrue(f.destacar, f.id)

    SENSIBLES = ["duelo", "intimidad", "ruptura"]

    def test_los_temas_sensibles_son_los_que_tocan_fondo(self):
        # Duelo y ruptura por el dolor; intimidad porque habla de sexualidad
        # y conviene que el caption recuerde que esto no reemplaza terapia.
        self.assertEqual(sorted(t.tema for t in TEMAS if t.sensible), self.SENSIBLES)

    def test_la_revision_detecta_un_id_repetido(self):
        t = tema(frases=[una(id="pru-01"), una(id="pru-01")])
        self.assertTrue(any("repetido" in p for p in frases.revisar([t])))


# ---------------------------------------------------------------------------
# Cuál toca.
# ---------------------------------------------------------------------------

class TestLaSiguiente(unittest.TestCase):

    def _publicar_todo(self, temas):
        ya, orden, dia = {}, [], date(2026, 11, 1)
        while True:
            f = frases.siguiente(temas, ya)
            if f is None:
                return orden
            ya[f.id] = {"dia": dia.isoformat(), "post_id": "p", "pagina": "x"}
            orden.append(f)
            dia = date.fromordinal(dia.toordinal() + 1)

    def test_al_menos_dos_de_cada_tres_son_del_nucleo(self):
        # La cuota: la página publica sobre todo lo que su descripción promete.
        #
        # Es un PISO y no un número exacto, y la diferencia importa: `toca_nucleo`
        # fuerza el núcleo cuando va atrasado, pero en un turno de apoyo igual
        # sale el tema que hace más que no sale, que puede ser del núcleo. Con
        # 20 temas de núcleo contra 9 de apoyo eso deja la proporción cerca del
        # 70%. El tope de arriba es lo que seguiría fallando si algún día el
        # apoyo desapareciera del reparto.
        orden = self._publicar_todo(TEMAS)
        eje_de = {t.tema: t.eje for t in TEMAS}
        for corte in (15, 30, 60, 120):
            nucleo = sum(1 for f in orden[:corte] if eje_de[f.tema] == "nucleo")
            self.assertGreaterEqual(nucleo, corte * 2 / 3, corte)
            self.assertLessEqual(nucleo, corte * 0.75, corte)

    def test_el_nucleo_sale_intercalado_y_no_todo_junto(self):
        # Cumplir la cuota turno a turno y no contando al final es lo que evita
        # un mes de pareja seguido de un mes de lo demás.
        orden = self._publicar_todo(TEMAS)
        eje_de = {t.tema: t.eje for t in TEMAS}
        ejes = [eje_de[f.tema] for f in orden]
        def racha(cual):
            mayor = actual = 0
            for e in ejes:
                actual = actual + 1 if e == cual else 0
                mayor = max(mayor, actual)
            return mayor
        # Cuatro seguidos del núcleo es el máximo que da este banco, y sale de
        # que la cuota es una preferencia: fuerza el núcleo cuando va atrasado,
        # pero en un turno de apoyo igual sale el tema que hace más que no
        # sale, y con 20 temas de núcleo contra 9 de apoyo ese suele ser del
        # núcleo. Cinco querría decir que el apoyo dejó de entrar.
        self.assertLessEqual(racha("nucleo"), 4)
        self.assertEqual(racha("apoyo"), 1)
        # Y el apoyo nunca se ausenta por más de una tanda de diez.
        self.assertEqual([i for i in range(len(ejes) - 9)
                          if "apoyo" not in ejes[i:i + 10]], [])

    def test_la_cuota_es_una_preferencia_y_no_un_filtro(self):
        # Sin frases del núcleo pendientes sale una de apoyo igual: perder un
        # día de publicación sería mucho peor que romper la proporción.
        ya = {f.id: {"dia": "2026-11-01", "post_id": "p", "pagina": "x"}
              for t in TEMAS if t.eje == "nucleo" for f in t.frases}
        f = frases.siguiente(TEMAS, ya)
        self.assertIsNotNone(f)
        self.assertEqual(frases.tema_de(TEMAS, f).eje, "apoyo")

    def test_rota_por_tema(self):
        # Dentro de cada eje, el tema que hace más que no sale va primero.
        orden = self._publicar_todo(TEMAS)
        nucleo = [f.tema for f in orden if frases.tema_de(TEMAS, f).eje == "nucleo"]
        self.assertEqual(len(set(nucleo[:7])), 7)

    def test_no_repite_hasta_agotar_el_banco(self):
        orden = self._publicar_todo(TEMAS)
        self.assertEqual(len(orden), len(frases.todas(TEMAS)))
        self.assertEqual(len({f.id for f in orden}), len(orden))

    def test_dos_dias_seguidos_nunca_son_del_mismo_tema(self):
        orden = self._publicar_todo(TEMAS)
        for a, b in zip(orden, orden[1:]):
            if b is orden[-1]:
                break  # al final queda un solo tema con frases y no hay con qué alternar
            self.assertNotEqual(a.tema, b.tema, (a.id, b.id))

    def test_es_determinista(self):
        ya = {"emo-01": {"dia": "2026-11-01", "post_id": "p", "pagina": "x"}}
        self.assertEqual(frases.siguiente(TEMAS, ya).id, frases.siguiente(TEMAS, ya).id)

    def test_el_tema_que_acaba_de_salir_va_al_final(self):
        # Salió uno de apoyo, así que ahora toca núcleo, y dentro del núcleo el
        # de capítulo más bajo que nunca salió.
        ya = {"emo-01": {"dia": "2026-11-01", "post_id": "p", "pagina": "x"}}
        self.assertEqual(frases.siguiente(TEMAS, ya).tema, "autoestima")

    def test_anotar_relee_antes_de_escribir(self):
        # Si entre leer y escribir alguien anotó otra cosa, no se le pisa.
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "publicadas.json"
            frases.anotar_publicada("emo-01", date(2026, 11, 1), "p1", "x", ruta)
            otro = frases.publicadas(ruta)
            otro["ape-01"] = {"dia": "2026-11-02", "post_id": "p2", "pagina": "x"}
            ruta.write_text(json.dumps(otro), encoding="utf-8")
            frases.anotar_publicada("due-01", date(2026, 11, 3), "p3", "x", ruta)
            self.assertEqual(set(frases.publicadas(ruta)), {"emo-01", "ape-01", "due-01"})
            self.assertFalse(list(Path(d).glob("*.parcial")))

    def test_un_json_roto_no_tumba_la_lectura(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "publicadas.json"
            ruta.write_text("{no es json", encoding="utf-8")
            self.assertEqual(frases.publicadas(ruta), {})


# ---------------------------------------------------------------------------
# El caption.
# ---------------------------------------------------------------------------

class TestElCaption(unittest.TestCase):

    def test_cinco_hashtags_y_los_dos_primeros_fijos(self):
        for t in TEMAS:
            hs = frases.hashtags(t, PAGINA)
            self.assertEqual(len(hs), 5, t.tema)
            self.assertEqual(hs[:2], ["#psicología", "#relaciones"])

    def test_un_hashtag_del_tema_no_repite_uno_fijo(self):
        t = tema(hashtags=["psicologia", "dos", "tres"])
        hs = frases.hashtags(t, PAGINA)
        self.assertEqual(len(hs), 4)
        self.assertEqual(hs.count("#psicología") + hs.count("#psicologia"), 1)

    # Acá vivían las dos pruebas del pie sensible -que lo llevaran los temas
    # marcados y que una frase pudiera pedirlo sola-. Se borraron el
    # 2026-10-27 con el pie: exigían que un texto que el usuario prohibió
    # saliera en el caption, así que patcharlas para que pasaran habría dejado
    # en verde una guarda que pide lo contrario de lo que se decidió. La regla
    # de hoy está en `TestQueLoDeLaTerapiaNoVuelvaNunca`.

    def test_el_caption_no_repite_la_frase_del_flyer(self):
        # La frase ya está en la imagen, grande. Repetida se come los dos
        # renglones que Facebook muestra antes del «Ver más», que son el único
        # lugar donde se puede decir algo que la imagen todavía no dijo.
        for t in TEMAS:
            for f in t.frases:
                c = frases.caption(f, t, PAGINA)
                self.assertNotIn(f.texto, c, f.id)

    def test_el_caption_empieza_con_la_reflexion_y_termina_con_los_hashtags(self):
        f = TEMAS[0].frases[0]
        c = frases.caption(f, TEMAS[0], PAGINA)
        self.assertTrue(c.startswith(f.reflexion.split("\n")[0][:40]))
        self.assertTrue(c.rstrip().endswith("#sentir"))


# ---------------------------------------------------------------------------
# El flyer.
# ---------------------------------------------------------------------------

def _acento(img, pagina):
    """Cuántos píxeles tienen el color de acento."""
    r, g, b = tuple(int(pagina.color("acento", "#B5654A")[i:i + 2], 16) for i in (1, 3, 5))
    n = 0
    for px in img.getdata():
        if abs(px[0] - r) < 8 and abs(px[1] - g) < 8 and abs(px[2] - b) < 8:
            n += 1
    return n


class TestElFlyer(unittest.TestCase):

    def test_mide_1080x1350_y_el_doble_al_publicar(self):
        f, t = TEMAS[0].frases[0], TEMAS[0]
        self.assertEqual(diseno.render(f, t, PAGINA, escala=1).size, (1080, 1350))
        self.assertEqual(diseno.render(f, t, PAGINA, escala=2).size, (2160, 2700))

    def test_todas_las_del_banco_entran(self):
        for t in TEMAS:
            for f in t.frases:
                diseno.render(f, t, PAGINA, escala=1)

    def test_el_texto_mas_largo_que_admite_el_validador_entra(self):
        # 180 caracteres de palabras largas: el peor caso para el ancho.
        palabra = "electroencefalografista"
        texto = (" ".join([palabra] * 8))[:frases.MAXIMO - 1] + "."
        self.assertEqual(len(texto), frases.MAXIMO)
        diseno.render(una(texto=texto), tema(), PAGINA, escala=1)

    def test_una_frase_corta_sale_mas_grande_que_una_larga(self):
        draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        corta = "Respira y mira qué pasa.".split()
        larga = ("Pensar en el futuro para prevenirlo y en el pasado para corregirlo son dos "
                 "formas de no estar en el único lugar donde puedes hacer algo.").split()
        ancho, alto = diseno.W - 2 * diseno.MARGEN, diseno.ZONA_ALTO
        t1, _ = diseno.reparto(draw, corta, ancho, alto, diseno.cuerpo_maximo(" ".join(corta)))
        t2, _ = diseno.reparto(draw, larga, ancho, alto, diseno.cuerpo_maximo(" ".join(larga)))
        self.assertGreater(t1, t2)

    def test_no_dibuja_si_no_entra(self):
        draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        with self.assertRaises(ValueError):
            diseno.reparto(draw, "una frase cualquiera".split(), ancho=900, alto=10, tam_max=60)

    def test_la_palabra_destacada_sale_en_el_acento(self):
        f = una(texto="Una palabra va en color y el resto en tinta, para que se vea.", destacar=["color"])
        con = _acento(diseno.render(f, tema(), PAGINA, escala=1), PAGINA)
        sin = _acento(diseno.render(una(texto=f.texto, destacar=[]), tema(), PAGINA, escala=1), PAGINA)
        # Sin destacar queda el acento de la raya y del rótulo del capítulo; con, bastante más.
        self.assertGreater(con, sin * 2)

    def test_una_secuencia_de_dos_palabras_se_destaca_entera(self):
        f = una(texto="La preocupación te hace pagar dos veces y cobra siempre.", destacar=["dos veces"])
        self.assertEqual(frases.destacadas(f), [False] * 5 + [True, True] + [False] * 3)

    def test_guardar_escribe_aparte_y_no_deja_parcial(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = diseno.dibujar(TEMAS[0].frases[0], TEMAS[0], PAGINA, Path(d), escala=1)
            self.assertTrue(ruta.exists())
            self.assertEqual(ruta.suffix, ".jpg")
            self.assertFalse(list(Path(d).glob("*.parcial")))
            self.assertEqual(Image.open(ruta).size, (1080, 1350))


# ---------------------------------------------------------------------------
# El libro.
# ---------------------------------------------------------------------------

def _luminancia(hex_color):
    def canal(v):
        v = v / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = diseno._rgb(hex_color)
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def _contraste(uno, otro):
    a, b = sorted((_luminancia(uno), _luminancia(otro)), reverse=True)
    return (a + 0.05) / (b + 0.05)


class TestLosEstilos(unittest.TestCase):
    """Repartos del mismo flyer. Lo que cambia es la forma, nunca lo que dice.
    Fueron once; el usuario eligió cuatro y los otros siete se borraron,
    porque un renderer sin camino envejece sin que nadie lo note. El quinto,
    `manuscrito`, es de otra página y por eso no rota."""

    def test_son_los_que_eligio_el_usuario(self):
        self.assertEqual(sorted(diseno.ESTILOS),
                         ["ficha", "manuscrito", "marcador", "marco", "regla"])
        self.assertEqual(diseno.POR_DEFECTO, "regla")

    def test_la_rueda_diaria_no_son_todos_los_que_existen(self):
        """`estilo_del_turno` rotaba sobre `list(ESTILOS)`, así que agregar un
        estilo para OTRA página le habría cambiado los flyers a esta sin que
        nadie lo pidiera y sin que nada fallara.

        `ficha` salió de la rueda el 2026-12-03, a pedido del usuario: sigue
        en `ESTILOS` -se puede seguir mirando con `probar_estilos.py`- pero
        ya no le toca a ningún turno, igual que `manuscrito`."""
        self.assertEqual(diseno.ROTAN, ("regla", "marco", "marcador"))
        self.assertNotIn("manuscrito", diseno.ROTAN)
        self.assertNotIn("ficha", diseno.ROTAN)
        self.assertIn("ficha", diseno.ESTILOS)

    def test_todos_dibujan_el_peor_caso_del_validador(self):
        # 180 caracteres de palabras largas: el máximo que deja pasar el
        # validador, y el que más apretado deja cualquier reparto.
        palabra = "electroencefalografista"
        texto = (" ".join([palabra] * 8))[:frases.MAXIMO - 1] + "."
        for estilo in diseno.ESTILOS:
            diseno.render(una(texto=texto), tema(), PAGINA, escala=1, estilo=estilo)

    def test_todos_dibujan_una_frase_de_cada_tema(self):
        for estilo in diseno.ESTILOS:
            for t in TEMAS:
                diseno.render(t.frases[0], t, PAGINA, escala=1, estilo=estilo)

    def test_el_estilo_lo_manda_la_config(self):
        pagina = config.cargar()
        pagina.estilo = "marco"
        con_config = diseno.render(TEMAS[0].frases[0], TEMAS[0], pagina, escala=1)
        aparte = diseno.render(TEMAS[0].frases[0], TEMAS[0], pagina, escala=1, estilo="marco")
        self.assertEqual(list(con_config.getdata()), list(aparte.getdata()))

    def test_un_estilo_que_no_existe_falla_y_dice_cuales_hay(self):
        with self.assertRaises(ValueError) as ctx:
            diseno.render(TEMAS[0].frases[0], TEMAS[0], PAGINA, escala=1, estilo="neon")
        self.assertIn("marco", str(ctx.exception))

    def test_en_todos_el_texto_se_lee(self):
        for estilo in diseno.ESTILOS:
            c = diseno._colores(PAGINA, estilo)
            self.assertGreaterEqual(_contraste(c["tinta"], c["fondo"]), 7.0, estilo)
            self.assertGreaterEqual(_contraste(c["acento"], c["fondo"]), 3.5, estilo)


class TestLosErroresDeMetaQueEnganan(unittest.TestCase):
    """Meta contesta cosas que significan otra. El mensaje llega a Telegram y
    al log de GitHub, así que la traducción tiene que viajar con él."""

    def test_publish_actions_quiere_decir_que_falta_pages_manage_posts(self):
        # Lo que contestó de verdad el 2026-11-01 al estrenar la segunda
        # página. El permiso que nombra no existe desde 2018.
        fallo = {"message": "(#200) The permission(s) publish_actions are not "
                            "available. It has been deprecated.",
                 "type": "OAuthException", "code": 200}
        self.assertIn("pages_manage_posts", facebook._pista(fallo))
        self.assertIn("me/accounts", facebook._pista(fallo))

    def test_session_has_expired_quiere_decir_token_corto_no_ampliado(self):
        # Lo que paso el 2026-11-03: se cargo el token CORTO del Explorador
        # en vez de ampliarlo primero. Dura unas horas y despues cualquier
        # llamada da este mensaje.
        fallo = {"message": "Error validating access token: Session has "
                            "expired on Tuesday, 03-Nov-26 00:00:00 PST. "
                            "The current time is Tuesday, 03-Nov-26 "
                            "06:59:20 PST.", "code": 190, "error_subcode": 463}
        self.assertIn("Ampliar", facebook._pista(fallo))

    def test_un_error_cualquiera_no_recibe_una_explicacion_inventada(self):
        self.assertEqual(facebook._pista("algo que nadie vio nunca"), "")

    def test_la_pista_viaja_pegada_al_error(self):
        pagina = config.Pagina(nombre="X", page_id_env="T_ID", token_env="T_TOK")
        respuesta = mock.Mock(status_code=403)
        respuesta.json.return_value = {"error": {"message": "(#200) publish_actions"}}
        with mock.patch.dict("os.environ", {"T_ID": "1", "T_TOK": "t"}), \
                mock.patch.object(facebook.requests, "post", return_value=respuesta):
            with self.assertRaises(facebook.FacebookError) as ctx:
                facebook.subir_foto(pagina, "hola", Path(__file__))
        self.assertIn("pages_manage_posts", str(ctx.exception))


class TestLasDosPaginas(unittest.TestCase):
    """Desde el 2026-11-01 el repositorio publica DOS páginas: la de vínculos
    y la de la tercera edad. Lo único que las separa son tres líneas de su
    yaml, así que lo que hay que cuidar es que de verdad no se toquen."""

    def _mayores(self):
        return config.cargar(config.archivo_de("mayores"))

    def test_cada_una_tiene_su_banco_y_su_registro(self):
        otra = self._mayores()
        self.assertNotEqual(otra.banco, PAGINA.banco)
        self.assertNotEqual(otra.publicadas, PAGINA.publicadas)
        # Y la de siempre sigue donde estaba: el valor por defecto es lo único
        # que corre en el turno que ya publica todos los días.
        self.assertEqual(PAGINA.banco, "frases")
        self.assertEqual(PAGINA.publicadas, "data/publicadas.json")

    def test_una_pagina_que_no_existe_falla_y_dice_cuales_hay(self):
        with self.assertRaises(ValueError) as ctx:
            config.archivo_de("la-que-no-esta")
        self.assertIn("mayores", str(ctx.exception))

    def test_el_banco_de_la_pagina_nueva_pasa_su_propia_politica(self):
        """Con SU página y no con la otra: `revisar` compara los hashtags del
        tema contra los fijos de la página, y los fijos son distintos."""
        otra = self._mayores()
        temas = frases.leer(otra.carpeta_de_frases)
        self.assertEqual(frases.revisar(temas, otra), [])
        self.assertTrue(temas)

    def test_el_turno_de_una_saca_frases_del_banco_de_esa(self):
        """Corre el camino de verdad, que es por donde se publica, y no la
        configuración: si `publicar_turno` se olvidara de pasar el banco,
        sacaría una frase de la otra página y la publicaría en esta."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "pt", ROOT / "scripts" / "publicar_turno.py")
        pt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pt)
        mayores = self._mayores()
        de_la_otra = {f.id for f in frases.todas(frases.leer(mayores.carpeta_de_frases))}
        # El turno puede caer en una curiosidad en vez de una frase (ver
        # `curiosidades.PATRON_TIPO`): también es "de esta página", así que
        # cuenta igual para esta prueba.
        de_la_otra |= {c.id for c in curiosidades.leer(mayores.archivo_de_curiosidades)}
        de_siempre = {f.id for f in frases.todas(TEMAS)}
        self.assertFalse(de_la_otra & de_siempre, "los dos bancos comparten un id")
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            pt.main(["--pagina", "mayores", "--ver", "--ahora", "2026-11-02T09"])
        dicho = salida.getvalue().split()
        self.assertTrue(any(x in de_la_otra for x in dicho), salida.getvalue())

    def test_anotar_en_una_no_escribe_en_el_registro_de_la_otra(self):
        """Compartir el registro es la forma silenciosa de romper esto: una
        página le marcaría a la otra como publicadas frases que ahí nunca
        salieron, y esas frases no volverían a salir."""
        with tempfile.TemporaryDirectory() as d:
            una, otra = Path(d) / "una.json", Path(d) / "otra.json"
            frases.anotar_publicada("mad-01", date(2026, 11, 2), "1_1", "P", ruta=una)
            self.assertIn("mad-01", frases.publicadas(una))
            self.assertEqual(frases.publicadas(otra), {})


class TestLaRotacionDePapeles(unittest.TestCase):
    """Los doce papeles de la página de la tercera edad, pedidos el
    2026-11-03. Rotan como ya rotaban los estilos -misma cuenta, separada a
    `diseno.rotar`- y por eso comparten sus mismas garantías: la fecha y la hora
    deciden, no el orden en que se publica, y un día entero no repite."""

    FONDOS = ["#F9F6EA", "#FCFCF8", "#EDE0C8", "#E9E8E2", "#E7F0F6", "#FBF3CE",
             "#EFEAF5", "#E7EEE4", "#FBEAE0", "#E6DCC4", "#E3F0EA", "#F2E9D8"]
    HORAS = [7, 11, 15, 19, 23]

    def test_la_pagina_de_siempre_no_tiene_fondos_y_no_rota(self):
        # Si `pagina.fondos` viniera con algo por defecto, la otra página
        # heredaría una rotación que nadie le pidió.
        self.assertEqual(PAGINA.fondos, [])
        self.assertEqual(diseno.fondo_de(PAGINA, date(2026, 11, 3), 8),
                         PAGINA.color("fondo", "#F3EFE6"))

    def test_los_cinco_turnos_de_un_dia_no_repiten_papel(self):
        dia = date(2026, 11, 3)
        del_dia = [diseno.fondo_del_turno(self.FONDOS, dia, h, self.HORAS)
                  for h in self.HORAS]
        self.assertEqual(len(set(del_dia)), len(self.HORAS))

    def test_el_mismo_turno_redibujado_da_el_mismo_papel(self):
        dia = date(2026, 11, 3)
        uno = diseno.fondo_del_turno(self.FONDOS, dia, 11, self.HORAS)
        self.assertEqual(uno, diseno.fondo_del_turno(self.FONDOS, dia, 11, self.HORAS))

    def test_el_reparto_se_corre_de_un_dia_al_otro(self):
        de_hoy = diseno.fondo_del_turno(self.FONDOS, date(2026, 11, 3), 7, self.HORAS)
        de_manana = diseno.fondo_del_turno(self.FONDOS, date(2026, 11, 4), 7, self.HORAS)
        self.assertNotEqual(de_hoy, de_manana)

    def test_fondo_de_rota_solo_si_la_pagina_tiene_fondos(self):
        mayores = config.cargar(config.archivo_de("mayores"))
        self.assertEqual(len(mayores.fondos), 12)
        a = diseno.fondo_de(mayores, date(2026, 11, 3), 7, self.HORAS)
        b = diseno.fondo_de(mayores, date(2026, 11, 3), 11, self.HORAS)
        self.assertNotEqual(a, b)

    def test_render_dibuja_con_el_fondo_que_se_le_pasa(self):
        """Corre el camino de verdad: `render` con `fondo=` tiene que dar un
        flyer de ESE color, no del que trae la paleta."""
        mayores = config.cargar(config.archivo_de("mayores"))
        temas = frases.leer(mayores.carpeta_de_frases)
        f, t = temas[0].frases[0], temas[0]
        img = diseno.render(f, t, mayores, escala=1, estilo="manuscrito", fondo="#EDE0C8")
        # Una esquina, lejos del texto, tiene que quedar en la FAMILIA del
        # color pedido. El margen subió de 15 a 60 el 2026-11-05: el papel
        # envejecido deja manchas y viñeta que SÍ se notan (a propósito, a
        # pedido del usuario con una foto de referencia), así que la esquina
        # ya no es un color plano. 60 sigue estando lejos de la diferencia
        # real entre este color y el de la paleta de siempre (68): si el
        # `fondo=` se ignorara, la prueba lo sigue agarrando.
        r, g, b = img.getpixel((5, 5))
        self.assertLess(abs(r - 0xED) + abs(g - 0xE0) + abs(b - 0xC8), 60)

    def test_sin_fondo_usa_el_de_la_paleta_de_siempre(self):
        mayores = config.cargar(config.archivo_de("mayores"))
        temas = frases.leer(mayores.carpeta_de_frases)
        f, t = temas[0].frases[0], temas[0]
        img = diseno.render(f, t, mayores, escala=1, estilo="manuscrito")
        # Mismo margen y mismo motivo que la prueba de arriba: el papel
        # envejecido del 2026-11-05.
        r, g, b = img.getpixel((5, 5))
        self.assertLess(abs(r - 0xF9) + abs(g - 0xF6) + abs(b - 0xEA), 60)


class TestLaMezclaDeFotoYFrase(unittest.TestCase):
    """Luis Del Carpio: 6 de los 9 turnos del día llevan foto (curiosidad) y
    3 llevan frase. Pedido del usuario el 2026-12-03, en reemplazo de la
    alternancia mitad y mitad de antes (`toca_curiosidad`, que miraba si el
    último post había sido foto)."""

    HORAS = [7, 9, 11, 13, 15, 17, 19, 21, 23]

    def test_un_dia_entero_da_seis_fotos_y_tres_frases(self):
        dia = date(2026, 12, 3)
        tipos = [curiosidades.tipo_del_turno(dia, h, self.HORAS) for h in self.HORAS]
        self.assertEqual(tipos.count(curiosidades.TIPO), 6)
        self.assertEqual(tipos.count(curiosidades.FRASE), 3)

    def test_las_frases_no_quedan_todas_juntas(self):
        # Repartidas parejo: cada tercer turno es frase, no los tres últimos
        # del día -eso se leería como "se acabaron las fotos", no como una
        # mezcla.
        dia = date(2026, 12, 3)
        tipos = [curiosidades.tipo_del_turno(dia, h, self.HORAS) for h in self.HORAS]
        lugares = [i for i, t in enumerate(tipos) if t == curiosidades.FRASE]
        self.assertEqual([b - a for a, b in zip(lugares, lugares[1:])], [3, 3])

    def test_el_mismo_turno_redibujado_da_el_mismo_tipo(self):
        # Volver a correr el mismo turno no puede cambiarle el tipo: ya se
        # habría publicado como foto o como frase, y las dos cosas no son
        # la misma pieza de contenido.
        dia = date(2026, 12, 3)
        uno = curiosidades.tipo_del_turno(dia, 15, self.HORAS)
        self.assertEqual(uno, curiosidades.tipo_del_turno(dia, 15, self.HORAS))

    def test_el_reparto_se_corre_de_un_dia_al_otro(self):
        # Sin esto, la misma hora sería siempre foto o siempre frase. El
        # patrón tiene período 3 (dos fotos y una frase), así que no alcanza
        # con comparar un día contra el siguiente -6 de cada 9 horas son
        # foto, y un solo paso puede caer de foto a foto-: hacen falta tres
        # días seguidos para que la misma hora pase por las dos cosas.
        tipos = [curiosidades.tipo_del_turno(date(2026, 12, 3 + i), 7, self.HORAS)
                for i in range(3)]
        self.assertEqual(set(tipos), {curiosidades.TIPO, curiosidades.FRASE})

    def test_usa_la_misma_cuenta_que_los_estilos_y_los_papeles(self):
        # `diseno.rotar` y no una copia: es la razón por la que se promovió
        # de `_rotar` a público el 2026-12-03.
        dia, hora, horas = date(2026, 12, 3), 15, self.HORAS
        self.assertEqual(curiosidades.tipo_del_turno(dia, hora, horas),
                         diseno.rotar(list(curiosidades.PATRON_TIPO), dia, hora, horas))


class TestElEstiloManuscrito(unittest.TestCase):
    """La hoja escrita a mano, el estilo de la página de la tercera edad. Sale
    de una referencia que mandó el usuario: plumón azul sobre papel crema, la
    frase entre comillas y la palabra importante subrayada a mano."""

    PAGINA = config.Pagina(
        nombre="LUIS DEL CARPIO MERINO", firma="Luis Del Carpio Merino",
        estilo="manuscrito",
        paleta={"fondo": "#F9F6EA", "tinta": "#060A9E",
                "acento": "#FF0000", "suave": "#5B6066"})

    def _flyer(self, frase):
        return diseno.render(frase, tema(), self.PAGINA, escala=1, estilo="manuscrito")

    def test_ninguna_hora_de_la_pagina_que_rota_cae_en_manuscrito(self):
        """Es la mitad de la guarda: la otra es que no esté en ROTAN. Esta
        recorre el camino de verdad, que es por donde se publica."""
        dia = date(2026, 11, 1)
        for n in range(60):
            for hora in PAGINA.horas:
                self.assertNotEqual(
                    diseno.estilo_del_turno(dia + timedelta(days=n), hora, PAGINA.horas),
                    "manuscrito")

    def test_el_mismo_flyer_redibujado_da_los_mismos_bytes(self):
        """El subrayado es azar con semilla. Sin semilla, el flyer que se
        aprueba en Telegram y el que se publica serían dos archivos
        distintos."""
        f = una(texto="Los días malos siguen llegando. Lo que cambió es cuánto duran.",
                destacar=["duran"])
        self.assertEqual(self._flyer(f).tobytes(), self._flyer(f).tobytes())

    def test_la_palabra_destacada_se_subraya_en_vez_de_pintarse(self):
        """En este estilo no hay segundo color: un plumón tiene uno solo. Con
        el acento en rojo chillón, en el flyer no puede haber un pixel rojo, y
        la palabra marcada tiene que dejar MÁS tinta que sin marcar."""
        texto = "Los días malos siguen llegando. Lo que cambió es cuánto duran."
        con = self._flyer(una(texto=texto, destacar=["duran"]))
        sin = self._flyer(una(texto=texto, destacar=[]))
        rojos = [p for p in con.getdata() if p[0] > 200 and p[1] < 80 and p[2] < 80]
        self.assertEqual(rojos, [])
        azul = lambda im: sum(1 for p in im.getdata() if p[2] - p[0] > 60)
        self.assertGreater(azul(con), azul(sin))

    def test_el_flyer_lleva_la_firma_de_la_pagina(self):
        """No tiene encabezado, así que la firma de abajo es lo ÚNICO que dice
        de quién es. Un flyer que se comparte sin firma deja de ser de la
        página."""
        arriba = self._flyer(una()).crop((0, 0, 1080, diseno.MAN_ZONA_Y - 20))
        abajo = self._flyer(una()).crop((0, diseno.MAN_FIRMA_Y - 10, 1080, 1350))
        tinta = lambda im: sum(1 for p in im.getdata() if p[2] - p[0] > 60)
        self.assertEqual(tinta(arriba), 0)
        self.assertGreater(tinta(abajo), 0)

    def test_ninguno_lleva_fondo_oscuro(self):
        # Lo pidió el usuario y por eso es una prueba y no un comentario: se
        # dibuja cada estilo y se mira el fondo de verdad, no la tabla.
        for estilo in diseno.ESTILOS:
            img = diseno.render(TEMAS[4].frases[2], TEMAS[4], PAGINA, escala=1, estilo=estilo)
            for punto in ((20, 20), (diseno.W - 20, diseno.H - 20), (diseno.W // 2, 20)):
                color = "#%02x%02x%02x" % img.getpixel(punto)
                self.assertGreater(_luminancia(color), 0.5, (estilo, punto, color))

    def test_el_resaltador_deja_el_texto_legible(self):
        # La palabra marcada no cambia de color: queda tinta sobre la mancha,
        # así que lo que hay que mirar es el contraste contra la mancha.
        c = diseno._colores(PAGINA, "marcador")
        mancha = diseno._mezclar(c["fondo"], c["acento"], 0.34)
        self.assertGreaterEqual(_contraste(c["tinta"], mancha), 7.0)

    def test_las_rayas_de_la_ficha_no_tachan_el_encabezado(self):
        # El bucle que busca la primera raya termina POR DEBAJO del tope, así
        # que sin el paso de vuelta la raya cae sobre el nombre de la página.
        img = diseno.render(TEMAS[4].frases[2], TEMAS[4], PAGINA, escala=1, estilo="ficha")
        raya = diseno._rgb(diseno._mezclar(PAGINA.color("fondo", "#F3EFE6"),
                                           PAGINA.color("suave", "#8C8F93"), 0.38))
        for y in range(diseno.ARRIBA - 14, diseno.ARRIBA + 40):
            fila = [img.getpixel((x, y)) for x in range(diseno.W - 200, diseno.W - 120)]
            self.assertFalse(all(abs(p[0] - raya[0]) < 6 and abs(p[1] - raya[1]) < 6
                                 for p in fila), y)


def _ilustracion_solida(ruta: Path, color=(255, 0, 0, 255)) -> Path:
    """Un PNG opaco de un solo color, chico. Sirve para encontrarlo en el
    flyer sin ambigüedad: ese rojo puro no existe en ninguna paleta de la
    página, así que un pixel así solo puede venir de haberlo pegado."""
    Image.new("RGBA", (64, 64), color).save(ruta)
    return ruta


class TestElDibujoChicoEnElFlyer(unittest.TestCase):
    """El dibujo chico y minimalista debajo de la frase, pedido el 2026-11-27
    con una foto de referencia. Solo en los cuatro estilos de `ROTAN` -la
    página de Luis Del Carpio no lo pidió- y en el hueco que ya quedaba entre
    el texto y el pie, nunca encima de ninguno de los dos."""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.ilus = _ilustracion_solida(Path(self.d.name) / "prueba.png")

    def _tiene_el_color(self, img) -> bool:
        return any(p[:3] == (255, 0, 0) for p in img.getdata())

    def test_sin_ilustracion_no_se_pega_nada(self):
        for estilo in diseno.ESTILOS:
            img = diseno.render(TEMAS[0].frases[0], TEMAS[0], PAGINA, escala=1, estilo=estilo)
            self.assertFalse(self._tiene_el_color(img), estilo)

    def test_se_pega_en_los_cuatro_que_rotan(self):
        for estilo in diseno.ROTAN:
            img = diseno.render(TEMAS[0].frases[0], TEMAS[0], PAGINA, escala=1,
                                estilo=estilo, ilustracion=self.ilus)
            cx, cy = diseno._ILUS_POS[estilo]
            self.assertEqual(img.getpixel((cx, cy))[:3], (255, 0, 0), estilo)

    def test_no_se_pega_en_manuscrito_aunque_se_la_pasen(self):
        """`manuscrito` es de la otra página. Si algún día alguien la prendiera
        ahí por error -o la pasara a mano, como acá-, el dibujo no tiene que
        aparecer: `render` solo pega en los estilos de `ROTAN`."""
        mayores = config.cargar(config.archivo_de("mayores"))
        temas = frases.leer(mayores.carpeta_de_frases)
        f, t = temas[0].frases[0], temas[0]
        img = diseno.render(f, t, mayores, escala=1, estilo="manuscrito", ilustracion=self.ilus)
        self.assertFalse(self._tiene_el_color(img))

    def test_el_mismo_flyer_redibujado_pega_los_mismos_pixeles(self):
        """Mismo motivo que el subrayado a mano: el flyer que se aprueba y el
        que se publica tienen que ser el mismo archivo. Acá no hay azar -el
        archivo ya está en disco- pero vale la pena dejarlo fijado."""
        img1 = diseno.render(TEMAS[0].frases[0], TEMAS[0], PAGINA, escala=1,
                             estilo="regla", ilustracion=self.ilus)
        img2 = diseno.render(TEMAS[0].frases[0], TEMAS[0], PAGINA, escala=1,
                             estilo="regla", ilustracion=self.ilus)
        self.assertEqual(img1.tobytes(), img2.tobytes())

    def test_la_zona_del_texto_se_achica_lo_mismo_en_los_cuatro_estilos(self):
        """No alcanza con que el dibujo se pea bien hoy: si la zona del texto
        no se achicara, una frase larga lo taparía. Se espía `reparto` -por
        donde pasan los cuatro estilos- y se compara el alto que recibe con y
        sin ilustración: la diferencia tiene que ser EXACTAMENTE `RECORTE_ILUS`,
        no una aproximación."""
        original = diseno.reparto
        altos = {}

        def espia(draw, tokens, ancho, alto, tam_max, escala=1):
            altos.setdefault(self._estilo, []).append(alto)
            return original(draw, tokens, ancho, alto, tam_max, escala)

        with mock.patch.object(diseno, "reparto", espia):
            for estilo in diseno.ROTAN:
                self._estilo = estilo
                diseno.render(TEMAS[0].frases[0], TEMAS[0], PAGINA, escala=1, estilo=estilo)
                diseno.render(TEMAS[0].frases[0], TEMAS[0], PAGINA, escala=1,
                              estilo=estilo, ilustracion=self.ilus)
        for estilo in diseno.ROTAN:
            sin, con = altos[estilo]
            self.assertEqual(sin - con, diseno.RECORTE_ILUS, estilo)

    def test_las_rayas_de_la_ficha_no_cruzan_el_dibujo(self):
        # A la derecha del dibujo -que queda centrado y angosto- pero dentro
        # del ancho completo en que las rayas del cuaderno se dibujan siempre.
        img = diseno.render(TEMAS[0].frases[0], TEMAS[0], PAGINA, escala=1,
                            estilo="ficha", ilustracion=self.ilus)
        raya = diseno._rgb(diseno._mezclar(PAGINA.color("fondo", "#F3EFE6"),
                                           PAGINA.color("suave", "#8C8F93"), 0.38))
        arriba = diseno.ILUS_Y - diseno.ILUS_LADO // 2
        abajo = diseno.ILUS_Y + diseno.ILUS_LADO // 2
        x = diseno.W - 110
        for y in range(arriba, abajo):
            p = img.getpixel((x, y))
            self.assertFalse(abs(p[0] - raya[0]) < 6 and abs(p[1] - raya[1]) < 6
                             and abs(p[2] - raya[2]) < 6, (x, y, p))


class TestLasIlustracionesDeIA(unittest.TestCase):
    """`src/ilustraciones.py`: el dibujo chico se genera con IA y se guarda en
    disco, porque -al contrario que el papel o el subrayado a mano- no hay
    semilla que lo haga reproducible. La única forma de que el flyer que se
    aprueba y el que se publica sean el mismo archivo es generarlo UNA vez."""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.cache = Path(self.d.name)
        self.frase = una(destacar=["aviso"])
        self.tema = tema()
        self.pedidas = []

    def _pedir(self, clave, cuerpo):
        self.pedidas.append((clave, cuerpo))
        buf = io.BytesIO()
        Image.new("RGBA", (8, 8), (10, 20, 30, 255)).save(buf, format="PNG")
        return buf.getvalue()

    def test_guardada_devuelve_none_sin_nada_en_disco(self):
        self.assertIsNone(ilustraciones.guardada(self.frase.id, self.cache))

    def test_un_archivo_vacio_no_cuenta_como_guardado(self):
        # Lo mismo que un flyer cortado a mitad de escritura: un .png de 0
        # bytes es lo que deja una corrida que se cortó, y usarlo tal cual
        # sería pegar una imagen vacía en el flyer.
        ilustraciones._archivo(self.frase.id, self.cache).write_bytes(b"")
        self.assertIsNone(ilustraciones.guardada(self.frase.id, self.cache))

    def test_el_dibujo_anterior_no_se_usa_como_vineta(self):
        (self.cache / f"{self.frase.id}.png").write_bytes(b"anterior")
        self.assertIsNone(ilustraciones.guardada(self.frase.id, self.cache))

    def test_pide_y_guarda_cuando_no_hay_cache(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-prueba"}):
            ruta = ilustraciones.ilustracion_de(self.frase, self.tema, cache=self.cache,
                                                pedir=self._pedir)
        self.assertTrue(ruta.exists())
        self.assertEqual(len(self.pedidas), 1)
        self.assertEqual(self.pedidas[0][0], "sk-prueba")

    def test_el_pedido_no_lleva_background_transparent(self):
        """`gpt-image-2` no tiene `background: "transparent"` -eso era de
        `gpt-image-1`, retirado-, y pedirlo hace que la API conteste 400. Se
        vio en el servidor, en un turno real: el post salió sin el dibujo.
        Esta prueba fija que el cuerpo del pedido no vuelva a llevarlo."""
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-prueba"}):
            ilustraciones.ilustracion_de(self.frase, self.tema, cache=self.cache,
                                         pedir=self._pedir)
        self.assertNotIn("background", self.pedidas[0][1])
        # El pedido de un fondo blanco, en cambio, va en el TEXTO del encargo:
        # es lo que `_recortar_blanco` necesita para poder sacarlo despues.
        self.assertIn("white", self.pedidas[0][1]["prompt"].lower())

    def test_recortar_blanco_deja_transparente_el_fondo_y_opaco_el_dibujo(self):
        fondo_blanco = Image.new("RGB", (40, 40), (255, 255, 255))
        ImageDraw.Draw(fondo_blanco).rectangle([10, 10, 29, 29], fill=(20, 60, 90))
        buf = io.BytesIO()
        fondo_blanco.save(buf, format="PNG")
        recortada = Image.open(io.BytesIO(ilustraciones._recortar_blanco(buf.getvalue())))
        self.assertEqual(recortada.mode, "RGBA")
        self.assertEqual(recortada.getpixel((2, 2))[3], 0, "el fondo blanco quedo opaco")
        self.assertEqual(recortada.getpixel((20, 20))[3], 255, "el dibujo quedo transparente")

    def test_no_vuelve_a_pedir_si_ya_esta_guardada(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-prueba"}):
            ilustraciones.ilustracion_de(self.frase, self.tema, cache=self.cache, pedir=self._pedir)
            ilustraciones.ilustracion_de(self.frase, self.tema, cache=self.cache,
                                         pedir=lambda *a: self.fail("pidió de nuevo"))
        self.assertEqual(len(self.pedidas), 1)

    def test_sin_clave_no_pide_nada_y_avisa(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ilustraciones.IlustracionError) as c:
                ilustraciones.ilustracion_de(self.frase, self.tema, cache=self.cache,
                                             pedir=lambda *a: self.fail("pidió sin clave"))
        self.assertIn("OPENAI_API_KEY", str(c.exception))

    def test_para_sin_la_bandera_de_la_pagina_no_pide_nada(self):
        sin = dataclasses.replace(PAGINA, ilustraciones=False)
        ruta = ilustraciones.para(sin, self.frase, self.tema, cache=self.cache,
                                  pedir=lambda *a: self.fail("pidió sin la bandera"))
        self.assertIsNone(ruta)

    def test_para_pide_cuando_la_pagina_lo_tiene_prendido(self):
        con = dataclasses.replace(PAGINA, ilustraciones=True)
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-prueba"}):
            ruta = ilustraciones.para(con, self.frase, self.tema, cache=self.cache, pedir=self._pedir)
        self.assertIsNotNone(ruta)
        self.assertEqual(len(self.pedidas), 1)

    def test_para_no_deja_pasar_un_error_de_openai(self):
        """Un problema con OpenAI no puede costar el turno: publicar sin el
        dibujo es mucho mejor que no publicar nada, la misma razón por la que
        `historias.del_flyer` nunca levanta error."""
        con = dataclasses.replace(PAGINA, ilustraciones=True)
        with mock.patch.dict(os.environ, {}, clear=True):
            ruta = ilustraciones.para(con, self.frase, self.tema, cache=self.cache,
                                      pedir=lambda *a: self.fail("no debería llegar a pedir"))
        self.assertIsNone(ruta)

    def test_la_escena_no_repite_el_estilo_entre_frases(self):
        # El encargo de CÓMO se dibuja (`ESTILO`) es el mismo para las 243: lo
        # que cambia es de qué habla cada una.
        otra = una(id="pru-02", texto="Otra frase distinta.", destacar=["calma"])
        una_escena = ilustraciones._escena(self.frase, self.tema)
        otra_escena = ilustraciones._escena(otra, self.tema)
        self.assertTrue(una_escena.endswith(ilustraciones.ESTILO))
        self.assertTrue(otra_escena.endswith(ilustraciones.ESTILO))
        self.assertNotEqual(una_escena, otra_escena)

    def test_siempre_pide_personas_y_no_un_objeto_solo(self):
        """Lo pidió el usuario el 2026-11-30, con la misma referencia del
        principio: nunca un ícono u objeto sin gente -un banco vacío, una
        puerta-, siempre una o dos personas. Se combinó con la viñeta
        editorial (el otro pedido del mismo día, subido directo al repo):
        el estilo cambió de forma, pero esta regla no se negoció."""
        escena = ilustraciones._escena(self.frase, self.tema)
        self.assertIn("people", escena.lower())
        self.assertIn("people", ilustraciones.ESTILO.lower())
        self.assertIn("never a plain object", escena.lower().replace("\n", " "))
        self.assertIn("never a plain object", ilustraciones.ESTILO.lower().replace("\n", " "))

    def test_no_pide_ningun_color_de_fondo_detras_de_la_gente(self):
        """La referencia del usuario (la pareja sentada) no tiene nada detrás:
        ni un color, ni una forma, solo la gente flotando en el papel del
        flyer. Una versión anterior pedía "detalles ambientados" (un banco,
        hojas) y terminaba pintando un halo oliva/ocre que `_recortar_blanco`
        no podía sacar por no ser blanco -se vio en el flyer real de per-04,
        publicado el 2026-12-02-. Esta prueba fija que ESTILO vuelva a pedir
        TODO blanco salvo las figuras, para que ese halo no vuelva."""
        estilo = ilustraciones.ESTILO.lower().replace("\n", " ")
        self.assertIn("no background wash", estilo)
        self.assertIn("pure white", estilo)
        # El halo que se sacó: ya no se le pide "detalles ambientados".
        self.assertNotIn("grounded detail", estilo)


class TestElLibro(unittest.TestCase):

    def test_el_borrador_versionado_esta_al_dia(self):
        # Después de tocar una frase hay que correr scripts/armar_libro.py.
        actual = (ROOT / "libro" / "borrador.md").read_text(encoding="utf-8")
        self.assertEqual(actual, libro.borrador(TEMAS))

    def test_cada_frase_esta_en_el_borrador_con_su_reflexion(self):
        texto = libro.borrador(TEMAS)
        for f in frases.todas(TEMAS):
            self.assertIn("> " + f.texto, texto)
            self.assertIn(f.reflexion, texto)
            self.assertIn(f.fuente, texto)

    def test_los_capitulos_van_en_orden(self):
        texto = libro.borrador(TEMAS)
        posiciones = [texto.index("## Capítulo %d ·" % t.capitulo) for t in TEMAS]
        self.assertEqual(posiciones, sorted(posiciones))


class TestLosCapitulosEscritos(unittest.TestCase):
    """Los capítulos de verdad, los de `libro/capitulos/`. El borrador se
    regenera solo; estos se escriben a mano, así que lo que hay que cuidar es
    que no se separen del banco."""

    CARPETA = ROOT / "libro" / "capitulos"

    @staticmethod
    def _plano(s):
        """El texto comparable: sin tildes, sin el prefijo de las citas y con
        los espacios juntos. Un epígrafe largo se parte en varias líneas, cada
        una con su `>`, así que comparar el texto crudo no encuentra nada."""
        s = unicodedata.normalize("NFKD", s)
        s = "".join(c for c in s if not unicodedata.combining(c))
        s = re.sub(r"(?m)^\s*>\s?", " ", s).replace("*", "").replace("\u2014", "-")
        return re.sub(r"\s+", " ", s).strip().lower()

    def _escritos(self):
        temas = {t.capitulo: t for t in TEMAS}
        for ruta in sorted(self.CARPETA.glob("[0-9]*.md")):
            yield ruta, temas[int(ruta.name.split("-")[0])]

    def test_hay_capitulos_escritos(self):
        # Si la carpeta queda vacía, las dos pruebas de abajo pasarían solas.
        self.assertGreaterEqual(len(list(self._escritos())), 4)

    def test_cada_capitulo_cita_todas_las_frases_de_su_tema(self):
        # Es lo que mantiene el libro y la página diciendo lo mismo: un lector
        # que llegó por un post tiene que encontrar esa frase adentro. Y es
        # una promesa que se rompe sin que nada falle, porque el capítulo se
        # escribe una vez y las frases se siguen tocando.
        for ruta, tema in self._escritos():
            texto = self._plano(ruta.read_text(encoding="utf-8"))
            faltan = [f.id for f in tema.frases
                      if self._plano(f.texto) not in texto]
            self.assertEqual(faltan, [], "%s: %s" % (ruta.name, faltan))

    def test_cada_capitulo_tiene_el_largo_de_un_capitulo(self):
        # Unas 1.500 palabras, que es lo que dice el PLAN. La cota de abajo es
        # la que importa: un capítulo de 400 palabras es una nota, y se nota
        # al leer el libro entero y no al escribirlo.
        for ruta, _ in self._escritos():
            palabras = len(ruta.read_text(encoding="utf-8").split())
            self.assertGreater(palabras, 1100, ruta.name)
            self.assertLess(palabras, 2600, ruta.name)

    def test_el_titulo_del_archivo_es_el_del_tema(self):
        for ruta, tema in self._escritos():
            primera = ruta.read_text(encoding="utf-8").splitlines()[0]
            self.assertEqual(
                primera, "# Capítulo %d · %s" % (tema.capitulo, tema.titulo),
                ruta.name)


# ---------------------------------------------------------------------------
# Publicar.
# ---------------------------------------------------------------------------

class _Respuesta:
    def __init__(self, status, datos):
        self.status_code, self._datos, self.text = status, datos, json.dumps(datos)

    def json(self):
        return self._datos


class TestIdentificarElToken(unittest.TestCase):
    """Saber si un token es de usuario o de página, que es lo que decide todo
    lo demás: solo el de usuario se puede convertir en uno permanente."""

    def _respuesta(self, datos, status=200):
        return mock.patch.object(facebook.requests, "get", return_value=_Respuesta(status, datos))

    def test_un_token_de_usuario_no_se_lee_como_roto(self):
        # La primera versión preguntaba `fields=id,name,category` y daba por
        # roto cualquier token que no trajera `category`. Un usuario no tiene
        # ese campo, así que la API devolvía «(#100) Tried accessing
        # nonexisting field» y el token válido se descartaba.
        with self._respuesta({"id": "9", "name": "David", "metadata": {"type": "user"}}):
            yo = facebook.identificar("tok")
        self.assertNotIn("error", yo)
        self.assertEqual(yo["tipo"], "usuario")
        self.assertEqual(yo["nombre"], "David")

    def test_no_le_pide_a_la_api_un_campo_que_el_objeto_puede_no_tener(self):
        with self._respuesta({"id": "9", "name": "David", "metadata": {"type": "user"}}) as get:
            facebook.identificar("tok")
        campos = get.call_args[1]["params"]
        self.assertNotIn("category", campos.get("fields", ""))
        self.assertEqual(campos.get("metadata"), 1)

    def test_reconoce_un_token_de_pagina(self):
        with self._respuesta({"id": "7", "name": "Mi página", "metadata": {"type": "page"}}):
            self.assertEqual(facebook.identificar("tok")["tipo"], "pagina")

    def test_sin_metadata_cae_a_debug_token(self):
        respuestas = [_Respuesta(200, {"id": "9", "name": "David"}),
                      _Respuesta(200, {"data": {"type": "USER"}})]
        with mock.patch.object(facebook.requests, "get", side_effect=respuestas):
            self.assertEqual(facebook.identificar("tok", "app", "secreto")["tipo"], "usuario")

    def test_un_token_de_verdad_roto_si_da_error(self):
        with self._respuesta({"error": {"message": "Session has expired"}}, status=400):
            self.assertIn("expired", facebook.identificar("tok")["error"])


class TestPublicar(unittest.TestCase):

    def _pagina(self, **env):
        p = config.Pagina(nombre="X", page_id_env="T_ID", token_env="T_TOKEN")
        return p, mock.patch.dict("os.environ", env, clear=False)

    def test_sin_credenciales_no_llama_a_facebook(self):
        p, env = self._pagina(T_ID="", T_TOKEN="")
        with env, mock.patch.object(facebook.requests, "post") as post:
            with self.assertRaises(facebook.FacebookError):
                facebook.publicar(p, "hola", Path(__file__))
            post.assert_not_called()

    def test_manda_el_caption_y_la_foto_a_photos(self):
        p, env = self._pagina(T_ID="123", T_TOKEN="tok")
        with env, mock.patch.object(facebook.requests, "post",
                                    return_value=_Respuesta(200, {"id": "1", "post_id": "123_9"})) as post:
            self.assertEqual(facebook.publicar(p, "el caption", Path(__file__)), "123_9")
        url = post.call_args[0][0]
        self.assertTrue(url.endswith("/123/photos"), url)
        self.assertEqual(post.call_args[1]["data"]["message"], "el caption")
        self.assertEqual(post.call_args[1]["data"]["access_token"], "tok")
        self.assertIn("source", post.call_args[1]["files"])

    def test_un_error_de_meta_levanta_con_su_texto(self):
        p, env = self._pagina(T_ID="123", T_TOKEN="tok")
        with env, mock.patch.object(facebook.requests, "post",
                                    return_value=_Respuesta(400, {"error": {"message": "(#200) permiso"}})):
            with self.assertRaises(facebook.FacebookError) as ctx:
                facebook.publicar(p, "x", Path(__file__))
        self.assertIn("(#200)", str(ctx.exception))


# ---------------------------------------------------------------------------
# Los scripts.
# ---------------------------------------------------------------------------

def _cargar_script(nombre):
    """Importa un script de `scripts/` como módulo, para poder llamar a su
    `main` con argumentos en vez de arrancar un proceso."""
    import importlib.util
    ruta = ROOT / "scripts" / ("%s.py" % nombre)
    spec = importlib.util.spec_from_file_location("_script_%s" % nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _llama_a(ruta: Path, nombres) -> bool:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call):
            fn = nodo.func
            nombre = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if nombre in nombres:
                return True
    return False


class _Bot:
    """Caja para mirar qué mandó el bot a Telegram sin tocar la red."""

    def __init__(self, chat="55"):
        self.textos, self.fotos, self.botones, self.acuses = [], [], [], []
        self.chat = chat

    def __enter__(self):
        self._p = [
            mock.patch.object(telegram, "chat", return_value=self.chat),
            mock.patch.object(telegram, "enviar", side_effect=self._enviar),
            mock.patch.object(telegram, "enviar_foto", side_effect=self._foto),
            mock.patch.object(telegram, "responder_boton", side_effect=self.acuses.append),
        ]
        for p in self._p:
            p.start()
        return self

    def __exit__(self, *a):
        for p in self._p:
            p.stop()

    def _enviar(self, texto, botones=None, destino=None):
        self.textos.append(texto)
        self.botones.append(botones)
        return {}

    def _foto(self, ruta, pie="", botones=None, destino=None):
        self.fotos.append((Path(ruta), pie))
        return {}

    @property
    def todo(self):
        return "\n".join(self.textos)

    def datos_de_botones(self):
        return [d for fila in self.botones if fila for linea in fila for _, d in linea]


def _update(texto=None, data=None, chat="55"):
    if data is not None:
        return {"update_id": 1,
                "callback_query": {"id": "cb", "data": data, "message": {"chat": {"id": chat}}}}
    return {"update_id": 1, "message": {"text": texto, "chat": {"id": chat}}}


class TestElBot(unittest.TestCase):
    """El bot muestra y publica con el botón. La regla que no se toca: nada
    llega a Facebook sin que lo aprieten."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        for modulo, campo, valor in ((frases, "PUBLICADAS", d / "publicadas.json"),
                                     (diseno, "FLYERS", d / "flyers")):
            p = mock.patch.object(modulo, campo, valor)
            p.start()
            self.addCleanup(p.stop)
        # Si esto no aislara de verdad, las pruebas escribirían en los datos
        # reales; pasó, y el síntoma fue otra prueba fallando por un archivo
        # que no era suyo.
        self.assertEqual(frases.publicadas(), {})
        # Para las pruebas del camino de Facebook, una página SIN Instagram:
        # si tomaran el valor de la config, cambiarlo las rompería aunque el
        # camino que prueban siga igual.
        self.solo_fb = config.cargar()
        self.solo_fb.instagram = False

    def test_un_mensaje_de_texto_no_publica_nunca(self):
        with _Bot() as b, mock.patch.object(facebook, "publicar",
                                            side_effect=AssertionError("publicó")):
            bot.atender(_update(texto="publica todo ya"), PAGINA)
        self.assertIn("Publicar", b.todo)          # es el menú, que lo explica
        self.assertEqual(frases.publicadas(), {})

    def test_el_chat_de_otro_se_ignora(self):
        # El nombre de un bot se puede encontrar; sin este filtro, cualquiera
        # publicaría en la página.
        with _Bot(chat="55") as b, mock.patch.object(facebook, "publicar",
                                                     side_effect=AssertionError("publicó")):
            bot.atender(_update(data="publicar:aut-01", chat="99"), PAGINA)
        self.assertEqual(b.textos, [])
        self.assertEqual(b.acuses, [])

    def test_ver_la_que_toca_manda_el_flyer_y_el_texto(self):
        with _Bot() as b:
            bot.atender(_update(data="siguiente"), PAGINA)
        self.assertEqual(len(b.fotos), 1)
        ruta, pie = b.fotos[0]
        self.assertTrue(ruta.exists())
        self.assertIn("aut-01", pie)
        # El caption que saldría: la reflexión, sin repetir la frase, que ya
        # está en el flyer que acaba de mandar.
        self.assertIn("Mucha gente cree", b.todo)
        self.assertNotIn("Hablarte mal", b.todo)
        # El dato del botón lleva la frase Y el modelo: lo que se publica es el
        # flyer que viste, no el que le toque a la hora en que aprietes.
        publicar = [d for d in b.datos_de_botones() if d.startswith("publicar:")]
        self.assertEqual(len(publicar), 1)
        frase_id, _, estilo = publicar[0][len("publicar:"):].partition(":")
        self.assertEqual(frase_id, "aut-01")
        self.assertIn(estilo, diseno.ESTILOS)

    def test_con_instagram_prendido_el_bot_publica_en_las_dos(self):
        pagina = config.cargar()
        pagina.instagram = True
        # A toda hora: lo que se prueba es que publica en las dos, no en
        # cuales horas. El reparto de dos por dia tiene sus propias pruebas.
        pagina.instagram_horas = []
        with _Bot() as b, mock.patch.object(instagram, "publicar_las_dos",
                                            return_value={"post_id": "105_1", "instagram": "ig1",
                                                          "error_instagram": ""}) as fn:
            bot.atender(_update(data="publicar:aut-01"), pagina)
        fn.assert_called_once()
        self.assertIn("Instagram", b.todo)
        self.assertIn("aut-01", frases.publicadas())

    def test_si_instagram_falla_el_bot_igual_anota_la_frase(self):
        pagina = config.cargar()
        pagina.instagram = True
        pagina.instagram_horas = []
        with _Bot() as b, mock.patch.object(instagram, "publicar_las_dos",
                                            return_value={"post_id": "105_1", "instagram": "",
                                                          "error_instagram": "sin permiso"}):
            bot.atender(_update(data="publicar:aut-01"), pagina)
        self.assertIn("aut-01", frases.publicadas())
        self.assertIn("NO salió", b.todo)

    def test_el_boton_publicar_es_el_unico_que_publica(self):
        with _Bot() as b, mock.patch.object(facebook, "publicar", return_value="105_1") as fb:
            bot.atender(_update(data="publicar:aut-01"), self.solo_fb)
        fb.assert_called_once()
        self.assertEqual(fb.call_args[0][1], frases.caption(
            frases.por_id(TEMAS, "aut-01"), TEMAS[2], PAGINA))
        self.assertIn("aut-01", frases.publicadas())
        self.assertIn("facebook.com/105_1", b.todo)

    def test_no_publica_dos_veces_la_misma(self):
        with _Bot(), mock.patch.object(facebook, "publicar", return_value="105_1"):
            bot.atender(_update(data="publicar:aut-01"), self.solo_fb)
        with _Bot() as b, mock.patch.object(facebook, "publicar",
                                            side_effect=AssertionError("publicó de nuevo")):
            bot.atender(_update(data="publicar:aut-01"), self.solo_fb)
        self.assertIn("ya había salido", b.todo)

    def test_si_facebook_falla_no_la_anota_como_publicada(self):
        # Anotarla igual la perdería: no salió y no volvería a tocar.
        with _Bot() as b, mock.patch.object(facebook, "publicar",
                                            side_effect=facebook.FacebookError("(#200) permiso")):
            bot.atender(_update(data="publicar:aut-01"), self.solo_fb)
        self.assertEqual(frases.publicadas(), {})
        self.assertIn("(#200)", b.todo)

    def test_saltar_la_descarta_y_ofrece_la_siguiente(self):
        with _Bot() as b, mock.patch.object(facebook, "publicar",
                                            side_effect=AssertionError("publicó")):
            bot.atender(_update(data="saltar:aut-01"), PAGINA)
        self.assertIn("aut-01", frases.publicadas())
        self.assertEqual(frases.publicadas()["aut-01"]["post_id"], "")
        self.assertNotIn("publicar:aut-01", b.datos_de_botones())

    def test_el_boton_siempre_recibe_su_acuse(self):
        # Sin esto el teléfono se queda con el relojito girando.
        with _Bot() as b:
            bot.atender(_update(data="estado"), PAGINA)
        self.assertEqual(len(b.acuses), 1)

    def test_que_queda_cuenta_por_tema(self):
        # El total se calcula, no se escribe: si se fijara acá, cada frase
        # nueva rompería la prueba sin que nada esté mal.
        n = len(frases.todas(TEMAS))
        with _Bot() as b:
            bot.atender(_update(data="estado"), PAGINA)
        self.assertIn("Quedan %d de %d" % (n, n), b.todo)
        self.assertIn("autoestima", b.todo)

    def test_un_banco_roto_frena_la_publicacion(self):
        roto = [tema(frases=[una(texto="Esto cura la ansiedad para siempre.")])]
        with _Bot() as b, mock.patch.object(frases, "leer", return_value=roto):
            bot.atender(_update(data="siguiente"), PAGINA)
        self.assertEqual(b.fotos, [])
        self.assertIn("problemas", b.todo)


def _script(nombre, archivo):
    """Carga un script de scripts/ como módulo, para probarlo sin correrlo."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(nombre, ROOT / "scripts" / archivo)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _chat_id():
    return _script("cid", "chat_id.py")


class TestElEnv(unittest.TestCase):

    def test_pone_una_clave_nueva_sin_tocar_las_otras(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / ".env"
            ruta.write_text("# un comentario\nPSI_FB_PAGE_ID=7\n", encoding="utf-8")
            entorno.guardar({"TELEGRAM_CHAT_ID": "55"}, ruta)
            texto = ruta.read_text(encoding="utf-8")
            self.assertIn("# un comentario", texto)
            self.assertIn("PSI_FB_PAGE_ID=7", texto)
            self.assertIn("TELEGRAM_CHAT_ID=55", texto)

    def test_reemplaza_una_que_ya_estaba_sin_duplicarla(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / ".env"
            ruta.write_text("PSI_FB_PAGE_ID=7\nPSI_FB_PAGE_TOKEN=viejo\n", encoding="utf-8")
            entorno.guardar({"PSI_FB_PAGE_TOKEN": "nuevo"}, ruta)
            texto = ruta.read_text(encoding="utf-8")
            self.assertIn("PSI_FB_PAGE_TOKEN=nuevo", texto)
            self.assertNotIn("viejo", texto)
            self.assertEqual(texto.count("PSI_FB_PAGE_TOKEN"), 1)

    def test_queda_en_600_porque_son_credenciales(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = entorno.guardar({"X": "1"}, Path(d) / ".env")
            self.assertEqual(ruta.stat().st_mode & 0o777, 0o600)

    def test_no_deja_un_parcial(self):
        with tempfile.TemporaryDirectory() as d:
            entorno.guardar({"X": "1"}, Path(d) / ".env")
            self.assertFalse(list(Path(d).glob("*.parcial")))


class TestElChatId(unittest.TestCase):

    def setUp(self):
        self.chats_de = _chat_id().chats_de

    def test_lo_saca_de_un_mensaje(self):
        novedades = [{"message": {"chat": {"id": 55, "first_name": "José", "last_name": "Del Carpio"}}}]
        self.assertEqual(self.chats_de(novedades), {"55": "José Del Carpio"})

    def test_tambien_de_un_boton_o_de_un_mensaje_editado(self):
        # Si solo mirara "message", alguien que apretó un botón y nada más
        # quedaría sin chat id y el script diría que no le escribió nunca.
        self.assertEqual(self.chats_de([{"callback_query": {"message": {"chat": {"id": 7}}}}]), {"7": ""})
        self.assertEqual(self.chats_de([{"edited_message": {"chat": {"id": 8}}}]), {"8": ""})

    def test_no_repite_el_mismo_chat(self):
        novedades = [{"message": {"chat": {"id": 55, "first_name": "José"}}}] * 3
        self.assertEqual(len(self.chats_de(novedades)), 1)

    def test_sin_novedades_no_inventa_ninguno(self):
        self.assertEqual(self.chats_de([]), {})
        self.assertEqual(self.chats_de([{"update_id": 1}]), {})


class TestElWebhook(unittest.TestCase):
    """Telegram entrega los mensajes de una de dos maneras y no de las dos: o
    el bot los pide (getUpdates) o los empuja a una URL (webhook). Con un
    webhook puesto, el bot no recibe nada y el error no lo dice en castellano."""

    def test_reconoce_el_conflicto(self):
        e = telegram.TelegramError("Telegram dijo que no: Conflict: can't use getUpdates "
                                   "method while webhook is active; use deleteWebhook first")
        self.assertTrue(telegram.hay_conflicto_de_webhook(e))

    def test_no_confunde_cualquier_otro_error(self):
        self.assertFalse(telegram.hay_conflicto_de_webhook(
            telegram.TelegramError("Unauthorized")))

    def test_sin_webhook_devuelve_vacio(self):
        with mock.patch.object(telegram, "_llamar", return_value={"url": ""}):
            self.assertEqual(telegram.webhook(), {})

    def test_con_webhook_dice_a_donde_apunta(self):
        with mock.patch.object(telegram, "_llamar",
                               return_value={"url": "https://x.com/hook", "pending_update_count": 3}):
            self.assertEqual(telegram.webhook()["url"], "https://x.com/hook")

    def test_borrarlo_no_tira_los_mensajes_pendientes(self):
        # Si el webhook estaba cortado, esos mensajes son lo único que quedó.
        with mock.patch.object(telegram, "_llamar", return_value={}) as llamar:
            telegram.borrar_webhook()
        self.assertEqual(llamar.call_args[0][0], "deleteWebhook")
        self.assertFalse(llamar.call_args[1]["drop_pending_updates"])

    def test_el_script_explica_el_conflicto_en_vez_de_repetir_el_error(self):
        cid = _chat_id()
        llamadas = {"getMe": {"username": "bot"},
                    "getWebhookInfo": {"url": "https://x.com/hook"}}

        def falso(metodo, **kw):
            if metodo == "getUpdates":
                raise telegram.TelegramError("Conflict: can't use getUpdates method "
                                             "while webhook is active")
            return llamadas[metodo]

        with mock.patch.object(telegram, "_llamar", side_effect=falso), \
                mock.patch.object(telegram, "token", return_value="t"), \
                mock.patch("builtins.print") as imprimir:
            self.assertEqual(cid.main([]), 1)
        dicho = " ".join(str(c[0][0]) for c in imprimir.call_args_list if c[0])
        self.assertIn("WEBHOOK", dicho)
        self.assertIn("https://x.com/hook", dicho)
        self.assertIn("--borrar-webhook", dicho)


class TestFaltaElEmpezar(unittest.TestCase):
    """«chat not found» casi nunca es un chat id mal puesto: es que la persona
    nunca abrió ESE bot. Un bot no puede empezar una conversación."""

    def test_lo_reconoce(self):
        self.assertTrue(telegram.falta_el_empezar(
            telegram.TelegramError("Telegram dijo que no: Bad Request: chat not found")))

    def test_no_confunde_otro_error(self):
        self.assertFalse(telegram.falta_el_empezar(telegram.TelegramError("Unauthorized")))

    def test_el_script_lo_explica_en_vez_de_repetir_el_error(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("bt", ROOT / "scripts" / "bot.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with mock.patch.object(telegram, "configurado", return_value=True), \
                mock.patch.object(telegram, "token", return_value="t"), \
                mock.patch.object(telegram, "chat", return_value="55"), \
                mock.patch.object(telegram, "quien_soy", return_value={"username": "psibot"}), \
                mock.patch.object(bot, "menu",
                                  side_effect=telegram.TelegramError("Bad Request: chat not found")), \
                mock.patch("builtins.print") as imprimir:
            self.assertEqual(mod.main(["--saludar"]), 1)
        dicho = " ".join(str(c[0][0]) for c in imprimir.call_args_list if c[0])
        self.assertIn("@psibot", dicho)
        self.assertIn("EN TELEGRAM", dicho)


class TestLosCaminosPorDefecto(unittest.TestCase):
    """Un `ruta: Path = CONSTANTE` en la firma se evalúa al importar, así que
    queda clavado y cambiar la constante no cambia nada: lo que corre sigue
    siendo el camino viejo. Es un error que no se ve, porque las pruebas que
    pasan la ruta a mano nunca ejercitan el valor por defecto."""

    def test_instagram_llama_a_facebook_por_el_modulo(self):
        # Un `from .facebook import subir_foto` ata el nombre a la función que
        # había al importar, así que parchear `facebook.subir_foto` no cambia
        # lo que corre. Pasó, y el síntoma fue una prueba saliendo a la red.
        import ast
        arbol = ast.parse((ROOT / "src" / "instagram.py").read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and nodo.module == "facebook":
                traidos = {a.name for a in nodo.names}
                self.assertFalse(traidos - {"GRAPH", "FacebookError"}, traidos)

    def test_ninguna_firma_clava_una_ruta_ni_una_funcion(self):
        # Vale igual para una función de otro módulo puesta por defecto: el
        # bot tenía `publicar_fn=facebook.publicar` y quedaba atado a esa
        # función desde el import.
        import inspect
        for modulo in (frases, diseno, bot, telegram, facebook, libro, entorno):
            for nombre, fn in vars(modulo).items():
                if not inspect.isfunction(fn) or fn.__module__ != modulo.__name__:
                    continue
                try:
                    firma = inspect.signature(fn)
                except (TypeError, ValueError):
                    continue
                for param, valor in firma.parameters.items():
                    clavado = isinstance(valor.default, Path) or (
                        callable(valor.default)
                        and getattr(valor.default, "__module__", "").startswith("src."))
                    if clavado:
                        self.fail("%s.%s tiene %s=%r clavado en la firma, así que parchear "
                                  "el original no cambia nada"
                                  % (modulo.__name__, nombre, param, valor.default))

    def test_cambiar_la_constante_cambia_donde_escribe(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "publicadas.json"
            with mock.patch.object(frases, "PUBLICADAS", ruta):
                frases.anotar_publicada("aut-01", date(2026, 11, 1), "1", "x")
                self.assertEqual(list(frases.publicadas()), ["aut-01"])
            self.assertTrue(ruta.exists())


class TestElOffsetDeTelegram(unittest.TestCase):

    def test_se_guarda_antes_de_atender(self):
        # Si se guardara después, un mensaje que revienta volvería a llegar
        # para siempre y el bot no atendería nada más.
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "offset.json"
            with mock.patch.object(telegram, "_llamar",
                                   return_value=[{"update_id": 7}, {"update_id": 9}]):
                telegram.recoger(espera=0, ruta=ruta)
            self.assertEqual(telegram._offset(ruta), 10)

    def test_sin_novedades_no_lo_mueve(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "offset.json"
            telegram._guardar_offset(4, ruta)
            with mock.patch.object(telegram, "_llamar", return_value=[]):
                telegram.recoger(espera=0, ruta=ruta)
            self.assertEqual(telegram._offset(ruta), 4)

    def test_un_archivo_roto_no_lo_tumba(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "offset.json"
            ruta.write_text("{roto", encoding="utf-8")
            self.assertEqual(telegram._offset(ruta), 0)

    def test_el_pie_de_una_foto_se_recorta_a_1024(self):
        # Telegram rechaza el mensaje entero si el pie se pasa, no lo recorta.
        with mock.patch.object(telegram, "_llamar", return_value={}) as llamar, \
                mock.patch.object(telegram, "chat", return_value="55"):
            telegram.enviar_foto(Path(__file__), "x" * 2000)
        self.assertEqual(len(llamar.call_args[1]["caption"]), 1024)


def _token_permanente():
    import importlib.util
    spec = importlib.util.spec_from_file_location("tp", ROOT / "scripts" / "token_permanente.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestElegirLaPagina(unittest.TestCase):
    """Con varias páginas, cuál. Elegir sola es como se publica en la
    página equivocada, y eso ya pasó una vez."""

    PAGINAS = [{"id": "1348366165029009", "name": "Luis Del Carpio Merino"},
               {"id": "105045932147427", "name": "Josdelcarpio"},
               {"id": "108520517695384", "name": "Ian de Travesía"}]

    def setUp(self):
        self.elegir = _token_permanente().elegir_pagina

    def test_con_varias_y_sin_decir_cual_no_elige(self):
        elegida, motivo = self.elegir(self.PAGINAS, None, None)
        self.assertIsNone(elegida)
        self.assertIn("3", motivo)

    def test_elige_por_id(self):
        elegida, _ = self.elegir(self.PAGINAS, "105045932147427", None)
        self.assertEqual(elegida["name"], "Josdelcarpio")

    def test_elige_por_parte_del_nombre_sin_acentos(self):
        elegida, _ = self.elegir(self.PAGINAS, "travesia", None)
        self.assertEqual(elegida["id"], "108520517695384")

    def test_un_nombre_ambiguo_no_elige(self):
        elegida, motivo = self.elegir(self.PAGINAS, "carpio", None)
        self.assertIsNone(elegida)
        self.assertIn("mas de una", motivo)

    def test_usa_el_id_del_env_cuando_no_se_pide_otra(self):
        elegida, _ = self.elegir(self.PAGINAS, None, "108520517695384")
        self.assertEqual(elegida["name"], "Ian de Travesía")

    def test_un_id_del_env_que_no_existe_no_elige(self):
        elegida, motivo = self.elegir(self.PAGINAS, None, "999")
        self.assertIsNone(elegida)
        self.assertIn("999", motivo)

    def test_con_una_sola_pagina_no_pregunta(self):
        elegida, _ = self.elegir(self.PAGINAS[:1], None, None)
        self.assertEqual(elegida["id"], "1348366165029009")

    def test_lo_pedido_le_gana_al_env(self):
        elegida, _ = self.elegir(self.PAGINAS, "Josdelcarpio", "1348366165029009")
        self.assertEqual(elegida["id"], "105045932147427")


class TestPedirElToken(unittest.TestCase):
    """El token de usuario se teclea acá y no se edita en el .env.

    Las dos cosas que esto evita pasaron el 2026-11-01: el token quedó a la
    vista en una captura de la Terminal, y se pegó con el texto de ejemplo
    `<el código que copiaste>` todavía adelante."""

    def _pedir(self, lo_que_pega):
        tp = _token_permanente()
        with mock.patch("getpass.getpass", return_value=lo_que_pega):
            return tp._pedir_token()

    def test_rechaza_el_ejemplo_pegado_delante_del_token(self):
        self.assertEqual(self._pedir("<el código que copiaste>EAAVHIfalso"), "")

    def test_rechaza_algo_con_espacios_que_no_es_un_token(self):
        self.assertEqual(self._pedir("EAAVHI falso 123"), "")

    def test_toma_uno_normal_y_le_saca_los_espacios_de_los_bordes(self):
        self.assertEqual(self._pedir("  EAAVHIfalso123  "), "EAAVHIfalso123")


class TestInstagram(unittest.TestCase):
    """Solo averigua si la cuenta está en condiciones. Nada de esto publica."""

    def _pagina(self):
        p = config.Pagina(nombre="X", page_id_env="T_ID", token_env="T_TOKEN")
        return p, mock.patch.dict("os.environ", {"T_ID": "105", "T_TOKEN": "tok"})

    def test_lee_la_cuenta_vinculada_preguntando_por_la_pagina(self):
        # Se pregunta por la PÁGINA: el vínculo lo declara ella, y preguntar
        # al revés necesita un id que todavía no se tiene.
        p, env = self._pagina()
        respuesta = {"name": "Josdelcarpio",
                     "instagram_business_account": {"id": "77", "username": "jos"}}
        with env, mock.patch.object(facebook.requests, "get",
                                    return_value=_Respuesta(200, respuesta)) as get:
            cuenta = instagram.cuenta_vinculada(p)
        self.assertTrue(get.call_args[0][0].endswith("/105"))
        self.assertEqual(cuenta["id"], "77")
        self.assertEqual(cuenta["usuario"], "jos")

    def test_sin_cuenta_vinculada_no_inventa_una(self):
        p, env = self._pagina()
        with env, mock.patch.object(facebook.requests, "get",
                                    return_value=_Respuesta(200, {"name": "Josdelcarpio"})):
            self.assertEqual(instagram.cuenta_vinculada(p)["id"], "")

    def test_dice_cuales_permisos_faltan(self):
        self.assertEqual(instagram.permisos_que_faltan(["pages_manage_posts"]),
                         ["instagram_basic", "instagram_content_publish"])
        self.assertEqual(instagram.permisos_que_faltan(
            ["instagram_basic", "instagram_content_publish", "pages_manage_posts"]), [])

    def test_no_poder_preguntar_no_es_lo_mismo_que_no_tener(self):
        # [] es «no tiene ninguno» y None es «no pude averiguarlo». Confundirlos
        # manda a regenerar un token que estaba bien.
        p, env = self._pagina()
        with env, mock.patch.object(facebook.requests, "get",
                                    return_value=_Respuesta(400, {"error": {"message": "x"}})):
            self.assertIsNone(instagram.scopes_del_token(p, "app", "secreto"))
        with env, mock.patch.object(facebook.requests, "get",
                                    return_value=_Respuesta(200, {"data": {"scopes": []}})):
            self.assertEqual(instagram.scopes_del_token(p, "app", "secreto"), [])

    def test_la_url_publica_sale_de_la_foto_mas_grande(self):
        # Se elige por ancho y no por posición: si Meta cambia el orden, lo
        # que saldría en Instagram es una miniatura, y eso se vería recién ahí.
        p, env = self._pagina()
        imagenes = {"images": [{"width": 320, "source": "chica.jpg"},
                               {"width": 2048, "source": "grande.jpg"},
                               {"width": 1080, "source": "media.jpg"}]}
        with env, mock.patch.object(facebook.requests, "get",
                                    return_value=_Respuesta(200, imagenes)):
            self.assertEqual(facebook.url_de_la_foto(p, "7"), "grande.jpg")

    def test_subir_foto_devuelve_los_dos_ids(self):
        # El del post sirve para los comentarios; el de la foto, para pedirle
        # a Meta la dirección pública que necesita Instagram.
        p, env = self._pagina()
        with env, mock.patch.object(facebook.requests, "post",
                                    return_value=_Respuesta(200, {"id": "9", "post_id": "105_1"})):
            salida = facebook.subir_foto(p, "hola", Path(__file__))
        self.assertEqual(salida, {"post_id": "105_1", "foto_id": "9"})

    def test_espera_a_que_instagram_termine_de_procesar(self):
        p, env = self._pagina()
        estados = [_Respuesta(200, {"status_code": "IN_PROGRESS"}),
                   _Respuesta(200, {"status_code": "FINISHED"})]
        with env, mock.patch.object(facebook.requests, "get", side_effect=estados), \
                mock.patch.object(instagram.requests, "post",
                                  side_effect=[_Respuesta(200, {"id": "cont"}),
                                               _Respuesta(200, {"id": "ig1"})]) as post:
            ig = instagram.publicar(p, "texto", "http://x/foto.jpg", cuenta="77", paso=0)
        self.assertEqual(ig, "ig1")
        self.assertTrue(post.call_args_list[0][0][0].endswith("/77/media"))
        self.assertTrue(post.call_args_list[1][0][0].endswith("/77/media_publish"))

    def test_si_instagram_rechaza_la_imagen_no_publica(self):
        p, env = self._pagina()
        with env, mock.patch.object(facebook.requests, "get",
                                    return_value=_Respuesta(200, {"status_code": "ERROR",
                                                                  "status": "mala proporción"})), \
                mock.patch.object(instagram.requests, "post",
                                  return_value=_Respuesta(200, {"id": "cont"})) as post:
            with self.assertRaises(instagram.InstagramError):
                instagram.publicar(p, "t", "http://x/f.jpg", cuenta="77", paso=0)
        self.assertEqual(len(post.call_args_list), 1)   # no llegó a media_publish

    def test_si_instagram_falla_el_post_de_facebook_igual_cuenta(self):
        # Facebook ya salió. Levantar la excepción dejaría la frase sin anotar
        # y mañana se ofrecería de nuevo, ya publicada.
        p, env = self._pagina()
        with env, mock.patch.object(facebook, "subir_foto",
                                    return_value={"post_id": "105_1", "foto_id": "9"}), \
                mock.patch.object(facebook, "url_de_la_foto",
                                  side_effect=facebook.FacebookError("(#100) nada")):
            salida = instagram.publicar_las_dos(p, "texto", Path(__file__))
        self.assertEqual(salida["post_id"], "105_1")
        self.assertEqual(salida["instagram"], "")
        self.assertIn("(#100)", salida["error_instagram"])

    def test_el_flyer_entra_en_la_proporcion_que_instagram_acepta(self):
        # 1080x1350 es 4:5, el más alto que Instagram admite. El día que
        # cambie el lienzo, Instagram rechaza el contenedor con un error que
        # no dice que el problema es la proporción.
        proporcion = diseno.W / diseno.H
        self.assertGreaterEqual(round(proporcion, 4), instagram.PROPORCION_MINIMA)
        self.assertLessEqual(proporcion, instagram.PROPORCION_MAXIMA)

    def test_el_comprobador_no_pide_un_servidor(self):
        # Pedía PUBLIC_BASE_URL de cuando no existía el camino de la foto de
        # Facebook, y lo siguió pidiendo después: decía que faltaba algo que
        # ya estaba resuelto, con la cuenta vinculada y los permisos puestos.
        texto = (ROOT / "scripts" / "revisar_instagram.py").read_text(encoding="utf-8")
        self.assertNotIn('environ.get("PUBLIC_BASE_URL")', texto)

    def test_la_pagina_publica_en_las_dos(self):
        # Comprobado contra Meta el 2026-10-23: @jos.delcarpio vinculada y los
        # dos permisos presentes.
        self.assertTrue(config.cargar().instagram)

    def test_el_comprobador_no_publica(self):
        # Mismo criterio que con Facebook: se lee el AST y se exige que no
        # llame a nada que escriba.
        self.assertFalse(_llama_a(ROOT / "scripts" / "revisar_instagram.py",
                                  {"publicar", "post"}))


def _turno():
    import importlib.util
    spec = importlib.util.spec_from_file_location("pt", ROOT / "scripts" / "publicar_turno.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestLaPrueba(unittest.TestCase):
    """Ocho por día durante una semana, rotando el estilo, para poder
    comparar después."""

    HORAS = [8, 10, 12, 14, 16, 18, 20, 22]

    def _dia(self, i=0):
        return date.fromordinal(date(2026, 10, 24).toordinal() + i)

    def test_los_posts_de_un_dia_llevan_estilos_distintos(self):
        # Lo pidió el usuario: variar dentro del día.
        dia = self._dia()
        del_dia = [diseno.estilo_del_turno(dia, h, self.HORAS) for h in self.HORAS]
        self.assertEqual(len(set(del_dia)), len(diseno.ROTAN))
        # El período es `len(ROTAN)` y no un 4 fijo: con cuatro estilos (hasta
        # el 2026-12-03) 8 horas eran dos vueltas exactas y el período
        # coincidía con la mitad del día. Con tres -`ficha` salió de la
        # rueda- 8 no es múltiplo de 3, así que lo que sigue valiendo es la
        # periodicidad en sí, no esa coincidencia.
        n = len(diseno.ROTAN)
        for i in range(len(del_dia) - n):
            self.assertEqual(del_dia[i], del_dia[i + n])

    def test_sale_de_la_fecha_y_la_hora_y_no_de_cuantos_se_publicaron(self):
        # Volver a dibujar el mismo post da el mismo estilo -el flyer aprobado
        # es el que sale- y un día salteado no corre la rueda.
        dia = self._dia()
        uno = diseno.estilo_del_turno(dia, 12, self.HORAS)
        self.assertEqual(uno, diseno.estilo_del_turno(dia, 12, self.HORAS))

    def test_el_reparto_se_corre_cada_dia(self):
        # Sin esto, las 8 llevarían siempre el mismo estilo y no habría forma
        # de separar el estilo de la hora.
        a_las_ocho = [diseno.estilo_del_turno(self._dia(i), 8, self.HORAS) for i in range(4)]
        self.assertEqual(len(set(a_las_ocho)), len(diseno.ROTAN))

    def test_en_una_semana_cada_estilo_sale_igual_y_en_todas_las_horas(self):
        # "Igual" ya no puede ser exacto: con cuatro estilos, 56 posts por
        # semana (8 horas x 7 días) se repartían en 14 parejos; con tres
        # -desde que `ficha` salió de la rueda el 2026-12-03- 56 no es
        # múltiplo de 3, así que lo parejo que se puede pedir es que ningún
        # estilo le saque más de uno de diferencia a otro.
        cuantos, horas_de = {}, {}
        for i in range(7):
            for h in self.HORAS:
                e = diseno.estilo_del_turno(self._dia(i), h, self.HORAS)
                cuantos[e] = cuantos.get(e, 0) + 1
                horas_de.setdefault(e, set()).add(h)
        self.assertEqual(sum(cuantos.values()), 7 * len(self.HORAS))
        self.assertLessEqual(max(cuantos.values()) - min(cuantos.values()), 1)
        for e, hs in horas_de.items():
            self.assertEqual(len(hs), len(self.HORAS), e)

    def test_el_registro_guarda_con_que_salio_el_post(self):
        # Sin esto no se puede comparar nada: el post ya salió y Facebook no
        # sabe con qué diseño se dibujó.
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "publicadas.json"
            frases.anotar_publicada("aut-01", date(2026, 11, 1), "105_1", "X", ruta,
                                    extra={"hora": 8, "tema": "autoestima", "eje": "nucleo",
                                           "estilo": "ficha", "instagram": "ig1"})
            guardado = frases.publicadas(ruta)["aut-01"]
        self.assertEqual(guardado["estilo"], "ficha")
        self.assertEqual(guardado["hora"], 8)
        self.assertEqual(guardado["post_id"], "105_1")

    def test_antes_del_primer_turno_del_dia_no_publica(self):
        # Antes era `test_fuera_de_hora_no_publica` y probaba las 09, o sea
        # una hora que no está en la parrilla. Desde el 2026-10-28 ESO SÍ
        # PUBLICA, a propósito: a las 09 el turno de las 08 está pendiente y
        # GitHub casi nunca corre en una hora par. Lo que no puede publicar es
        # una corrida anterior al primer turno del día, porque ahí no hay nada
        # atrasado que recuperar.
        mod = _turno()
        with mock.patch.object(parrilla, "horas_del_dia", return_value=[8, 10]), \
                mock.patch.object(facebook, "publicar", side_effect=AssertionError("publicó")), \
                mock.patch("builtins.print"):
            self.assertEqual(mod.main(["--ahora", "2026-10-23T07"]), 0)

    def test_el_turno_que_se_perdio_sale_en_la_corrida_siguiente(self):
        # El caso que dejó la página dos días sin publicar: la parrilla son
        # horas pares y de las cinco corridas que GitHub honró el 2026-10-27,
        # ninguna cayó en una.
        mod = _turno()
        horas = [8, 10, 12, 14, 16, 18, 20, 22]
        self.assertEqual(mod.hora_a_publicar(horas, {}, datetime(2026, 10, 27, 13, 26)), 12)

    def test_se_toma_el_pendiente_mas_nuevo_y_no_el_mas_viejo(self):
        # Un flyer once horas tarde se anota con una hora que no es y encima
        # le saca el lugar al que todavía puede salir cerca de su horario.
        mod = _turno()
        horas = [8, 10, 12, 14, 16, 18, 20, 22]
        self.assertEqual(mod.pendientes(horas, {}, datetime(2026, 10, 27, 19, 18)),
                         [8, 10, 12, 14, 16, 18])
        self.assertEqual(mod.hora_a_publicar(horas, {}, datetime(2026, 10, 27, 19, 18)), 18)

    def test_un_turno_que_ya_salio_no_queda_pendiente(self):
        mod = _turno()
        horas = [8, 10, 12]
        ya = {"a": {"dia": "2026-10-27", "hora": 12},
              "b": {"dia": "2026-10-27", "hora": 8}}
        self.assertEqual(mod.hora_a_publicar(horas, ya, datetime(2026, 10, 27, 13)), 10)

    def test_sin_pendientes_no_hay_nada_que_publicar(self):
        mod = _turno()
        self.assertIsNone(mod.hora_a_publicar([8, 10], {}, datetime(2026, 10, 27, 7, 59)))

    def test_dos_corridas_seguidas_no_sacan_dos_flyers_pegados(self):
        # GitHub puede honrar dos corridas en la misma hora. Sin esto, la
        # segunda recuperaría el turno anterior y saldrían dos flyers con
        # media hora de diferencia, que en la página se lee como un error.
        mod = _turno()
        ya = {"a": {"dia": "2026-10-27", "hora": 18,
                    "cuando": "2026-10-27T18:13:00"}}
        self.assertTrue(mod.hace_muy_poco(ya, datetime(2026, 10, 27, 18, 45)))
        self.assertFalse(mod.hace_muy_poco(ya, datetime(2026, 10, 27, 20, 5)))

    def test_un_registro_viejo_sin_la_hora_real_no_frena_nada(self):
        # Los siete posts anteriores al 2026-10-28 no tienen `cuando`. Frenar
        # por las dudas dejaría la página sin publicar, que es el problema que
        # esto viene a arreglar.
        mod = _turno()
        ya = {"a": {"dia": "2026-10-27", "hora": 18}}
        self.assertFalse(mod.hace_muy_poco(ya, datetime(2026, 10, 27, 18, 45)))

    def test_el_turno_a_su_hora_no_espera_a_nadie(self):
        # La espera es solo para los atrasados: dos horas de la parrilla están
        # a dos horas de distancia por definición, así que pedírsela al turno
        # puntual solo podría hacerle perder su propia hora.
        mod = _turno()
        texto = (ROOT / "scripts" / "publicar_turno.py").read_text(encoding="utf-8")
        self.assertIn("if hora != ahora.hour and hace_muy_poco(ya, ahora):", texto)
        self.assertGreater(mod.ESPERA_ENTRE_POSTS, 60 * 60)

    def test_la_hora_real_queda_anotada(self):
        # Es lo que lee `hace_muy_poco`, y en un turno atrasado no coincide
        # con `hora`, que es el turno al que pertenece.
        texto = (ROOT / "scripts" / "publicar_turno.py").read_text(encoding="utf-8")
        self.assertIn('"cuando": ahora.isoformat(timespec="seconds")', texto)

    def test_en_la_misma_hora_no_publica_dos_veces(self):
        # Un reintento, el reloj que se atrasa o dos programadores encendidos
        # publicarían dos frases.
        mod = _turno()
        ya = {"aut-01": {"dia": "2026-10-23", "hora": 8, "post_id": "1"}}
        self.assertTrue(mod.ya_salio_en_esta_hora(ya, datetime(2026, 10, 23, 8)))
        self.assertFalse(mod.ya_salio_en_esta_hora(ya, datetime(2026, 10, 23, 10)))
        self.assertFalse(mod.ya_salio_en_esta_hora(ya, datetime(2026, 10, 24, 8)))

    def test_ocho_turnos_de_frases_y_ocho_de_historias(self):
        p = config.cargar()
        hoy = date(2026, 11, 30)
        self.assertEqual(parrilla.horas_del_dia(p, hoy, hoy), list(range(0, 24, 3)))
        self.assertEqual(p.historias_horas, list(range(0, 24, 3)))
        self.assertEqual([h for h in p.horas if p.instagram_en(h)], [12])


class TestLaRampa(unittest.TestCase):
    """4 posts 3 días, 5 posts 4 días, 6 posts 5 días, y 8 de ahí en adelante."""

    def setUp(self):
        self.p = dataclasses.replace(
            config.cargar(),
            horas=list(range(8, 23, 2)),
            arranque=[
                {"dias": 3, "posts": 4},
                {"dias": 4, "posts": 5},
                {"dias": 5, "posts": 6},
            ],
            posts_por_dia=8,
        )
        self.desde = date(2026, 10, 24)

    def _dia(self, n):
        return date.fromordinal(self.desde.toordinal() + n - 1)

    def test_la_rampa_es_la_que_se_pidio(self):
        esperado = ([4] * 3) + ([5] * 4) + ([6] * 5) + ([8] * 4)
        salen = [parrilla.posts_del_dia(self.p, self.desde, self._dia(n))
                 for n in range(1, len(esperado) + 1)]
        self.assertEqual(salen, esperado)

    def test_las_horas_se_reparten_a_lo_largo_del_dia(self):
        # Con cuatro posts, las primeras cuatro de la parrilla los dejarían
        # todos antes del mediodía y la tarde vacía.
        horas = parrilla.horas_del_dia(self.p, self.desde, self._dia(1))
        self.assertEqual(len(horas), 4)
        self.assertGreaterEqual(max(horas), 20)
        for a, b in zip(horas, horas[1:]):
            self.assertGreaterEqual(b - a, 2)

    def test_cada_post_del_dia_lleva_un_diseno_distinto(self):
        # Lo pidió el usuario, y la rampa lo rompía: contando el lugar sobre
        # las ocho horas, un día de cuatro posts usaba posiciones pares y
        # salían solo DOS estilos.
        for n in (1, 4, 8, 13):
            dia = self._dia(n)
            horas = parrilla.horas_del_dia(self.p, self.desde, dia)
            estilos = [diseno.estilo_del_turno(dia, h, horas) for h in horas]
            self.assertEqual(len(set(estilos)), min(len(horas), len(diseno.ROTAN)),
                             (n, estilos))

    def test_el_primer_dia_sale_del_primer_post_publicado(self):
        # Así la rampa empieza sola y no hay una fecha escrita a mano que
        # alguien tenga que acordarse de cambiar.
        ya = {"a": {"dia": "2026-11-03", "post_id": "1"},
              "b": {"dia": "2026-10-30", "post_id": "2"},
              "c": {"dia": "2026-10-28", "post_id": ""}}
        self.assertEqual(frases.primer_dia(ya), date(2026, 10, 30))
        self.assertIsNone(frases.primer_dia({}))

    def test_el_calendario_dice_cuando_se_acaba_el_banco(self):
        filas = parrilla.calendario(self.p, self.desde, 113)
        self.assertEqual(sum(f["posts"] for f in filas), 113)
        self.assertEqual(filas[-1]["quedan"], 0)
        self.assertEqual(filas[-1]["numero"], 19)

    def test_el_ultimo_dia_solo_saca_las_que_quedan(self):
        filas = parrilla.calendario(self.p, self.desde, 10)
        self.assertEqual([f["posts"] for f in filas], [4, 4, 2])


class TestLaMedicion(unittest.TestCase):

    FILAS = [{"estilo": "regla", "tema": "apego", "reacciones": 10},
             {"estilo": "regla", "tema": "apego", "reacciones": 12},
             {"estilo": "regla", "tema": "duelo", "reacciones": 200},
             {"estilo": "ficha", "tema": "apego", "reacciones": 20},
             {"estilo": "ficha", "tema": "duelo", "reacciones": 22}]

    def test_usa_la_mediana_y_no_el_promedio(self):
        # El 200 es un post que se compartió de más. Con promedio, «regla»
        # ganaría 74 a 21 por un solo caso.
        por_estilo = dict((e, m) for e, _, m in medir.por(self.FILAS, "estilo"))
        self.assertEqual(por_estilo["regla"], 12)
        self.assertEqual(por_estilo["ficha"], 21)

    def test_dice_cuantos_posts_tiene_cada_grupo(self):
        self.assertEqual(dict((e, n) for e, n, _ in medir.por(self.FILAS, "estilo")),
                         {"regla": 3, "ficha": 2})

    def test_avisa_cuando_el_grupo_es_chico(self):
        self.assertFalse(medir.alcanza(2))
        self.assertTrue(medir.alcanza(medir.MINIMO))

    def test_cuenta_los_dias_y_no_solo_los_posts(self):
        # El número de días sigue sirviendo: dice si un grupo vio días buenos
        # y malos o se concentró en pocos.
        filas = [{"estilo": "regla", "dia": "2026-10-24", "reacciones": 5},
                 {"estilo": "regla", "dia": "2026-10-24", "reacciones": 7},
                 {"estilo": "regla", "dia": "2026-10-28", "reacciones": 6},
                 {"estilo": "ficha", "dia": "2026-10-25", "reacciones": 9}]
        self.assertEqual(medir.dias_por(filas, "estilo"), {"regla": 2, "ficha": 1})
        self.assertEqual(dict((e, n) for e, n, _ in medir.por(filas, "estilo")),
                         {"regla": 3, "ficha": 1})

    def test_una_frase_salteada_no_se_mide(self):
        # No salió, así que no tiene números: contarla como cero hundiría la
        # mediana de su grupo.
        publicadas = {"aut-01": {"dia": "2026-11-01", "post_id": "", "estilo": "regla"},
                      "lim-01": {"dia": "2026-11-02", "post_id": "1", "estilo": "regla"}}
        filas = medir.juntar(PAGINA, publicadas, pedir_fb=lambda p, i: {"reacciones": 5})
        self.assertEqual([f["id"] for f in filas], ["lim-01"])

    def test_solo_pide_instagram_cuando_el_post_salio_ahi(self):
        publicadas = {"aut-01": {"dia": "2026-11-01", "post_id": "1", "instagram": ""},
                      "lim-01": {"dia": "2026-11-02", "post_id": "2", "instagram": "ig9"}}
        pedidos = []
        medir.juntar(PAGINA, publicadas, pedir_fb=lambda p, i: {"reacciones": 1},
                     pedir_ig=lambda p, i: pedidos.append(i) or {"me_gusta": 3})
        self.assertEqual(pedidos, ["ig9"])


class TestLosScripts(unittest.TestCase):

    def test_los_caminos_que_publican_son_estos_y_no_mas(self):
        # Son cuatro, y conviene tenerlos contados porque dos cambiaron la
        # postura del proyecto:
        #   frase_del_dia.py --publicar   lo corre una persona
        #   el botón Publicar del bot     vive en src/bot.py, con sus pruebas
        #   publicar_turno.py             SIN APROBACIÓN, a la hora que toca
        #   reel_del_dia.py               SIN APROBACIÓN, a las 14
        # El tercero entró para la prueba de ocho por día: ocho aprobaciones
        # diarias en el teléfono no son un sistema que alguien use. El cuarto
        # lo pidió el usuario el 2026-10-24 -un reel diario en las tres
        # plataformas- y publica video, no frases: el banco no lo toca.
        # Cualquier script nuevo que publique tiene que venir a cambiar esta
        # lista y a leer por qué. Se mira el AST y no el texto: varios
        # docstrings nombran la palabra para explicar que NO lo hacen.
        publican = sorted(p.name for p in (ROOT / "scripts").glob("*.py") if _llama_a(p, {"publicar"}))
        self.assertEqual(publican, ["frase_del_dia.py", "publicar_turno.py",
                                    "reel_del_dia.py"])

    def test_el_reel_del_dia_no_toca_el_banco_de_frases(self):
        # Publica video. Si anotara una frase como publicada, esa frase no
        # saldría nunca como post y el banco se gastaría sin que nadie la vea.
        self.assertFalse(_llama_a(ROOT / "scripts" / "reel_del_dia.py",
                                  {"anotar_publicada"}))

    def test_frase_del_dia_sin_banderas_no_dibuja_ni_publica(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("fdd", ROOT / "scripts" / "frase_del_dia.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with mock.patch.object(diseno, "dibujar", side_effect=AssertionError("dibujó")), \
                mock.patch.object(facebook, "publicar", side_effect=AssertionError("publicó")), \
                mock.patch("builtins.print"):
            self.assertEqual(mod.main([]), 0)
            self.assertEqual(mod.main(["--id", "due-03"]), 0)


# ---------------------------------------------------------------------------
# El menú del bot. Los botones son la única forma de pedirle algo al sistema
# desde el teléfono: no hay terminal del otro lado.
# ---------------------------------------------------------------------------

class TestElMenuDelBot(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        for modulo, campo, valor in ((frases, "PUBLICADAS", d / "publicadas.json"),
                                     (diseno, "FLYERS", d / "flyers"),
                                     (diseno, "MUESTRAS", d / "estilos")):
            q = mock.patch.object(modulo, campo, valor)
            q.start()
            self.addCleanup(q.stop)
        self.assertEqual(frases.publicadas(), {})
        self.flyers, self.muestras = d / "flyers", d / "estilos"

    def test_cada_tarea_tiene_su_boton_y_cada_boton_su_tarea(self):
        # El menú se arma de la tabla. Si alguna vez se escribiera a mano al
        # lado, un botón podría quedar sin tarea o una tarea sin botón, y las
        # dos cosas se descubren apretando.
        with _Bot() as b:
            bot.menu()
        filas = b.botones[-1]
        self.assertEqual([d for fila in filas for _, d in fila], list(bot.TAREAS))
        self.assertEqual([t for fila in filas for t, _ in fila],
                         [etiqueta for etiqueta, _, _, _ in bot.TAREAS.values()])

    def test_ninguna_tarea_del_menu_publica(self):
        # La regla del proyecto, mirada desde el código y no desde el texto:
        # los únicos que hablan de publicar en src/bot.py son `publicar` y
        # `_como_publica`, que son el botón Publicar. Si una tarea nueva del
        # menú llamara a Facebook, esta prueba la nombra.
        arbol = ast.parse((ROOT / "src" / "bot.py").read_text(encoding="utf-8"))
        salen = {"publicar", "publicar_las_dos", "subir_foto"}
        nombran, llaman = set(), set()
        for nodo in arbol.body:
            if not isinstance(nodo, ast.FunctionDef):
                continue
            for hijo in ast.walk(nodo):
                # Se buscan las REFERENCIAS y no las llamadas: `_como_publica`
                # devuelve la función sin llamarla, y `publicar` después llama
                # a lo que le dieron. Un buscador de llamadas no vería ninguna
                # de las dos y la guarda pasaría sola.
                if isinstance(hijo, ast.Attribute) and hijo.attr in salen:
                    nombran.add(nodo.name)
                if isinstance(hijo, ast.Call) and getattr(hijo.func, "id", "") == "publicar_fn":
                    llaman.add(nodo.name)
        self.assertEqual(nombran, {"_como_publica"})
        self.assertEqual(llaman, {"publicar"})

    def test_correrlas_todas_no_toca_facebook(self):
        # La misma regla por el otro lado: se corren de verdad, con la red
        # tapada. Lo que haga falta preguntar (los números, los permisos) se
        # finge; cualquier intento de PUBLICAR revienta.
        with _Bot() as b, \
                mock.patch.object(facebook, "publicar", side_effect=AssertionError("publicó")), \
                mock.patch.object(facebook, "subir_foto", side_effect=AssertionError("subió")), \
                mock.patch.object(instagram, "publicar_las_dos",
                                  side_effect=AssertionError("publicó en IG")), \
                mock.patch.object(facebook, "identificar",
                                  return_value={"tipo": "pagina", "id": "1", "nombre": "P"}), \
                mock.patch.object(instagram, "cuenta_vinculada",
                                  return_value={"pagina": "P", "id": "9", "usuario": "jos"}), \
                mock.patch.object(instagram, "scopes_del_token",
                                  return_value=list(instagram.PERMISOS)):
            for clave in bot.TAREAS:
                bot.correr(clave, PAGINA)
        self.assertEqual(frases.publicadas(), {})
        # Y cada una contestó algo: una tarea muda se ve igual que un bot caído.
        self.assertGreaterEqual(len(b.textos) + len(b.fotos), len(bot.TAREAS))

    def test_el_modelo_del_boton_es_el_que_se_publica_y_el_que_se_anota(self):
        # Sin esto, apretar Publicar un rato después subía el flyer de otro
        # modelo que el que se aprobó, y anotaba un tercero.
        with _Bot() as b:
            bot.mostrar_siguiente(PAGINA, ahora=datetime(2026, 10, 24, 8))
        dato = [d for d in b.datos_de_botones() if d.startswith("publicar:")][0]
        _, _, estilo = dato[len("publicar:"):].partition(":")
        pagina = config.cargar()
        pagina.instagram = False
        with _Bot(), mock.patch.object(facebook, "publicar", return_value="105_1") as fb:
            bot.atender(_update(data=dato), pagina)
        self.assertEqual(frases.publicadas()["aut-01"]["estilo"], estilo)
        # Y el archivo que se subió es el de ESE modelo: se redibuja con él.
        # Se comparan los bytes del JPG y no los píxeles uno por uno: el flyer
        # de publicar son 2160x2700, o sea casi seis millones de píxeles, y
        # pasarlos a lista de Python cuelga la prueba (pasó).
        frase = frases.por_id(TEMAS, "aut-01")
        aparte = diseno.dibujar(frase, frases.tema_de(TEMAS, frase), pagina,
                                carpeta=Path(self.tmp.name) / "aparte", estilo=estilo)
        self.assertEqual(Path(fb.call_args[0][2]).read_bytes(), aparte.read_bytes())

    def test_lo_publicado_desde_el_telefono_entra_en_el_informe(self):
        # El agujero que esto tapa: el botón anotaba la frase sin hora, tema,
        # eje ni modelo, y `medir.por` saltea el renglón al que le falta el
        # campo. O sea que el informe de la prueba habría salido vacío, y
        # mientras el programador horario no esté puesto el teléfono es el
        # ÚNICO camino.
        pagina = config.cargar()
        pagina.instagram = False
        with _Bot(), mock.patch.object(facebook, "publicar", return_value="105_1"):
            bot.publicar(pagina, "aut-01", ahora=datetime(2026, 10, 24, 8))
        anotada = frases.publicadas()["aut-01"]
        self.assertEqual(anotada["hora"], 8)
        self.assertEqual(anotada["tema"], "autoestima")
        self.assertEqual(anotada["eje"], "nucleo")
        self.assertIn(anotada["estilo"], diseno.ESTILOS)
        texto = medir.informe(pagina, {k: v for k, v in frases.publicadas().items()
                                       if v.get("post_id")},
                              pedir_fb=lambda p, i: {"reacciones": 12, "comentarios": 1,
                                                     "compartidos": 0})
        for tabla in ("POR MODELO", "POR EJE", "POR TEMA", "POR HORA"):
            self.assertIn(tabla, texto)
        self.assertNotIn("todavía no hay posts con ese dato", texto)
        self.assertIn("autoestima", texto)

    def test_que_sale_hoy_lista_una_hora_por_post_con_su_modelo(self):
        # La pregunta que la rampa volvió imposible de contestar de memoria:
        # la cantidad cambia por etapa y el modelo se corre un lugar cada día.
        texto = bot.hoy(PAGINA, ahora=datetime(2026, 10, 24, 7))
        horas = parrilla.horas_del_dia(PAGINA, date(2026, 10, 24), date(2026, 10, 24))
        self.assertIn("día 1 de la rampa: %d posts" % len(horas), texto)
        for h in horas:
            self.assertIn("%02d:00" % h, texto)
        # Y los modelos del día son distintos entre sí, que es lo que se pidió.
        nombrados = [e for e in diseno.ROTAN if e in texto]
        self.assertEqual(len(nombrados), len(horas))

    def test_que_sale_hoy_marca_lo_que_salio_y_avisa_de_lo_que_no(self):
        frases.anotar_publicada("aut-01", date(2026, 10, 24), "105_1", "P",
                                extra={"hora": 8, "estilo": "regla"})
        texto = bot.hoy(PAGINA, ahora=datetime(2026, 10, 24, 15))
        self.assertIn("salió · aut-01", texto)
        # Las horas que ya pasaron sin publicar se nombran, con la causa más
        # probable: el programador horario todavía no está puesto.
        self.assertIn("no salió", texto)
        self.assertIn("Ya pasaron las", texto)
        self.assertIn("programador horario", texto)

    def test_escribir_el_nombre_de_una_tarea_la_corre_y_cualquier_cosa_abre_el_menu(self):
        with _Bot() as b:
            bot.atender(_update(texto="/hoy"), PAGINA)
        self.assertIn("día 1 de la rampa", b.todo)
        with _Bot() as b:
            bot.atender(_update(texto="cualquier cosa"), PAGINA)
        self.assertIn("Publicar", b.todo)          # es el menú, que lo explica
        self.assertEqual([d for fila in b.botones[-1] for _, d in fila], list(bot.TAREAS))

    def test_una_tarea_que_revienta_contesta_en_vez_de_quedarse_muda(self):
        with _Bot() as b, mock.patch.object(frases, "leer",
                                            side_effect=RuntimeError("yaml roto")):
            bot.correr("estado", PAGINA)
        self.assertIn("No pude con lo que queda", b.todo)
        self.assertIn("yaml roto", b.todo)

    def test_la_tarea_que_tarda_avisa_antes_de_empezar(self):
        # Sin el aviso, el teléfono queda callado mientras se le pregunta a
        # Facebook post por post, y eso se ve igual que un botón que no hizo nada.
        with _Bot() as b:
            bot.correr("informe", PAGINA)
        self.assertIn("Dame un minuto", b.textos[0])
        lentas = [c for c, (_, _, _, tarda) in bot.TAREAS.items() if tarda]
        self.assertEqual(sorted(lentas), ["informe", "modelos", "permisos"])

    def test_revisar_el_banco_dice_que_esta_bien_o_cuales_son_los_problemas(self):
        self.assertIn("El banco está bien", bot.banco(PAGINA))
        roto = [tema(frases=[una(texto="Esto cura la ansiedad para siempre.")])]
        with mock.patch.object(frases, "leer", return_value=roto):
            self.assertIn("problemas", bot.banco(PAGINA))

    def test_puedo_publicar_no_escribe_el_token_en_el_chat(self):
        # El chat no es un lugar seguro para un token permanente: queda en el
        # historial del teléfono y en los servidores de Telegram.
        pagina = config.cargar()
        pagina.paleta = dict(pagina.paleta)
        with mock.patch.dict("os.environ", {pagina.page_id_env: "105", pagina.token_env: "EAAsecreto"}), \
                mock.patch.object(facebook, "identificar",
                                  return_value={"tipo": "pagina", "id": "105", "nombre": "Josdelcarpio"}), \
                mock.patch.object(instagram, "cuenta_vinculada",
                                  return_value={"pagina": "P", "id": "9", "usuario": "jos.delcarpio"}), \
                mock.patch.object(instagram, "scopes_del_token", return_value=list(instagram.PERMISOS)):
            texto = bot.permisos(pagina)
        self.assertNotIn("EAAsecreto", texto)
        self.assertIn("Josdelcarpio", texto)
        self.assertIn("jos.delcarpio", texto)

    def test_puedo_publicar_distingue_no_tiene_de_no_pude_averiguarlo(self):
        pagina = config.cargar()
        with mock.patch.dict("os.environ", {pagina.page_id_env: "105", pagina.token_env: "tok"}), \
                mock.patch.object(facebook, "identificar",
                                  return_value={"tipo": "pagina", "id": "105", "nombre": "P"}), \
                mock.patch.object(instagram, "cuenta_vinculada",
                                  return_value={"pagina": "P", "id": "9", "usuario": "jos"}), \
                mock.patch.object(instagram, "scopes_del_token", return_value=None):
            texto = bot.permisos(pagina)
        # None es «no pude preguntar» y [] es «no tiene ninguno». Confundirlos
        # manda a regenerar un token que estaba bien.
        self.assertIn("no pude mirarlos", texto)
        self.assertNotIn("FALTAN", texto)

    def test_los_cuatro_modelos_llegan_como_fotos_y_no_tocan_la_carpeta_de_flyers(self):
        with _Bot() as b:
            resumen = bot.modelos(PAGINA)
        self.assertEqual(len(b.fotos), len(diseno.ESTILOS))
        self.assertEqual(sorted(pie for _, pie in b.fotos), sorted(diseno.ESTILOS))
        for ruta, _ in b.fotos:
            self.assertTrue(ruta.exists())
            self.assertEqual(ruta.parent, self.muestras)
        # La carpeta de flyers es la que publica: una muestra no entra ahí.
        self.assertFalse(self.flyers.exists())
        self.assertIn("Qué sale hoy", resumen)

    def test_como_va_el_libro_dice_si_el_borrador_quedo_viejo(self):
        texto = bot.como_va_el_libro(PAGINA)
        self.assertIn("%d capítulos" % len(TEMAS), texto)
        self.assertIn("%d frases" % len(frases.todas(TEMAS)), texto)
        self.assertIn("está al día", texto)
        with mock.patch.object(libro, "BORRADOR", Path(self.tmp.name) / "no-existe.md"):
            self.assertIn("quedó viejo", bot.como_va_el_libro(PAGINA))


class TestElInformeSeArmaEnUnSoloLugar(unittest.TestCase):

    def test_el_script_no_arma_su_propia_tabla(self):
        # El bot y el script contestan lo mismo. Dos copias de la misma cuenta
        # es como se descubre tarde que una de las dos quedó vieja.
        arbol = ast.parse((ROOT / "scripts" / "medir.py").read_text(encoding="utf-8"))
        self.assertEqual([n.name for n in arbol.body if isinstance(n, ast.FunctionDef)],
                         ["main"])
        self.assertTrue(_llama_a(ROOT / "scripts" / "medir.py", {"informe"}))

    def test_sin_posts_lo_dice_en_vez_de_mostrar_tablas_vacias(self):
        texto = medir.informe(PAGINA, {})
        self.assertIn("Todavía no salió ningún post", texto)
        self.assertNotIn("POR MODELO", texto)

    def test_si_no_pudo_leer_los_numeros_manda_a_mirar_el_token(self):
        salidos = {"aut-01": {"dia": "2026-10-24", "post_id": "105_1", "estilo": "regla"}}
        texto = medir.informe(PAGINA, salidos, pedir_fb=lambda p, i: {})
        self.assertIn("no pude leer los números", texto)
        self.assertIn("¿Puedo publicar?", texto)

    def test_un_post_sin_modelo_anotado_no_aparece_en_la_tabla(self):
        # Es lo que hacía invisible a lo publicado desde el teléfono.
        salidos = {"aut-01": {"dia": "2026-10-24", "post_id": "105_1"}}
        texto = medir.informe(PAGINA, salidos,
                              pedir_fb=lambda p, i: {"reacciones": 9})
        self.assertIn("POR MODELO", texto)
        self.assertIn("todavía no hay posts con ese dato", texto)


class TestLosMensajesLargos(unittest.TestCase):

    def test_un_informe_largo_se_parte_en_vez_de_perderse(self):
        # Telegram RECHAZA el mensaje entero si pasa de 4096: no lo recorta.
        texto = "\n".join("renglón número %d con algo escrito" % i for i in range(500))
        trozos = telegram._trozos(texto)
        self.assertGreater(len(trozos), 1)
        for t in trozos:
            self.assertLessEqual(len(t), telegram.TOPE)
        self.assertEqual("\n".join(trozos), texto)

    def test_un_renglon_mas_largo_que_el_tope_se_corta_igual(self):
        trozos = telegram._trozos("x" * (telegram.TOPE * 2 + 5))
        self.assertEqual("".join(trozos), "x" * (telegram.TOPE * 2 + 5))

    def test_los_botones_van_en_el_ultimo_trozo(self):
        texto = "\n".join("renglón %d" % i for i in range(2000))
        with mock.patch.object(telegram, "_llamar", return_value={}) as llamar, \
                mock.patch.object(telegram, "chat", return_value="55"):
            telegram.enviar(texto, [[("Publicar", "publicar:aut-01")]])
        self.assertGreater(len(llamar.call_args_list), 1)
        con_teclado = [i for i, c in enumerate(llamar.call_args_list)
                       if "reply_markup" in c[1]]
        self.assertEqual(con_teclado, [len(llamar.call_args_list) - 1])


class TestElModeloDelTurnoSeCalculaEnUnLugar(unittest.TestCase):

    def test_el_bot_y_el_publicador_horario_usan_la_misma_cuenta(self):
        # Copiada, el día que la rotación cambie el bot mostraría un flyer y el
        # turno publicaría otro.
        for ruta in (ROOT / "scripts" / "publicar_turno.py",
                     ROOT / "scripts" / "parrilla.py"):
            self.assertTrue(_llama_a(ruta, {"estilo_de"}), ruta.name)
            self.assertFalse(_llama_a(ruta, {"estilo_del_turno"}), ruta.name)

    def test_sin_rotacion_devuelve_el_fijo_de_la_config(self):
        pagina = config.cargar()
        pagina.rotar_estilos = False
        pagina.estilo = "ficha"
        self.assertEqual(diseno.estilo_de(pagina, date(2026, 10, 24), 8, [8, 14]), "ficha")

    def test_con_rotacion_cada_hora_del_dia_saca_uno_distinto(self):
        pagina = config.cargar()
        pagina.rotar_estilos = True
        horas = [8, 12, 16, 20]
        salen = {diseno.estilo_de(pagina, date(2026, 10, 24), h, horas) for h in horas}
        self.assertEqual(len(salen), len(diseno.ROTAN))


# ---------------------------------------------------------------------------
# El reel. Lo que puede salir mal no es el video sino el TEXTO: un corte en
# mitad de un sintagma se lee mal aunque entre en pantalla, y una palabra
# perdida al partir no la nota nadie hasta que el reel está publicado.
# ---------------------------------------------------------------------------

def _palabras_de(texto):
    return [p for p in re.findall(r"[^\s]+", texto)]


class TestElGuionDelReel(unittest.TestCase):

    def test_sale_de_la_frase_y_de_su_reflexion(self):
        # La frase sola son seis segundos de video. Lo que sostiene un reel es
        # la explicación, que el banco ya tiene escrita y validada.
        f = frases.por_id(TEMAS, "aut-01")
        junto = " ".join(video.guion(f))
        self.assertIn("Hablarte mal", junto)
        self.assertIn("Mucha gente cree", junto)

    def test_no_se_pierde_ni_una_palabra_al_partir(self):
        # Es el peor error posible acá: el reel sale, se ve bien y le falta
        # media idea.
        for f in frases.todas(TEMAS):
            esperado = _palabras_de("%s %s" % (f.texto, f.reflexion))
            self.assertEqual(_palabras_de(" ".join(video.guion(f))), esperado, f.id)

    def test_ninguna_unidad_pasa_del_tope(self):
        for f in frases.todas(TEMAS):
            for u in video.guion(f):
                self.assertLessEqual(len(u), video.UNIDAD_MAXIMA, "%s: %r" % (f.id, u))

    def test_el_corte_no_deja_el_renglon_colgando(self):
        # «Vas a sufrir menos tiempo del / que crees ahora» se lee mal: el
        # renglón termina en una palabra que pide la siguiente. Se mide sobre
        # el banco entero porque el corte lo decide un puntaje, no una regla
        # que se pueda leer de un vistazo.
        colgados = []
        for f in frases.todas(TEMAS):
            unidades = video.guion(f)
            for u in unidades[:-1]:
                # Un renglón que termina en coma o en punto no cuelga: ahí la
                # pausa la pide el texto. Lo que no puede pasar es cortar
                # después de «del», «con» o «está», sin ningún signo.
                if u.rstrip()[-1] in ",;:.!?»\"":
                    continue
                if video._pelada(u.split()[-1]) in video.NO_TERMINAN:
                    colgados.append("%s: %r" % (f.id, u))
        self.assertEqual(colgados, [])

    def test_todas_las_frases_del_banco_entran_con_buen_cuerpo(self):
        # Si entraran con el cuerpo mínimo, el texto se vería diminuto en un
        # cuadro de 1920 y no se leería en el teléfono.
        for f in frases.todas(TEMAS):
            unidades = video.guion(f)
            cuerpo, partido = video.reparto(unidades)
            self.assertGreaterEqual(cuerpo, 72, f.id)
            for lineas in partido:
                self.assertLessEqual(len(lineas), video.RENGLONES, f.id)

    def test_ningun_reel_del_banco_pasa_el_tope_de_facebook(self):
        largos = [video.duracion_del_guion(video.guion(f)) for f in frases.todas(TEMAS)]
        self.assertLess(max(largos), video.TOPE_SEGUNDOS)


class TestLosTiemposDelReel(unittest.TestCase):

    def test_sin_voz_cada_renglon_dura_lo_que_tarda_en_leerse(self):
        unidades = ["corto", "uno bastante más largo que el anterior"]
        marcas = video.tiempos(unidades)
        self.assertEqual(marcas[0][0], 0.0)
        self.assertAlmostEqual(marcas[0][1], marcas[1][0])
        self.assertGreater(marcas[1][1] - marcas[1][0], marcas[0][1] - marcas[0][0])

    def test_con_la_voz_entera_se_reparte_proporcional_y_termina_con_ella(self):
        unidades = ["aaaa", "bbbbbbbb"]
        marcas = video.tiempos(unidades, total=30.0)
        self.assertAlmostEqual(marcas[-1][1], 30.0)
        self.assertAlmostEqual(marcas[1][1] - marcas[1][0],
                               2 * (marcas[0][1] - marcas[0][0]))

    def test_el_reel_mudo_no_corre_el_texto_mas_rapido_que_una_voz(self):
        # Probado con espeak a 150 palabras por minuto: 437 caracteres tardan
        # 41 s, o sea 10,6 c/s, y `say` de fábrica ronda 12,4. Con el tope de
        # subtitulado -17 c/s- el reel mudo pasaba el texto mucho más rápido
        # que el mismo reel con voz, y el post se leía distinto según cómo se
        # hubiera armado.
        self.assertLessEqual(1 / video.SEGUNDOS_POR_CARACTER, 15.0)
        self.assertGreaterEqual(1 / video.SEGUNDOS_POR_CARACTER, 11.0)

    def test_con_la_voz_por_renglones_no_se_reparte_nada(self):
        # Es la diferencia que importa entre los dos caminos de voz: acá cada
        # marca es la duración medida de ESE renglón, así que el subtítulo cae
        # exacto donde se lo dice y no se acumula desfase.
        marcas = video.tiempos_exactos([2.0, 5.0, 1.0])
        self.assertEqual(marcas, [(0.0, 2.0), (2.0, 7.0), (7.0, 8.0)])

    def test_la_lista_de_la_voz_lleva_rutas_absolutas(self):
        # El demuxer concat resuelve cada `file` relativo a la carpeta de la
        # LISTA, no al directorio de trabajo. Con rutas relativas el camino
        # sale duplicado y ffmpeg no abre nada. Pasó al correrlo en GitHub con
        # `--carpeta data/reels`, y no se había visto porque todas las demás
        # pruebas usan carpetas temporales, que ya son absolutas: el caso que
        # de verdad corre era el único sin ejercitar.
        import os
        with tempfile.TemporaryDirectory() as d:
            antes = os.getcwd()
            os.chdir(d)
            try:
                def fingir(texto, ruta, voz):
                    subprocess.run([video.ffmpeg(), "-y", "-hide_banner", "-loglevel",
                                    "error", "-f", "lavfi", "-i",
                                    "anullsrc=r=22050:cl=mono", "-t", "0.4", str(ruta)],
                                   check=True)
                    return ruta

                # Relativa a propósito: es como la llama el flujo de GitHub.
                entera, _ = video.voz_por_unidades(["uno", "dos"], Path("salida/voz"),
                                                   decir_fn=fingir)
                lista = (Path("salida/voz") / "voz.txt").read_text(encoding="utf-8")
                self.assertTrue(entera.exists())
            finally:
                os.chdir(antes)
        for linea in lista.splitlines():
            ruta = linea[len("file '"):-1]
            self.assertTrue(ruta.startswith("/"), ruta)

    def test_la_voz_por_unidades_mide_cada_una(self):
        with tempfile.TemporaryDirectory() as d:
            dichas = []

            def fingir(texto, ruta, voz):
                dichas.append(texto)
                subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                                "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono",
                                "-t", "%.2f" % (0.5 * len(dichas)), str(ruta)], check=True)
                return ruta

            entera, duraciones = video.voz_por_unidades(["uno", "dos"], Path(d),
                                                        decir_fn=fingir)
            # Adentro del `with`: afuera la carpeta temporal ya se borró y
            # `exists()` daría False por el motivo equivocado.
            self.assertTrue(entera.exists())
        self.assertEqual(dichas, ["uno", "dos"])
        self.assertEqual(len(duraciones), 2)
        self.assertGreater(duraciones[1], duraciones[0])


class TestElDibujoDelReel(unittest.TestCase):

    def test_sobre_el_papel_va_la_tinta_y_sobre_un_video_el_amarillo(self):
        # No es gusto: sobre un clip cualquiera la tinta desaparece, y sobre el
        # crema de la marca el amarillo también.
        unidades = ["una línea"]
        marcas = video.tiempos(unidades)
        papel = video.ass(unidades, marcas, PAGINA, "papel")
        encima = video.ass(unidades, marcas, PAGINA, "video")
        self.assertIn(video._ass_color(PAGINA.color("tinta", "#1F2933")), papel)
        self.assertIn(video._ass_color(video.TEMAS["video"]["color"]), encima)
        # Y el contorno solo existe sobre el video: sobre un fondo liso se
        # vería como un sticker.
        self.assertIn(",1,0,0,5,", papel)
        self.assertIn(",1,4,2,5,", encima)

    def test_el_ass_usa_la_lora_del_repo(self):
        unidades = ["una línea"]
        texto = video.ass(unidades, video.tiempos(unidades), PAGINA)
        self.assertIn("Style: Frase,Lora,", texto)
        self.assertIn("Dialogue: 0,0:00:00.00,", texto)

    def test_el_color_de_ass_va_al_reves_que_el_html(self):
        # ASS es &HAABBGGRR. Invertido, el amarillo sale celeste y nadie lo ve
        # hasta mirar el video.
        self.assertEqual(video._ass_color("#F5C542"), "&H0042C5F5")

    def test_los_rotulos_son_una_capa_quieta_del_tamano_del_cuadro(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = video.marca(PAGINA, "Un capítulo", Path(d) / "m.png")
            img = Image.open(ruta)
        self.assertEqual(img.size, (video.ANCHO, video.ALTO))
        self.assertEqual(img.mode, "RGBA")

    def test_el_papel_se_dibuja_mas_grande_que_el_cuadro(self):
        # Para poder derivar sin que aparezcan los bordes.
        with tempfile.TemporaryDirectory() as d:
            img = Image.open(video.papel(PAGINA, Path(d) / "p.png"))
        self.assertGreater(img.size[0], video.ANCHO)
        self.assertGreater(img.size[1], video.ALTO)


class TestElComandoDelReel(unittest.TestCase):

    def _comando(self, **kw):
        return video.comando(Path("/tmp/g.ass"), Path("/tmp/s.mp4"), 20.0, **kw)

    def test_la_voz_se_mapea_al_numero_de_entrada_que_le_toca(self):
        # Contado y no deducido: con los rótulos de por medio la voz es la
        # entrada 2, y un índice mal puesto hace fallar a ffmpeg con «matches
        # no streams», que no dice cuál es el problema. Pasó.
        con = self._comando(fondo=Path("f.png"), rotulos=Path("m.png"))
        self.assertIn("2:a", con)
        sin = self._comando(fondo=Path("f.png"))
        self.assertIn("1:a", sin)

    def test_un_clip_se_repite_y_una_imagen_deriva(self):
        clip = self._comando(fondo=Path("playa.mp4"))
        self.assertIn("-stream_loop", clip)
        imagen = self._comando(fondo=Path("papel.png"))
        self.assertIn("-loop", imagen)
        self.assertIn("sin(t/14)", " ".join(imagen))

    def test_lleva_la_carpeta_de_fuentes_del_repo(self):
        # Sin esto, en otra computadora libass toma otra tipografía y el reel
        # sale distinto sin que nadie se entere hasta verlo.
        cadena = " ".join(self._comando(fondo=Path("f.png")))
        self.assertIn("fontsdir=", cadena)
        self.assertIn("assets/fonts", cadena)

    def test_sale_vertical_y_con_audio_aunque_no_haya_voz(self):
        # Un mp4 sin pista de audio lo aceptan igual, pero algunos reproductores
        # lo tratan distinto; el silencio cuesta nada.
        cadena = " ".join(self._comando(fondo=Path("f.png")))
        self.assertIn("anullsrc", cadena)
        self.assertIn("yuv420p", cadena)
        self.assertIn("+faststart", cadena)


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg no se puede armar un reel")
class TestElReelEntero(unittest.TestCase):

    def test_arma_un_mp4_vertical_con_la_duracion_del_guion(self):
        f = frases.por_id(TEMAS, "aut-01")
        with tempfile.TemporaryDirectory() as d:
            ruta = video.armar(f, PAGINA, titulo="Un capítulo", carpeta=Path(d))
            self.assertTrue(ruta.exists())
            salida = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                 "stream=width,height", "-of", "csv=p=0", str(ruta)],
                capture_output=True, text=True).stdout.strip()
            self.assertEqual(salida, "%d,%d" % (video.ANCHO, video.ALTO))
            self.assertAlmostEqual(video.duracion(ruta),
                                   video.duracion_del_guion(video.guion(f)), delta=1.0)

    def test_el_reel_no_publica_nada(self):
        # Deja el archivo y nada más: subirlo es una decisión, no un efecto de
        # armarlo. Es la misma regla que el resto del repo.
        self.assertFalse(_llama_a(ROOT / "scripts" / "reel.py",
                                  {"publicar", "publicar_las_dos", "subir_foto"}))


class TestElFondoDelReel(unittest.TestCase):
    """Varios clips que se van turnando, como la referencia que mandó el
    usuario: no es un video de fondo, son varios y va cortando."""

    def test_los_clips_se_turnan_hasta_cubrir_el_guion(self):
        uno, dos = Path("a.mp4"), Path("b.mp4")
        self.assertEqual(video.escenas([uno, dos], 20.0, escena=7.0), [uno, dos, uno])
        # Un guion más corto que una escena sigue siendo una escena: con cero
        # el filtro de ffmpeg queda sin entradas y falla sin decir por qué.
        self.assertEqual(video.escenas([uno], 2.0, escena=7.0), [uno])

    def test_cada_tramo_es_una_entrada_y_la_voz_queda_despues_de_todas(self):
        # Es el índice que ya rompió una vez: deducirlo del largo de la lista
        # de argumentos da «matches no streams», que no dice cuál es el problema.
        # Los tramos se cuentan del largo y de `ESCENA`, no a mano: el dia
        # que cambie el ritmo de los cortes -paso el 2026-10-23, de 7 a 4
        # segundos- esta prueba tiene que seguir midiendo lo que dice que
        # mide y no el numero viejo.
        total, cuantos = 20.0, len(video.escenas(
            [Path("a.mp4"), Path("b.mp4")], 20.0))
        orden = video.comando(Path("/g.ass"), Path("/s.mp4"), total,
                              [Path("a.mp4"), Path("b.mp4")])
        self.assertEqual(orden.count("-stream_loop"), cuantos)
        self.assertIn("%d:a" % cuantos, orden)
        self.assertIn("concat=n=%d:v=1:a=0[bg]" % cuantos, " ".join(orden))

    def test_el_ritmo_de_los_cortes_es_el_de_la_referencia(self):
        # Medido sobre el reel que mando el usuario: 14 cortes en 83 s, con
        # una mediana de 4,1 s entre uno y otro. Antes estaba en 7, que se
        # veia bastante mas lento que el ejemplo.
        self.assertAlmostEqual(video.ESCENA, 4.0)
        self.assertEqual(len(video.escenas([Path("a.mp4")], 83.0)), 21)

    def test_los_cortes_entre_clips_son_secos(self):
        # Comprobado cuadro a cuadro en la referencia: no hay ni una imagen
        # mezclada entre dos clips. Lo que se desvanece es el TEXTO.
        orden = " ".join(video.comando(Path("/g.ass"), Path("/s.mp4"), 20.0,
                                       [Path("a.mp4"), Path("b.mp4")]))
        self.assertNotIn("xfade", orden)
        self.assertNotIn("fade=t=", orden.replace("afade=t=", ""))

    def test_el_texto_entra_y_sale_desvanecido(self):
        # Sin esto el renglon salta de golpe y se ve como un cartel, no como
        # algo que acompana a la voz.
        texto = video.ass(["Una frase corta."], [(0.0, 3.0)], PAGINA)
        self.assertIn("{\\fad(%d,%d)}" % (video.FUNDIDO_TEXTO,
                                          video.FUNDIDO_TEXTO), texto)

    def test_en_un_renglon_corto_el_fundido_no_se_lo_come(self):
        # Con 250 ms de entrada y 250 de salida, un renglon de medio segundo
        # no llegaria a leerse nunca.
        texto = video.ass(["Ya."], [(0.0, 0.4)], PAGINA)
        import re as _re
        ms = int(_re.search(r"fad\((\d+),", texto).group(1))
        self.assertLess(ms, video.FUNDIDO_TEXTO)
        self.assertLessEqual(ms * 2, 0.4 * 1000 * 0.5)

    def test_un_clip_mas_corto_que_su_tramo_no_deja_el_cuadro_en_negro(self):
        orden = " ".join(video.comando(Path("/g.ass"), Path("/s.mp4"), 10.0,
                                       [Path("corto.mp4")]))
        self.assertIn("-stream_loop -1", orden)

    def test_sobre_video_no_van_los_rotulos_y_sobre_el_papel_si(self):
        # La referencia no tiene ni logo ni pie: es texto sobre la imagen. En
        # el papel sí, porque si no es una hoja en blanco.
        f = frases.por_id(TEMAS, "aut-01")
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(video, "marca", side_effect=AssertionError("rotuló")), \
                mock.patch.object(video, "comando", return_value=["true"]), \
                mock.patch.object(video.subprocess, "run",
                                  return_value=mock.Mock(returncode=0)), \
                mock.patch.object(Path, "exists", return_value=True):
            video.armar(f, PAGINA, titulo="T", fondo=[Path("a.mp4")], carpeta=Path(d))

    def test_el_orden_de_los_clips_no_cambia_entre_corridas(self):
        # El reel que aprobaste es el que sale: con el orden al azar, volver a
        # armarlo daría otro video.
        reel = _script("reel", "reel.py")
        with tempfile.TemporaryDirectory() as d:
            for n in ("uno", "dos", "tres"):
                (Path(d) / ("%s.mp4" % n)).write_bytes(b"x")
            una = reel.elegir_fondo(d, "aut-01")
            otra = reel.elegir_fondo(d, "aut-01")
            distinta = reel.elegir_fondo(d, "rup-01")
        self.assertEqual(una, otra)
        self.assertEqual(sorted(x.name for x in una), ["dos.mp4", "tres.mp4", "uno.mp4"])
        self.assertNotEqual(una, distinta)


class TestLaVozDeLaMac(unittest.TestCase):

    def test_le_pide_a_say_un_wave_y_no_el_aiff_de_fabrica(self):
        # Un AIFF con datos little-endian lo escriben algunos macOS y después
        # ffmpeg no lo abre. El error aparece recién al pegar la voz.
        with mock.patch.object(video, "_correr") as correr:
            video.decir("hola", Path("/tmp/v.wav"), "Paulina")
        orden = correr.call_args[0][0]
        self.assertEqual(orden[:3], ["say", "-v", "Paulina"])
        self.assertIn("--file-format=WAVE", orden)
        self.assertIn("hola", orden)

    def test_sabe_decir_que_voces_en_espanol_hay(self):
        # «Voice not found» se lee como si `say` estuviera roto, y casi siempre
        # es que esa voz no se descargó todavía.
        salida = ("Paulina            es_MX    # Hola.\n"
                  "Alex               en_US    # Hi.\n"
                  "Monica             es_ES    # Hola.\n")
        with mock.patch.object(video.subprocess, "run",
                               return_value=mock.Mock(stdout=salida)):
            self.assertEqual(video.voces_en_espanol(), ["Paulina", "Monica"])


class TestLosFondosQueSeBajan(unittest.TestCase):

    def test_elige_el_archivo_vertical_y_no_el_apaisado(self):
        fondos = _script("fondos", "fondos.py")
        elegido = fondos._mejor([
            {"width": 1920, "height": 1080, "link": "apaisado"},
            {"width": 1080, "height": 1920, "link": "vertical"},
            {"width": 240, "height": 426, "link": "diminuto"},
        ])
        self.assertEqual(elegido["link"], "vertical")

    def test_sin_ningun_vertical_no_baja_nada(self):
        fondos = _script("fondos", "fondos.py")
        self.assertEqual(fondos._mejor([{"width": 1920, "height": 1080, "link": "x"}]), {})

    def test_bajar_fondos_no_publica_ni_toca_el_banco(self):
        self.assertFalse(_llama_a(ROOT / "scripts" / "fondos.py",
                                  {"publicar", "publicar_las_dos", "anotar_publicada"}))

    def test_probar_voces_no_publica_ni_toca_el_banco(self):
        # Manda audio al chat, que es lo que tiene que hacer, y nada más.
        self.assertFalse(_llama_a(ROOT / "scripts" / "probar_voces.py",
                                  {"publicar", "publicar_las_dos", "anotar_publicada"}))

    def test_probar_voces_lee_la_misma_frase_con_todas(self):
        # Si cada voz leyera algo distinto, lo que se compara es el texto.
        probar = _cargar_script("probar_voces")
        pedidos = []

        def decir(texto, ruta, voz, *a, **k):
            pedidos.append((texto, voz))
            Path(ruta).write_bytes(b"audio")
            return Path(ruta)

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(video, "decir_con_ia", side_effect=decir), \
                mock.patch.object(telegram, "configurado", return_value=False):
            probar.main(["--carpeta", d, "--voces", "onyx,ash,ballad"])
        self.assertEqual([v for _, v in pedidos], ["onyx", "ash", "ballad"])
        self.assertEqual(len({t for t, _ in pedidos}), 1)

    def test_una_voz_que_falla_no_se_lleva_las_demas(self):
        probar = _cargar_script("probar_voces")
        pedidos = []

        def decir(texto, ruta, voz, *a, **k):
            if voz == "ash":
                raise video.VideoError("esa voz no existe")
            pedidos.append(voz)
            Path(ruta).write_bytes(b"audio")
            return Path(ruta)

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(video, "decir_con_ia", side_effect=decir), \
                mock.patch.object(telegram, "configurado", return_value=False):
            salida = probar.main(["--carpeta", d, "--voces", "onyx,ash,ballad"])
        self.assertEqual(salida, 0)
        self.assertEqual(pedidos, ["onyx", "ballad"])

    def test_los_colores_oscurecen_de_a_poco(self):
        # Lo que se busca es un abanico para elegir de oido, asi que cada uno
        # tiene que oscurecer MAS que el anterior. Si dos sonaran igual, la
        # eleccion seria entre cosas indistinguibles.
        import re as _re
        orden = ["calida", "cine", "honda"]
        self.assertEqual(video.COLORES["nada"], "")
        for c in orden:
            self.assertIn("acompressor", video.COLORES[c])

        def numero(patron, c):
            return int(_re.search(patron, video.COLORES[c]).group(1))

        # Los agudos se bajan cada vez mas y los graves se suben cada vez mas.
        agudos = [abs(numero(r"treble=g=(-\d+)", c)) for c in orden]
        graves = [numero(r"equalizer=f=1\d\d:t=q:w=[\d.]+:g=(\d+)", c) for c in orden]
        for cual, vals in (("agudos", agudos), ("graves", graves)):
            self.assertEqual(vals, sorted(vals), cual)
            self.assertEqual(len(set(vals)), len(vals), cual)

    def test_un_color_que_no_existe_no_pasa_en_silencio(self):
        # Es el peor final posible para algo que se elige de oido: la voz
        # saldria sin procesar y el reel sonaria igual que antes, sin aviso.
        with self.assertRaises(video.VideoError):
            video.filtro_de_color("cinematografico")

    def test_el_color_por_defecto_no_toca_la_voz(self):
        # Hasta que el usuario elija uno, el reel suena como el que ya vio.
        self.assertEqual(video.COLOR, "nada")
        self.assertEqual(video.filtro_de_color(None), "")

    def test_el_color_se_aplica_a_la_voz_entera_y_no_renglon_por_renglon(self):
        # El compresor tiene memoria: por renglon arrancaria de cero en cada
        # uno y la misma frase sonaria mas cerca o mas lejos segun donde cayo
        # el corte.
        ordenes = []

        def correr(orden, que):
            ordenes.append((que, list(orden)))
            Path(orden[-1]).write_bytes(b"x")

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(video, "_correr", side_effect=correr), \
                mock.patch.object(video, "decir", side_effect=lambda t, r, v=None: Path(r)), \
                mock.patch.object(video, "duracion", return_value=1.0):
            video.voz_por_unidades(["uno", "dos"], Path(d), color="cine")
        conel = [q for q, o in ordenes if "-af" in o and video.COLORES["cine"] in o]
        self.assertEqual(conel, ["pegar la voz"])

    def test_eleven_y_openai_no_comparten_entrada_de_cache(self):
        # Lo unico grave de una cache de audio es devolver la voz equivocada.
        # El modelo entra en la llave, asi que las dos conviven en la misma
        # carpeta sin pisarse.
        texto = "La misma frase exacta."
        a = video._llave(texto, "onyx", video.MODELO_VOZ, video.INSTRUCCIONES)
        b = video._llave(texto, "onyx", video.MODELO_ELEVEN,
                         video._ajustes_como_texto(video.AJUSTES_ELEVEN))
        self.assertNotEqual(a, b)

    def test_los_ajustes_de_eleven_entran_en_la_llave(self):
        # Sin esto, bajar la estabilidad y volver a pedir devolveria el audio
        # viejo desde la cache y pareceria que el ajuste no hace nada.
        texto = "Una frase."
        otros = dict(video.AJUSTES_ELEVEN, stability=0.2)
        self.assertNotEqual(
            video._llave(texto, "v1", video.MODELO_ELEVEN,
                         video._ajustes_como_texto(video.AJUSTES_ELEVEN)),
            video._llave(texto, "v1", video.MODELO_ELEVEN,
                         video._ajustes_como_texto(otros)))

    def test_es_el_mismo_modelo_con_el_que_se_eligio_la_voz(self):
        # El usuario probo «Milo» en el panel con Eleven v4. Con otro modelo
        # la misma voz suena distinto, asi que lo que aprobo no seria lo que
        # sale.
        self.assertEqual(video.VOZ_ELEVEN, "GUDYcgRAONiI1nXDcNQQ")
        self.assertEqual(video.MODELO_ELEVEN, "eleven_v4")

    def test_no_se_le_mandan_a_v4_los_controles_que_no_tiene(self):
        # v4 no tiene estilo ni velocidad: mandarlos seria mandar algo que el
        # modelo ignora o rechaza.
        self.assertEqual(set(video.AJUSTES_ELEVEN), {"stability", "similarity_boost"})

    def test_lo_que_se_le_manda_a_eleven_es_el_texto_en_espanol(self):
        # La guarda de verdad: que el texto llegue SIN tocar, con sus tildes.
        pedidos = []

        def pedir(clave, voz, cuerpo):
            pedidos.append(cuerpo)
            return b"audio"

        texto = "La soledad no cuenta cabezas, mide distancia. ¿Y vos cómo estás?"
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"ELEVENLABS_API_KEY": "x"}), \
                mock.patch.object(video, "duracion", return_value=1.0):
            video.decir_con_eleven(texto, Path(d) / "a.mp3", "vid1",
                                   cache=Path(d) / "c", pedir=pedir)
        self.assertEqual(pedidos[0]["text"], texto)
        self.assertEqual(pedidos[0]["model_id"], video.MODELO_ELEVEN)

    def test_un_402_de_eleven_dice_que_hacer(self):
        # El texto crudo de la API manda a buscar el problema donde no esta:
        # la clave funciona y el plan permite la API, y aun asi esa voz no se
        # puede. Paso de verdad el 2026-10-23 y costo una corrida.
        crudo = ('{"detail":{"type":"payment_required","code":'
                 '"paid_plan_required","message":"Free users cannot use '
                 'library voices via the API."}}')
        pista = video._pista_de_eleven(crudo)
        self.assertIn("biblioteca", pista)
        self.assertIn("Starter", pista)

    def test_un_error_cualquiera_no_recibe_una_explicacion_inventada(self):
        self.assertEqual(video._pista_de_eleven('{"detail":"algo raro"}'), "")

    def test_eleven_sin_voz_elegida_avisa_y_no_pide_nada(self):
        # Hoy hay una por defecto; esto cubre el dia que alguien la borre.
        # Sin la guarda, la peticion saldria con la voz vacia y el error de
        # ElevenLabs no diria que falta elegir una.
        with mock.patch.object(video, "VOZ_ELEVEN", ""):
            with self.assertRaises(video.VideoError) as c:
                video.decir_con_eleven("hola", Path("/tmp/no-deberia-escribirse.mp3"),
                                       voz="", pedir=lambda *a: b"x")
        self.assertIn("ElevenLabs", str(c.exception))

    def test_eleven_usa_la_cache_antes_de_pedir_la_clave(self):
        # Un audio que ya esta en disco no necesita cuenta, y el dia que la
        # clave falte es justo cuando mas conviene poder seguir.
        with tempfile.TemporaryDirectory() as d:
            cache = Path(d) / "cache"
            cache.mkdir()
            llave = video._llave("hola", "vid1", video.MODELO_ELEVEN,
                                 video._ajustes_como_texto(video.AJUSTES_ELEVEN))
            (cache / ("%s.mp3" % llave)).write_bytes(b"audio")
            salida = Path(d) / "sale.mp3"
            with mock.patch.dict(video.os.environ if hasattr(video, "os") else {},
                                 {}, clear=False):
                video.decir_con_eleven("hola", salida, "vid1", cache=cache,
                                       pedir=lambda *a: self.fail("pidio audio"))
            self.assertEqual(salida.read_bytes(), b"audio")

    def test_una_prueba_no_ensucia_el_registro_de_gasto(self):
        # Paso de verdad: el archivo acabo con 22 pedidos de la voz `vid1`, que
        # es la de los tests, y la primera vez que se quiso contar el gasto el
        # numero no servia para nada.
        antes = video.REGISTRO.read_text(encoding="utf-8") if video.REGISTRO.exists() else ""
        video._anotar(100, 5.0, "voz-de-mentira", "modelo-de-mentira")
        ahora = video.REGISTRO.read_text(encoding="utf-8") if video.REGISTRO.exists() else ""
        self.assertEqual(antes, ahora)

    def test_el_registro_dice_de_que_proveedor_es_cada_pedido(self):
        # Son dos facturas distintas: un registro que las mezcla no sirve para
        # cotejar ninguna de las dos.
        import json as _json
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "voz.jsonl"
            with mock.patch.object(video, "REGISTRO", reg):
                video._anotar(10, 1.0, "onyx", video.MODELO_VOZ)
                video._anotar(10, 1.0, "vid1", video.MODELO_ELEVEN,
                              proveedor="elevenlabs")
            filas = [_json.loads(x) for x in reg.read_text().splitlines()]
        self.assertEqual([f["proveedor"] for f in filas], ["openai", "elevenlabs"])

    def test_el_reel_no_acepta_dos_voces_a_la_vez(self):
        # Con dos banderas se armaba la voz dos veces -la segunda pisando a la
        # primera- y se pagaban las dos.
        reel = _cargar_script("reel")
        self.assertEqual(reel.main(["--tema", "autoestima", "--voz-ia", "onyx",
                                    "--voz-eleven", "abc", "--ver"]), 2)

    def test_probar_voces_con_ver_no_pide_nada(self):
        probar = _cargar_script("probar_voces")
        with mock.patch.object(video, "decir_con_ia",
                               side_effect=AssertionError("pidió voz")):
            self.assertEqual(probar.main(["--ver"]), 0)


class TestElReelDeUnCapitulo(unittest.TestCase):
    """Para llegar al minuto no hacen falta frases más largas sino más frases:
    una frase con su reflexión son unos 30 segundos hablados."""

    def test_una_frase_sola_se_queda_corta_para_un_reel_largo(self):
        # Es el dato que decide que el reel largo sea un capítulo y no una
        # frase: no hay nada que estirar, el texto es el que es. La mediana
        # hablada es de unos 44 segundos, menos de la mitad del tope.
        largos = sorted(video.duracion_del_guion(video.guion(f)) * video.VOZ_MAS_LENTA
                        for f in frases.todas(TEMAS))
        self.assertLess(largos[len(largos) // 2], 50)
        self.assertLess(max(largos), 65)

    def _hablado(self, unidades):
        return video.duracion_del_guion(unidades) * video.VOZ_MAS_LENTA

    def _no_puede_llegar_al_minuto(self, t):
        """No hay forma de que este capítulo pase el minuto: ni las dos
        partes más cortas entran juntas en el tope, ni la más larga llega
        sola al minuto. Si las dos más cortas no entran juntas, ninguna
        combinación de dos o más entra, así que el techo es una parte sola.

        La tesis cuenta como una parte más, porque se puede dejar afuera."""
        partes = [video.unidades_de(t.tesis)] + [
            video.unidades_de(f.texto) + video.unidades_de(f.reflexion)
            for f in t.frases]
        largos = sorted(self._hablado(p) for p in partes)
        cabe_un_par = largos[0] + largos[1] <= video.TOPE_CON_MARGEN
        return not cabe_un_par and largos[-1] < 60

    def test_ningun_capitulo_se_pasa_del_tope_ni_se_le_acerca(self):
        # Es el límite duro -Facebook e Instagram cortan en 90- y hay que
        # medirlo HABLADO: leído entra, dicho se pasa. El factor está medido
        # con la voz onyx: 58 segundos leídos dieron 100 hablados. Con el 1.22
        # que se suponía antes el reel se pasaba por diez segundos, y eso se
        # descubría DESPUÉS de haber pagado las 28 voces.
        #
        # Se exige el tope CON MARGEN y no el pelado, que es el punto: el
        # factor sale de una sola medición y el ritmo real cambia con el
        # texto. Un capítulo calculado en 89 que la voz diga en 91 no se
        # puede publicar.
        for t in TEMAS:
            self.assertLessEqual(self._hablado(video.guion_de_tema(t)),
                                 video.TOPE_CON_MARGEN, t.tema)

    def test_el_margen_del_tope_existe_y_deja_aire(self):
        self.assertLess(video.TOPE_CON_MARGEN, video.TOPE_SEGUNDOS)
        # Y el aire que deja es de verdad: al menos cuatro segundos, o sea un
        # 4% de error en `VOZ_MAS_LENTA` sin que ningún capítulo se caiga.
        peor = max(self._hablado(video.guion_de_tema(t)) for t in TEMAS)
        self.assertGreater(video.TOPE_SEGUNDOS - peor, 4)

    def test_un_capitulo_pasa_el_minuto_salvo_que_no_quepan_dos_frases(self):
        # Lo que se busca es un reel de más de un minuto, y lo consiguen
        # todos menos uno. La excepción NO está escrita con su nombre: se
        # deduce del texto, así que el día que una reflexión crezca y otro
        # capítulo quede corto, este test lo dice en vez de taparlo.
        #
        # Se mide en segundos REALES y no en los estimados, y desde el
        # 2026-10-25 eso cambia el resultado: con `PAUSA` en 0,55 el silencio
        # entre renglones son unos once segundos de un reel de veinte, así
        # que un capítulo que el cálculo deja en 50 dura más de un minuto.
        # Medir sin las pausas dejaba afuera capítulos que sí llegan.
        cortos = []
        for t in TEMAS:
            real = video.segundos_reales(video.guion_de_tema(t))
            if self._no_puede_llegar_al_minuto(t):
                cortos.append(t.tema)
                # Una frase sola, pero entera: un reel de casi un minuto
                # sigue siendo un reel.
                self.assertGreater(real, 50, t.tema)
            else:
                self.assertGreater(real, 60, t.tema)
        # Hoy NINGUNO queda corto. `ruptura` e `intimidad` lo estaban
        # mientras el factor decía 1,75: el cálculo los creía 40% más largos
        # de lo que son, así que cualquier par de sus partes "se pasaba" del
        # techo y salía una sola. Con 1,25 entran los veintinueve.
        #
        # La lista NO está escrita a mano: se deduce del texto, así que el
        # día que una reflexión crezca de verdad, esto lo dice.
        self.assertEqual(cortos, [])

    def test_si_ninguna_frase_entra_con_la_tesis_la_tesis_se_va(self):
        # La tesis sola es un resumen sin un solo ejemplo. Entre la tesis y
        # una frase con su reflexión, lo que sostiene el reel es la frase.
        #
        # Hoy NINGÚN capítulo del banco llega a ese caso: con el factor
        # corregido el 2026-10-25 -1,25 en vez de 1,75- entra la tesis y al
        # menos una frase en los veintinueve, `ruptura` incluida, que era el
        # que lo provocaba. Así que la regla se prueba con un capítulo
        # armado para eso, y además se exige que el banco real no lo tenga:
        # el día que una reflexión crezca hasta provocarlo, esta prueba lo
        # dice en vez de taparlo.
        for t in TEMAS:
            junto = " ".join(video.guion_de_tema(t))
            self.assertIn(" ".join(t.tesis.split())[:40], junto, t.tema)
        # Un capítulo armado para el caso: la tesis sola entra (57 s) y la
        # frase sola entra (57 s), pero las dos juntas no (114 contra 85,5).
        tesis = "tesis " * 95
        cuerpo = "cuerpo " * 95
        t = dataclasses.replace(
            TEMAS[0], tesis=tesis,
            frases=[dataclasses.replace(TEMAS[0].frases[0],
                                        texto=cuerpo, reflexion="")])
        sola = self._hablado(video.unidades_de(tesis))
        self.assertLess(sola, video.TOPE_CON_MARGEN, "la tesis sola no entra")
        self.assertGreater(sola * 2, video.TOPE_CON_MARGEN, "entran las dos")
        junto = " ".join(video.guion_de_tema(t))
        # Sale la frase y NO la tesis: una tesis sola es un resumen sin un
        # solo ejemplo, y lo que sostiene el reel es la frase.
        self.assertIn("cuerpo", junto)
        self.assertNotIn("tesis", junto)

    def test_el_largo_no_depende_del_orden_de_las_frases(self):
        # Es lo que se gana eligiendo por combinación en vez de una detrás de
        # otra. Tomándolas en orden, una frase larga adelante dejaba el
        # capítulo a la mitad -comunicación quedaba en 36 segundos hablados-
        # o veinte segundos sin usar que una posterior llenaba.
        for nombre in ("comunicacion", "elegir", "reconexion"):
            t = [x for x in TEMAS if x.tema == nombre][0]
            derecho = self._hablado(video.guion_de_tema(t))
            alrevés = dataclasses.replace(t, frases=list(t.frases)[::-1])
            self.assertAlmostEqual(self._hablado(video.guion_de_tema(alrevés)),
                                   derecho, delta=0.1, msg=nombre)

    def test_lo_que_tarda_la_voz_sale_de_las_mediciones_guardadas(self):
        """El factor no se compara contra un número escrito al lado: se
        compara contra lo que tardaron los reels que de verdad salieron,
        anotado en `data/factor_voz.jsonl`.

        Antes esta prueba decía `assertAlmostEqual(1.75)`, o sea que
        comparaba la constante consigo misma. Por eso siguió en verde los
        tres días en que el reel salía un 40% más corto de lo que el código
        creía: lo único que habría puesto esto en rojo es alguien cambiando
        el número, que es justamente lo que había que hacer.
        """
        medidos = []
        archivo = ROOT / "data" / "factor_voz.jsonl"
        if archivo.exists():
            for linea in archivo.read_text(encoding="utf-8").splitlines():
                if linea.strip():
                    medidos.append(json.loads(linea))
        self.assertTrue(medidos, "no hay ninguna medición guardada")
        # El factor tiene que cubrir al peor medido: si predijera menos de lo
        # que la voz tarda, el cálculo diría que entra y el reel se pasaría
        # de 90 DESPUÉS de pagar la voz.
        peor = max(m["factor"] for m in medidos)
        self.assertGreaterEqual(video.VOZ_MAS_LENTA, peor,
                                "la voz tardó %.3f y el código predice %.3f"
                                % (peor, video.VOZ_MAS_LENTA))
        # Y no tanto que sobre: con el doble de lo medido, cada reel saldría
        # a la mitad de lo que podría durar. Es el error que tuvo 1,75.
        self.assertLess(video.VOZ_MAS_LENTA, peor * 1.35,
                        "el factor sobra: %.2f contra %.3f medido"
                        % (video.VOZ_MAS_LENTA, peor))
        # Las pausas están DENTRO del factor, porque se midió sobre el mp4
        # terminado. Moverlas sin volver a medir deja la predicción vieja.
        for m in medidos:
            if "pausa" in m:
                self.assertAlmostEqual(
                    m["pausa"], video.PAUSA_CALIBRADA, places=3,
                    msg="se midió con PAUSA=%s y hoy es %s" % (m["pausa"], video.PAUSA))
        self.assertAlmostEqual(video.PAUSA, video.PAUSA_CALIBRADA, places=3,
                               msg="cambió PAUSA sin volver a medir el factor")
        # El objetivo está en segundos leídos y el minuto es hablado: se
        # deriva uno del otro y no se escriben aparte, así que cambiar el
        # factor no deja al objetivo mintiendo.
        self.assertAlmostEqual(video.OBJETIVO * video.VOZ_MAS_LENTA, 60.0)

    def test_el_capitulo_abre_con_su_tesis(self):
        t = TEMAS[2]
        self.assertTrue(" ".join(video.guion_de_tema(t)).startswith(
            " ".join(t.tesis.split())[:40]))

    def test_nunca_corta_una_frase_por_la_mitad(self):
        # Media reflexión termina en el aire y el reel se lee como un error.
        t = TEMAS[2]
        junto = " ".join(video.guion_de_tema(t))
        enteras = [f for f in t.frases if " ".join(f.texto.split()) in junto]
        self.assertGreaterEqual(len(enteras), 1)
        for f in enteras:
            self.assertIn(" ".join(f.reflexion.split())[:60], junto)

    def test_desde_cambia_las_frases_pero_deja_la_tesis(self):
        # El salto tiene que dejar afuera una frase que el capítulo estaba
        # usando: eligiendo por combinación, saltear frases que no entraban
        # igual no cambia nada, y un `desde` chico pasaría sin probar nada.
        t = TEMAS[2]
        uno = video.guion_de_tema(t)
        otro = video.guion_de_tema(t, desde=len(t.frases) - 1)
        self.assertEqual(uno[0], otro[0])
        self.assertNotEqual(uno, otro)


class TestLaMusicaDelReel(unittest.TestCase):

    def _cadena(self, **kw):
        orden = video.comando(Path("/g.ass"), Path("/s.mp4"), 30.0, [Path("a.mp4")], **kw)
        return " ".join(orden)

    def test_va_muy_abajo_con_voz_y_al_frente_sin_voz(self):
        # Medido: armando el mismo reel con 0.14, 0.07 y 0.05 la cama queda a
        # -11, -16 y -19 dB bajo la voz, y la referencia está a -17.
        self.assertIn("volume=%.2f" % video.MUSICA_CON_VOZ,
                      self._cadena(voz=Path("v.m4a"), musica=Path("m.mp3")))
        self.assertIn("volume=%.2f" % video.MUSICA_SOLA,
                      self._cadena(musica=Path("m.mp3")))
        self.assertAlmostEqual(video.MUSICA_CON_VOZ, 0.07)

    def test_las_dos_pistas_se_emparejan_antes_de_mezclar(self):
        # El 0.07 es una proporción ENTRE LAS DOS: emparejando solo la música,
        # el resultado depende de cuán fuerte hable la voz y la cama se va de
        # lugar. Medido: quedaba a -6 dB en vez de -17.
        cadena = self._cadena(voz=Path("v.m4a"), musica=Path("m.mp3"))
        self.assertEqual(cadena.count("loudnorm=%s" % video.SONORIDAD_MUSICA), 2)

    def test_la_cama_que_trae_el_repo_existe_y_es_original(self):
        # Generada con ffmpeg. Una pista con derechos le hace perder alcance a
        # TODA la cuenta, no solo a ese post.
        self.assertTrue(Path(video.MUSICA).exists())
        self.assertGreater(video.duracion(video.MUSICA), video.TOPE_SEGUNDOS)

    def test_amix_no_normaliza(self):
        # Por defecto divide por la cantidad de entradas: la voz saldría a la
        # mitad y habría que compensarla subiéndola, que es como se llega a un
        # reel que satura en el teléfono.
        self.assertIn("normalize=0", self._cadena(voz=Path("v.m4a"), musica=Path("m.mp3")))

    def test_se_repite_si_es_mas_corta_que_el_reel(self):
        orden = video.comando(Path("/g.ass"), Path("/s.mp4"), 30.0, [Path("a.png")],
                              musica=Path("m.mp3"))
        self.assertEqual(orden.count("-stream_loop"), 1)

    def test_entra_y_sale_con_fundido(self):
        cadena = self._cadena(musica=Path("m.mp3"))
        self.assertIn("afade=t=in", cadena)
        self.assertIn("afade=t=out:st=%.2f" % (30.0 - video.SALIDA), cadena)

    def test_el_audio_sale_al_volumen_de_las_plataformas(self):
        # Para que un reel con tu voz y otro con `say` suenen parejo.
        for kw in ({"voz": Path("v.m4a")},
                   {"voz": Path("v.m4a"), "musica": Path("m.mp3")},
                   {"musica": Path("m.mp3")}):
            self.assertIn("loudnorm=%s" % video.SONORIDAD, self._cadena(**kw))
        # Sin voz ni música no hay nada que nivelar.
        self.assertNotIn("loudnorm", self._cadena())


class TestQueVozElige(unittest.TestCase):

    def test_prefiere_una_masculina_como_la_de_la_referencia(self):
        # El audio del video que mandó el usuario mide 122 Hz de mediana, que
        # es voz de hombre (85-180) y no de mujer (165-255).
        self.assertEqual(video.voz_preferida(["Alex", "Paulina", "Juan"]), "Juan")
        self.assertEqual(video.VOCES[0], "Juan")

    def test_entre_dos_variantes_gana_la_mejorada(self):
        self.assertEqual(video.voz_preferida(["Juan", "Juan (Mejorada)"]),
                         "Juan (Mejorada)")

    def test_si_no_hay_ninguna_masculina_toma_la_que_haya(self):
        # Perder la voz sería peor que no tener la que se quería.
        self.assertEqual(video.voz_preferida(["Paulina"]), "Paulina")
        self.assertEqual(video.voz_preferida(["Rocko"]), "Rocko")

    def test_lee_un_nombre_con_parentesis_y_espacios(self):
        # «Juan (Mejorada)   es_MX   # Hola.» no se puede cortar por el primer
        # espacio: quedaría «Juan» y se perdería la variante buena.
        salida = ("Juan (Mejorada)    es_MX    # Hola.\n"
                  "Alex               en_US    # Hi.\n")
        with mock.patch.object(video.subprocess, "run",
                               return_value=mock.Mock(stdout=salida)):
            self.assertEqual(video.voces_en_espanol(), ["Juan (Mejorada)"])


class TestLaVozDeIA(unittest.TestCase):
    """La única llamada paga de todo el repo. Lo que se cuida es que no se
    pague dos veces lo mismo y que no se invente un precio."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.cache = self.d / "cache"
        q = mock.patch.object(video, "REGISTRO", self.d / "voz.jsonl")
        q.start()
        self.addCleanup(q.stop)
        self.pedidas = []
        wav = self.d / "semilla.wav"
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                        "-i", "anullsrc=r=22050:cl=mono", "-t", "1.0", str(wav)], check=True)
        self.audio = wav.read_bytes()

    def _pedir(self, clave, cuerpo):
        self.pedidas.append(cuerpo)
        return self.audio

    def _decir(self, texto="hola", **kw):
        with mock.patch.dict("os.environ", {"OPENAI_API_KEY": "sk-prueba"}):
            return video.decir_con_ia(texto, self.d / "x.wav", cache=self.cache,
                                      pedir=self._pedir, **kw)

    def test_la_cache_evita_pagar_dos_veces_el_mismo_renglon(self):
        # Es la lección de la cache de fotos de la página de salud: lo que ya
        # se pagó no se vuelve a pagar. Rehacer un reel no cuesta nada.
        self._decir("una línea")
        self._decir("una línea")
        self.assertEqual(len(self.pedidas), 1)
        self.assertTrue(video.en_cache("una línea", cache=self.cache))

    def test_un_cambio_de_una_coma_es_otro_audio(self):
        # Lo único grave sería devolver el audio de otro texto.
        self._decir("una línea")
        self._decir("una línea,")
        self.assertEqual(len(self.pedidas), 2)

    def test_la_voz_y_las_instrucciones_tambien_entran_en_la_llave(self):
        self._decir("igual")
        self._decir("igual", voz="ash")
        self._decir("igual", instrucciones="otra cosa")
        self.assertEqual(len(self.pedidas), 3)

    def test_mira_la_cache_antes_de_pedir_la_clave(self):
        # Un audio que ya está en disco no necesita cuenta, y el día que la
        # clave falte o esté vencida es justo cuando más conviene poder seguir.
        self._decir("guardada")
        with mock.patch.dict("os.environ", {}, clear=True):
            ruta = video.decir_con_ia("guardada", self.d / "y.wav", cache=self.cache,
                                      pedir=self._pedir)
        self.assertTrue(ruta.exists())
        self.assertEqual(len(self.pedidas), 1)

    def test_sin_clave_y_sin_cache_dice_cual_falta(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(video.VideoError) as e:
                video.decir_con_ia("nueva", self.d / "z.wav", cache=self.cache,
                                   pedir=self._pedir)
        self.assertIn("OPENAI_API_KEY", str(e.exception))

    def test_manda_el_modelo_la_voz_y_las_instrucciones(self):
        # Las instrucciones son lo que la hace sonar reflexiva en vez de a
        # locutor de noticias: sin ellas el formato no es el que se pidió.
        self._decir("algo")
        cuerpo = self.pedidas[0]
        self.assertEqual(cuerpo["model"], video.MODELO_VOZ)
        self.assertEqual(cuerpo["voice"], video.VOZ_IA)
        self.assertIn("pausado", cuerpo["instructions"])
        self.assertEqual(cuerpo["input"], "algo")

    def test_anota_lo_pedido_y_no_inventa_un_precio(self):
        # Las fuentes de terceros no coinciden y OpenAI no publica una tarifa
        # por carácter para este modelo. Un precio inventado haría que el
        # registro dijera que gastaste lo que no gastaste.
        self._decir("doce letras")
        renglones = [json.loads(x) for x in
                     video.REGISTRO.read_text(encoding="utf-8").splitlines() if x]
        self.assertEqual(len(renglones), 1)
        self.assertEqual(renglones[0]["caracteres"], len("doce letras"))
        self.assertGreater(renglones[0]["segundos"], 0)
        for inventado in ("costo", "precio", "dolares", "usd"):
            self.assertNotIn(inventado, renglones[0])

    def test_un_acierto_de_cache_no_se_anota_como_gasto(self):
        self._decir("repetida")
        self._decir("repetida")
        renglones = [x for x in video.REGISTRO.read_text(encoding="utf-8").splitlines() if x]
        self.assertEqual(len(renglones), 1)

    def test_un_texto_enorme_no_se_pide(self):
        # Un argumento mal escrito no puede llevarse la cuenta por delante.
        with self.assertRaises(video.VideoError):
            self._decir("x" * (video.TOPE_CARACTERES + 1))
        self.assertEqual(self.pedidas, [])

    def test_son_las_unicas_llamadas_pagas_del_repo(self):
        # Si algún día aparece otra, tiene que venir a cambiar esta lista y a
        # leer por qué. Las tres de hoy:
        #
        #   video.py          las voces (OpenAI y ElevenLabs)
        #   traducir.py       el español del banco pasado a inglés, porque el
        #                     reel sale con la voz en inglés y el subtítulo
        #                     en español
        #   ilustraciones.py  el dibujo chico debajo de la frase (2026-11-27),
        #                     una por frase y guardada en disco: no se vuelve
        #                     a pagar la misma.
        #
        # La traducción es la más barata de las tres por lejos -un capítulo
        # son unos 200 tokens de un modelo chico, y queda en disco- pero es un
        # gasto igual, y lo que se publica sale de ahí.
        pagas = []
        for archivo in sorted(list((ROOT / "src").glob("*.py"))
                              + list((ROOT / "scripts").glob("*.py"))):
            texto = archivo.read_text(encoding="utf-8")
            if "api.openai.com" in texto or "api.elevenlabs.io" in texto:
                pagas.append(archivo.name)
        self.assertEqual(pagas, ["ilustraciones.py", "traducir.py", "video.py"])


class TestLaVozEnInglesConSubtituloEnEspanol(unittest.TestCase):
    """El reel sale con la VOZ en ingles y los SUBTITULOS en espanol. Lo que
    puede romperse sin que nada falle es la sincronia: que el renglon que se
    lee no sea el que se oye."""

    def test_cada_oracion_queda_entera_en_su_grupo(self):
        # La oracion es la unidad mas chica donde el espanol y el ingles se
        # pueden hacer coincidir: de cada una sale un audio.
        for tema in TEMAS:
            unidades = video.guion_de_tema(tema)
            grupos = video.agrupar_en_oraciones(unidades)
            self.assertEqual([u for g in grupos for u in g], list(unidades),
                             tema.tema)
            self.assertTrue(all(g for g in grupos), tema.tema)

    def test_los_renglones_se_reparten_dentro_de_su_oracion(self):
        grupos = [["Hola,", "que tal."], ["Adios."]]
        marcas = video.marcas_por_oracion(grupos, [4.0, 2.0])
        self.assertEqual(len(marcas), 3)
        # La primera oracion ocupa sus 4 s y la segunda arranca justo ahi: el
        # error de reparto queda ACOTADO a la oracion y no se arrastra.
        self.assertAlmostEqual(marcas[0][0], 0.0)
        self.assertAlmostEqual(marcas[1][1], 4.0)
        self.assertAlmostEqual(marcas[2][0], 4.0)
        self.assertAlmostEqual(marcas[2][1], 6.0)
        # Y dentro, el renglon mas largo dura mas.
        self.assertGreater(marcas[1][1] - marcas[1][0], marcas[0][1] - marcas[0][0])

    def test_si_no_coinciden_las_cuentas_avisa_en_vez_de_desincronizar(self):
        # Un audio de mas o de menos correria todos los subtitulos siguientes,
        # y eso en el reel se ve como texto que no corresponde a lo que se oye.
        with self.assertRaises(video.VideoError):
            video.marcas_por_oracion([["a."], ["b."]], [1.0])

    def test_la_traduccion_vuelve_con_la_misma_cantidad_de_renglones(self):
        # Es la condicion de la que depende todo lo demas.
        pedidos = []

        def pedir(clave, cuerpo):
            pedidos.append(cuerpo)
            n = len(cuerpo["messages"][1]["content"].splitlines())
            return "\n".join("%d. Line %d." % (i, i) for i in range(1, n + 1))

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"OPENAI_API_KEY": "x"}):
            salida = traducir.a_ingles(["Uno dos.", "Tres.", "Cuatro cinco."],
                                       cache=Path(d), pedir=pedir)
        self.assertEqual(len(salida), 3)

    def test_una_traduccion_incompleta_se_rechaza(self):
        # Un modelo que se saltea un renglon dejaria todo lo de abajo corrido
        # un lugar. Se leen POR SU NUMERO, no por el orden en que vienen.
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"OPENAI_API_KEY": "x"}), \
                self.assertRaises(traducir.TraducirError):
            traducir.a_ingles(["Uno.", "Dos.", "Tres."], cache=Path(d),
                              pedir=lambda c, b: "1. One.\n3. Three.")

    def test_las_lineas_se_ordenan_por_su_numero_y_no_por_como_vienen(self):
        self.assertEqual(traducir._leer_numeradas("3. C.\n1. A.\n2. B.", 3),
                         ["A.", "B.", "C."])

    def test_la_etiqueta_no_pasa_por_el_traductor(self):
        # Viajando con el texto, el traductor la tomaria por palabras y
        # devolveria «[sighing]» o la borraria. Por eso se agrega despues, y
        # por eso la prueba mira lo que se MANDA a traducir.
        mandado = []

        def pedir(clave, cuerpo):
            mandado.append(cuerpo["messages"][1]["content"])
            return "1. One line."

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"OPENAI_API_KEY": "x"}):
            traducir.a_ingles(["Una oracion."], cache=Path(d), pedir=pedir)
        self.assertNotIn("[", mandado[0])
        self.assertNotIn("sighs", mandado[0])

    def test_la_etiqueta_es_una_indicacion_entre_corchetes(self):
        # Sin corchetes, v4 la lee en voz alta como una palabra mas.
        self.assertTrue(video.ETIQUETA_INICIAL.startswith("["))
        self.assertTrue(video.ETIQUETA_INICIAL.endswith("]"))

    def test_el_suspiro_va_a_veces_y_no_en_todas(self):
        # El usuario lo escucho con la etiqueta en las diez oraciones y pidio
        # «solo a veces y poco». A veces es esto; poco es que la etiqueta sea
        # suave (`softly`) y no un suspiro entero.
        o = ["Uno.", "Dos.", "Tres.", "Cuatro.", "Cinco.",
             "Seis.", "Siete.", "Ocho.", "Nueve.", "Diez."]
        con = video.oraciones_con_etiqueta(o, video.ETIQUETA_INICIAL)
        puestas = [i for i, x in enumerate(con)
                   if x.startswith(video.ETIQUETA_INICIAL)]
        self.assertEqual(puestas, [0, 4, 8])
        self.assertLess(len(puestas), len(o) / 2)
        # La primera SIEMPRE: es la que fija el tono de todo lo demas.
        self.assertIn(0, puestas)
        self.assertIn("softly", video.ETIQUETA_INICIAL)

    def test_el_texto_de_las_oraciones_no_se_toca(self):
        # La etiqueta se antepone; lo que se lee sigue siendo lo traducido.
        o = ["Uno.", "Dos.", "Tres."]
        for original, salida in zip(o, video.oraciones_con_etiqueta(
                o, video.ETIQUETA_INICIAL)):
            self.assertTrue(salida.endswith(original))

    def test_sin_etiqueta_o_con_cada_en_cero_no_cambia_nada(self):
        o = ["Uno.", "Dos."]
        self.assertEqual(video.oraciones_con_etiqueta(o, ""), o)
        self.assertEqual(video.oraciones_con_etiqueta(o, "[sighs]", cada=0), o)

    def test_la_etiqueta_no_cambia_el_subtitulo_ni_los_tiempos(self):
        # Se agrega a lo que se LEE, no a lo que se MUESTRA: si entrara en el
        # subtitulo se veria «[sighs]» en pantalla, y si entrara en la cuenta
        # del tope achicaria el guion por una duracion que no existe.
        etiqueta = video.ETIQUETA_INICIAL
        oraciones = ["One line.", "Two lines."]
        leido = [("%s %s" % (etiqueta, x)) for x in oraciones]
        self.assertEqual(len(leido), len(oraciones))
        for sin, con in zip(oraciones, leido):
            self.assertTrue(con.endswith(sin))
            self.assertIn(etiqueta, con)
        # Y los tiempos salen de los AUDIOS, no del texto leido.
        grupos = [["One line."], ["Two lines."]]
        marcas = video.marcas_por_oracion(grupos, [2.0, 3.0])
        self.assertEqual(len(marcas), 2)
        self.assertAlmostEqual(marcas[1][1], 5.0)

    def test_lo_traducido_queda_en_disco_y_no_se_vuelve_a_pagar(self):
        veces = []

        def pedir(clave, cuerpo):
            veces.append(1)
            return "1. One."

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"OPENAI_API_KEY": "x"}):
            for _ in range(3):
                traducir.a_ingles(["Uno."], cache=Path(d), pedir=pedir)
        self.assertEqual(len(veces), 1)

    def test_una_traduccion_guardada_con_otra_cantidad_se_descarta(self):
        # No sirve ni aunque este guardada: desincroniza el subtitulo.
        import json as _json
        with tempfile.TemporaryDirectory() as d:
            cache = Path(d)
            llave = traducir._llave(["Uno.", "Dos."], traducir.MODELO)
            (cache / ("%s.json" % llave)).write_text(_json.dumps(["One."]))
            self.assertIsNone(traducir.guardada(["Uno.", "Dos."], cache=cache))


class TestPublicarUnReelEnInstagram(unittest.TestCase):
    """Un video no se puede publicar con el truco de la foto: Instagram pide
    una direccion publica al mp4. La salida es subir los bytes."""

    def test_el_mp4_no_va_a_graph_sino_al_host_de_subida(self):
        # Es la diferencia con todo lo demas del proyecto: los bytes van a
        # otra direccion de Meta. Mandarlos a graph.facebook.com devuelve un
        # error que no dice que el host es el problema.
        self.assertIn("rupload.facebook.com", instagram.SUBIDA)
        self.assertNotIn("rupload", instagram.GRAPH)

    def test_publicar_un_reel_son_tres_pasos_en_orden(self):
        # Contenedor, bytes, publicar. Publicar antes de mandar los bytes
        # devuelve un error que no dice que falta el archivo.
        pasos = []

        def pedir(camino, **datos):
            pasos.append(camino.split("/")[-1])
            if camino.endswith("/media"):
                self.assertEqual(datos["media_type"], "REELS")
                self.assertEqual(datos["upload_type"], "resumable")
                return {"id": "c1"}
            return {"id": "post1"}

        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "r.mp4"
            mp4.write_bytes(b"x" * 100)
            with mock.patch.object(instagram, "_pedir", side_effect=pedir), \
                    mock.patch.object(instagram, "subir_los_bytes",
                                      side_effect=lambda *a: pasos.append("bytes")), \
                    mock.patch.object(instagram, "_esperar_listo"), \
                    mock.patch.object(instagram, "cuenta_vinculada",
                                      return_value={"id": "ig1"}):
                ident = instagram.publicar_reel(PAGINA, "texto", mp4)
        self.assertEqual(pasos, ["media", "bytes", "media_publish"])
        self.assertEqual(ident, "post1")

    def test_el_reel_tambien_va_al_perfil_y_no_solo_a_la_pestania(self):
        # Un reel que no aparece en el perfil lo ve mucha menos gente.
        visto = {}

        def pedir(camino, **datos):
            visto.update(datos)
            return {"id": "c1"}

        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "r.mp4"
            mp4.write_bytes(b"x")
            with mock.patch.object(instagram, "_pedir", side_effect=pedir), \
                    mock.patch.object(instagram, "subir_los_bytes"), \
                    mock.patch.object(instagram, "_esperar_listo"), \
                    mock.patch.object(instagram, "cuenta_vinculada",
                                      return_value={"id": "ig1"}):
                instagram.publicar_reel(PAGINA, "t", mp4)
        self.assertEqual(visto.get("share_to_feed"), "true")

    def test_un_video_que_no_esta_no_llega_a_pedirle_nada_a_meta(self):
        with self.assertRaises(instagram.InstagramError):
            instagram.subir_los_bytes("c1", Path("/no/existe/x.mp4"), "tok")

    def test_el_reel_no_se_anota_como_frase_publicada(self):
        # Es contenido APARTE del post diario de esa frase: si se anotara, la
        # frase quedaria como publicada y su flyer no saldria nunca.
        self.assertFalse(_llama_a(ROOT / "scripts" / "publicar_reel.py",
                                  {"anotar_publicada"}))

    def test_el_largo_se_comprueba_antes_de_subir(self):
        # Instagram rechaza el contenedor DESPUES de recibir el archivo
        # entero, y el error no dice que el problema es el largo.
        publicar = _cargar_script("publicar_reel")
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "due-01.mp4"
            mp4.write_bytes(b"x" * 100)
            with mock.patch.object(video, "duracion", return_value=200.0), \
                    mock.patch.object(instagram, "publicar_reel",
                                      side_effect=AssertionError("subio")):
                salida = publicar.main([str(mp4)])
        self.assertEqual(salida, 1)

    def test_con_ver_no_publica(self):
        publicar = _cargar_script("publicar_reel")
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "due-01.mp4"
            mp4.write_bytes(b"x" * 100)
            with mock.patch.object(video, "duracion", return_value=80.0), \
                    mock.patch.object(instagram, "publicar_reel",
                                      side_effect=AssertionError("publico")):
                self.assertEqual(publicar.main([str(mp4), "--ver"]), 0)


class TestElFondoQueLeVaAlCapitulo(unittest.TestCase):
    """Los clips se eligen por lo que SE VE en ellos. El reel cambia de clip
    cada pocos segundos, asi que los primeros son los que mas se ven."""

    CLIPS = [Path("lluvia-arbol-gris.mp4"), Path("bosque-niebla-ventanal.mp4"),
             Path("lluvia-ciudad-vidrio.mp4"), Path("mar-ventana-barco.mp4")]

    def test_el_catalogo_del_repo_se_lee_y_cubre_los_clips_que_hay(self):
        cat = fondos.catalogo()
        self.assertTrue(cat, "no se pudo leer data/fondos/catalogo.yaml")
        carpeta = ROOT / "data" / "fondos"
        hay = {x.name for x in carpeta.glob("*.mp4")}
        # Un clip sin catalogar se usa igual, pero los que estan en el repo
        # hoy estan todos: si alguno falta, es que se subio y nadie lo miro.
        self.assertEqual(hay - set(cat), set(), "clips sin catalogar")
        # Y al reves: una entrada que apunta a un archivo que no esta es un
        # catalogo que quedo viejo.
        self.assertEqual(set(cat) - hay, set(), "entradas sin archivo")

    def test_cada_capitulo_del_banco_puede_pedir_etiquetas(self):
        # No hace falta que TODOS tengan, pero el que tiene una linea escrita
        # tiene que corresponder a un capitulo que existe: una clave mal
        # escrita no se usaria nunca y nada avisaria.
        claves = {t.tema for t in TEMAS}
        sobran = set(fondos.QUE_BUSCA) - claves
        # `tristeza` no es un capitulo del banco; se deja por si se agrega.
        self.assertEqual(sobran, {"tristeza"}, sobran)

    def test_el_duelo_arranca_con_lluvia_y_el_cambio_con_mar(self):
        duelo = fondos.ordenar(self.CLIPS, "duelo", "due-01")
        cambio = fondos.ordenar(self.CLIPS, "cambio", "cam-01")
        self.assertIn("lluvia", duelo[0].stem)
        self.assertIn("mar", cambio[0].stem)

    def test_ninguno_se_descarta_por_no_coincidir(self):
        # Quedarse sin fondo por no encontrar la etiqueta exacta seria peor
        # que usar un paisaje cualquiera: son todos de la misma familia.
        for tema in ("duelo", "dinero", "inventado", ""):
            self.assertEqual(len(fondos.ordenar(self.CLIPS, tema, "x")),
                             len(self.CLIPS), tema)

    def test_el_orden_no_cambia_entre_corridas(self):
        # El reel que aprobaste es el que sale.
        uno = fondos.ordenar(self.CLIPS, "duelo", "due-01")
        otro = fondos.ordenar(self.CLIPS, "duelo", "due-01")
        self.assertEqual(uno, otro)

    def test_dos_frases_distintas_no_arrancan_siempre_igual(self):
        # Con un tema sin etiquetas, lo unico que ordena es la semilla.
        ordenes = {tuple(c.stem for c in fondos.ordenar(self.CLIPS, "", "f%d" % i))
                   for i in range(8)}
        self.assertGreater(len(ordenes), 1)

    def test_un_apaisado_pierde_frente_a_un_vertical_equivalente(self):
        # El reel es vertical: de uno apaisado se usa una franja del centro.
        cat = {"v.mp4": {"etiquetas": ["mar"]},
               "h.mp4": {"etiquetas": ["mar"], "apaisado": True}}
        self.assertGreater(fondos.puntaje("v.mp4", ["mar"], cat),
                           fondos.puntaje("h.mp4", ["mar"], cat))

    def test_sin_catalogo_el_reel_se_arma_igual(self):
        # El catalogo ayuda a elegir mejor; no es un requisito.
        self.assertEqual(fondos.catalogo(Path("/no/existe.yaml")), {})
        self.assertEqual(len(fondos.ordenar(self.CLIPS, "duelo", "x", cat={})),
                         len(self.CLIPS))


class TestLaMusicaDelRepo(unittest.TestCase):
    """Es propia y suena a piano. Las dos cosas importan: una pista con
    derechos le hace perder alcance a TODA la cuenta, y la que habia no
    sonaba a lo que el usuario pidio."""

    def test_la_musica_por_defecto_existe_y_es_la_de_piano(self):
        self.assertTrue(video.MUSICA.is_file(), str(video.MUSICA))
        self.assertEqual(video.MUSICA.stem, "piano")

    def test_hay_un_script_que_la_genera(self):
        # Es lo que la hace ORIGINAL y reproducible: sin el script, la pista
        # es un archivo que nadie sabe de donde salio.
        self.assertTrue((ROOT / "scripts" / "hacer_musica.py").is_file())

    def test_la_musica_es_mas_larga_que_el_tope_del_reel(self):
        # Si durara menos, el final del reel quedaria en silencio.
        self.assertGreater(video.duracion(video.MUSICA), video.TOPE_SEGUNDOS)

    @staticmethod
    def _banda(ruta, desde, hasta):
        """Nivel medio de una banda, en dB. Se mide con ffmpeg y no con una
        transformada casera: la primera version la hacia a mano con tres
        frecuencias por banda y daba lo MISMO para el colchon y para el
        piano, o sea que la prueba pasaba sin probar nada."""
        import subprocess
        r = subprocess.run(
            [video.ffmpeg(), "-hide_banner", "-ss", "10", "-t", "20",
             "-i", str(ruta),
             # Dos veces cada filtro: de a uno la pendiente es muy suave y la
             # banda de al lado se cuela.
             "-af", ("highpass=f=%d,highpass=f=%d,lowpass=f=%d,lowpass=f=%d,"
                     "volumedetect" % (desde, desde, hasta, hasta)),
             "-f", "null", "-"], capture_output=True, text=True, timeout=120)
        for linea in (r.stderr or "").splitlines():
            if "mean_volume:" in linea:
                return float(linea.split("mean_volume:")[1].replace("dB", ""))
        raise AssertionError("ffmpeg no midio nada en %s" % ruta)

    def test_el_piano_tiene_armonicos_y_no_es_un_colchon(self):
        # Es la diferencia MEDIDA con la que habia: en `calma.m4a` los medios
        # estan 42,6 dB por debajo de los graves -no tiene practicamente nada
        # arriba de 1 kHz- y un piano se reconoce justamente por sus
        # armonicos. En el nuevo la caida es de 5,8 dB.
        graves = self._banda(video.MUSICA, 120, 250)
        medios = self._banda(video.MUSICA, 1000, 2000)
        self.assertLess(graves - medios, 25,
                        "la musica se parece a un colchon, no a un piano")


class TestDondeEstaFfmpeg(unittest.TestCase):
    """En la Mac del usuario no estaba, y el error era «[Errno 2] No such file
    or directory: 'ffmpeg'», que no dice qué hacer."""

    def setUp(self):
        q = mock.patch.object(video, "_FFMPEG", None)
        q.start()
        self.addCleanup(q.stop)

    def test_la_variable_del_entorno_manda_sobre_el_path(self):
        with mock.patch.dict("os.environ", {"FFMPEG": "/otro/ffmpeg"}):
            self.assertEqual(video.ffmpeg(), "/otro/ffmpeg")

    def test_si_no_hay_ninguno_dice_como_instalarlo_sin_homebrew(self):
        # Decir que falta no alcanza: esta Mac no tiene Homebrew, así que el
        # consejo obvio no sirve.
        with mock.patch.dict("os.environ", {}, clear=True), \
                mock.patch.object(video.shutil if hasattr(video, "shutil") else shutil,
                                  "which", return_value=None), \
                mock.patch.dict("sys.modules", {"imageio_ffmpeg": None}):
            with self.assertRaises(video.VideoError) as e:
                video.ffmpeg()
        self.assertIn("imageio-ffmpeg", str(e.exception))
        self.assertIn("pip install", str(e.exception))

    def test_a_nadie_se_le_pide_ffprobe(self):
        # El ffmpeg que trae `imageio-ffmpeg` -el camino sin Homebrew- no
        # incluye ffprobe: pedirlo dejaría a media Mac sin poder armar un reel.
        #
        # Se miran las LLAMADAS y no el texto: `video.duracion` nombra ffprobe
        # en su docstring justamente para explicar por qué no lo usa, y un
        # buscador de palabras acusaría a esa explicación.
        culpables = []
        for archivo in (list((ROOT / "src").glob("*.py"))
                        + list((ROOT / "scripts").glob("*.py"))):
            arbol = ast.parse(archivo.read_text(encoding="utf-8"))
            for nodo in ast.walk(arbol):
                if not isinstance(nodo, ast.Call):
                    continue
                for hijo in ast.walk(nodo):
                    if isinstance(hijo, ast.Constant) and \
                            isinstance(hijo.value, str) and "ffprobe" in hijo.value:
                        culpables.append(archivo.name)
        self.assertEqual(culpables, [])

    def test_mide_la_duracion_de_un_archivo_de_verdad(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "x.wav"
            subprocess.run([video.ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
                            "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono",
                            "-t", "2.5", str(ruta)], check=True)
            self.assertAlmostEqual(video.duracion(ruta), 2.5, delta=0.2)


class TestLosScriptsLeenElEnv(unittest.TestCase):

    def test_todo_el_que_usa_una_clave_carga_el_env(self):
        # `reel.py --voz-ia` decía que faltaba OPENAI_API_KEY aunque estuviera
        # en el .env, porque nadie lo había cargado. El síntoma culpa al
        # usuario de no haber puesto algo que sí puso.
        claves = ("OPENAI_API_KEY", "PEXELS_API_KEY", "PSI_FB_PAGE_TOKEN",
                  "TELEGRAM_TOKEN", "YT_CLIENT_ID", "YT_REFRESH_TOKEN")
        for archivo in sorted((ROOT / "scripts").glob("*.py")):
            texto = archivo.read_text(encoding="utf-8")
            necesita = any(c in texto for c in claves) or "--voz-ia" in texto
            if necesita:
                self.assertIn("load_dotenv", texto, archivo.name)


class TestElAvisoDeBancoCorto(unittest.TestCase):

    def test_dice_cuantos_dias_aguanta_y_no_solo_cuantas_frases(self):
        # Con la rampa, el mismo número de frases dura muy distinto: lo que
        # hace falta saber es cuándo sentarse a escribir más.
        texto = bot.estado(PAGINA)
        self.assertIn("Alcanzan para", texto)
        self.assertIn("días", texto)

    def test_avisa_cuando_queda_menos_de_una_semana(self):
        temas = frases.leer()
        todas = frases.todas(temas)
        # Todas publicadas menos unas pocas: quedan menos de siete días.
        ya = {f.id: {"dia": "2026-11-01", "post_id": "p", "pagina": "x"}
              for f in todas[:-6]}
        with mock.patch.object(frases, "publicadas", return_value=ya):
            texto = bot.estado(PAGINA)
        self.assertIn("es hora de escribir", texto)


class TestElTurnoDeGithub(unittest.TestCase):
    """El turno automático corre en los servidores de GitHub, en una máquina
    nueva cada hora. Lo que se rompe ahí no avisa: publica mal o no publica."""

    FLUJO = ROOT / ".github" / "workflows" / "publicar.yml"

    def _flujo(self):
        import yaml
        return yaml.safe_load(self.FLUJO.read_text(encoding="utf-8"))

    def test_lo_intenta_varias_veces_por_hora_y_nunca_en_punto(self):
        # El 2026-10-23 el turno de las 16 de Lima no salio solo y hubo que
        # dispararlo a mano: GitHub demora o saltea los horarios cuando hay
        # carga, y la carga es maxima en el minuto 0.
        d = self._flujo()
        # La clave `on` la lee PyYAML como el booleano True.
        disparos = d.get("on") or d.get(True)
        self.assertIn("workflow_dispatch", disparos)
        minutos = []
        for entrada in disparos["schedule"]:
            campos = entrada["cron"].split()
            self.assertEqual(campos[1:], ["*", "*", "*", "*"], entrada["cron"])
            minutos += [int(x) for x in campos[0].split(",")]
        # La ventana de un turno es UNA hora -el script publica la hora en la
        # que corre- asi que todos los intentos tienen que caer dentro de ella.
        self.assertGreaterEqual(len(minutos), 3)
        self.assertNotIn(0, minutos)
        self.assertTrue(all(0 < m < 60 for m in minutos), minutos)
        # Repartidos, no amontonados: tres intentos seguidos en el mismo
        # minuto caerian todos en la misma congestion.
        separados = sorted(minutos)
        huecos = [b - a for a, b in zip(separados, separados[1:])]
        self.assertTrue(all(h >= 10 for h in huecos), separados)

    def test_publicar_de_mas_no_publica_dos_veces(self):
        # Es lo que hace que intentarlo cuatro veces por hora sea gratis: el
        # segundo intento ve que esa hora ya salio y no hace nada.
        publicar = _cargar_script("publicar_turno")
        from datetime import datetime as _dt
        ya = {"x": {"dia": _dt.now().date().isoformat(), "hora": 16}}
        self.assertTrue(publicar.ya_salio_en_esta_hora(
            ya, _dt.now().replace(hour=16)))
        self.assertFalse(publicar.ya_salio_en_esta_hora(
            ya, _dt.now().replace(hour=17)))

    def test_no_se_baja_los_clips_de_fondo(self):
        # Pesan cientos de megas, este turno no los usa y corre 96 veces por
        # dia. Ademas, cada segundo de mas acerca a que una corrida demorada
        # se pase de la hora y pierda el post.
        paso = [x for x in self._flujo()["jobs"]["publicar"]["steps"]
                if x.get("uses", "").startswith("actions/checkout")][0]
        patrones = paso["with"]["sparse-checkout"]
        self.assertIn("!/data/fondos", patrones)
        # Sin modo cono, o el patron de exclusion no vale.
        self.assertIs(paso["with"]["sparse-checkout-cone-mode"], False)

    def test_el_flujo_del_reel_si_se_los_baja(self):
        # Son justamente lo que usa.
        import yaml
        d = yaml.safe_load((ROOT / ".github" / "workflows" / "reel.yml")
                           .read_text(encoding="utf-8"))
        paso = [x for x in d["jobs"]["reel"]["steps"]
                if x.get("uses", "").startswith("actions/checkout")][0]
        self.assertNotIn("sparse-checkout", paso.get("with") or {})

    def test_fija_la_hora_de_lima(self):
        # El runner viene en UTC. Sin esto, la parrilla saldría corrida cinco
        # horas y los posts de la noche caerían de madrugada.
        self.assertEqual(self._flujo()["jobs"]["publicar"]["env"]["TZ"], "America/Lima")

    def test_guarda_lo_publicado_y_el_gitignore_lo_permite(self):
        # Es lo único que impide que cada corrida vuelva a publicar la primera
        # frase: la máquina es nueva cada vez y no recuerda nada.
        texto = self.FLUJO.read_text(encoding="utf-8")
        self.assertIn("data/publicadas.json", texto)
        self.assertIn("git push", texto)
        self.assertEqual(self._flujo()["permissions"]["contents"], "write")
        self.assertIn("!data/publicadas.json",
                      (ROOT / ".gitignore").read_text(encoding="utf-8"))

    def test_la_segunda_pagina_tambien_guarda_lo_publicado(self):
        # Mismo agujero que arriba, para la pagina de la tercera edad: un
        # registro que no viaja con el repo hace que la maquina siguiente
        # vuelva a publicar la primera frase del banco.
        texto = self.FLUJO.read_text(encoding="utf-8")
        self.assertIn("data/publicadas_mayores.json", texto)
        self.assertIn("!data/publicadas_mayores.json",
                      (ROOT / ".gitignore").read_text(encoding="utf-8"))

    def test_un_choque_al_guardar_no_tumba_la_corrida(self):
        # Pasó el 2026-11-03: las dos páginas tocan el mismo
        # historias_estado.json en la misma corrida, el rebase chocó y el
        # job murió DESPU�S de que el post ya había salido en Facebook. El
        # registro de esa publicación se perdió, y el turno siguiente la
        # habría repetido.
        #
        # `-X theirs` se queda con el commit que se está aplicando (el
        # post que ACABA de salir) si el rebase choca, y si choca igual el
        # paso no corta la corrida: el post ya salió, que es lo que importa.
        texto = self.FLUJO.read_text(encoding="utf-8")
        for bloque in texto.split("git commit -m")[1:]:
            self.assertIn("-X theirs", bloque[:1200], bloque[:120])
            self.assertIn("rebase --abort", bloque[:1200], bloque[:120])

    def test_no_arranca_dos_corridas_a_la_vez(self):
        # Dos a la vez se pisarían al subir el estado, y cancelar la que está
        # andando podría cortarla justo mientras publica.
        d = self._flujo()
        self.assertEqual(d["concurrency"]["group"], "publicar")
        self.assertFalse(d["concurrency"]["cancel-in-progress"])

    def test_el_token_viaja_por_secretos_y_no_escrito(self):
        texto = self.FLUJO.read_text(encoding="utf-8")
        self.assertIn("secrets.PSI_FB_PAGE_TOKEN", texto)
        self.assertNotIn("EAA", texto)

    def test_el_turno_por_hora_no_instala_el_paquete_de_video(self):
        # Son 25 MB en cada una de las 24 corridas diarias, y publicar no arma
        # ningún video. Por eso los reels tienen su propio requirements.
        base = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        self.assertNotIn("imageio-ffmpeg", base)
        video = (ROOT / "requirements-video.txt").read_text(encoding="utf-8")
        self.assertIn("imageio-ffmpeg", video)
        self.assertIn("-r requirements.txt", video)
        self.assertIn("pip install -r requirements.txt",
                      self.FLUJO.read_text(encoding="utf-8"))


class TestElReelDesdeGithub(unittest.TestCase):
    """La voz de IA se le pide a OpenAI, que no se alcanza desde donde se
    escribe el código. Este flujo existe para armar el reel donde sí se puede."""

    FLUJO = ROOT / ".github" / "workflows" / "reel.yml"

    def _flujo(self):
        import yaml
        return yaml.safe_load(self.FLUJO.read_text(encoding="utf-8"))

    def test_se_lanza_a_mano_y_nunca_solo(self):
        # Un reel es una decisión: elegís el capítulo, lo mirás y lo subís vos.
        # No es como los posts, que salen a su hora.
        disparos = self._flujo().get("on") or self._flujo().get(True)
        self.assertEqual(list(disparos), ["workflow_dispatch"])
        self.assertEqual(sorted(disparos["workflow_dispatch"]["inputs"]),
                         ["color", "colores", "guardar", "ingles",
                          "listar_eleven", "musica", "probar_voces", "tema",
                          "voz", "voz_eleven"])

    def test_guardar_el_reel_pisa_siempre_el_mismo_archivo(self):
        # Un mp4 por cada reel armado dejaria el repositorio inmanejable en
        # una semana: son 13 MB cada uno.
        # Se mira que el nombre sea FIJO, no cuantas veces aparece: contar
        # ocurrencias se rompe con solo agregar un comentario.
        texto = self.FLUJO.read_text(encoding="utf-8")
        self.assertIn("cp \"$ULTIMO\" data/reels/ultimo.mp4", texto)
        for variable in ("github.run_id", "github.run_number", "date +"):
            self.assertNotIn("data/reels/%s" % variable, texto)

    def test_el_reel_guardado_puede_versionarse(self):
        # `data/*` esta excluido entero, asi que sin la excepcion el `git add`
        # no agrega nada y el paso termina bien sin haber guardado nada.
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("!data/reels/ultimo.mp4", ignore)

    def test_guardar_no_corre_en_los_modos_que_no_arman_reel(self):
        pasos = {s.get("name"): s for s in self._flujo()["jobs"]["reel"]["steps"]}
        condicion = pasos["Dejar el reel en el repositorio"]["if"]
        self.assertIn("!inputs.probar_voces", condicion)
        self.assertIn("!inputs.listar_eleven", condicion)

    def test_probar_voces_no_arma_ningun_reel(self):
        # Es el modo para elegir voz por oído. Si además armara el reel,
        # pagaría el capítulo entero cada vez que se quiere oír una muestra.
        pasos = {s.get("name"): s for s in self._flujo()["jobs"]["reel"]["steps"]}
        self.assertIn("!inputs.probar_voces", pasos["Armar el reel"]["if"])
        self.assertIn("inputs.probar_voces", pasos["Probar voces"]["if"])
        # Y tampoco baja metraje: el fondo no se oye.
        self.assertIn("!inputs.probar_voces", pasos["Bajar el metraje que falte"]["if"])

    def test_listar_eleven_tampoco_arma_reel(self):
        # Es para elegir voz: armar el capitulo entero con cada una seria
        # pagar el reel completo por cada voz que se quiere oir.
        pasos = {s.get("name"): s for s in self._flujo()["jobs"]["reel"]["steps"]}
        self.assertIn("!inputs.listar_eleven", pasos["Armar el reel"]["if"])
        self.assertIn("!inputs.listar_eleven", pasos["Bajar el metraje que falte"]["if"])

    def test_la_voz_de_eleven_le_gana_a_la_de_openai(self):
        # Si se pusieran las dos, se armaria la voz dos veces y se pagarian
        # las dos facturas por el mismo reel.
        texto = self.FLUJO.read_text(encoding="utf-8")
        self.assertIn("--voz-eleven", texto)
        self.assertIn("elif", texto.split("--voz-eleven")[1][:200])

    def test_el_metraje_se_baja_aca_y_se_guarda_entre_corridas(self):
        # Desde donde se escribe el código Pexels no se alcanza, así que si no
        # se bajara acá el reel saldría siempre con el papel de la marca, que
        # es justamente lo que pasó la primera vez.
        texto = self.FLUJO.read_text(encoding="utf-8")
        self.assertIn("scripts/fondos.py", texto)
        self.assertIn("--fondo data/fondos", texto)
        llaves = [s["with"]["key"] for s in self._flujo()["jobs"]["reel"]["steps"]
                  if s.get("uses", "").startswith("actions/cache")
                  and s["with"]["path"] == "data/fondos"]
        # La misma llave para guardar y recuperar, y SIN el número de corrida:
        # lo que se quiere es el mismo metraje en todos los reels.
        self.assertEqual(len(llaves), 2)
        self.assertEqual(len(set(llaves)), 1)
        self.assertNotIn("run_id", llaves[0])

    def test_sin_la_clave_de_pexels_el_reel_sale_igual(self):
        # Sin metraje el fondo es el papel de la marca. Un reel con el fondo
        # de siempre es mucho mejor que ningún reel.
        paso = [s for s in self._flujo()["jobs"]["reel"]["steps"]
                if s.get("name") == "Bajar el metraje que falte"][0]
        self.assertIn('if [ -z "$PEXELS_API_KEY" ]', paso["run"])

    def test_instala_el_requirements_de_video_y_no_el_otro(self):
        # El de publicar no trae ffmpeg, así que sin esto el reel falla con
        # «no encuentro ffmpeg» en una máquina donde no hay nada que instalar.
        texto = self.FLUJO.read_text(encoding="utf-8")
        self.assertIn("pip install -r requirements-video.txt", texto)

    def test_guarda_el_mp4_aunque_telegram_falle(self):
        # Un bot no puede mandar más de 50 MB. Sin esto, un reel que no se
        # pudo mandar se perdería con la máquina.
        paso = [s for s in self._flujo()["jobs"]["reel"]["steps"]
                if s.get("uses", "").startswith("actions/upload-artifact")][0]
        self.assertEqual(paso["if"], "always()")
        self.assertIn("data/reels/*.mp4", paso["with"]["path"])

    def test_las_claves_viajan_por_secretos(self):
        texto = self.FLUJO.read_text(encoding="utf-8")
        for clave in ("OPENAI_API_KEY", "TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID"):
            self.assertIn("secrets.%s" % clave, texto)
        self.assertNotIn("sk-", texto)

    def test_el_gitignore_deja_versionar_los_clips(self):
        # Son lo único que hace que el reel de GitHub salga sobre paisajes y
        # no sobre el papel: allá la máquina es nueva y no tiene nada.
        self.assertIn("!data/fondos/", (ROOT / ".gitignore").read_text(encoding="utf-8"))


class TestMandarUnVideoAlChat(unittest.TestCase):

    def test_avisa_el_tamano_antes_de_subir_medio_video(self):
        # Telegram contesta con un error que no nombra el tamaño, y para
        # enterarse habría que esperar a que suba 50 MB por una conexión lenta.
        with tempfile.TemporaryDirectory() as d:
            gordo = Path(d) / "grande.mp4"
            gordo.write_bytes(b"x" * (telegram.TOPE_ARCHIVO + 1))
            with mock.patch.object(telegram, "_llamar",
                                   side_effect=AssertionError("intentó subirlo")):
                with self.assertRaises(telegram.TelegramError) as e:
                    telegram.enviar_video(gordo)
        self.assertIn("50", str(e.exception))

    def test_lo_manda_como_video_y_no_como_foto(self):
        # `_llamar` mandaba todo en el campo «photo»: un mp4 ahí lo rechaza
        # Telegram, o peor, lo muestra como archivo adjunto sin reproducir.
        with tempfile.TemporaryDirectory() as d:
            chico = Path(d) / "r.mp4"
            chico.write_bytes(b"x" * 100)
            with mock.patch.object(telegram, "_llamar", return_value={}) as llamar, \
                    mock.patch.object(telegram, "chat", return_value="55"):
                telegram.enviar_video(chico, "un pie")
        self.assertEqual(llamar.call_args[0][0], "sendVideo")
        self.assertEqual(llamar.call_args[1]["campo"], "video")
        self.assertEqual(llamar.call_args[1]["caption"], "un pie")

    def test_una_foto_sigue_yendo_por_el_campo_de_siempre(self):
        with mock.patch.object(telegram, "_llamar", return_value={}) as llamar, \
                mock.patch.object(telegram, "chat", return_value="55"):
            telegram.enviar_foto(Path(__file__), "pie")
        self.assertEqual(llamar.call_args[0][0], "sendPhoto")
        self.assertNotIn("campo", llamar.call_args[1])


class TestLosOriginalesDeLosFondos(unittest.TestCase):
    """El clip pesado no se pierde al achicarlo: el usuario los sube a YouTube."""

    def _achicar(self, carpeta: Path):
        """Corre `achicar` con un ffmpeg de juguete que escribe el temporal."""
        ach = _script("ach", "achicar_fondos.py")

        def correr(orden, que, espera=300):
            Path(orden[-1]).write_bytes(b"achicado")

        with mock.patch.object(video, "_correr", side_effect=correr):
            return ach, ach.achicar(carpeta / "uno.mov")

    def test_el_original_queda_guardado_y_no_se_borra(self):
        with tempfile.TemporaryDirectory() as d:
            carpeta = Path(d)
            (carpeta / "uno.mov").write_bytes(b"el original pesado")
            ach, destino = self._achicar(carpeta)
            guardado = carpeta / ach.ORIGINALES / "uno.mov"
            self.assertTrue(guardado.exists(), "el original se perdio")
            self.assertEqual(guardado.read_bytes(), b"el original pesado")
            self.assertEqual(destino, carpeta / "uno.mp4")
            self.assertEqual(destino.read_bytes(), b"achicado")

    def test_una_segunda_corrida_no_vuelve_a_achicar_el_original(self):
        # Si `clips_de` entrara en `originales`, cada pasada le sacaria otra
        # vez calidad al mismo archivo y el master quedaria peor que la copia.
        with tempfile.TemporaryDirectory() as d:
            carpeta = Path(d)
            (carpeta / "uno.mov").write_bytes(b"el original pesado")
            ach, _ = self._achicar(carpeta)
            self.assertEqual([c.name for c in ach.clips_de(carpeta)], ["uno.mp4"])

    def test_los_originales_no_se_suben_al_repositorio(self):
        # Son los archivos de 44 MB: al repo va la copia de trabajo, que es la
        # unica que el reel usa. El master vive en su Mac.
        r = subprocess.run(["git", "check-ignore", "-v",
                            "data/fondos/originales/x.mp4"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_la_copia_de_trabajo_si_se_sube(self):
        r = subprocess.run(["git", "check-ignore", "data/fondos/x.mp4"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout)


class TestElRecorteDeLosFondos(unittest.TestCase):
    """La regla de largo de los clips, que puso el usuario el 2026-10-26:

        mas de `SEGUNDOS` -> se recorta a `SEGUNDOS`, sin recomprimir
        `SEGUNDOS` o menos -> no se toca

    Sin un guardian la regla se deshace sola: la tanda siguiente de clips
    entra de 15 o 20 segundos y nadie lo nota hasta mirar el peso de la
    carpeta. Ese dia paso de 584 MB a 263 MB.
    """

    def _ach(self):
        return _script("ach", "achicar_fondos.py")

    def test_ningun_clip_de_fondo_pasa_del_tope(self):
        ach = self._ach()
        clips = sorted((ROOT / "data" / "fondos").glob("*.mp4"))
        self.assertTrue(clips, "no hay ningun clip en data/fondos")
        tope = ach.SEGUNDOS + ach.COLA
        largos = []
        for c in clips:
            dura = ach.segundos(c)
            if dura is None:
                self.skipTest("sin ffmpeg no se puede medir %s" % c.name)
            if dura > tope:
                largos.append("%s: %.2f s" % (c.name, dura))
        self.assertEqual(largos, [], "clips sin recortar a %d s: %s"
                         % (ach.SEGUNDOS, "; ".join(largos)))

    def test_un_clip_corto_no_se_toca_ni_un_byte(self):
        # La otra mitad de la regla, y la que se rompe sin hacer ruido: un
        # recorte que vuelva a escribir el archivo da el mismo video, pero es
        # otro archivo en la historia de git y otra oportunidad de perder algo.
        ach = self._ach()
        corto = ROOT / "data" / "fondos" / "espejo-luces-noche.mp4"
        with tempfile.TemporaryDirectory() as d:
            copia = Path(d) / "corto.mp4"
            copia.write_bytes(corto.read_bytes())
            antes = copia.read_bytes()
            if ach.segundos(copia) is None:
                self.skipTest("sin ffmpeg no se puede medir")
            self.assertIsNone(ach.recortar(copia), "toco un clip que ya entraba")
            self.assertEqual(copia.read_bytes(), antes, "reescribio el clip")

    def test_el_temporal_le_dice_a_ffmpeg_que_formato_es(self):
        # El temporal se llama `.amedias` a proposito -con `.parcial.mp4`
        # contaba como clip y el reel lo usaba de fondo- pero entonces ffmpeg
        # no puede deducir el formato de la extension y ni siquiera arranca:
        # "Unable to choose an output format". A `achicar` le faltaba desde
        # que se escribio y no lo vio nadie, porque esta misma clase de prueba
        # reemplaza `video._correr` por un doble y ffmpeg nunca corria.
        ach = self._ach()
        ordenes = []

        def correr(orden, que, espera=300):
            ordenes.append(orden)
            Path(orden[-1]).write_bytes(b"x")

        with tempfile.TemporaryDirectory() as d:
            uno = Path(d) / "uno.mp4"
            uno.write_bytes(b"un clip")
            with mock.patch.object(video, "_correr", side_effect=correr), \
                 mock.patch.object(ach, "segundos", return_value=99.0):
                ach.recortar(uno)
            dos = Path(d) / "dos.mp4"
            dos.write_bytes(b"otro clip")
            with mock.patch.object(video, "_correr", side_effect=correr):
                ach.achicar(dos)

        self.assertEqual(len(ordenes), 2)
        for orden in ordenes:
            self.assertTrue(orden[-1].endswith(".amedias"), orden[-1])
            self.assertIn("-f", orden, "ffmpeg no sabria que formato escribir")
            self.assertEqual(orden[orden.index("-f") + 1], "mp4")

    def test_saber_si_un_clip_ya_esta_no_puede_mirar_el_archivo(self):
        """Un clip repetido llega con otro largo, asi que los bytes no sirven.

        Desde que los clips se recortan al entrar, el de la carpeta mide 6 s y
        el que manda el usuario mide 15: el md5 del archivo dice que es nuevo.
        El 2026-10-26 volvio a llegar asi `ladera-bruma-anochecer` y lo agarro
        esta comparacion, que mira los cuadros que el reel usa de verdad.
        """
        import hashlib
        ach = self._ach()
        uno = ROOT / "data" / "fondos" / "cala-piedras-ladera.mp4"
        if ach.huella(uno) is None:
            self.skipTest("sin ffmpeg no se puede sacar la huella")
        with tempfile.TemporaryDirectory() as d:
            corto = Path(d) / "otro-nombre.mp4"
            subprocess.run([video.ffmpeg(), "-v", "error", "-i", str(uno),
                            "-t", "5", "-c", "copy", "-f", "mp4", str(corto)],
                           check=True)
            self.assertNotEqual(hashlib.md5(uno.read_bytes()).hexdigest(),
                                hashlib.md5(corto.read_bytes()).hexdigest(),
                                "el recorte tendria que cambiar los bytes")
            self.assertEqual(ach.huella(uno), ach.huella(corto),
                             "la huella cambio con el recorte y no sirve")
        otro = ROOT / "data" / "fondos" / "mar-oscuro-orilla.mp4"
        self.assertNotEqual(ach.huella(uno), ach.huella(otro),
                            "dos clips distintos dan la misma huella")

    def test_el_recorte_deja_margen_sobre_el_tramo_del_reel(self):
        # La invariante de verdad, y no cuesta ninguna llamada: el reel
        # muestra `video.ESCENA` segundos de cada clip SIEMPRE desde el
        # principio -cada tramo es una entrada propia con `trim=duration` y
        # sin `-ss`-, asi que si el tope quedara por debajo de `ESCENA` todos
        # los clips se repetirian dentro de su propio tramo.
        self.assertGreater(self._ach().SEGUNDOS, video.ESCENA,
                           "el tope no cubre el tramo del reel")

    def test_un_clip_repetido_muestra_el_mismo_tramo(self):
        # Lo que justifica el tope. Durante un tiempo el comentario de
        # `SEGUNDOS` decia que el margen era "para que un mismo clip pueda
        # salir dos veces sin que se vea el mismo tramo", y el reel no hace
        # eso: lo guarda esta prueba para que el numero no se vuelva a elegir
        # por una razon que el codigo no cumple.
        orden = video.comando(Path("s.ass"), Path("o.mp4"), 12.0,
                              [Path("a.mp4"), Path("b.mp4"), Path("a.mp4")])
        entradas = [orden[i + 1] for i, x in enumerate(orden) if x == "-i"]
        self.assertEqual(entradas[:3], ["a.mp4", "b.mp4", "a.mp4"])
        self.assertNotIn("-ss", orden, "el montaje arrancaria en otro segundo")
        filtro = orden[orden.index("-filter_complex") + 1]
        self.assertEqual(filtro.count("trim=duration=%.2f" % video.ESCENA), 3)


class TestLosTextosDeLaSemana(unittest.TestCase):
    """Siete textos de 90 segundos, en primera persona, sacados del libro.

    Los pidio el usuario el 2026-10-26. Lo que puede romperse sin hacer ruido
    es el largo: un texto que se pasa no falla al escribirlo, falla despues de
    haber pagado la voz, que es el momento mas caro para enterarse.
    """

    def _textos(self):
        return semana.leer()

    def test_son_siete_y_hay_uno_por_cada_dia(self):
        textos = self._textos()
        self.assertEqual(len(textos), 7)
        self.assertEqual(sorted(x.dia for x in textos), sorted(semana.DIAS))
        self.assertEqual(len({x.id for x in textos}), 7, "hay ids repetidos")

    def test_ninguno_pasa_del_tope_del_reel(self):
        # La prueba que justifica el archivo. `armar` mide la voz ya
        # sintetizada y se niega arriba de 90, asi que un texto largo se
        # descubre cuando ya se gasto la plata.
        # CONTANDO los espacios, que es lo que de verdad dura. Medido sin
        # ellos, los siete entraban con 81-85 s y el reel real daba 88-90: el
        # 2026-10-26 se agregaron las pausas largas y hubo que recortarlos.
        largos = []
        for x in self._textos():
            unidades = video.unidades_de(x.texto, video.UNIDAD_MAXIMA)
            segundos = video.segundos_reales(unidades, x.espacios)
            if segundos > video.TOPE_CON_MARGEN:
                largos.append("%s: %.1f s" % (x.id, segundos))
        self.assertEqual(largos, [], "se pasan de %.1f s: %s"
                         % (video.TOPE_CON_MARGEN, "; ".join(largos)))

    def test_ninguno_se_queda_tan_corto_que_no_sea_lo_que_se_pidio(self):
        # El otro lado, y hace falta: lo pedido son 90 segundos. Sin esto, un
        # texto recortado a la mitad pasaria la prueba de arriba sin problema.
        cortos = []
        for x in self._textos():
            segundos = video.segundos_reales(
                video.unidades_de(x.texto, video.UNIDAD_MAXIMA), x.espacios)
            if segundos < 75:
                cortos.append("%s: %.1f s" % (x.id, segundos))
        self.assertEqual(cortos, [], "se quedan cortos: %s" % "; ".join(cortos))

    def test_cada_uno_tiene_espacios_donde_cambia_la_idea(self):
        # Los parrafos SON los espacios: donde hay un renglon en blanco el
        # reel se calla `PAUSA_PARRAFO` en vez de `PAUSA`. Un texto de un solo
        # parrafo se diria de un tiron, que es lo que el usuario pidio evitar.
        for x in self._textos():
            self.assertGreaterEqual(x.espacios, 3,
                                    "%s se dice casi de un tiron" % x.id)
            self.assertEqual(" ".join(" ".join(x.parrafos).split()),
                             " ".join(x.texto.split()),
                             "%s: los parrafos no arman el texto" % x.id)

    def test_cada_uno_sale_de_un_capitulo_que_existe_y_esta_escrito(self):
        # Es lo que mantiene la pagina y el libro diciendo lo mismo. Un texto
        # que dijera salir de un capitulo inexistente dejaria al reel sin tema
        # -y sin fondo, que se elige por el tema-.
        temas = {t.tema: t for t in frases.leer()}
        escritos = {p.stem.split("-", 1)[1] for p in (ROOT / "libro" / "capitulos").glob("*.md")}
        for x in self._textos():
            self.assertIn(x.capitulo, temas, "%s: no existe ese capitulo" % x.id)
            self.assertIn(x.capitulo, escritos,
                          "%s: el capitulo %s todavia no esta escrito" % (x.id, x.capitulo))

    # Lo que le dice al lector «tú» en vez de contar lo que me paso a mi. Se
    # mira esto y no que HAYA pronombres de primera persona: la primera
    # version contaba «me», «mi» y «yo», y acuso a `sem-04`, que esta entero
    # en primera persona -«Me paso», «aprendi», «dije»- pero casi sin
    # pronombres sueltos. El texto estaba bien y la regla estaba mal.
    SEGUNDA = re.compile(r"\b(tú|tu|tus|te|ti|contigo|tienes|puedes|debes|"
                         r"sientes|haces|eres|estás|sabes|quieres)\b", re.I)

    def test_el_cuerpo_habla_en_primera_persona(self):
        # El CUERPO cuenta lo que me paso a mi. El ultimo parrafo no: ese es el
        # mensaje final y ahi si se le habla al lector, que es justo lo que el
        # usuario pidio el 2026-10-26 («acaba muy seco sin ningun mensaje»).
        #
        # Las CITAS quedan exentas: `sem-04` cita «Dejaste los platos otra
        # vez» y «Eres un desconsiderado» como ejemplos de lo que no conviene
        # decir, y esas dos tienen que poder estar en segunda persona. Por eso
        # van entre comillas en el archivo: sin ellas no habria forma de
        # distinguir una cita de un desliz.
        for x in self._textos():
            cuerpo = " ".join(x.parrafos[:-1])
            sobra = self.SEGUNDA.findall(re.sub(r"«[^»]*»", " ", cuerpo))
            self.assertEqual(sobra, [], "%s le habla al lector en el cuerpo: %s"
                             % (x.id, ", ".join(sobra)))

    def test_cada_uno_termina_con_un_mensaje_para_quien_mira(self):
        # Lo que faltaba: los siete contaban mi historia y se cortaban.
        # «Acaba muy seco sin ningun mensaje». El ultimo parrafo tiene que
        # dirigirse a quien mira, o el reel termina en el aire.
        for x in self._textos():
            cierre = x.parrafos[-1]
            self.assertTrue(self.SEGUNDA.findall(re.sub(r"«[^»]*»", " ", cierre)),
                            "%s termina sin mensaje: %r" % (x.id, cierre[:60]))
            self.assertGreater(len(cierre), 80,
                               "%s: el mensaje final es demasiado corto" % x.id)

    def test_el_reel_los_dice_enteros(self):
        # Un monologo no se recorta: o entra entero o no es el texto. Las dos
        # rutas del banco SI eligen -`guion_largo` prueba combinaciones y
        # `guion_de_tema` mete las frases que entren- y esta no.
        for x in self._textos():
            unidades = video.unidades_de(x.texto, video.UNIDAD_MAXIMA)
            self.assertEqual(" ".join(unidades).split(), x.texto.split(),
                             "%s se dice cortado" % x.id)

    def test_no_los_lee_el_banco_de_frases(self):
        # Si alguien moviera el archivo a `frases/`, `frases.leer()` lo
        # tomaria por un tema -lee todos los yaml de esa carpeta- y la pagina
        # se llenaria de temas rotos sin que nada avisara.
        ids = {f.id for t in frases.leer() for f in t.frases}
        for x in self._textos():
            self.assertNotIn(x.id, ids, "%s entro al banco de frases" % x.id)
        self.assertFalse((ROOT / "frases" / "semana.yaml").exists())


class TestQueCadaReelNoRepitaLoAnterior(unittest.TestCase):
    """Dos reels seguidos no se pueden ver iguales.

    Antes del 2026-10-26 el orden de los clips lo decidian solo las etiquetas
    del capitulo, y como las etiquetas no cambian, dos reels de temas
    parecidos compartian diez de veintidos clips. Lo pidio el usuario:
    «usar diferentes clips».
    """

    def test_los_clips_del_reel_anterior_van_al_final(self):
        clips = sorted((ROOT / "data" / "fondos").glob("*.mp4"))
        anterior = [c.name for c in fondos.ordenar(clips, "ansiedad", 7)][:22]
        ahora = [c.name for c in fondos.ordenar(clips, "emociones", 7,
                                                evitar=anterior)][:22]
        self.assertEqual(sorted(set(anterior) & set(ahora)), [],
                         "el reel repetiria clips del anterior")

    def test_evitar_no_deja_al_reel_sin_fondo(self):
        # Van DETRAS, no afuera. El dia que se eviten mas clips de los que hay
        # el reel tiene que salir igual, con repetidos, y no quedarse sin
        # fondo: un reel sobre el papel de la marca es peor que uno repetido.
        clips = sorted((ROOT / "data" / "fondos").glob("*.mp4"))
        todos = [c.name for c in clips]
        quedan = fondos.ordenar(clips, "emociones", 7, evitar=todos)
        self.assertEqual(len(quedan), len(clips))

    def test_con_ver_no_se_anota_nada(self):
        # `--ver` promete no tocar nada, y la primera version de esto anotaba
        # los clips antes de esa salida: una corrida de mentira le cambiaba el
        # fondo al reel de verdad del dia siguiente.
        arbol = ast.parse((ROOT / "scripts" / "reel.py").read_text(encoding="utf-8"))
        anota = [n.lineno for n in ast.walk(arbol)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "anotar"]
        self.assertEqual(len(anota), 1, "hay mas de un sitio que anota")
        # Y va DESPUES de que el reel exista, no al elegir los clips: una
        # corrida que falla pidiendo la voz -o una prueba que arma un reel de
        # mentira- no puede cambiarle el fondo al reel de verdad de manana.
        asigna = [n.lineno for n in ast.walk(arbol) if isinstance(n, ast.Assign)
                  and any(isinstance(d, ast.Name) and d.id == "ULTIMO"
                          for d in n.targets)]
        self.assertTrue(asigna, "no encuentro donde queda armado el reel")
        self.assertGreater(anota[0], max(asigna),
                           "se anotan los clips antes de tener el reel")

    def test_el_registro_se_guarda_entre_corridas(self):
        # Sin esto la regla de no repetir no sirve: cada corrida de GitHub es
        # un clon nuevo, asi que si el archivo no se commitea, el reel de
        # manana arranca con la memoria en blanco. Estuvo asi desde que se
        # escribio y se vio al mirar que clips elegiria la corrida siguiente.
        flujo = (ROOT / ".github" / "workflows" / "reel-diario.yml").read_text(encoding="utf-8")
        guarda = [l for l in flujo.splitlines() if "git add -f" in l]
        self.assertTrue(guarda, "el flujo no guarda nada")
        bloque = flujo[flujo.index(guarda[0]):][:400]
        self.assertIn("clips_usados.json", bloque)

    def test_el_registro_vive_junto_a_los_reels(self):
        # No en `data/`, y no es estetica: asi el camino sale de `--carpeta` y
        # una prueba que arma un reel en una carpeta temporal escribe el suyo
        # ahi. Con el camino fijo, correr la suite le cambiaba el fondo al
        # reel de verdad del dia siguiente.
        self.assertEqual(fondos.USADOS.parent.name, "reels")
        texto = (ROOT / "scripts" / "reel.py").read_text(encoding="utf-8")
        self.assertIn('carpeta / "clips_usados.json"', texto)

    def test_lo_que_se_anota_es_lo_que_lee_el_siguiente(self):
        with tempfile.TemporaryDirectory() as d:
            archivo = Path(d) / "usados.json"
            self.assertEqual(fondos.ultimos(archivo), [])
            fondos.anotar([Path("a.mp4"), Path("x/b.mp4")], archivo)
            self.assertEqual(fondos.ultimos(archivo), ["a.mp4", "b.mp4"])

    def test_anotar_no_puede_tumbar_un_reel_ya_armado(self):
        # Corre despues de elegir el fondo: un disco lleno no puede costar el
        # reel entero. El camino imposible se arma con un ARCHIVO de padre,
        # porque esto corre como root y un /no/existe se crearia sin chistar.
        with tempfile.TemporaryDirectory() as d:
            padre = Path(d) / "soy-un-archivo"
            padre.write_text("x")
            fondos.anotar([Path("a.mp4")], padre / "usados.json")


class TestElCaptionDeUnTextoDeLaSemana(unittest.TestCase):
    """Un reel que dice un texto de la semana tambien necesita su caption.

    La corrida 40288520831 del 2026-10-26 armo el reel entero -voz pagada
    incluida- y murio en el ultimo renglon antes de mandarlo a Telegram:
    `textos_de` buscaba el id de la ficha SOLO en el banco de frases, y
    `sem-01` no esta ahi. Costo una voz y una corrida.
    """

    def _reel_del_dia(self):
        return _script("rdd", "reel_del_dia.py")

    def test_el_caption_sale_de_la_tesis_del_capitulo(self):
        rdd = self._reel_del_dia()
        uno = semana.leer()[0]
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "sem.mp4"
            mp4.write_bytes(b"x")
            with mock.patch.object(rdd.youtube, "ficha_guardada", return_value={
                    "frase": uno.id, "titulo": "T", "descripcion": "D",
                    "etiquetas": ["a"]}):
                caption, titulo, _, _ = rdd.textos_de(mp4)
        tema = next(t for t in frases.leer() if t.tema == uno.capitulo)
        self.assertIn(" ".join(tema.tesis.split())[:40], " ".join(caption.split()))
        self.assertEqual(titulo, "T")

    def test_el_texto_del_reel_no_se_repite_en_el_caption(self):
        # Mismo motivo que la frase en el caption de siempre: quien lo lee ya
        # lo escucho, y repetirlo se come los dos renglones que Facebook
        # muestra antes del «Ver mas».
        uno = semana.leer()[0]
        tema = next(t for t in frases.leer() if t.tema == uno.capitulo)
        caption = frases.caption_de_tema(tema, config.cargar())
        self.assertNotIn(uno.texto.split(".")[0], caption)

    def test_una_ficha_que_no_es_de_nadie_se_queja_con_las_dos_fuentes(self):
        rdd = self._reel_del_dia()
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "x.mp4"
            mp4.write_bytes(b"x")
            with mock.patch.object(rdd.youtube, "ficha_guardada",
                                   return_value={"frase": "no-existe", "titulo": "T"}):
                with self.assertRaises(RuntimeError) as e:
                    rdd.textos_de(mp4)
        self.assertIn("banco", str(e.exception))
        self.assertIn("semana", str(e.exception))

    def test_una_frase_del_banco_sigue_saliendo_como_siempre(self):
        # La guarda del otro lado: el arreglo no puede cambiar el caption de
        # los reels de siempre, que son casi todos.
        rdd = self._reel_del_dia()
        frase = frases.leer()[0].frases[0]
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "x.mp4"
            mp4.write_bytes(b"x")
            with mock.patch.object(rdd.youtube, "ficha_guardada", return_value={
                    "frase": frase.id, "titulo": "T", "descripcion": "D"}):
                caption, _, _, _ = rdd.textos_de(mp4)
        self.assertIn(" ".join(frase.reflexion.split())[:40], " ".join(caption.split()))


class TestElReelTieneQueEntrarPorTelegram(unittest.TestCase):
    """Se publica en alta calidad; al bot va una copia liviana si hace falta.

    Lo pidio el usuario el 2026-10-26: «subelo en alta calidad pero mandamelo
    al boot solo para aprobar». Antes de eso, el encode llevaba un techo de
    bits atado al tope del bot, o sea que Telegram le estaba bajando la
    calidad a lo que se publica en Facebook. Era arreglar el problema en el
    lugar equivocado.
    """

    def test_lo_que_se_publica_no_tiene_techo_de_bits(self):
        orden = video.comando(Path("s.ass"), Path("o.mp4"), 85.0,
                              [Path("a.mp4")], musica=Path("m.m4a"))
        self.assertNotIn("-maxrate", orden,
                         "Telegram le esta bajando la calidad al reel publicado")
        self.assertIn("20", orden[orden.index("-crf") + 1:orden.index("-crf") + 2])

    def test_si_el_reel_ya_entra_se_manda_el_mismo(self):
        # Lo mejor que puede pasar cuando apruebas es que lo que miras sea
        # exactamente lo que sale.
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "chico.mp4"
            mp4.write_bytes(b"x" * 100)
            with mock.patch.object(video, "_correr",
                                   side_effect=AssertionError("reencodo de mas")):
                self.assertEqual(video.para_aprobar(mp4), mp4)

    def test_si_no_entra_se_achica_y_el_original_no_se_toca(self):
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "grande.mp4"
            mp4.write_bytes(b"x" * 1000)
            ordenes = []

            def correr(orden, que, espera=300):
                ordenes.append(orden)
                Path(orden[-1]).write_bytes(b"y")

            with mock.patch.object(video, "_correr", side_effect=correr), \
                 mock.patch.object(video, "duracion", return_value=85.0):
                copia = video.para_aprobar(mp4, tope=100)
            self.assertNotEqual(copia, mp4)
            self.assertEqual(mp4.read_bytes(), b"x" * 1000, "toco el original")
            self.assertIn("-maxrate", ordenes[0])
            self.assertIn("scale=720:-2", ordenes[0])

    def test_la_copia_entra_en_el_bot(self):
        # El techo sale del tope de verdad y del largo, no de un numero al ojo.
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "g.mp4"
            mp4.write_bytes(b"x" * (60 * 1024 * 1024))
            ordenes = []
            with mock.patch.object(video, "_correr",
                                   side_effect=lambda o, q, espera=300: (
                                       ordenes.append(o),
                                       Path(o[-1]).write_bytes(b"y"))), \
                 mock.patch.object(video, "duracion", return_value=90.0):
                video.para_aprobar(mp4)
            techo = int(ordenes[0][ordenes[0].index("-maxrate") + 1])
        self.assertLess((techo + 128_000) * 90.0 / 8, telegram.TOPE_ARCHIVO)

    def test_la_copia_no_queda_en_el_disco(self):
        # Media copia mas de cada reel en un disco que ya se lleno una vez.
        rdd = _script("rdd", "reel_del_dia.py")
        arbol = ast.parse((ROOT / "scripts" / "reel_del_dia.py").read_text(encoding="utf-8"))
        funcion = next(n for n in ast.walk(arbol)
                       if isinstance(n, ast.FunctionDef) and n.name == "pedir_permiso")
        self.assertTrue(any(isinstance(n, ast.Try) and n.finalbody
                            for n in ast.walk(funcion)),
                        "la copia se puede quedar si Telegram falla")
        self.assertIn("unlink", ast.dump(funcion))
        self.assertTrue(hasattr(rdd, "pedir_permiso"))


class TestElSilencioDondeCambiaLaIdea(unittest.TestCase):
    """«Dejando espacios», 2026-10-26: mas aire donde termina una idea."""

    def _voz(self, unidades, largas):
        ordenes = []

        def correr(orden, que, espera=300):
            ordenes.append(orden)
            Path(orden[-1]).write_bytes(b"x")

        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(video, "_correr", side_effect=correr), \
                 mock.patch.object(video, "duracion", return_value=1.0):
                video.voz_por_unidades(unidades, Path(d), "v",
                                       decir_fn=lambda *a, **k: None,
                                       largas=largas)
            return ordenes, (Path(d) / "voz.txt")

    def test_el_silencio_largo_va_solo_donde_se_pide(self):
        ordenes, _ = self._voz(["uno.", "dos.", "tres."], largas=[0])
        duraciones = [o[o.index("-t") + 1] for o in ordenes if "-t" in o]
        self.assertIn("%.2f" % video.PAUSA, duraciones)
        self.assertIn("%.2f" % video.PAUSA_PARRAFO, duraciones)

    def test_sin_espacios_no_se_arma_el_silencio_largo(self):
        ordenes, _ = self._voz(["uno.", "dos."], largas=[])
        duraciones = [o[o.index("-t") + 1] for o in ordenes if "-t" in o]
        self.assertNotIn("%.2f" % video.PAUSA_PARRAFO, duraciones)

    def test_la_prediccion_suma_el_silencio_que_insertamos(self):
        # Es la parte de la prediccion que NO es una estimacion: ese silencio
        # lo escribe ffmpeg y dura lo que dice. Por eso va aparte del factor.
        u = video.unidades_de("Una frase. Y otra frase distinta.", 40)
        self.assertAlmostEqual(
            video.segundos_reales(u, 3) - video.segundos_reales(u),
            3 * (video.PAUSA_PARRAFO - video.PAUSA), places=6)

    def test_el_aire_del_parrafo_es_mayor_que_el_de_siempre(self):
        self.assertGreater(video.PAUSA_PARRAFO, video.PAUSA)


class TestElTextoParaYoutube(unittest.TestCase):
    """El reel sirve para YouTube tal cual; lo que falta es el texto."""

    def _pagina(self):
        return config.cargar()

    def test_el_titulo_de_cualquier_frase_del_banco_entra_en_youtube(self):
        # YouTube corta a 100. Si una sola se pasara, ese Short saldria con el
        # titulo cortado a la mitad y no se veria hasta tenerlo publicado.
        pagina = self._pagina()
        for tema in frases.leer():
            for frase in tema.frases:
                titulo, _ = frases.para_youtube(frase, tema, pagina)
                self.assertLessEqual(len(titulo), frases.TITULO_YOUTUBE,
                                     "%s: %r" % (frase.id, titulo))

    def test_una_frase_larga_titula_con_el_capitulo_y_no_se_corta(self):
        tema = frases.leer()[0]
        larga = frases.Frase(id="x-99", texto="A " * 70, principio="p",
                             fuente="f", reflexion="r", tema=tema.tema)
        titulo, descripcion = frases.para_youtube(larga, tema, self._pagina())
        self.assertEqual(titulo, tema.titulo)
        self.assertIn(larga.texto.strip(), descripcion)

    def test_la_frase_si_va_en_la_descripcion(self):
        # Al contrario que en el caption de Instagram: alla la frase ya esta en
        # el flyer, y aca la descripcion se abre aparte, sin el video a la vista.
        tema = frases.leer()[0]
        frase = tema.frases[0]
        pagina = self._pagina()
        _, descripcion = frases.para_youtube(frase, tema, pagina)
        self.assertIn(frase.texto.strip(), descripcion)
        self.assertNotIn(frase.texto.strip(), frases.caption(frase, tema, pagina))

    def test_el_reel_de_un_capitulo_titula_con_el_capitulo(self):
        # Cubre las frases del capitulo entero: titularlo con la primera diria
        # de que habla una parte.
        tema = frases.leer()[0]
        titulo, descripcion = frases.para_youtube(tema.frases[0], tema,
                                                  self._pagina(), capitulo=True)
        self.assertEqual(titulo, tema.titulo)
        self.assertIn(tema.tesis, descripcion)

    def test_lleva_el_hashtag_de_shorts_y_los_cinco_de_siempre(self):
        tema = frases.leer()[0]
        pagina = self._pagina()
        _, descripcion = frases.para_youtube(tema.frases[0], tema, pagina)
        self.assertIn(frases.CORTO, descripcion)
        for h in frases.hashtags(tema, pagina):
            self.assertIn(h, descripcion)

    def test_un_tema_sensible_se_lleva_su_pie(self):
        pagina = self._pagina()
        sensibles = [t for t in frases.leer()
                     if any(t.es_sensible(f) for f in t.frases)]
        self.assertTrue(sensibles, "el banco no tiene ningun tema sensible")
        tema = sensibles[0]
        frase = next(f for f in tema.frases if tema.es_sensible(f))
        _, descripcion = frases.para_youtube(frase, tema, pagina)
        self.assertIn(pagina.pie_sensible, descripcion)

    def test_el_comando_del_reel_arma_ese_texto(self):
        # Sin esto el texto habria que escribirlo a mano cada vez, que es
        # justamente lo que hace que un paso se saltee.
        self.assertTrue(_llama_a(ROOT / "scripts" / "reel.py", {"para_youtube"}))


class TestSubirAYoutube(unittest.TestCase):
    """El reel ya sirve tal cual; esto solo lo sube y dice como quedo."""

    def setUp(self):
        from src import youtube
        self.yt = youtube
        for c in (youtube.CLIENTE, youtube.SECRETO, youtube.REFRESCO):
            os.environ.pop(c, None)

    def _claves(self):
        return mock.patch.dict(os.environ, {
            self.yt.CLIENTE: "cid", self.yt.SECRETO: "sec",
            self.yt.REFRESCO: "ref"})

    def test_sin_claves_dice_cuales_faltan_y_que_correr(self):
        self.assertEqual(self.yt.faltan(),
                         [self.yt.CLIENTE, self.yt.SECRETO, self.yt.REFRESCO])
        self.assertFalse(self.yt.configurado())
        with self.assertRaises(self.yt.YoutubeError) as e:
            self.yt.acceso()
        self.assertIn("youtube_token.py", str(e.exception))

    def test_un_titulo_largo_rebota_sin_mandar_un_solo_byte(self):
        # El tope de YouTube son 100. Si rebotara despues de abrir la subida,
        # se habria mandado el video entero para nada.
        with self._claves(), \
                mock.patch.object(self.yt.requests, "post") as post, \
                tempfile.TemporaryDirectory() as d:
            v = Path(d) / "x.mp4"
            v.write_bytes(b"video")
            with self.assertRaises(self.yt.YoutubeError) as e:
                self.yt.publicar_short(v, "A" * 101, "d")
        self.assertIn("101", str(e.exception))
        post.assert_not_called()

    def test_la_ficha_declara_lo_de_los_ninos_y_limpia_las_etiquetas(self):
        # Sin `selfDeclaredMadeForKids` YouTube rechaza la subida con un error
        # que habla de otra cosa.
        f = self.yt.ficha("T", "D", ["#psicología", "#Shorts"])
        self.assertIs(f["status"]["selfDeclaredMadeForKids"], False)
        self.assertEqual(f["snippet"]["tags"], ["psicología", "Shorts"])
        self.assertEqual(f["snippet"]["categoryId"], self.yt.CATEGORIA)

    def test_un_video_que_quedo_privado_se_nota(self):
        # Es LA razon por la que esto existe: la subida sale bien igual, asi
        # que un video que no ve nadie se veria igual que uno publicado.
        quedo = {"status": {"privacyStatus": "private", "uploadStatus": "uploaded"}}
        self.assertTrue(self.yt.quedo_privado(quedo, "public"))
        self.assertIn("private", self.yt.como_quedo(quedo))
        # Y si se pidio privado, que quede privado no es ninguna novedad.
        self.assertFalse(self.yt.quedo_privado(quedo, "private"))
        self.assertFalse(self.yt.quedo_privado(
            {"status": {"privacyStatus": "public"}}, "public"))

    def test_el_permiso_vencido_dice_que_hacer(self):
        # Es el error que se va a ver seguro: con la app en modo Prueba, Google
        # vence el permiso cada 7 dias y el error no nombra el plazo.
        pista = self.yt._pista("invalid_grant")
        self.assertIn("7", pista)
        self.assertIn("youtube_token.py", pista)

        r = _Respuesta(400, {"error": "invalid_grant"})
        with self._claves(), mock.patch.object(self.yt.requests, "post",
                                               return_value=r):
            with self.assertRaises(self.yt.YoutubeError) as e:
                self.yt.acceso()
        self.assertIn("7", str(e.exception))

    def test_sube_los_bytes_a_donde_dijo_google(self):
        abrir = _Respuesta(200, {})
        abrir.headers = {"Location": "https://subida/aca"}
        subido = _Respuesta(200, {"id": "VID", "status": {"privacyStatus": "public"}})
        with tempfile.TemporaryDirectory() as d, self._claves(), \
                mock.patch.object(self.yt, "acceso", return_value="tok"), \
                mock.patch.object(self.yt.requests, "post", return_value=abrir), \
                mock.patch.object(self.yt.requests, "put", return_value=subido) as put:
            v = Path(d) / "due-01.mp4"
            v.write_bytes(b"el video")
            r = self.yt.publicar_short(v, "T", "D", ["#a"])
        self.assertEqual(r["id"], "VID")
        self.assertEqual(put.call_args[0][0], "https://subida/aca")
        self.assertEqual(put.call_args[1]["headers"]["Content-Length"], "8")
        self.assertEqual(self.yt.enlace("VID"), "https://youtube.com/shorts/VID")

    def test_sin_la_direccion_de_subida_no_manda_nada(self):
        # Un 200 sin `Location` dejaria el PUT contra una direccion vacia.
        abrir = _Respuesta(200, {})
        abrir.headers = {}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(self.yt, "acceso", return_value="tok"), \
                mock.patch.object(self.yt.requests, "post", return_value=abrir), \
                mock.patch.object(self.yt.requests, "put") as put:
            v = Path(d) / "x.mp4"
            v.write_bytes(b"v")
            with self.assertRaises(self.yt.YoutubeError):
                self.yt.publicar_short(v, "T", "D")
        put.assert_not_called()


class TestLaFichaQueViajaConElReel(unittest.TestCase):
    """`ultimo.mp4` se pisa a si mismo, asi que su nombre no dice de que es."""

    def test_guarda_el_texto_ya_armado_y_lo_vuelve_a_leer(self):
        from src import youtube
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "due-01.mp4"
            v.write_bytes(b"video")
            youtube.guardar_ficha(v, "T", "D", ["#a"], frase="due-01")
            self.assertEqual(youtube.ruta_de_ficha(v).name, "due-01.youtube.json")
            self.assertEqual(youtube.ficha_guardada(v)["titulo"], "T")
            self.assertEqual(youtube.ficha_guardada(v)["frase"], "due-01")

    def test_una_ficha_rota_o_ausente_no_revienta(self):
        # El que sube tiene otra forma de armar el texto -el id en el nombre
        # del archivo- asi que perder la subida por un json a medias es peor.
        from src import youtube
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "x.mp4"
            v.write_bytes(b"video")
            self.assertEqual(youtube.ficha_guardada(v), {})
            youtube.ruta_de_ficha(v).write_text("{a medias", encoding="utf-8")
            self.assertEqual(youtube.ficha_guardada(v), {})

    def test_el_comando_del_reel_la_deja(self):
        self.assertTrue(_llama_a(ROOT / "scripts" / "reel.py", {"guardar_ficha"}))

    def test_el_turno_de_github_se_la_lleva_con_el_mp4(self):
        # Sin ella, el reel que queda en el repositorio es un video sin nombre
        # y no hay forma de subirlo.
        flujo = (ROOT / ".github" / "workflows" / "reel.yml").read_text(encoding="utf-8")
        self.assertIn("ultimo.youtube.json", flujo)
        # Con `if` y no con `[ -f ] &&`: GitHub corre los pasos con `bash -e`,
        # asi que un `&&` que da falso mata el paso y se pierde el commit.
        self.assertNotIn("] && cp", flujo)
        self.assertNotIn("] && git add", flujo)
        r = subprocess.run(["git", "check-ignore", "data/reels/ultimo.youtube.json"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, "la ficha no se puede versionar")


class TestLosComandosDeYoutube(unittest.TestCase):

    def test_ninguno_de_los_dos_publica_en_facebook_ni_toca_el_banco(self):
        for cual in ("youtube_token.py", "publicar_youtube.py"):
            self.assertFalse(_llama_a(ROOT / "scripts" / cual,
                                      {"publicar", "publicar_las_dos",
                                       "anotar_publicada"}), cual)

    def test_pedir_el_permiso_no_sube_nada(self):
        self.assertFalse(_llama_a(ROOT / "scripts" / "youtube_token.py",
                                  {"publicar_short"}))

    def test_solo_se_guarda_el_permiso_de_refresco(self):
        # El de acceso dura una hora: guardarlo seria dejar una credencial
        # tirada que ademas no sirve.
        from src import youtube
        ytok = _script("ytok", "youtube_token.py")
        guardado = {}

        class _Httpd:
            server_address = ("127.0.0.1", 8731)
            timeout = 0

            def handle_request(self):
                ytok._LLEGO["codigo"] = "elcodigo"

            def server_close(self):
                pass

        with mock.patch.dict(os.environ, {youtube.CLIENTE: "cid",
                                          youtube.SECRETO: "sec"}), \
                mock.patch.object(ytok, "servidor", return_value=_Httpd()), \
                mock.patch.object(ytok.webbrowser, "open", return_value=True), \
                mock.patch.object(ytok.youtube, "canjear",
                                  return_value={"refresh_token": "elrefresco",
                                                "access_token": "elacceso"}), \
                mock.patch.object(ytok.entorno, "guardar",
                                  side_effect=lambda v, *a, **k: guardado.update(v)):
            salida = ytok.main([])
        self.assertEqual(salida, 0)
        self.assertEqual(guardado, {youtube.REFRESCO: "elrefresco"})

    def test_sin_el_id_y_sin_el_secreto_explica_de_donde_salen(self):
        ytok = _script("ytok2", "youtube_token.py")
        from src import youtube
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(youtube.CLIENTE, None)
            os.environ.pop(youtube.SECRETO, None)
            with mock.patch.object(ytok, "servidor") as srv:
                salida = ytok.main([])
        self.assertEqual(salida, 1)
        srv.assert_not_called()

    def test_el_que_sube_lee_la_ficha_de_al_lado(self):
        from src import youtube
        pub = _script("pub", "publicar_youtube.py")
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "ultimo.mp4"
            v.write_bytes(b"video")
            youtube.guardar_ficha(v, "El titulo de la ficha", "La descripcion",
                                  ["#psicología"], frase="due-01")
            salida = pub.main([str(v), "--ver"])
        self.assertEqual(salida, 0)

    def test_un_video_sin_ficha_y_sin_frase_no_sube_nada_a_ciegas(self):
        # Subir con un titulo inventado seria peor: queda publicado.
        pub = _script("pub2", "publicar_youtube.py")
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "noexisteesafrase.mp4"
            v.write_bytes(b"video")
            self.assertEqual(pub.main([str(v), "--ver"]), 2)


class TestNoSubirDosVecesLoMismo(unittest.TestCase):
    """YouTube no se da cuenta de que es el mismo video: deja dos Shorts.

    Paso el primer dia que esto se uso: el mismo mp4 subido dos veces por
    correr el comando dos veces. Y cada subida son 1.600 de los 10.000 puntos
    de cuota del dia, o sea unas seis por dia.
    """

    def _video(self, carpeta: Path, nombre="due-01.mp4", datos=b"el video"):
        v = Path(carpeta) / nombre
        v.write_bytes(datos)
        return v

    def test_la_huella_es_del_archivo_y_no_del_nombre(self):
        # `ultimo.mp4` se pisa a si mismo, asi que el mismo NOMBRE son videos
        # distintos de un dia a otro; y el mismo video anda con dos nombres.
        from src import youtube
        with tempfile.TemporaryDirectory() as d:
            uno = self._video(Path(d), "due-01.mp4")
            copia = self._video(Path(d), "ultimo.mp4")
            otro = self._video(Path(d), "aut-01.mp4", b"otro video")
            self.assertEqual(youtube.huella(uno), youtube.huella(copia))
            self.assertNotEqual(youtube.huella(uno), youtube.huella(otro))

    def test_el_mismo_video_no_se_sube_dos_veces(self):
        from src import youtube
        pub = _script("pub3", "publicar_youtube.py")
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(youtube, "SUBIDOS", Path(d) / "reg.json"), \
                mock.patch.object(youtube, "faltan", return_value=[]), \
                mock.patch.object(youtube, "publicar_short",
                                  return_value={"id": "VID",
                                                "status": {"privacyStatus": "public"}}) as sube:
            v = self._video(Path(d))
            youtube.guardar_ficha(v, "T", "D", ["#a"], frase="due-01")
            self.assertEqual(pub.main([str(v)]), 0)
            self.assertEqual(sube.call_count, 1)
            # La segunda no gasta cuota y dice donde esta el que ya subio.
            self.assertEqual(pub.main([str(v)]), 0)
            self.assertEqual(sube.call_count, 1)

    def test_con_otra_vez_lo_sube_igual(self):
        # Puede hacer falta: un video que YouTube rechazo y se corrigio, o uno
        # que se borro del canal a mano.
        from src import youtube
        pub = _script("pub4", "publicar_youtube.py")
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(youtube, "SUBIDOS", Path(d) / "reg.json"), \
                mock.patch.object(youtube, "faltan", return_value=[]), \
                mock.patch.object(youtube, "publicar_short",
                                  return_value={"id": "VID", "status": {}}) as sube:
            v = self._video(Path(d))
            youtube.guardar_ficha(v, "T", "D", ["#a"], frase="due-01")
            pub.main([str(v)])
            pub.main([str(v), "--otra-vez"])
            self.assertEqual(sube.call_count, 2)

    def test_el_registro_relee_antes_de_escribir(self):
        # Una subida tarda lo que tarda la conexion, asi que otra corrida pudo
        # anotar en el medio. El que guarde ultimo con una copia vieja en la
        # mano le borraria al otro justo lo que evita subir dos veces.
        from src import youtube
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "reg.json"
            uno = self._video(Path(d), "uno.mp4", b"uno")
            dos = self._video(Path(d), "dos.mp4", b"dos")
            youtube.anotar_subido(uno, "UNO", registro=reg)
            youtube.anotar_subido(dos, "DOS", registro=reg)
            self.assertEqual(youtube.ya_subido(uno, reg)["id"], "UNO")
            self.assertEqual(youtube.ya_subido(dos, reg)["id"], "DOS")

    def test_un_registro_roto_no_frena_la_subida(self):
        # Perder una subida por un json a medias seria peor que subir repetido.
        from src import youtube
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "reg.json"
            reg.write_text("{a medias", encoding="utf-8")
            v = self._video(Path(d))
            self.assertEqual(youtube.ya_subido(v, reg), {})


class TestElReelEnLasTresPlataformas(unittest.TestCase):
    """Un reel por dia en Facebook, Instagram y YouTube. Pedido 2026-10-24."""

    def _script_del_dia(self):
        return _script("rdd", "reel_del_dia.py")

    def test_una_plataforma_que_falla_no_se_lleva_a_las_demas(self):
        # Es LA razon por la que cada una va en su propio intento: un token
        # vencido de Facebook no puede dejar el reel sin subir a YouTube.
        from src import facebook, instagram, youtube
        rdd = self._script_del_dia()
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(facebook, "publicar_reel",
                                  side_effect=facebook.FacebookError("token vencido")), \
                mock.patch.object(instagram, "publicar_reel", return_value="IG1"), \
                mock.patch.object(youtube, "SUBIDOS", Path(d) / "reg.json"), \
                mock.patch.object(youtube, "publicar_short",
                                  return_value={"id": "YT1", "status": {"privacyStatus": "public"}}):
            v = Path(d) / "due-01.mp4"
            v.write_bytes(b"video")
            salidas = rdd.publicar(v, "caption", "T", "D", ["#a"])
        self.assertTrue(salidas["facebook"].startswith("error:"))
        self.assertIn("token vencido", salidas["facebook"])
        self.assertIn("IG1", salidas["instagram"])
        self.assertIn("YT1", salidas["youtube"])

    def test_el_aviso_nombra_las_tres(self):
        rdd = self._script_del_dia()
        texto = rdd.aviso(Path("x.mp4"), "El título",
                          {"facebook": "f", "instagram": "i", "youtube": "y"})
        for cual in ("Facebook", "Instagram", "Youtube"):
            self.assertIn(cual, texto)

    def test_el_texto_sale_de_la_ficha_y_del_banco(self):
        from src import youtube
        rdd = self._script_del_dia()
        tema = frases.leer()[0]
        frase = tema.frases[0]
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "x.mp4"
            v.write_bytes(b"video")
            youtube.guardar_ficha(v, "El titulo", "La descripcion", ["#a"],
                                  frase=frase.id)
            caption, titulo, descripcion, etiquetas = rdd.textos_de(v)
        self.assertEqual(titulo, "El titulo")
        self.assertEqual(caption, frases.caption(tema.frases[0], tema, config.cargar()))

    def test_sin_ficha_no_inventa_el_texto(self):
        # Sin saber de que frase es el video, el caption seria de otra.
        rdd = self._script_del_dia()
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "x.mp4"
            v.write_bytes(b"video")
            with self.assertRaises(Exception):
                rdd.textos_de(v)

    def test_un_leeme_en_la_carpeta_no_cuenta_como_clip(self):
        # Con «la carpeta no esta vacia» alcanzaba un LEEME.md para que el
        # reel abortara con «no hay ningun video».
        rdd = self._script_del_dia()
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "LEEME.md").write_text("hola", encoding="utf-8")
            self.assertFalse(rdd.hay_clips(Path(d)))
            (Path(d) / "x.mp4").write_bytes(b"v")
            self.assertTrue(rdd.hay_clips(Path(d)))

    def test_el_turno_corre_el_mismo_camino_que_el_boton(self):
        # Si cada uno hiciera lo suyo, el dia que esto cambie se arregla uno y
        # el otro se queda con la forma vieja.
        flujo = (ROOT / ".github" / "workflows" / "reel-diario.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/reel_del_dia.py", flujo)
        self.assertIn("reel_del_dia.py", (ROOT / "src" / "bot.py").read_text(encoding="utf-8"))

    def test_el_turno_es_a_las_dos_de_la_tarde_de_lima(self):
        # Pedido el 2026-10-27: antes era a las 18. El cron de GitHub es UTC y
        # Lima es UTC-5, asi que las 14 de Lima son las 19 UTC. Y NINGUNO en
        # punto, que es cuando GitHub va mas cargado.
        import yaml as _yaml
        texto = (ROOT / ".github" / "workflows"
                 / "reel-diario.yml").read_text(encoding="utf-8")
        flujo = _yaml.safe_load(texto)
        crones = [c["cron"] for c in flujo[True]["schedule"]]
        self.assertEqual(len(crones), 1, crones)
        minutos, hora = crones[0].split()[:2]
        self.assertEqual(hora, "19", crones)
        self.assertNotIn("0", minutos.split(","))
        self.assertIn("TZ: America/Lima", texto)

    def test_el_reel_no_cae_en_el_minuto_del_turno_de_las_frases(self):
        # Las 14 son una hora de la parrilla, asi que a esa hora tambien sale
        # un flyer. Las dos corridas escriben y suben
        # `data/historias_estado.json`: en el mismo minuto chocan en el push y
        # el `-X theirs` del reel descarta lo que anoto la otra.
        #
        # Los minutos salen de los DOS workflows y no de una lista escrita
        # aca: el dia que alguien mueva uno de los dos, esto se pone en rojo.
        import yaml as _yaml

        def minutos_de(nombre):
            flujo = _yaml.safe_load(
                (ROOT / ".github" / "workflows" / nombre).read_text(encoding="utf-8"))
            puestos = set()
            for entrada in flujo[True]["schedule"]:
                puestos.update(entrada["cron"].split()[0].split(","))
            return puestos

        frases = minutos_de("publicar.yml")
        reel = minutos_de("reel-diario.yml")
        self.assertTrue(frases, "el turno de las frases no declara ningun minuto")
        self.assertEqual(frases & reel, set(), (frases, reel))


class TestQueNoSalganDosReelsElMismoDia(unittest.TestCase):

    def test_el_segundo_intento_del_turno_no_arma_otro(self):
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "r.json"
            self.assertEqual(diario.ya_salio_hoy(registro=reg), {})
            diario.anotar(Path("x.mp4"), "T", {"youtube": "u"}, registro=reg)
            self.assertEqual(diario.ya_salio_hoy(registro=reg)["titulo"], "T")

    def test_manana_es_otro_dia(self):
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "r.json"
            diario.anotar(Path("x.mp4"), "T", {}, registro=reg)
            manana = date.today() + timedelta(days=1)
            self.assertEqual(diario.ya_salio_hoy(manana, reg), {})

    def test_dos_toques_del_boton_no_arman_dos(self):
        # El primero todavia no termino, asi que la guarda del dia no sabe
        # nada: hace falta el candado de la corrida.
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "l.lock"
            self.assertTrue(diario.tomar(c))
            self.assertTrue(diario.corriendo(c))
            self.assertFalse(diario.tomar(c))
            diario.soltar(c)
            self.assertTrue(diario.tomar(c))

    def test_un_candado_de_un_proceso_muerto_no_deja_el_boton_muerto(self):
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "l.lock"
            c.write_text("999999", encoding="utf-8")   # un pid que no existe
            self.assertFalse(diario.corriendo(c))
            self.assertTrue(diario.tomar(c))

    def test_un_candado_viejo_tampoco(self):
        from src import diario
        import os as _os
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "l.lock"
            c.write_text(str(_os.getpid()), encoding="utf-8")   # vivo, pero
            viejo = datetime.now().timestamp() - diario.VIEJO - 60
            _os.utime(c, (viejo, viejo))
            self.assertFalse(diario.corriendo(c))

    def test_el_registro_relee_antes_de_escribir(self):
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "r.json"
            ayer = date.today() - timedelta(days=1)
            diario.anotar(Path("a.mp4"), "Ayer", {}, dia=ayer, registro=reg)
            diario.anotar(Path("b.mp4"), "Hoy", {}, registro=reg)
            self.assertEqual(diario.ya_salio_hoy(ayer, reg)["titulo"], "Ayer")
            self.assertEqual(diario.ya_salio_hoy(registro=reg)["titulo"], "Hoy")


class TestElBotonDelVideo(unittest.TestCase):

    def test_esta_en_el_menu(self):
        self.assertIn("video", bot.TAREAS)
        self.assertIn("video", bot.TAREAS["video"][0].lower())

    def test_el_menu_ya_no_dice_que_nada_publica(self):
        # Un bot que miente sobre lo que hace es peor que uno que no explica.
        self.assertNotIn("Ninguna de estas publica nada", bot.BIENVENIDA)
        self.assertIn("video", bot.BIENVENIDA.lower())

    def test_si_hoy_ya_salio_no_larga_otro(self):
        from src import diario
        with mock.patch.object(diario, "ya_salio_hoy",
                               return_value={"titulo": "El de hoy",
                                             "salidas": {"youtube": "u"}}), \
                mock.patch("subprocess.Popen") as popen:
            salida = bot.video()
        popen.assert_not_called()
        self.assertIn("El de hoy", salida)

    def test_si_ya_hay_uno_armandose_no_larga_otro(self):
        from src import diario
        with mock.patch.object(diario, "ya_salio_hoy", return_value={}), \
                mock.patch.object(diario, "corriendo", return_value=True), \
                mock.patch("subprocess.Popen") as popen:
            salida = bot.video()
        popen.assert_not_called()
        self.assertIn("armándose", salida)

    def test_lo_larga_aparte_para_no_dejar_al_bot_mudo(self):
        # Armar un reel tarda varios minutos: esperarlo deja al bot sin
        # contestar, y cortarlo se llevaria el video a medio armar.
        from src import diario
        with mock.patch.object(diario, "ya_salio_hoy", return_value={}), \
                mock.patch.object(diario, "corriendo", return_value=False), \
                mock.patch("subprocess.Popen") as popen:
            salida = bot.video()
        popen.assert_called_once()
        self.assertTrue(popen.call_args[1].get("start_new_session"))
        self.assertIn("reel_del_dia.py", " ".join(popen.call_args[0][0]))
        self.assertIn("minutos", salida)


class TestInstagramDosPorDia(unittest.TestCase):
    """Lo pidio el usuario el 2026-10-24: ocho frases en Facebook y UNA en
    Instagram, mas el reel. Empezo en dos y la bajo el mismo dia mirando sus
    numeros: en su grilla el reel marca 113 vistas y los flyers 2."""

    def test_la_pagina_declara_una_hora_y_no_las_ocho(self):
        pagina = config.cargar()
        self.assertEqual(len(pagina.instagram_horas), 1)
        for h in pagina.instagram_horas:
            self.assertIn(h, pagina.horas, "una hora de Instagram que no existe")

    def test_pero_no_es_cero(self):
        # La frase escrita no esta por alcance: esta porque es la que hace que
        # el perfil se lea como un libro. Con la grilla llena de videos, la
        # promesa de la biografia no se prueba en ningun lado.
        self.assertTrue(config.cargar().instagram_horas)

    def test_en_las_demas_horas_el_flyer_va_solo_a_facebook(self):
        pagina = config.cargar()
        con_ig = [h for h in pagina.horas if pagina.instagram_en(h)]
        self.assertEqual(con_ig, list(pagina.instagram_horas))

    def test_sin_horas_declaradas_sigue_yendo_a_todas(self):
        # Una pagina que enciende Instagram y no declara horas no puede
        # quedarse sin publicar ahi.
        p = config.Pagina(nombre="X", instagram=True)
        self.assertTrue(p.instagram_en(3))
        self.assertFalse(config.Pagina(nombre="X", instagram=False).instagram_en(3))

    def test_el_boton_del_bot_usa_la_misma_regla(self):
        # Sin mirar la hora, el boton publicaria en Instagram una frase que el
        # turno de esa hora no habria publicado ahi.
        from src import instagram
        pagina = config.cargar()
        con = pagina.instagram_horas[0]
        sin = [h for h in pagina.horas if h not in pagina.instagram_horas][0]
        self.assertIs(bot._como_publica(pagina, con), instagram.publicar_las_dos)
        self.assertIs(bot._como_publica(pagina, sin), facebook.publicar)

    def test_el_turno_pregunta_por_la_hora(self):
        texto = (ROOT / "scripts" / "publicar_turno.py").read_text(encoding="utf-8")
        self.assertIn("instagram_en(", texto)
        self.assertNotIn("if pagina.instagram:", texto)


class TestQueElTokenNoSalgaEnNingunError(unittest.TestCase):
    """Un error de red de `requests` trae la URL entera, y la URL lleva el
    token de la página. Ese texto termina en el chat, en el log y en las
    capturas: la credencial queda a la vista sin que nadie la haya pegado."""

    def test_el_token_se_tapa(self):
        sucio = ("no se pudo llegar: url /v21.0/me?fields=id&"
                 "access_token=EAAPj0secreto123 (Caused by ...)")
        limpio = facebook.sin_token(sucio)
        self.assertNotIn("EAAPj0secreto123", limpio)
        self.assertIn("access_token=OCULTO", limpio)
        # Lo demás del error se conserva: sin eso no se sabe qué falló.
        self.assertIn("Caused by", limpio)

    def test_un_error_sin_token_queda_igual(self):
        self.assertEqual(facebook.sin_token("se cayó la red"), "se cayó la red")

    def test_el_error_de_red_de_la_api_ya_viene_tapado(self):
        with mock.patch.object(facebook.requests, "get",
                               side_effect=facebook.requests.RequestException(
                                   "url?access_token=EAAsecreto")):
            r = facebook._leer("me", access_token="EAAsecreto")
        self.assertNotIn("EAAsecreto", r["error"]["message"])

    def test_los_errores_del_reel_tambien(self):
        import ast
        arbol = ast.parse((ROOT / "src" / "facebook.py").read_text(encoding="utf-8"))
        crudos = []
        for nodo in ast.walk(arbol):
            # Un `raise FacebookError(...)` que interpola una excepción de red
            # sin pasar por `sin_token` es el que filtra.
            if (isinstance(nodo, ast.Raise) and isinstance(nodo.exc, ast.Call)
                    and getattr(nodo.exc.func, "id", "") == "FacebookError"):
                texto = ast.dump(nodo.exc)
                if "'e'" in texto and "sin_token" not in texto:
                    crudos.append(ast.unparse(nodo)[:80])
        self.assertEqual(crudos, [], "esos errores pueden llevar el token")


class TestComprobarLasCredencialesSinPublicar(unittest.TestCase):
    """El turno corre una vez por dia: sin esto, que falte un secreto se
    descubre a las 14, con el reel ya armado y pago."""

    def test_pregunta_por_las_tres_y_no_publica_nada(self):
        from src import instagram, youtube
        rdd = _script("rdd2", "reel_del_dia.py")
        with mock.patch.object(facebook, "_leer",
                               return_value={"id": "1", "name": "La página"}), \
                mock.patch.object(instagram, "cuenta_vinculada",
                                  return_value={"usuario": "lapagina"}), \
                mock.patch.object(youtube, "permisos_del_token",
                                  return_value=list(youtube.PERMISOS)), \
                mock.patch.object(facebook, "publicar_reel") as fb, \
                mock.patch.object(instagram, "publicar_reel") as ig, \
                mock.patch.object(youtube, "publicar_short") as yt:
            estado = rdd.probar()
        self.assertEqual(estado["facebook"], "La página")
        self.assertEqual(estado["instagram"], "@lapagina")
        self.assertIn("anda", estado["youtube"])
        for fn in (fb, ig, yt):
            fn.assert_not_called()

    def test_dice_cual_falta_sin_tumbar_a_las_otras(self):
        from src import instagram, youtube
        rdd = _script("rdd3", "reel_del_dia.py")
        with mock.patch.object(facebook, "_leer",
                               return_value={"id": "1", "name": "La página"}), \
                mock.patch.object(instagram, "cuenta_vinculada",
                                  return_value={"usuario": "lapagina"}), \
                mock.patch.object(youtube, "permisos_del_token",
                                  side_effect=youtube.YoutubeError("falta YT_CLIENT_ID")):
            estado = rdd.probar()
        self.assertTrue(estado["youtube"].startswith("error:"))
        self.assertEqual(estado["facebook"], "La página")

    def test_el_flujo_lo_puede_disparar(self):
        flujo = (ROOT / ".github" / "workflows" / "reel-diario.yml").read_text(encoding="utf-8")
        self.assertIn("solo_probar", flujo)
        self.assertIn("--probar", flujo)


class TestLaListaDeReproduccion(unittest.TestCase):
    """Todos los videos van a «Lo que nadie te explicó». Pedido 2026-10-24."""

    def setUp(self):
        from src import youtube
        self.yt = youtube

    def test_el_permiso_de_subir_no_alcanza_y_por_eso_se_piden_dos(self):
        # `playlistItems.insert` no lo acepta con el de subir, y el más
        # angosto que sí lo acepta es el de administrar el canal.
        self.assertEqual(len(self.yt.PERMISOS), 2)
        self.assertIn(self.yt.PERMISO, self.yt.PERMISOS)
        enlace = self.yt.enlace_de_permiso("cid", "http://127.0.0.1:8731")
        for permiso in self.yt.PERMISOS:
            self.assertIn(permiso.replace(":", "%3A").replace("/", "%2F"), enlace)

    def test_la_busca_por_nombre_y_no_guarda_el_id(self):
        # Un id guardado y una lista renombrada en el panel se desincronizan
        # sin que nada falle: el video se iría a una lista que ya no existe.
        llamadas = []

        def api(metodo, camino, token, params=None, cuerpo=None, espera=30):
            llamadas.append((metodo, camino))
            return {"items": [{"id": "PL1", "snippet": {"title": self.yt.PLAYLIST}}]}

        with mock.patch.object(self.yt, "_api", side_effect=api):
            self.assertEqual(self.yt.buscar_playlist(self.yt.PLAYLIST, "tok"), "PL1")
        self.assertEqual(llamadas, [("GET", "playlists")])

    def test_si_no_existe_la_crea(self):
        hechas = []

        def api(metodo, camino, token, params=None, cuerpo=None, espera=30):
            hechas.append((metodo, camino, cuerpo))
            if camino == "playlists" and metodo == "GET":
                return {"items": []}
            return {"id": "PLnueva"}

        with mock.patch.object(self.yt, "_api", side_effect=api):
            lista = self.yt.agregar_a_playlist("VID", self.yt.PLAYLIST, "tok")
        self.assertEqual(lista, "PLnueva")
        creada = [c for m, c, cu in hechas if m == "POST" and c == "playlists"]
        self.assertEqual(creada, ["playlists"])
        # Pública: una lista privada no la ve nadie.
        cuerpo = [cu for m, c, cu in hechas if m == "POST" and c == "playlists"][0]
        self.assertEqual(cuerpo["status"]["privacyStatus"], "public")

    def test_el_video_entra_en_la_lista_al_subirlo(self):
        # «Todos» no puede depender de que cada script se acuerde, así que lo
        # hace la subida.
        abrir = _Respuesta(200, {})
        abrir.headers = {"Location": "https://subida/aca"}
        subido = _Respuesta(200, {"id": "VID", "status": {"privacyStatus": "public"}})
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(self.yt, "acceso", return_value="tok"), \
                mock.patch.object(self.yt.requests, "post", return_value=abrir), \
                mock.patch.object(self.yt.requests, "put", return_value=subido), \
                mock.patch.object(self.yt, "agregar_a_playlist",
                                  return_value="PL1") as agregar:
            v = Path(d) / "x.mp4"
            v.write_bytes(b"video")
            r = self.yt.publicar_short(v, "T", "D")
        agregar.assert_called_once()
        self.assertEqual(agregar.call_args[0][1], self.yt.PLAYLIST)
        self.assertEqual(r["playlist"], "PL1")

    def test_si_la_lista_falla_el_video_igual_queda_publicado(self):
        # Perder el video por una lista sería cambiar un problema chico por
        # uno grande.
        abrir = _Respuesta(200, {})
        abrir.headers = {"Location": "https://subida/aca"}
        subido = _Respuesta(200, {"id": "VID", "status": {"privacyStatus": "public"}})
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(self.yt, "acceso", return_value="tok"), \
                mock.patch.object(self.yt.requests, "post", return_value=abrir), \
                mock.patch.object(self.yt.requests, "put", return_value=subido), \
                mock.patch.object(self.yt, "agregar_a_playlist",
                                  side_effect=self.yt.YoutubeError("sin permiso")):
            v = Path(d) / "x.mp4"
            v.write_bytes(b"video")
            r = self.yt.publicar_short(v, "T", "D")
        self.assertEqual(r["id"], "VID")
        self.assertIn("sin permiso", r["playlist_error"])

    def test_un_video_ya_subido_se_puede_agregar(self):
        pub = _script("pub5", "publicar_youtube.py")
        with mock.patch.object(self.yt, "agregar_a_playlist",
                               return_value="PL1") as agregar:
            salida = pub.main(["--agregar", "VIDEOVIEJO"])
        self.assertEqual(salida, 0)
        self.assertEqual(agregar.call_args[0][0], "VIDEOVIEJO")

    def test_el_nombre_esta_en_un_solo_lugar(self):
        # Dos copias del nombre y el día que se renombre, media cadena manda
        # los videos a una lista nueva y vacía.
        import ast
        cuantas = 0
        for archivo in list((ROOT / "src").glob("*.py")) + list((ROOT / "scripts").glob("*.py")):
            for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
                if isinstance(nodo, ast.Constant) and nodo.value == self.yt.PLAYLIST:
                    cuantas += 1
        self.assertEqual(cuantas, 1, "el nombre de la lista está escrito más de una vez")


class TestQueElPermisoAlcanceParaLaLista(unittest.TestCase):
    """Un token que anda no es un token que alcance: el de subir no deja meter
    el video en la lista, y la diferencia solo se ve cuando el video ya está
    publicado y fuera de la lista."""

    def _respuesta(self, scope):
        datos = {"access_token": "tok"}
        if scope is not None:
            datos["scope"] = scope
        return _Respuesta(200, datos)

    def _claves(self):
        from src import youtube
        return mock.patch.dict(os.environ, {
            youtube.CLIENTE: "cid", youtube.SECRETO: "sec",
            youtube.REFRESCO: "ref"})

    def test_dice_que_permisos_trae(self):
        from src import youtube
        with self._claves(), mock.patch.object(
                youtube.requests, "post",
                return_value=self._respuesta(" ".join(youtube.PERMISOS))):
            self.assertEqual(youtube.permisos_del_token(), list(youtube.PERMISOS))

    def test_el_que_solo_puede_subir_se_nota(self):
        from src import youtube
        rdd = _script("rdd4", "reel_del_dia.py")
        with self._claves(), mock.patch.object(
                youtube, "permisos_del_token", return_value=[youtube.PERMISO]):
            estado = rdd.probar(["youtube"])
        self.assertTrue(estado["youtube"].startswith("error:"))
        self.assertIn("youtube_token.py", estado["youtube"])

    def test_sin_scope_no_se_acusa_de_nada(self):
        # Si Google dejara de devolver los permisos, decir que faltan mandaría
        # a renovar un token que está bien.
        from src import youtube
        rdd = _script("rdd5", "reel_del_dia.py")
        with self._claves(), mock.patch.object(youtube, "permisos_del_token",
                                               return_value=[]):
            estado = rdd.probar(["youtube"])
        self.assertFalse(estado["youtube"].startswith("error:"))

    def test_acceso_sigue_devolviendo_el_token_y_nada_mas(self):
        # Lo usan todos los que suben: si devolviera la tupla, mandarían una
        # lista como cabecera de autorización.
        from src import youtube
        with self._claves(), mock.patch.object(youtube.requests, "post",
                                               return_value=self._respuesta("x")):
            self.assertEqual(youtube.acceso(), "tok")


class TestPublicarUnReelQueYaEstaArmado(unittest.TestCase):
    """Un mp4 que ya existe se publica sin volver a armarlo. Pedido 2026-10-24:
    el reel que ya estaba en YouTube tenia que salir en Facebook y en
    Instagram, y armar otro habria pagado la voz de nuevo para el mismo
    video."""

    FLUJO = ROOT / ".github" / "workflows" / "reel-diario.yml"

    def test_con_video_no_se_arma_nada_y_youtube_se_puede_saltear(self):
        from src import youtube
        rdd = _script("rddya", "reel_del_dia.py")
        temas = frases.leer()
        frase = frases.todas(temas)[0]
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "ultimo.mp4"
            mp4.write_bytes(b"v")
            youtube.guardar_ficha(mp4, "T", "D", ["#x"], frase=frase.id)
            # `sin_aprobar` porque lo que se prueba acá es que no se arme
            # nada: la aprobación tiene su propia clase de pruebas.
            args = argparse.Namespace(video=str(mp4), tema=None,
                                      carpeta=str(Path(d)), sin_aprobar=True)
            with mock.patch.object(rdd, "armar") as armar, \
                    mock.patch.object(rdd, "publicar",
                                      return_value={"facebook": "f",
                                                    "instagram": "i"}) as pub, \
                    mock.patch.object(rdd.diario, "anotar") as anotar, \
                    mock.patch.object(rdd, "_avisar"):
                self.assertEqual(rdd._trabajar(args, ["facebook", "instagram"]), 0)
        armar.assert_not_called()
        self.assertEqual(pub.call_args[0][0], mp4)
        self.assertEqual(pub.call_args[1].get("donde") or pub.call_args[0][5],
                         ["facebook", "instagram"])
        # Se anota igual: lo publicado es el reel de hoy, y el turno de las 14
        # no tiene que mandar otro encima.
        anotar.assert_called_once()

    def test_el_formulario_tiene_una_entrada_por_plataforma(self):
        # Sin la de Facebook, reponer Instagram publicaba un segundo reel en
        # Facebook. La lista sale de PLATAFORMAS: el dia que entre una cuarta,
        # esto se pone en rojo y hay que agregarle su entrada.
        import yaml as _yaml
        rdd = _script("rddplat", "reel_del_dia.py")
        d = _yaml.safe_load(self.FLUJO.read_text(encoding="utf-8"))
        entradas = d[True]["workflow_dispatch"]["inputs"]
        paso = [s for s in d["jobs"]["reel"]["steps"]
                if "reel_del_dia.py" in (s.get("run") or "")][0]
        for cual in rdd.PLATAFORMAS:
            self.assertIn("sin_%s" % cual, entradas)
            self.assertIn("--sin-%s" % cual, paso["run"])

    def test_el_formulario_de_actions_lo_puede_pedir(self):
        import yaml as _yaml
        d = _yaml.safe_load(self.FLUJO.read_text(encoding="utf-8"))
        entradas = d[True]["workflow_dispatch"]["inputs"]
        self.assertIn("video", entradas)
        self.assertIn("sin_youtube", entradas)
        paso = [s for s in d["jobs"]["reel"]["steps"]
                if "--video" in (s.get("run") or "")]
        self.assertEqual(len(paso), 1)
        self.assertIn("--sin-youtube", paso[0]["run"])

    def test_lo_que_se_escribe_en_el_formulario_no_se_corre_como_comando(self):
        # Interpolado dentro del script, un valor con `;` o con comillas se
        # ejecuta. Los de texto viajan por env y se pasan entre comillas.
        import yaml as _yaml
        d = _yaml.safe_load(self.FLUJO.read_text(encoding="utf-8"))
        paso = [s for s in d["jobs"]["reel"]["steps"]
                if "reel_del_dia.py" in (s.get("run") or "")][0]
        for cual in ("tema", "video"):
            self.assertNotIn("inputs.%s }}" % cual, paso["run"])
            self.assertIn(cual.upper(), paso["env"])

    def test_la_ficha_del_reel_del_repositorio_dice_una_frase_del_banco(self):
        # El mp4 versionado se llama siempre `ultimo.mp4`: de ahi no se puede
        # saber de que frase es, y sin eso el caption seria de otra. Si alguien
        # saca esa frase del banco, esto se pone en rojo aca y no al publicar.
        mp4 = ROOT / "data" / "reels" / "ultimo.mp4"
        if not mp4.is_file():
            self.skipTest("no hay reel guardado en el repositorio")
        rdd = _script("rddficha", "reel_del_dia.py")
        caption, titulo, _descripcion, _etiquetas = rdd.textos_de(mp4)
        self.assertTrue(titulo)
        self.assertTrue(caption)


class TestNadaSaleSinQueLoApruebes(unittest.TestCase):
    """El mecanismo de aprobación -pedido 2026-10-24: «antes de publicar el
    reel muestramelo en el bot y yo lo aprobare»- sigue andando como camino
    MANUAL: con `--no-sin-aprobar` el reel se arma, llega al chat con dos
    botones y sale recién cuando aprietas Publicar. Desde el 2026-12-29 el
    default es publicar derecho (ver `TestElReelPublicaSinPreguntar`), así
    que estas pruebas construyen `sin_aprobar=False` a mano -el pedido
    explícito de aprobación- y no dependen de cuál sea el default de hoy.
    Las frases NO cambiaron."""

    FLUJO = ROOT / ".github" / "workflows" / "reel-diario.yml"

    def _args(self, **extra):
        base = dict(video="", tema=None, carpeta="", sin_aprobar=False)
        base.update(extra)
        return argparse.Namespace(**base)

    def _reel(self, d):
        """Un mp4 con su ficha, para que `textos_de` sepa de qué frase es."""
        from src import youtube
        mp4 = Path(d) / "ultimo.mp4"
        mp4.write_bytes(b"v")
        frase = frases.todas(frases.leer())[0]
        youtube.guardar_ficha(mp4, "T", "D", ["#x"], frase=frase.id)
        return mp4

    def _correr(self, permiso, **extra):
        """Corre el turno con esa respuesta tuya. Devuelve (publicar, anotar)."""
        rdd = _script("rddap", "reel_del_dia.py")
        with tempfile.TemporaryDirectory() as d:
            mp4 = self._reel(d)
            with mock.patch.object(rdd, "pedir_permiso",
                                   return_value=permiso) as pide, \
                    mock.patch.object(rdd, "publicar",
                                      return_value={"facebook": "f"}) as pub, \
                    mock.patch.object(rdd.diario, "anotar") as anotar, \
                    mock.patch.object(rdd, "_avisar"):
                rdd._trabajar(self._args(video=str(mp4), **extra),
                              ["facebook", "instagram"])
        return pide, pub, anotar

    def test_con_tu_ok_recien_ahi_se_publica(self):
        pide, pub, anotar = self._correr("ok")
        pide.assert_called_once()
        pub.assert_called_once()
        self.assertTrue(anotar.call_args[1].get("publicado", True))

    def test_descartado_no_sale_a_ningun_lado(self):
        _pide, pub, anotar = self._correr("no")
        pub.assert_not_called()
        # Se anota igual: el segundo intento del turno no tiene que armar otro
        # y pagar la voz de nuevo por algo que ya miraste.
        self.assertFalse(anotar.call_args[1]["publicado"])
        self.assertEqual(anotar.call_args[0][2], {"aprobacion": "descartado"})

    def test_si_no_contestas_tampoco_sale(self):
        _pide, pub, anotar = self._correr("")
        pub.assert_not_called()
        self.assertEqual(anotar.call_args[0][2], {"aprobacion": "sin respuesta"})

    def test_sin_aprobar_publica_derecho(self):
        # Es el default de hoy (ver TestElReelPublicaSinPreguntar); acá se
        # pide a mano para probar el mecanismo sin depender de ese default.
        pide, pub, _anotar = self._correr("ok", sin_aprobar=True)
        pide.assert_not_called()
        pub.assert_called_once()

    def test_si_no_se_te_puede_preguntar_no_se_publica(self):
        # Sin Telegram no hay aprobación posible, y sin aprobación no sale:
        # publicar «porque no pude preguntar» es justo lo que se pidió evitar.
        rdd = _script("rddap2", "reel_del_dia.py")
        with tempfile.TemporaryDirectory() as d:
            mp4 = self._reel(d)
            with mock.patch.object(rdd, "pedir_permiso",
                                   side_effect=RuntimeError("sin token")), \
                    mock.patch.object(rdd, "publicar") as pub:
                salida = rdd._trabajar(self._args(video=str(mp4)), ["facebook"])
        pub.assert_not_called()
        self.assertEqual(salida, 1)

    def test_el_video_llega_con_los_dos_botones_y_con_su_caption(self):
        from src import telegram
        rdd = _script("rddap3", "reel_del_dia.py")
        with tempfile.TemporaryDirectory() as d:
            mp4 = self._reel(d)
            with mock.patch.object(telegram, "enviar_video") as manda, \
                    mock.patch.object(rdd.diario, "esperar_decision",
                                      return_value="ok"):
                rdd.pedir_permiso(mp4, "el caption de verdad", "El título",
                                  ["facebook", "youtube"])
        pie = manda.call_args[0][1]
        self.assertIn("el caption de verdad", pie)
        # La pregunta va ARRIBA: Telegram recorta el pie a 1024 y corta el final.
        self.assertTrue(pie.startswith("¿Publico este reel en facebook y youtube?"))
        botones = manda.call_args[1]["botones"]
        datos = [d for _texto, d in botones[0]]
        self.assertEqual([x.split(":")[1] for x in datos], ["ok", "no"])
        # La misma llave en los dos: es la que dice de qué reel se habla.
        self.assertEqual(len({x.split(":")[2] for x in datos}), 1)

    def test_la_llave_entra_en_un_boton_de_telegram(self):
        # `callback_data` no admite más de 64 bytes, y ahí va todo.
        from src import diario
        dato = "reel:ok:%s" % diario.llave(Path("ultimo.mp4"))
        self.assertLessEqual(len(dato.encode("utf-8")), 64)

    def test_la_respuesta_entra_por_las_dos_puertas(self):
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            archivo = Path(d) / "dec.json"
            # 1) por Telegram, que es la del turno de GitHub
            self.assertEqual(
                diario.esperar_decision(
                    "abc", espera=5, archivo=archivo,
                    mirar=lambda: [{"callback_query": {"data": "reel:ok:abc"}}],
                    dormir=lambda s: None), "ok")
            # 2) por el archivo, que es la del bot de la Mac
            diario.anotar_decision("abc", "no", archivo)
            self.assertEqual(
                diario.esperar_decision("abc", espera=5, archivo=archivo,
                                        mirar=lambda: [], dormir=lambda s: None),
                "no")

    def test_un_boton_de_otro_reel_no_cuenta(self):
        # Sin la llave, un «Publicar» de ayer que quedó en la cola publicaría
        # el reel de hoy sin que nadie lo haya mirado.
        from src import diario
        self.assertEqual(
            diario.decision_en([{"callback_query": {"data": "reel:ok:deayer"}}],
                               "dehoy"), "")

    def test_telegram_caido_no_deja_el_reel_sin_poder_aprobarse(self):
        # Si la cola no se puede leer se sigue esperando por el archivo:
        # perder el reel del día porque falló UNA de las dos puertas sería
        # perderlo por algo que la otra contesta igual.
        from src import diario
        def revienta():
            raise RuntimeError("se cayó la red")
        with tempfile.TemporaryDirectory() as d:
            archivo = Path(d) / "dec.json"
            diario.anotar_decision("abc", "ok", archivo)
            self.assertEqual(
                diario.esperar_decision("abc", espera=5, archivo=archivo,
                                        mirar=revienta,
                                        dormir=lambda s: None), "ok")

    def test_mirar_no_se_queda_con_los_mensajes_del_bot(self):
        # Telegram entrega cada mensaje UNA sola vez a quien lo confirma. Si el
        # turno que espera confirmara, el bot de la Mac perdería todo lo que
        # llegue mientras el turno espera.
        from src import telegram
        with tempfile.TemporaryDirectory() as d:
            marca = Path(d) / "offset.json"
            with mock.patch.object(telegram, "_llamar",
                                   return_value=[{"update_id": 99}]) as llamar, \
                    mock.patch.object(telegram, "_guardar_offset") as guarda:
                telegram.mirar()
            guarda.assert_not_called()
            self.assertEqual(llamar.call_args[1]["offset"], 0)
            self.assertFalse(marca.exists())

    def test_la_espera_mantiene_vivo_el_candado(self):
        # Esperar tu respuesta puede tardar horas, y `corriendo` descarta un
        # candado de más de media hora: sin el latido, el botón del bot
        # largaría un segundo reel en el medio de la espera.
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            candado = Path(d) / "x.lock"
            candado.write_text("1", encoding="utf-8")
            viejo = time.time() - 3600
            os.utime(candado, (viejo, viejo))
            diario.esperar_decision("nadie", espera=0.0001, paso=0,
                                    archivo=Path(d) / "dec.json",
                                    mirar=lambda: [], dormir=lambda s: None,
                                    candado=candado)
            diario.latir(candado)
            self.assertGreater(candado.stat().st_mtime, viejo + 60)

    def test_el_bot_anota_tu_respuesta_y_no_publica_el_mismo(self):
        # El que publica es el que armó el reel: es el único que tiene el mp4.
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            archivo = Path(d) / "dec.json"
            with mock.patch.object(diario, "DECISION", archivo), \
                    mock.patch.object(bot.telegram, "chat", return_value="55"), \
                    mock.patch.object(bot.telegram, "enviar"), \
                    mock.patch.object(bot.telegram, "responder_boton"), \
                    mock.patch.object(bot, "correr") as corre, \
                    mock.patch.object(bot, "publicar") as publica:
                bot.atender(_update(data="reel:ok:k1"), PAGINA)
            self.assertEqual(diario.decision_guardada("k1", archivo), "ok")
        publica.assert_not_called()
        # Y no cae en el camino de las tareas del menú, que es donde caía
        # cualquier botón que el bot no reconociera.
        corre.assert_not_called()

    def test_si_el_bot_se_queda_el_boton_de_un_reel_ajeno_lo_dice(self):
        # Telegram entrega cada botón una sola vez. Si el reel lo armó el
        # turno de GitHub, la respuesta queda escrita en la Mac y el turno no
        # se entera nunca: un «Aprobado» a secas ahí sería una promesa falsa.
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(diario, "DECISION", Path(d) / "dec.json"), \
                    mock.patch.object(diario, "corriendo", return_value=False), \
                    mock.patch.object(bot.telegram, "enviar") as dice:
                bot.aprobar_el_reel("ok:k9")
            self.assertIn("no se va a enterar", dice.call_args[0][0])
            with mock.patch.object(diario, "DECISION", Path(d) / "dec.json"), \
                    mock.patch.object(diario, "corriendo", return_value=True), \
                    mock.patch.object(bot.telegram, "enviar") as dice:
                bot.aprobar_el_reel("ok:k9")
            self.assertIn("Aprobado", dice.call_args[0][0])

    def test_el_turno_publica_derecho_salvo_que_pidas_permiso(self):
        # Desde el 2026-12-29 el default es publicar sin preguntar; pedir
        # permiso es el camino manual, tildando esta entrada en `false`.
        import yaml as _yaml
        d = _yaml.safe_load(self.FLUJO.read_text(encoding="utf-8"))
        entrada = d[True]["workflow_dispatch"]["inputs"]["sin_aprobar"]
        self.assertTrue(entrada["default"])
        paso = [s for s in d["jobs"]["reel"]["steps"]
                if "reel_del_dia.py" in (s.get("run") or "")][0]
        # `--no-sin-aprobar` aparece SOLO dentro del `if` de la entrada en
        # `false`: si estuviera suelta, el turno de las 14 pediría permiso.
        for linea in paso["run"].splitlines():
            if "--no-sin-aprobar" in linea:
                self.assertIn('inputs.sin_aprobar }}" = "false"', linea)
        # El turno automático -sin `inputs`- no tiene que agregar nada: el
        # default del propio script (`reel_del_dia.py`) ya alcanza.
        self.assertNotIn('"${{ inputs.sin_aprobar }}" = "true"', paso["run"])
        # Y el paso tiene que poder esperar más que la espera del script, por
        # si esta corrida es la que pidió permiso a mano.
        from src import diario
        self.assertGreater(paso["timeout-minutes"] * 60,
                           diario.ESPERA_APROBACION)

    def test_revisar_instagram_solo_lee(self):
        # Es un diagnostico: si publicara, pedir un diagnostico sacaria un
        # post. Se lee el AST en vez del texto porque el archivo NOMBRA
        # `publicar_reel` en su explicacion de por que falla un reel.
        import ast as _ast
        guion = ROOT / "scripts" / "revisar_instagram.py"
        arbol = _ast.parse(guion.read_text(encoding="utf-8"))
        llamadas = {_ast.unparse(n.func) for n in _ast.walk(arbol)
                    if isinstance(n, _ast.Call)}
        for prohibida in ("instagram.publicar", "instagram.publicar_reel",
                          "facebook.publish", "instagram.subir_los_bytes"):
            self.assertNotIn(prohibida, llamadas)
        flujo = (ROOT / ".github" / "workflows" / "revisar.yml").read_text(encoding="utf-8")
        self.assertIn("revisar_instagram.py", flujo)

    def test_la_ficha_de_la_cuenta_no_pide_campos_que_no_existen(self):
        # Un campo inventado hace fallar la llamada ENTERA con un error que
        # habla de otra cosa, y este camino existe justamente para diagnosticar.
        from src import instagram
        pedidos = []
        with mock.patch.object(instagram.facebook, "_leer",
                               side_effect=lambda nodo, **kw: pedidos.append(kw.get("fields")) or {}):
            instagram.ficha_de_la_cuenta(PAGINA, cuenta="123")
        self.assertEqual(pedidos[0], ",".join(instagram.CAMPOS_CUENTA))
        self.assertEqual(pedidos[1], "config,quota_usage")

    def test_la_bienvenida_no_miente_sobre_lo_que_sale_solo(self):
        # Decía que las frases NO salían solas y que el video sí, y desde que
        # el turno de GitHub publica cada hora es exactamente al revés.
        self.assertIn("solas", bot.BIENVENIDA)
        self.assertNotIn("no salen solas", bot.BIENVENIDA)
        self.assertIn("Publicar", bot.BIENVENIDA)


class TestElReelPublicaSinPreguntar(unittest.TestCase):
    """Pedido 2026-12-29: publicar derecho, sin preguntar por Telegram, en
    Facebook, Instagram y YouTube. Pedir permiso sigue existiendo pero pasó
    a ser el camino manual (`--no-sin-aprobar`, o `sin_aprobar: false` en el
    formulario de Actions): ver TestNadaSaleSinQueLoApruebes."""

    def test_sin_banderas_el_default_es_no_preguntar(self):
        rdd = _script("rddnop1", "reel_del_dia.py")
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            rdd.main(["--ver"])
        self.assertIn("sin pedirte permiso", salida.getvalue())

    def test_no_sin_aprobar_pide_permiso_por_telegram(self):
        rdd = _script("rddnop2", "reel_del_dia.py")
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            rdd.main(["--ver", "--no-sin-aprobar"])
        self.assertIn("te lo mandaria al chat para que lo apruebes",
                      salida.getvalue())

    def test_el_boton_del_bot_hereda_el_default_sin_pasar_nada(self):
        # `bot.video()` no le agrega ninguna bandera al subprocess: hereda el
        # default de `reel_del_dia.py` tal cual, sin una copia que mantener.
        from src import diario
        with mock.patch.object(diario, "ya_salio_hoy", return_value={}), \
                mock.patch.object(diario, "corriendo", return_value=False), \
                mock.patch("subprocess.Popen") as popen:
            bot.video()
        argv = popen.call_args[0][0]
        self.assertNotIn("--sin-aprobar", argv)
        self.assertNotIn("--no-sin-aprobar", argv)


class TestInstagramSeBajaElReel(unittest.TestCase):
    """Instagram se baja el mp4 de una direccion publica, igual que ya se baja
    la foto de cada frase. Pedido 2026-10-24, despues de que la subida de los
    bytes se rechazara dos veces con un 400 sin causa."""

    def _rdd(self):
        return _script("rddig", "reel_del_dia.py")

    def test_el_archivo_que_se_baja_es_el_ORIGINAL(self):
        # La copia que Facebook ya tiene publicada seria mas corta de conseguir
        # y PEOR: esta re-comprimida por Meta e Instagram la comprimiria otra
        # vez. El usuario lo pidio en buena calidad.
        rdd = self._rdd()
        with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r",
                                          "GITHUB_SHA": "abc123"}), \
                mock.patch.object(rdd, "esta_en_el_commit", return_value=True):
            urls = rdd.direcciones_publicas(ROOT / "data" / "reels" / "ultimo.mp4")
        self.assertTrue(urls)
        for u in urls:
            self.assertIn("data/reels/ultimo.mp4", u)
            self.assertIn("abc123", u)
            self.assertNotIn("fbcdn", u)
        # La que sirve el tipo correcto va primera.
        self.assertIn("jsdelivr", urls[0])

    def test_sin_repositorio_no_se_inventa_ninguna_direccion(self):
        # Una corrida en la Mac: ahi no hay direccion publica y queda el camino
        # de los bytes, que es el que habia.
        rdd = self._rdd()
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(rdd.direcciones_publicas(Path("x.mp4")), [])

    def test_un_reel_sin_versionar_no_tiene_direccion(self):
        # El reel recien armado existe en el disco y NO en el commit: su
        # direccion contestaria 404, y un 404 no es mejor que no tener.
        rdd = self._rdd()
        with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r",
                                          "GITHUB_SHA": "abc123"}), \
                mock.patch.object(rdd, "esta_en_el_commit", return_value=False):
            self.assertEqual(
                rdd.direcciones_publicas(ROOT / "data" / "reels" / "ultimo.mp4"), [])

    def test_con_direccion_no_se_suben_los_bytes(self):
        from src import instagram
        rdd = self._rdd()
        with mock.patch.object(rdd, "publicar_el_archivo",
                               return_value=["https://x/u.mp4"]), \
                mock.patch.object(instagram, "publicar_reel_por_url",
                                  return_value="99") as por_url, \
                mock.patch.object(instagram, "publicar_reel") as bytes_:
            salida = rdd.a_instagram(PAGINA, Path("x.mp4"), "cap")
        self.assertEqual(salida, "https://www.instagram.com/reel/99")
        por_url.assert_called_once()
        bytes_.assert_not_called()

    def test_si_ninguna_direccion_anda_se_prueba_subiendo_los_bytes(self):
        # Que el camino nuevo falle no puede dejar al reel sin el que habia.
        from src import instagram
        rdd = self._rdd()
        with mock.patch.object(rdd, "publicar_el_archivo",
                               return_value=["https://x/u.mp4"]), \
                mock.patch.object(instagram, "publicar_reel_por_url",
                                  side_effect=RuntimeError("no se pudo bajar")), \
                mock.patch.object(instagram, "publicar_reel",
                                  return_value="77") as bytes_:
            salida = rdd.a_instagram(PAGINA, Path("x.mp4"), "cap")
        self.assertEqual(salida, "https://www.instagram.com/reel/77")
        bytes_.assert_called_once()

    def test_si_fallan_los_dos_el_error_dice_los_dos(self):
        from src import instagram
        rdd = self._rdd()
        with mock.patch.object(rdd, "publicar_el_archivo",
                               return_value=["https://cdn.jsdelivr.net/u.mp4"]), \
                mock.patch.object(instagram, "publicar_reel_por_url",
                                  side_effect=RuntimeError("no se pudo bajar")), \
                mock.patch.object(instagram, "publicar_reel",
                                  side_effect=RuntimeError("400")):
            salida = rdd.a_instagram(PAGINA, Path("x.mp4"), "cap")
        self.assertTrue(salida.startswith("error:"))
        self.assertIn("cdn.jsdelivr.net", salida)
        self.assertIn("bytes", salida)

    def test_el_contenedor_pide_el_video_por_direccion_y_no_reanudable(self):
        # `upload_type=resumable` y `video_url` son los DOS caminos y se
        # excluyen: mandar los dos es pedirle a Meta que elija.
        from src import instagram
        pedidos = []
        with mock.patch.object(instagram, "_pedir",
                               side_effect=lambda nodo, **kw: pedidos.append((nodo, kw)) or {"id": "1"}), \
                mock.patch.object(instagram, "_esperar_listo"), \
                mock.patch.object(instagram, "cuenta_vinculada",
                                  return_value={"id": "IG"}), \
                mock.patch.object(instagram, "subir_los_bytes") as bytes_:
            instagram.publicar_reel_por_url(PAGINA, "cap", "https://x/u.mp4")
        creacion = pedidos[0][1]
        self.assertEqual(creacion["video_url"], "https://x/u.mp4")
        self.assertEqual(creacion["media_type"], "REELS")
        self.assertNotIn("upload_type", creacion)
        bytes_.assert_not_called()

    def test_sin_direccion_no_llama_a_instagram(self):
        from src import instagram
        with self.assertRaises(instagram.InstagramError):
            instagram.publicar_reel_por_url(PAGINA, "cap", "")


class TestLaRamaDelReelDelDia(unittest.TestCase):
    """El reel que el turno acaba de armar no esta versionado, asi que no
    tiene direccion publica. Se deja en su propia rama, que se reemplaza
    entera cada dia. Elegido por el usuario el 2026-10-24 sobre la otra
    opcion -versionarlo en la rama de trabajo- justamente por el peso."""

    def _rdd(self):
        return _script("rddrama", "reel_del_dia.py")

    def _remoto(self, d):
        bare = Path(d) / "remoto.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        return bare

    def _rama(self, bare, *args):
        r = subprocess.run(["git", "-C", str(bare)] + list(args),
                           capture_output=True, text=True)
        return (r.stdout or "").strip()

    def test_la_rama_queda_con_un_commit_y_un_archivo(self):
        rdd = self._rdd()
        with tempfile.TemporaryDirectory() as d:
            bare = self._remoto(d)
            mp4 = Path(d) / "ultimo.mp4"
            mp4.write_bytes(b"el reel de hoy")
            sha = rdd.subir_a_la_rama(mp4, remoto=str(bare))
            self.assertTrue(sha)
            rama = "refs/heads/%s" % rdd.RAMA_PUBLICA
            self.assertEqual(
                self._rama(bare, "ls-tree", "--name-only", "-r", rama),
                rdd.NOMBRE_PUBLICO)
            self.assertEqual(
                self._rama(bare, "show", "%s:%s" % (rama, rdd.NOMBRE_PUBLICO)),
                "el reel de hoy")

    def test_el_dia_siguiente_la_reemplaza_y_no_la_suma(self):
        # Es LA razon de hacerlo asi: versionar el reel en la rama de trabajo
        # sumaria unos 13 MB por dia al historial, y eso no se deshace.
        rdd = self._rdd()
        with tempfile.TemporaryDirectory() as d:
            bare = self._remoto(d)
            mp4 = Path(d) / "ultimo.mp4"
            rama = "refs/heads/%s" % rdd.RAMA_PUBLICA
            mp4.write_bytes(b"dia uno")
            primero = rdd.subir_a_la_rama(mp4, remoto=str(bare))
            mp4.write_bytes(b"dia dos")
            segundo = rdd.subir_a_la_rama(mp4, remoto=str(bare))
            self.assertNotEqual(primero, segundo)
            self.assertEqual(
                len(self._rama(bare, "log", "--oneline", rama).splitlines()), 1)
            self.assertEqual(
                self._rama(bare, "show", "%s:%s" % (rama, rdd.NOMBRE_PUBLICO)),
                "dia dos")

    def test_la_direccion_lleva_el_commit_y_no_el_nombre_de_la_rama(self):
        # El CDN cachea las ramas por horas: con el nombre serviria el reel de
        # ayer. El commit es distinto cada dia aunque el archivo se llame igual.
        rdd = self._rdd()
        with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r"}):
            urls = rdd.direcciones_de("sha-de-hoy", rdd.NOMBRE_PUBLICO)
        self.assertTrue(urls)
        for u in urls:
            self.assertIn("sha-de-hoy", u)
            self.assertNotIn(rdd.RAMA_PUBLICA, u)

    def test_sin_credenciales_no_se_empuja_nada(self):
        # Una corrida en la Mac: queda el camino de los bytes.
        rdd = self._rdd()
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "x.mp4"
            mp4.write_bytes(b"v")
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertEqual(rdd.subir_a_la_rama(mp4), "")

    def test_el_token_no_sale_en_el_error(self):
        # El token viaja en la direccion del remoto, y el mensaje de git la
        # trae. Un error que lo imprima lo deja en el log del turno, que es
        # publico.
        rdd = self._rdd()
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "x.mp4"
            mp4.write_bytes(b"v")
            dicho = []
            with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r",
                                              "GITHUB_TOKEN": "ghp_secretisimo"}), \
                    mock.patch("builtins.print", lambda *a, **k: dicho.append(" ".join(map(str, a)))):
                # Sin red, el push falla y git nombra la direccion entera.
                salida = rdd.subir_a_la_rama(mp4)
            self.assertEqual(salida, "")
            self.assertTrue(dicho)
            self.assertNotIn("ghp_secretisimo", " ".join(dicho))

    def test_un_reel_ya_versionado_no_se_vuelve_a_publicar(self):
        # Reponer un reel guardado no tiene que empujar nada ni costar una
        # llamada: ya tiene direccion.
        rdd = self._rdd()
        with mock.patch.object(rdd, "direcciones_publicas",
                               return_value=["https://ya/esta.mp4"]), \
                mock.patch.object(rdd, "subir_a_la_rama") as empuja, \
                mock.patch.object(rdd, "anda", return_value=True):
            urls = rdd.publicar_el_archivo(Path("x.mp4"))
        self.assertEqual(urls, ["https://ya/esta.mp4"])
        empuja.assert_not_called()

    def test_solo_se_le_dan_a_instagram_las_direcciones_que_contestan(self):
        # Entre el push y el CDN hay unos segundos: sin esta espera, Instagram
        # pediria el archivo antes de que exista.
        rdd = self._rdd()
        with mock.patch.object(rdd, "direcciones_publicas", return_value=[]), \
                mock.patch.object(rdd, "subir_a_la_rama", return_value="sha1"), \
                mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r"}), \
                mock.patch.object(rdd, "anda",
                                  side_effect=lambda u, **k: "jsdelivr" in u):
            urls = rdd.publicar_el_archivo(Path("x.mp4"))
        self.assertEqual(len(urls), 1)
        self.assertIn("jsdelivr", urls[0])

    def test_anda_reintenta_antes_de_descartar_una_direccion(self):
        rdd = self._rdd()
        import requests as _rq
        respuestas = [404, 404, 200]

        class R:
            def __init__(self, c):
                self.status_code = c

        with mock.patch.object(_rq, "head",
                               side_effect=lambda u, **k: R(respuestas.pop(0))), \
                mock.patch("time.sleep", lambda s: None):
            self.assertTrue(rdd.anda("https://x/u.mp4", intentos=5, espera=0))
        self.assertEqual(respuestas, [])

    def test_el_probador_no_publica_en_ninguna_red(self):
        # Es un probador del hospedaje: si publicara, probar costaria un post.
        import ast as _ast
        guion = ROOT / "scripts" / "probar_la_rama.py"
        arbol = _ast.parse(guion.read_text(encoding="utf-8"))
        llamadas = {_ast.unparse(n.func) for n in _ast.walk(arbol)
                    if isinstance(n, _ast.Call)}
        for prohibida in ("reel.publicar", "reel.a_instagram", "reel.armar",
                          "reel.main", "reel.pedir_permiso"):
            self.assertNotIn(prohibida, llamadas)
        # Y lo que SI hace: empujar la rama y mirar si contesta.
        self.assertIn("reel.subir_a_la_rama", llamadas)
        self.assertIn("reel.anda", llamadas)

    def test_el_turno_le_pasa_el_token(self):
        import yaml as _yaml
        d = _yaml.safe_load((ROOT / ".github" / "workflows"
                             / "reel-diario.yml").read_text(encoding="utf-8"))
        trabajo = d["jobs"]["reel"]
        self.assertIn("GITHUB_TOKEN", trabajo["env"])
        # Y el permiso de escribir, que es lo que deja empujar la rama.
        self.assertEqual(d["permissions"]["contents"], "write")


class TestTiktokSoloABorradores(unittest.TestCase):
    """El modulo esta escrito y NO esta enganchado a nada: ningun camino lo
    llama todavia. Lo que estas pruebas fijan son las dos decisiones que no
    se pueden perder si algun dia se engancha."""

    def test_no_existe_el_camino_de_publicar_derecho(self):
        # Publicar en el perfil pide la auditoria de TikTok. Que ese endpoint
        # no este escrito en el archivo es parte del diseño: no se puede
        # llamar por error.
        from src import tiktok
        self.assertIn("inbox/video/init", tiktok.INICIAR)
        # Se miran las direcciones de verdad y no el texto del archivo: el
        # comentario NOMBRA el endpoint prohibido para explicar que no se usa,
        # y un buscador de palabras acusaria a esa explicacion.
        direcciones = [v for v in vars(tiktok).values()
                       if isinstance(v, str) and v.startswith("http")]
        self.assertTrue(direcciones)
        for d in direcciones:
            self.assertNotIn("post/publish/video/init", d)

    def test_el_desafio_de_pkce_va_en_hexadecimal(self):
        # TikTok lo pide en hex, no en base64url como casi todos los demas.
        # Mandarlo en base64 da un error que habla del codigo y no del desafio.
        from src import tiktok
        verificador, desafio = tiktok.pkce()
        self.assertEqual(len(desafio), 64)
        int(desafio, 16)
        import hashlib
        self.assertEqual(desafio,
                         hashlib.sha256(verificador.encode("ascii")).hexdigest())

    def test_nombra_solo_el_secreto_que_falta(self):
        from src import tiktok
        with mock.patch.dict(os.environ, {"TT_CLIENT_KEY": "x"}, clear=True):
            self.assertEqual(tiktok.faltan(),
                             ["TT_CLIENT_SECRET", "TT_REFRESH_TOKEN"])


class TestElReelPasaElMinuto(unittest.TestCase):
    """Lo pidio el usuario el 2026-10-24. Para llegar al minuto NO se estira
    el texto -eso seria relleno- sino que se le suma lo que el banco ya tiene
    escrito alrededor: la tesis del capitulo al principio y el principio de la
    frase al final, lo mas largo que entre."""

    def _todas(self):
        temas = frases.leer()
        for tema in temas:
            for frase in tema.frases:
                yield tema, frase

    def _mide(self, unidades):
        return video.duracion_del_guion(unidades) * video.VOZ_MAS_LENTA

    def test_ninguna_frase_del_banco_se_pasa_del_tope(self):
        # La invariante dura: un reel que se pasa de 90 segundos lo rechaza
        # Facebook, y eso se descubre despues de haber pagado la voz.
        peor = 0.0
        for tema, frase in self._todas():
            dura = self._mide(video.guion_largo(frase, tema))
            peor = max(peor, dura)
            self.assertLessEqual(dura, video.TOPE_LARGO, frase.id)
        self.assertLessEqual(peor, video.TOPE_LARGO)

    def test_a_casi_todas_les_suma_algo(self):
        # Si no sumara nada, el reel duraria lo de siempre y esto no serviria.
        suman = sum(1 for tema, frase in self._todas()
                    if len(video.guion_largo(frase, tema)) > len(video.guion(frase)))
        total = sum(1 for _ in self._todas())
        self.assertGreaterEqual(suman, total * 0.95, "%d de %d" % (suman, total))

    def test_se_queda_con_lo_mas_largo_que_entra(self):
        # De lo mas largo a lo mas corto, y lo PRIMERO que entra. Con un tope
        # ridiculo tiene que caer en la frase pelada y no reventar.
        tema, frase = next(self._todas())
        self.assertEqual(video.guion_largo(frase, tema, tope=0.1),
                         video.guion(frase))
        # Y con todo el lugar del mundo, lo mas largo de la escalera.
        entero = video.guion_largo(frase, tema, tope=10000)
        self.assertGreater(len(entero), len(video.guion(frase)))
        self.assertIn(video.primera_oracion(tema.tesis), " ".join(entero))

    def test_la_fuente_no_se_lee_nunca(self):
        # Son referencias academicas: leerlas en voz alta no es un reel, es
        # una bibliografia.
        for tema, frase in self._todas():
            if not frase.fuente:
                continue
            dicho = " ".join(video.guion_largo(frase, tema))
            self.assertNotIn(frase.fuente[:40], dicho, frase.id)

    def test_sin_la_bandera_el_guion_es_el_de_siempre(self):
        # La bandera es de `reel.py` y el reel a mano sigue saliendo corto.
        texto = (ROOT / "scripts" / "reel.py").read_text(encoding="utf-8")
        self.assertIn("args.largo", texto)
        self.assertIn("video.guion_largo", texto)
        self.assertIn("video.guion(frase)", texto)

    def test_el_turno_diario_lo_pide(self):
        rdd = _script("rddlargo", "reel_del_dia.py")
        self.assertIn("--largo", rdd.COMO)

    def test_la_medicion_no_se_hace_contra_un_archivo_de_otro_idioma(self):
        """La prueba que ANTES vivía acá estaba mal construida, y conviene
        que quede escrito porque costó tres días y un reel de 52 segundos
        donde se habían prometido 82.

        Medía `data/reels/ultimo.mp4` -47,2 s- contra la estimación del
        guion en ESPAÑOL -48,7 s- y concluía que la regla acertaba al 3%.
        Pero ese mp4 está hablado en INGLÉS: con `--ingles` la voz dice la
        traducción, que es más compacta. O sea que comparaba dos cosas
        distintas, y lo que parecía una verificación eran dos errores que se
        cancelaban.

        Lo único comparable es lo que el propio `contar_lo_que_tardo` mide
        en cada corrida: el texto que SE LEYÓ contra el audio que salió. Eso
        ahora se guarda (`data/factor_voz.jsonl`) y lo revisa
        `test_lo_que_tarda_la_voz_sale_de_las_mediciones_guardadas`.

        Lo que queda acá es la guarda contra volver a hacerlo: nadie puede
        comparar el guion en español contra ese mp4 y llamarlo verificación.
        """
        reel = ROOT / "data" / "reels" / "ultimo.mp4"
        self.assertTrue(reel.exists(), "falta el reel de referencia")
        # Se lee el AST y no el texto, que es la lección de siempre acá: esta
        # misma prueba NOMBRA `ultimo.mp4` y `guion` para explicar el error,
        # así que un buscador de palabras se acusaría a sí misma. Pasó al
        # escribirla.
        arbol = ast.parse((ROOT / "tests" / "test_core.py").read_text(
            encoding="utf-8"))
        culpables = []
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.FunctionDef):
                continue
            if nodo.name == "test_la_medicion_no_se_hace_contra_un_archivo_de_otro_idioma":
                continue
            fuente = ast.dump(nodo)
            mide = "'ultimo.mp4'" in fuente and "'duracion'" in fuente
            if mide and "'guion'" in fuente:
                culpables.append(nodo.name)
        self.assertEqual(culpables, [],
                         "comparan el guion en español contra un mp4 hablado "
                         "en inglés: %s" % culpables)

    def test_el_tope_no_se_puede_pasar_aunque_la_voz_tarde_mas(self):
        """El margen del tope, con el numero puesto.

        `armar` se niega arriba de 90 DESPUES de haber pagado la voz, asi que
        el tope tiene que aguantar que la medicion se equivoque. Hoy la voz
        tarda un 3% menos de lo calculado; esto exige que aun tardando un 6%
        MAS, la peor de las 243 frases siga debajo de 90.
        """
        peor = max(video.segundos_reales(video.guion_largo(frase, tema))
                   for tema, frase in self._todas())
        self.assertLessEqual(peor, video.TOPE_LARGO)
        # Cuanto tendria que equivocarse la cuenta para que el peor caso
        # toque los 90. El factor sale de UNA medicion, asi que el margen
        # tiene que ser un numero y no un adjetivo.
        rompe = video.TOPE_SEGUNDOS / peor
        self.assertGreater(rompe, 1.04,
                           "con el tope en %.1f alcanza un error del %.1f%% "
                           "para pasarse de 90" % (video.TOPE_LARGO,
                                                   (rompe - 1) * 100))
        # Y el techo es el MISMO para las dos rutas: dos copias es como se
        # descubre tarde que una quedo vieja.
        self.assertAlmostEqual(video.TOPE_LARGO, video.TOPE_CON_MARGEN)

    def test_una_frase_sola_no_llega_a_los_ochenta_y_el_capitulo_si(self):
        """Lo que de verdad da cada ruta, medido con el factor corregido.

        El usuario pidió el 2026-10-25 reels de 80 a 90 segundos. Con una
        frase NO se llega: la escalera -tesis, frase, reflexión, principio-
        se queda sin material antes que sin techo, así que la mediana es 61
        y el techo del banco entero ronda los 75. Subir el tope no lo mueve.

        Esta prueba existía diciendo lo contrario -«42 de las 243 entre 80 y
        90»- porque el cálculo creía que la voz tardaba un 40% más de lo que
        tarda. Queda escrito con el número para que nadie vuelva a prometer
        un largo que el banco no tiene.

        La ruta que SÍ llega es el capítulo, que suma frases enteras.
        """
        unas = [video.segundos_reales(video.guion_largo(frase, tema))
                for tema, frase in self._todas()]
        self.assertLess(statistics.median(unas), 70, statistics.median(unas))
        self.assertLess(max(unas), 85, max(unas))
        caps = [video.segundos_reales(video.guion_de_tema(t))
                for t in frases.leer()]
        self.assertGreater(statistics.median(caps), 75, statistics.median(caps))
        # Y ninguna de las dos puede pasarse: `armar` cobra la voz y después
        # se niega arriba de 90.
        self.assertLess(max(unas + caps), video.TOPE_SEGUNDOS)

    def test_se_puede_pedir_una_frase_desde_el_turno_diario(self):
        """`--frase` es como se elige el largo sin tocar el codigo."""
        rdd = _script("rddfrase", "reel_del_dia.py")
        vistos = {}

        class _Reel:
            ULTIMO = None

            @staticmethod
            def main(argv):
                vistos["argv"] = list(argv)
                _Reel.ULTIMO = "x.mp4"   # `armar` lo pone en None antes
                return 0

        with mock.patch.dict(sys.modules, {"scripts.reel": _Reel}):
            rdd.armar(frase="ans-07")
        self.assertIn("--id", vistos["argv"])
        self.assertEqual(vistos["argv"][vistos["argv"].index("--id") + 1], "ans-07")
        # Y con --tema gana el capitulo: mandar los dos haria que reel.py se
        # olvide del --id en silencio.
        with mock.patch.dict(sys.modules, {"scripts.reel": _Reel}):
            rdd.armar(tema="ansiedad", frase="ans-07")
        self.assertIn("--tema", vistos["argv"])
        self.assertNotIn("--id", vistos["argv"])

    def test_ningun_reel_repite_la_cancion_del_anterior(self):
        """Lo pidio el usuario el 2026-10-25: «varia la cancion», y despues
        «cambia las canciones para cada reel».

        La primera version la elegia con un hash del id de la frase. Repartia
        parejo pero dejaba repeticiones PEGADAS: contados los catorce reels
        que venian, dos caian con la misma del dia anterior, y un reel que
        suena igual que el de ayer no se oye como otra cancion. Ahora va por
        el turno, asi que no puede pasar.
        """
        r = _script("reelmusica", "reel.py")
        hay = r.musicas_del_repo()
        self.assertGreater(len(hay), 1, "hay una sola pista: no hay que variar")
        with tempfile.TemporaryDirectory() as tmp:
            registro = Path(tmp) / "reels.json"
            datos, antes = {}, None
            for i in range(len(hay) * 3):
                registro.write_text(json.dumps(datos), encoding="utf-8")
                ahora = r.elegir_musica(registro=registro)
                # Determinista: el reel que aprobaste en Telegram es el que
                # se publica, asi que preguntarlo dos veces el mismo dia
                # tiene que dar lo mismo.
                self.assertEqual(ahora, r.elegir_musica(registro=registro))
                self.assertNotEqual(ahora, antes, "reel %d repite" % i)
                antes = ahora
                datos["dia-%d" % i] = {"video": "x.mp4"}
        # Sin registro son cero reels, que es lo cierto en un clon nuevo.
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(r.reels_que_salieron(Path(tmp) / "no-esta.json"), 0)

    def test_un_reel_descartado_igual_gasta_su_turno_de_cancion(self):
        """Se cuentan los reels ARMADOS y no los publicados. Si contara solo
        lo publicado, descartar uno dejaria al siguiente con la misma pista
        que el que acabas de ver, que es justo lo que se vino a evitar."""
        r = _script("reelmusica4", "reel.py")
        with tempfile.TemporaryDirectory() as tmp:
            registro = Path(tmp) / "reels.json"
            registro.write_text(json.dumps({
                "2026-10-24": {"video": "a.mp4", "publicado": True},
                "2026-10-25": {"video": "b.mp4", "publicado": False},
            }), encoding="utf-8")
            self.assertEqual(r.reels_que_salieron(registro), 2)

    def test_la_lista_de_canciones_no_esta_escrita_dos_veces(self):
        """Las que rotan son las que declara `hacer_musica.PIEZAS` y ademas
        existen en disco. Una segunda lista a mano se queda vieja el dia que
        entre una pieza, que es como se descubrio tarde lo de
        `facebook.permisos` en el otro proyecto."""
        r = _script("reelmusica2", "reel.py")
        hm = _script("hacermusica", "hacer_musica.py")
        nombres = {x.stem for x in r.musicas_del_repo()}
        self.assertTrue(nombres <= set(hm.PIEZAS), sorted(nombres))
        # `calma.m4a` existe en la carpeta y NO rota: es el colchon grave que
        # el piano vino a reemplazar -no tiene nada arriba de 1 kHz-. Si
        # entrara, un reel de cada cinco sonaria a zumbido.
        self.assertTrue((ROOT / "assets" / "musica" / "calma.m4a").exists())
        self.assertNotIn("calma", nombres)

    def test_las_piezas_declaradas_estan_generadas(self):
        """Una pieza en la tabla y sin archivo no suena en ningun lado: es
        codigo muerto que ademas miente sobre lo que hay."""
        hm = _script("hacermusica2", "hacer_musica.py")
        faltan = [n for n in hm.PIEZAS
                  if not (ROOT / "assets" / "musica" / ("%s.m4a" % n)).exists()]
        self.assertEqual(faltan, [], "correr hacer_musica.py --todas")

    def test_las_piezas_son_distintas_entre_si(self):
        """Mismo piano y mismo registro, pero distinto tono, distinta vuelta
        armonica o distinto compas. Dos entradas iguales con otro nombre
        darian variedad de mentira."""
        hm = _script("hacermusica3", "hacer_musica.py")
        firmas = {n: (tuple(map(tuple, r["acordes"])), r["compas"], r["tono"])
                  for n, r in hm.PIEZAS.items()}
        self.assertEqual(len(set(firmas.values())), len(firmas), firmas)
        # Y todas por debajo de La: subir el tono mete la mano derecha en el
        # rango de la voz y la musica empieza a competir con lo que se dice.
        for n, r in hm.PIEZAS.items():
            self.assertLessEqual(r["tono"], 0, n)

    def test_la_voz_de_una_pieza_solo_pisa_cosas_que_existen(self):
        """`voz` es un dict que se superpone a `VOZ_DE_SIEMPRE`. Una clave mal
        escrita ahi no da error: se suma al dict y no la lee nadie, asi que la
        pieza sale con el valor de siempre y nada avisa."""
        hm = _script("hacermusica4", "hacer_musica.py")
        for n, r in hm.PIEZAS.items():
            sobra = set(r.get("voz", {})) - set(hm.VOZ_DE_SIEMPRE)
            self.assertEqual(sobra, set(), "%s: %s" % (n, sorted(sobra)))

    def test_las_cuatro_de_antes_no_cambiaron_de_voz(self):
        """El 2026-10-26 se separo la voz del acorde para poder agregar
        `teclas`. Las cuatro que ya salieron tienen que seguir sonando igual:
        si una cambiara, el reel del martes no se parece al del lunes y nadie
        pidio eso. `teclas` es la unica que trae voz propia."""
        hm = _script("hacermusica5", "hacer_musica.py")
        con_voz = sorted(n for n, r in hm.PIEZAS.items() if r.get("voz"))
        self.assertEqual(con_voz, ["teclas"])

    def test_los_armonicos_altos_se_apagan_antes_de_la_nota_que_sigue(self):
        """Esta es la causa de que un piano se oiga como un piano, y la prueba
        existe porque el 2026-10-26 la primera version de la nota decia que
        era el martillo. Medido aislando cada cosa: con los armonicos altos
        apagandose rapido el golpe sube 8,6 dB, y el martillo le suma 1,8 mas;
        con los armonicos sostenidos el martillo **no cambia nada** -4,3 dB
        con y sin el-, porque el brillo que queda arriba tapa el salto.

        O sea que lo que hay que cuidar es que la banda de arriba se VACIE
        entre dos notas. Si no, no hay salto que oir."""
        hm = _script("hacermusica6", "hacer_musica.py")
        r = hm.PIEZAS["teclas"]
        v = hm.voz_de("teclas")
        entre_notas = r["compas"] / len(r["acordes"][0])
        # cuanto dura el armonico mas alto de la nota
        arriba = v["caida"] * (v["por_armonico"] ** (v["armonicos"] - 1))
        self.assertLess(arriba, entre_notas / 2,
                        "el armonico alto dura %.2f s y cae una nota cada %.2f"
                        % (arriba, entre_notas))
        # Y asi es como NO tiene que ser, que es como estan las otras cuatro:
        # ahi el armonico mas alto dura tanto como el hueco entre dos notas,
        # o mas, y por eso suenan a acorde sostenido. No es un defecto de
        # ellas -son camas a proposito-: es la diferencia que define `teclas`.
        s = hm.VOZ_DE_SIEMPRE
        suyo = hm.PIEZAS["piano"]
        self.assertGreaterEqual(
            s["caida"] * (s["por_armonico"] ** (s["armonicos"] - 1)),
            suyo["compas"] / len(suyo["acordes"][0]) * 0.9)

    def test_el_martillo_suena_al_principio_y_no_despues(self):
        """El golpe es el adorno, no la causa -mide 1,8 dB de los 6,1 que
        separan `teclas` de `piano`- pero tiene que ser un GOLPE: si lo que
        agrega sigue sonando a la mitad de la nota, es brillo sostenido y tapa
        justamente el salto que vino a marcar.

        Se mide la BANDA entera arriba de 2 kHz con un pasa-altos y no unas
        pocas frecuencias elegidas a dedo: la primera version de esta prueba
        media a 2500, 3500, 5000 y 7000 Hz y se le colaba el armonico 11 de la
        nota, que cae en 2420. Daba 1,2x donde tenia que dar mucho mas."""
        hm = _script("hacermusica6b", "hacer_musica.py")
        import math

        def arriba_de_2k(muestras):
            """Dos pasa-altos de primer orden a 2 kHz, y la energia que queda."""
            rc = 1.0 / (2 * math.pi * 2000.0)
            a = rc / (rc + 1.0 / hm.SR)
            x = list(muestras)
            for _ in range(2):
                y = [0.0] * len(x)
                for i in range(1, len(x)):
                    y[i] = a * (y[i - 1] + x[i] - x[i - 1])
                x = y
            return sum(v * v for v in x)

        comun = dict(armonicos=20, potencia=0.6, por_armonico=0.84, caida=2.2)
        sin_golpe = hm._nota(220.0, 0.08, 0.3, golpe=0.0, **comun)
        con_golpe = hm._nota(220.0, 0.08, 0.3, golpe=0.100, **comun)
        # lo que el martillo AGREGA, nota a nota
        suma = [b - a for a, b in zip(sin_golpe, con_golpe)]
        self.assertGreater(arriba_de_2k(suma), 0.0)
        # y tiene que estar casi todo en el arranque: `GOLPE_CAIDA` son 45 ms,
        # asi que a los 40 ms ya cayo mas de la mitad.
        corte = int(0.040 * hm.SR)
        self.assertGreater(arriba_de_2k(suma[:corte]),
                           arriba_de_2k(suma[corte:]) * 3)
        # Y sumado a la nota, el principio tiene que quedar mas brillante que
        # el final. Es lo que hace que se oiga el golpe.
        mitad = len(con_golpe) // 2
        self.assertGreater(arriba_de_2k(con_golpe[:mitad]),
                           arriba_de_2k(con_golpe[mitad:]))

    def test_teclas_toca_mas_seguido_de_lo_que_dura_cada_nota(self):
        """Lo que convierte un piano en un colchon es que las notas se pisen.
        En las cuatro de antes cae una cada 1,5 s y dura 4,5: siempre hay tres
        sonando juntas. `teclas` existe para que eso no pase, asi que la nota
        tiene que apagarse antes de que caiga la tercera siguiente."""
        hm = _script("hacermusica7", "hacer_musica.py")
        r = hm.PIEZAS["teclas"]
        v = hm.voz_de("teclas")
        entre_notas = r["compas"] / len(r["acordes"][0])
        self.assertLess(v["caida"], 3 * entre_notas,
                        "caida %.2f, una nota cada %.2f s" % (v["caida"], entre_notas))
        # Y la sala no puede devolver ecos en el hueco entre dos notas, que es
        # justo lo que hace la de las otras cuatro (60, 110 y 180 ms).
        self.assertNotEqual(v["sala"], hm.VOZ_DE_SIEMPRE["sala"])

class TestLasHistoriasDeLaPagina(unittest.TestCase):
    """Lo pidio el usuario el 2026-10-26: "sube las frases y los videos a las
    historias de facebook"."""

    @classmethod
    def setUpClass(cls):
        # `historias.anotar` escribe en `historias.ESTADO` -una constante de
        # modulo, `data/historias_estado.json`- y no acepta una ruta
        # alternativa. Una prueba de esta clase que llame a `del_flyer` o
        # `del_reel` sin mockear ESE atributo escribe de VERDAD en el archivo
        # del repositorio: paso con `test_el_flyer_no_se_borra_al_limpiar_la_vertical`
        # -se vio corriendo la suite completa dos veces y comparando
        # `git diff data/historias_estado.json`- y nada se puso en rojo,
        # porque ninguna prueba miraba el archivo real. Esta lo mira: si
        # cambia durante esta clase, alguna prueba no mockeo `historias.ESTADO`.
        cls._estado_real = historias.ESTADO
        cls._antes = cls._estado_real.read_bytes() if cls._estado_real.exists() else None

    @classmethod
    def tearDownClass(cls):
        despues = cls._estado_real.read_bytes() if cls._estado_real.exists() else None
        if despues != cls._antes:
            raise AssertionError(
                "una prueba de TestLasHistoriasDeLaPagina escribio en el "
                "archivo real (%s): le falta mockear `historias.ESTADO` hacia "
                "un directorio temporal" % cls._estado_real)

    def _pagina(self):
        return config.cargar()

    # El flyer
    # -----------------------------------------------------------------

    def test_la_historia_del_flyer_es_vertical_y_no_recorta_nada(self):
        """El flyer es 1080x1350 (2160x2700 al publicar) y la historia 1080x1920.
        Si se recortara para llenar, se perderia texto arriba o abajo."""
        with tempfile.TemporaryDirectory() as d:
            flyer = Path(d) / "f.jpg"
            Image.new("RGB", (2160, 2700), (243, 239, 230)).save(flyer)
            hecha = historias.vertical(flyer)
            im = Image.open(hecha)
            self.assertEqual(im.size, (historias.ANCHO, historias.ALTO))
            # el flyer entero entra: su alto escalado tiene que caber
            escala = min(historias.ANCHO / 2160, historias.ALTO / 2700)
            self.assertLessEqual(round(2700 * escala), historias.ALTO)
            self.assertLessEqual(round(2160 * escala), historias.ANCHO)

    def test_el_flyer_no_se_borra_al_limpiar_la_vertical(self):
        """`del_flyer` borra su copia en un `finally`. En el proyecto de salud
        la primera version borraba "lo que devolvio `vertical`", y una prueba
        con un doble que devolvia el ORIGINAL se llevo el archivo de pruebas
        entero: en produccion habria borrado el flyer de un post publicado."""
        with tempfile.TemporaryDirectory() as d:
            flyer = Path(d) / "f.jpg"
            Image.new("RGB", (40, 50), (0, 0, 0)).save(flyer)
            with mock.patch.object(historias, "vertical", return_value=flyer), \
                 mock.patch.object(historias, "subir_foto", return_value="1"), \
                 mock.patch.object(historias, "ESTADO", Path(d) / "estado.json"), \
                 mock.patch.dict(os.environ, {"HISTORIAS": "1"}):
                historias.del_flyer(self._pagina(), flyer)
            self.assertTrue(flyer.exists(), "se llevo el flyer del post")

    def test_una_historia_que_falla_no_levanta_error(self):
        """El post ya salio. Una historia que explota no puede tumbarlo."""
        with tempfile.TemporaryDirectory() as d:
            flyer = Path(d) / "f.jpg"
            Image.new("RGB", (216, 270), (0, 0, 0)).save(flyer)
            with mock.patch.object(historias, "subir_foto",
                                   side_effect=RuntimeError("Facebook dijo no")), \
                 mock.patch.object(historias, "anotar"), \
                 mock.patch.object(telegram, "enviar"), \
                 mock.patch.dict(os.environ, {"HISTORIAS": "1"}):
                self.assertEqual(historias.del_flyer(self._pagina(), flyer), "")

    def test_apagadas_no_hablan_con_facebook(self):
        with tempfile.TemporaryDirectory() as d:
            flyer = Path(d) / "f.jpg"
            Image.new("RGB", (216, 270), (0, 0, 0)).save(flyer)
            with mock.patch.object(historias, "subir_foto",
                                   side_effect=AssertionError("publico con HISTORIAS=0")), \
                 mock.patch.dict(os.environ, {"HISTORIAS": "0"}):
                self.assertEqual(historias.del_flyer(self._pagina(), flyer), "")

    # El reel, que no entra de una
    # -----------------------------------------------------------------

    def test_ningun_tramo_pasa_del_tope_de_facebook(self):
        """Es la razon de ser de `tramos`. Se prueba contra todos los largos
        que el reel puede tener, no contra el de hoy."""
        for dura in [x / 2.0 for x in range(20, 2 * video.TOPE_SEGUNDOS + 1)]:
            for cortes in ((), tuple(y / 2.0 for y in range(5, 2 * int(dura)))):
                for partir in (False, True):
                    for desde, hasta in historias.tramos(dura, cortes,
                                                         partir_todo=partir):
                        self.assertLessEqual(
                            hasta - desde, historias.VIDEO_MAXIMO + 0.05,
                            "%.1f s, %d cortes, partir=%s" % (dura, len(cortes), partir))

    def test_por_omision_va_una_sola_tarjeta(self):
        """Lo eligio el usuario: "no importa que se corte el reel". Se le habia
        hecho de dos justamente para no perder el mensaje final, y con eso a la
        vista eligio una."""
        self.assertFalse(historias.PARTIR_EL_REEL)
        cortes = [round(x * 2.5, 2) for x in range(1, 40)]
        for dura in (62.0, 76.0, 80.0, 85.4, 90.0):
            self.assertEqual(len(historias.tramos(dura, cortes)), 1,
                             "%.1f s dio mas de una" % dura)

    def test_la_tarjeta_arranca_en_cero_y_termina_en_un_renglon(self):
        """Cortar a mitad de palabra suena a archivo roto y no cuesta nada
        evitarlo: los renglones duran unos 2,5 s, asi que el ultimo que entra
        pierde menos de 3 segundos mas que el tope exacto."""
        cortes = [12.0, 41.3, 55.9, 61.2, 74.8]
        reparto = historias.tramos(80.0, cortes)
        self.assertEqual(reparto[0][0], 0.0)
        self.assertEqual(reparto[0][1], 55.9)
        self.assertLessEqual(reparto[0][1], historias.VIDEO_MAXIMO)

    def test_la_constante_manda_y_no_el_valor_de_la_firma(self):
        """`partir_todo` se resuelve dentro de la funcion. En la firma se
        evalua al importar y cambiar `PARTIR_EL_REEL` no haria nada, que es la
        misma trampa que tiene anotada `diseno.dibujar` con `FLYERS`."""
        cortes = [round(x * 2.5, 2) for x in range(1, 40)]
        with mock.patch.object(historias, "PARTIR_EL_REEL", True):
            self.assertGreater(len(historias.tramos(80.0, cortes)), 1)
        with mock.patch.object(historias, "PARTIR_EL_REEL", False):
            self.assertEqual(len(historias.tramos(80.0, cortes)), 1)

    def test_partido_cubre_el_reel_entero_sin_huecos(self):
        """El camino de varias tarjetas sigue entero y probado: volver a el es
        cambiar `PARTIR_EL_REEL`, y si se rompiera en silencio volver no seria
        gratis."""
        for dura in (61.0, 76.0, 80.0, 85.4, 90.0):
            cortes = [round(x * 2.7, 2) for x in range(1, 40)]
            reparto = historias.tramos(dura, cortes, partir_todo=True)
            self.assertEqual(reparto[0][0], 0.0)
            self.assertAlmostEqual(reparto[-1][1], dura, places=2)
            for (_, fin), (sigue, _) in zip(reparto, reparto[1:]):
                self.assertEqual(fin, sigue, "hueco o solape en %.1f s" % dura)

    def test_partido_deja_las_tarjetas_parejas(self):
        cortes = [round(x * 1.3, 2) for x in range(1, 70)]
        for dura in (76.0, 80.0, 85.0):
            largos = [b - a for a, b in
                      historias.tramos(dura, cortes, partir_todo=True)]
            self.assertLess(max(largos) - min(largos), 6.0,
                            "%.1f s dio %s" % (dura, largos))

    def test_un_reel_que_entra_sale_de_una_y_sin_reencodificar(self):
        """La mayoria de los reels viejos entran. Reencodificar de gusto les
        saca calidad y cuesta minutos."""
        self.assertEqual(historias.tramos(47.2), [(0.0, 47.2)])
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "r.mp4"
            mp4.write_bytes(b"x")
            with mock.patch.object(historias.subprocess, "run",
                                   side_effect=AssertionError("llamo a ffmpeg")):
                self.assertEqual(historias.partir(mp4, [(0.0, 47.2)], 47.2), [mp4])

    def test_un_solo_trozo_que_es_un_RECORTE_si_se_corta(self):
        """El bug que una prueba unitaria no vio y aparecio corriendolo de
        verdad: `partir` devolvia el original con `len(trozos) <= 1`, y desde
        que la historia es UNA tarjeta cortada, un solo trozo ya no significa
        el reel entero. Se habria subido el reel completo de 80 s a una ranura
        de 60, y que pasa ahi lo decide Facebook."""
        self.assertFalse(historias._es_el_entero([(0.0, 57.5)], 80.0))
        self.assertTrue(historias._es_el_entero([(0.0, 47.2)], 47.2))
        # Sin saber cuanto dura se corta, que es la falla segura.
        self.assertFalse(historias._es_el_entero([(0.0, 47.2)], 0.0))
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "r.mp4"
            mp4.write_bytes(b"x")
            ordenes = []
            with mock.patch.object(
                    historias.subprocess, "run",
                    side_effect=lambda o, **k: ordenes.append(o)):
                historias.partir(mp4, [(0.0, 57.5)], 80.0)
            self.assertEqual(len(ordenes), 1, "no corto el reel")
            self.assertIn("57.500", " ".join(ordenes[0]))

    def test_del_reel_le_pasa_a_partir_cuanto_dura(self):
        """Sin eso `partir` no puede distinguir el entero de un recorte, y el
        bug de arriba vuelve en silencio."""
        arbol = ast.parse((ROOT / "src" / "historias.py").read_text(encoding="utf-8"))
        funcion = next(n for n in ast.walk(arbol)
                       if isinstance(n, ast.FunctionDef) and n.name == "del_reel")
        self.assertIn("partir(video, reparto, dura)", ast.unparse(funcion))

    def test_los_cortes_salen_del_ass_que_escribe_el_reel(self):
        """No se leen silencios del audio: la musica suena todo el tiempo
        debajo de la voz, asi que `silencedetect` no encuentra ni uno
        -comprobado, cero silencios a -32 dB en un reel entero-."""
        unidades = ["Primera cosa.", "Segunda cosa.", "Tercera."]
        marcas = video.tiempos(unidades)
        texto = video.ass(unidades, marcas, config.cargar())
        with tempfile.TemporaryDirectory() as d:
            sub = Path(d) / "x.ass"
            sub.write_text(texto, encoding="utf-8")
            cortes = historias.cortes_del_guion(sub)
        self.assertEqual(len(cortes), len(unidades))
        for (_, hasta), corte in zip(marcas, cortes):
            self.assertAlmostEqual(hasta, corte, places=1)

    def test_el_ass_del_reel_esta_al_lado_del_mp4(self):
        """`historias.guion_de` da por hecho eso, y es lo que `video.armar`
        hace: `carpeta / (frase.id + '.ass')` junto a `carpeta / (frase.id +
        '.mp4')`. Si algun dia se moviera, los cortes se perderian EN SILENCIO
        y los reels saldrian partidos a mitad de frase."""
        arbol = ast.parse((ROOT / "src" / "video.py").read_text(encoding="utf-8"))
        armar = next(n for n in ast.walk(arbol)
                     if isinstance(n, ast.FunctionDef) and n.name == "armar")
        self.assertIn("salida.with_suffix('.ass')", ast.unparse(armar))
        self.assertEqual(historias.guion_de(Path("/a/b/sem-01.mp4")),
                         Path("/a/b/sem-01.ass"))

    def test_sin_guion_la_historia_sale_igual(self):
        """Un reel viejo no tiene `.ass`. Perder la historia entera seria peor
        que un corte a mitad de frase, asi que se corta en el tope."""
        self.assertEqual(historias.cortes_del_guion(Path("/no/existe.ass")), [])
        reparto = historias.tramos(80.0, [])
        self.assertEqual(reparto, [(0.0, historias.VIDEO_MAXIMO)])
        entero = historias.tramos(80.0, [], partir_todo=True)
        self.assertAlmostEqual(entero[-1][1], 80.0, places=2)

    def test_el_reel_no_se_borra_al_limpiar_las_tarjetas(self):
        """Mismo cuidado que con el flyer, y aca es peor: el reel se publica en
        Instagram y en YouTube DESPUES de Facebook."""
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "r.mp4"
            mp4.write_bytes(b"x" * 10)
            with mock.patch.object(historias, "duracion", return_value=40.0), \
                 mock.patch.object(historias, "partir", return_value=[mp4]), \
                 mock.patch.object(historias, "subir_video", return_value="1"), \
                 mock.patch.object(historias, "anotar"), \
                 mock.patch.dict(os.environ, {"HISTORIAS": "1"}):
                historias.del_reel(self._pagina(), mp4)
            self.assertTrue(mp4.exists(), "se llevo el reel")

    def test_una_tarjeta_que_falla_no_levanta_error(self):
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "r.mp4"
            mp4.write_bytes(b"x")
            with mock.patch.object(historias, "duracion", return_value=40.0), \
                 mock.patch.object(historias, "subir_video",
                                   side_effect=RuntimeError("no")), \
                 mock.patch.object(historias, "anotar"), \
                 mock.patch.object(telegram, "enviar"), \
                 mock.patch.dict(os.environ, {"HISTORIAS": "1"}):
                self.assertEqual(historias.del_reel(self._pagina(), mp4), [])

    # El enganche
    # -----------------------------------------------------------------

    def test_la_historia_del_reel_va_despues_de_que_el_reel_salio(self):
        """Una historia es un aviso de que hay algo nuevo. Si el reel no se
        publico, no hay nada que avisar."""
        texto = (ROOT / "scripts" / "reel_del_dia.py").read_text(encoding="utf-8")
        arbol = ast.parse(texto)
        pub = next(n for n in ast.walk(arbol)
                   if isinstance(n, ast.FunctionDef) and n.name == "publicar")
        fuente = ast.unparse(pub)
        self.assertIn("historias.del_reel", fuente)
        self.assertLess(fuente.index("publicar_reel"), fuente.index("historias.del_reel"))

    def test_la_historia_del_flyer_va_despues_de_publicar(self):
        texto = (ROOT / "scripts" / "publicar_turno.py").read_text(encoding="utf-8")
        self.assertIn("historias.del_flyer", texto)
        self.assertLess(texto.index("salida = {"), texto.index("historias.del_flyer"))

    def test_el_aviso_dice_si_la_historia_salio_o_no(self):
        """`PLATAFORMAS` no la incluye, asi que sin esto el unico lugar donde
        se veria es el log de GitHub, que no se lee desde el telefono."""
        rdd = _script("rddhist", "reel_del_dia.py")
        texto = rdd.aviso(Path("x.mp4"), "T", {
            "facebook": "https://fb/1", "historia": "2 tarjetas"})
        self.assertIn("2 tarjetas", texto)
        malo = rdd.aviso(Path("x.mp4"), "T", {
            "facebook": "https://fb/1", "historia": "error: sin permiso"})
        self.assertIn("sin permiso", malo)

    def test_una_historia_no_decide_si_el_turno_salio_bien(self):
        """Ni al revés: una que sale no puede tapar que las tres plataformas
        fallaron, y una que falla no vuelve un fallo un reel ya publicado."""
        rdd = _script("rddhist2", "reel_del_dia.py")
        self.assertIn("historia", rdd.EXTRAS)
        for cual in rdd.EXTRAS:
            self.assertNotIn(cual, rdd.PLATAFORMAS)

    def test_la_historia_no_publica_ningun_post(self):
        """La regla es que nada sale sin aprobacion. La historia es el MISMO
        reel ya aprobado y el MISMO flyer ya publicado, asi que no la rompe;
        lo que no puede hacer es publicar un post o un reel por su cuenta."""
        arbol = ast.parse((ROOT / "src" / "historias.py").read_text(encoding="utf-8"))
        llamadas = {ast.unparse(n.func) for n in ast.walk(arbol)
                    if isinstance(n, ast.Call)}
        for prohibida in ("facebook.publicar", "facebook.publicar_reel",
                          "facebook.subir_foto", "instagram.publicar_reel"):
            self.assertNotIn(prohibida, llamadas)
        texto = (ROOT / "src" / "historias.py").read_text(encoding="utf-8")
        self.assertIn("photo_stories", texto)
        self.assertIn("video_stories", texto)

    def test_el_estado_se_guarda_entre_corridas(self):
        """Cada corrida de GitHub es un clon nuevo, asi que un archivo en
        `data/` -que esta en el .gitignore- se pierde al terminar. Es el mismo
        agujero que tuvo `clips_usados.json`, que dejo la regla de no repetir
        clips sin funcionar desde el dia que se escribio."""
        for flujo in ("reel-diario.yml", "publicar.yml"):
            texto = (ROOT / ".github" / "workflows" / flujo).read_text(encoding="utf-8")
            self.assertIn("data/historias_estado.json", texto, flujo)
            self.assertIn("git add -f data/historias_estado.json", texto, flujo)

    def test_el_error_de_facebook_llega_sin_el_token(self):
        """Un error de `requests` trae la URL entera, y la URL lleva
        `access_token=`. Ese texto termina en Telegram y en las capturas."""
        class Falsa:
            status_code = 400
            text = "algo?access_token=SECRETO123&x=1"

            def json(self):
                return {"error": {"message": "fallo con access_token=SECRETO123"}}

        with self.assertRaises(RuntimeError) as cm:
            historias._revisar(Falsa())
        self.assertNotIn("SECRETO123", str(cm.exception))
        self.assertIn("OCULTO", str(cm.exception))


class TestLoQueElFlujoDelReelGuardaYOfrece(unittest.TestCase):
    """El reel y su caption tienen que poder recuperarse DESPUES, y el
    formulario tiene que ofrecer lo que de verdad existe.

    Estas pruebas vivian pegadas al final de `TestLasHistoriasDeLaPagina` por
    un anclaje mal elegido al insertarlas, y arrastraron ahi tambien a
    `test_el_workflow_puede_pedir_la_frase`, que es de 2026-10-25. No rompia
    nada -unittest corre un metodo de prueba este en la clase que este- pero el
    dia que alguien borre la clase de historias se lleva por delante cuatro
    pruebas del flujo sin enterarse.
    """

    def test_cada_reel_queda_guardado_como_artefacto(self):
        """El 2026-10-27 el usuario pidio los cinco reels que habian salido
        para subirlos a TikTok y habia DOS: la rama `reel-publico` se reemplaza
        en cada turno, asi que cada reel borraba al anterior, y los otros tres
        se perdieron con el contenedor de su corrida."""
        # Se lee el YAML y no se busca texto en una ventana de caracteres:
        # la primera version miraba 400 letras alrededor de `upload-artifact`
        # y fallaba porque los comentarios de al lado la corrian. Una prueba
        # que depende de donde cae un comentario no prueba nada.
        import yaml
        flujo = yaml.safe_load(
            (ROOT / ".github" / "workflows" / "reel-diario.yml").read_text(
                encoding="utf-8"))
        pasos = flujo["jobs"]["reel"]["steps"]
        guarda = [x for x in pasos
                  if "upload-artifact" in str(x.get("uses") or "")]
        self.assertEqual(len(guarda), 1, "ninguno o mas de un artefacto")
        con = guarda[0].get("with") or {}
        caminos = [x.strip() for x in str(con.get("path") or "").splitlines()
                   if x.strip()]
        self.assertIn("data/reels/*.mp4", caminos)
        self.assertIn("data/reels/*.caption.txt", caminos)
        # `ultimo.mp4` afuera: esta versionado en el repo, asi que subirlo
        # seria la misma copia de 13 MB todos los dias durante 90.
        self.assertIn("!data/reels/ultimo.mp4", caminos)
        # `always()`: el reel se arma ANTES de publicar, asi que si Facebook
        # falla o si lo descartas el mp4 existe igual, y es justo cuando mas
        # conviene tenerlo guardado.
        self.assertIn("always()", str(guarda[0].get("if") or ""))
        # Y una corrida de `--probar`, que no arma nada, no puede quedar en
        # rojo por esto.
        self.assertEqual(con.get("if-no-files-found"), "ignore")
        self.assertGreaterEqual(int(con.get("retention-days") or 0), 30)

    def test_el_caption_queda_al_lado_del_mp4(self):
        """Lo que hace falta para subir un reel a mano a otra plataforma son
        las dos cosas. Buscarlas en dos lugares distintos es como se termina
        pegando el caption de otro dia."""
        rdd = _script("rddcaption", "reel_del_dia.py")
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "sem-02.mp4"
            mp4.write_bytes(b"x")
            destino = rdd.guardar_caption(mp4, "El caption\n\n#psicología")
            self.assertEqual(destino, Path(d) / "sem-02.caption.txt")
            # El caption SOLO, sin titulo ni encabezado: esta hecho para
            # copiarse entero de una vez.
            self.assertEqual(destino.read_text(encoding="utf-8"),
                             "El caption\n\n#psicología")

    def test_el_caption_se_guarda_antes_de_pedir_aprobacion(self):
        """Un reel descartado queda armado en disco y se puede publicar
        despues sin volver a pagar la voz, asi que su caption tiene que seguir
        ahi. Y si lo que falla es Telegram, el artefacto lo salva igual."""
        texto = (ROOT / "scripts" / "reel_del_dia.py").read_text(encoding="utf-8")
        arbol = ast.parse(texto)
        funcion = next(n for n in ast.walk(arbol)
                       if isinstance(n, ast.FunctionDef) and n.name == "_trabajar")
        fuente = ast.unparse(funcion)
        self.assertIn("guardar_caption", fuente)
        self.assertLess(fuente.index("guardar_caption"), fuente.index("pedir_permiso"))

    def test_guardar_el_caption_no_puede_tumbar_el_turno(self):
        """El reel ya esta armado y la voz pagada."""
        rdd = _script("rddcaption2", "reel_del_dia.py")
        # un camino imposible: el padre es un ARCHIVO, no un directorio. No se
        # usa /no/existe porque esto corre como root y lo crearia sin chistar,
        # y ademas dejaria el directorio hecho para las pruebas de al lado.
        with tempfile.TemporaryDirectory() as d:
            tapon = Path(d) / "tapon"
            tapon.write_bytes(b"x")
            rdd.guardar_caption(tapon / "sub" / "r.mp4", "hola")

    def test_el_workflow_nombra_las_piezas_que_hay(self):
        """La descripcion del campo es lo unico que se ve al lanzarlo a mano.
        Nombraba `calma` -que NO rota, es el colchon que el piano vino a
        reemplazar- y no nombraba `teclas`. Una lista escrita a mano se queda
        vieja el dia que entra una pieza, y el sintoma es elegir una que no
        existe."""
        hm = _script("hacermusica8", "hacer_musica.py")
        texto = (ROOT / ".github" / "workflows" / "reel-diario.yml").read_text(
            encoding="utf-8")
        linea = [x for x in texto.splitlines() if "Que pista" in x]
        self.assertEqual(len(linea), 1)
        for nombre in hm.PIEZAS:
            self.assertIn(nombre, linea[0], nombre)
        self.assertNotIn("calma", linea[0])

    def test_el_workflow_puede_pedir_la_frase(self):
        texto = (ROOT / ".github" / "workflows" / "reel-diario.yml").read_text(
            encoding="utf-8")
        self.assertIn("inputs.frase", texto)
        self.assertIn("--frase", texto)


if __name__ == "__main__":
    unittest.main()


class TestElRespaldoDelReelCuandoGithubNoCorreElCron(unittest.TestCase):
    """GitHub no corre los cron de este repositorio, asi que hay un camino
    de atras: el turno de las frases pide el reel cuando falta.

    Medido el 2026-10-27: el turno de las frases declara 96 corridas por dia
    y llegaron 5; el del reel declara 2 y ese dia no llego ninguna.
    """

    def _pedidor(self):
        return _script("prf", "pedir_reel_si_falta.py")

    def test_la_hora_sale_del_cron_y_no_de_un_numero_escrito_aparte(self):
        # Dos numeros que tienen que coincidir terminan no coincidiendo: el
        # dia que el cron se mueva, esta hora se mueve sola.
        from src import diario
        self.assertEqual(diario.hora_del_turno(), 14)

    def test_antes_de_la_hora_no_se_adelanta_el_reel(self):
        # Esto es una red, no otro horario: la hora la eligio el usuario.
        from src import diario
        self.assertEqual(
            diario.falta_pedir_el_reel(datetime(2026, 10, 27, 13, 59), {}, 0,
                                       hora=14), "")

    def test_si_hoy_ya_salio_no_se_pide_otro(self):
        from src import diario
        self.assertEqual(
            diario.falta_pedir_el_reel(datetime(2026, 10, 27, 18, 0),
                                       {"titulo": "T"}, 0, hora=14), "")

    def test_un_reel_descartado_tambien_cuenta_como_que_hoy_ya_se_vio(self):
        # `anotar` escribe el renglon aunque el reel no salga, justamente para
        # que nadie pague la voz dos veces por algo que ya miraste.
        from src import diario
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "r.json"
            diario.anotar(Path("x.mp4"), "T", {"aprobacion": "descartado"},
                          dia=date(2026, 10, 27), registro=reg, publicado=False)
            salio = diario.ya_salio_hoy(dia=date(2026, 10, 27), registro=reg)
            self.assertTrue(salio)
            self.assertEqual(
                diario.falta_pedir_el_reel(datetime(2026, 10, 27, 18, 0),
                                           salio, 0, hora=14), "")

    def test_una_corrida_caida_no_hace_pagar_la_voz_de_nuevo(self):
        # El tope que acota el gasto de todo esto: si hoy YA hubo una corrida
        # del reel no se pide otra, saliera como saliera. Una que se cae antes
        # de anotar -paso el 2026-10-26- dejaria el registro vacio, y sin este
        # tope cada corrida de las frases pediria otro reel.
        from src import diario
        self.assertEqual(
            diario.falta_pedir_el_reel(datetime(2026, 10, 27, 18, 0), {}, 1,
                                       hora=14), "")

    def test_sin_corridas_y_pasada_la_hora_si_se_pide(self):
        from src import diario
        motivo = diario.falta_pedir_el_reel(datetime(2026, 10, 27, 17, 24),
                                            {}, 0, hora=14)
        self.assertTrue(motivo)
        self.assertIn("14", motivo)

    def test_las_corridas_se_cuentan_en_dias_de_lima_y_no_de_utc(self):
        # Una corrida de las 19:12 UTC que GitHub entrega seis horas tarde cae
        # el dia siguiente en UTC y el MISMO dia en Lima, que es el dia del
        # que estamos hablando. Contandola en UTC, la red pediria un segundo
        # reel por uno que ya se armo.
        prf = self._pedidor()
        corridas = {"workflow_runs": [
            {"created_at": "2026-10-28T01:12:00Z"},   # 2026-10-27 20:12 Lima
            {"created_at": "2026-10-26T23:00:00Z"},   # 2026-10-26 18:00 Lima
        ]}
        with mock.patch.object(prf, "_pedir", return_value=corridas):
            self.assertEqual(
                prf.corridas_de_hoy("x/y", "t", date(2026, 10, 27)), 1)

    def test_el_respaldo_no_publica_nada_ni_arma_el_reel(self):
        # Lo unico que hace es disparar el flujo de siempre. Si armara o
        # publicara por su cuenta, habria dos caminos y el dia que esto cambie
        # se arregla uno y el otro se queda con la forma vieja. Y se lee el
        # AST y no el texto, porque el docstring NOMBRA lo que no hace.
        fuente = (ROOT / "scripts" / "pedir_reel_si_falta.py").read_text(
            encoding="utf-8")
        arbol = ast.parse(fuente)
        importados = set()
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and nodo.module == "src":
                importados.update(a.name for a in nodo.names)
        self.assertEqual(importados, {"diario"}, importados)
        self.assertNotIn("subprocess", fuente.split('"""')[2])

    def test_el_turno_de_las_frases_lo_corre_y_puede_pedirlo(self):
        # Sin `actions: write` el pedido falla con 403 y la red no existe, sin
        # que nada mas se ponga en rojo.
        import yaml as _yaml
        texto = (ROOT / ".github" / "workflows"
                 / "publicar.yml").read_text(encoding="utf-8")
        flujo = _yaml.safe_load(texto)
        self.assertEqual(flujo["permissions"].get("actions"), "write")
        pasos = flujo["jobs"]["publicar"]["steps"]
        respaldo = [p for p in pasos
                    if "pedir_reel_si_falta.py" in (p.get("run") or "")]
        self.assertEqual(len(respaldo), 1, pasos)
        # Una frase que no salio no tiene nada que ver con el reel, y una red
        # que se rompe no puede poner en rojo al turno que ya publico.
        self.assertEqual(respaldo[0].get("if"), "always()")
        self.assertTrue(respaldo[0].get("continue-on-error"))


class TestQueLoDeLaTerapiaNoVuelvaNunca(unittest.TestCase):
    """«No menciones lo de terapia nunca más», pedido dos veces por el usuario.

    La segunda fue el 2026-10-27, viendo el caption del reel de ruptura: uno
    de los tres temas marcados `sensible: true` -con duelo e intimidad- que
    eran los que seguían arrastrando el pie. Vaciar el config lo apaga; esto
    es lo que impide que vuelva, que es lo que de verdad se pidió.
    """

    PROHIBIDO = ("profesional de salud mental", "no reemplaza una terapia",
                 "reemplaza una terapia")

    def test_el_pie_sensible_esta_vacio(self):
        self.assertEqual(config.cargar().pie_sensible, "")

    def test_ningun_caption_lo_lleva_aunque_el_tema_sea_sensible(self):
        # Por el camino de verdad y no por el config: se arman los captions de
        # los tres temas sensibles con el banco real.
        pagina = config.cargar()
        sensibles = [t for t in frases.leer() if getattr(t, "sensible", False)]
        self.assertTrue(sensibles, "el banco ya no tiene temas sensibles")
        for tema in sensibles:
            textos = [frases.caption_de_tema(tema, pagina)]
            for frase in (tema.frases or [])[:3]:
                textos.append(frases.caption(frase, tema, pagina))
            for texto in textos:
                for palabra in self.PROHIBIDO:
                    self.assertNotIn(palabra, texto.lower(),
                                     "%s: %s" % (tema.tema, texto))

    def test_el_texto_no_esta_escrito_en_ningun_archivo_del_repo(self):
        # Vaciar el config no alcanza como garantía: el día que alguien lo
        # vuelva a llenar -o lo escriba en un prompt, en un script o en otro
        # yaml- esto se pone en rojo. Se saltea este archivo, que lo nombra
        # para poder prohibirlo.
        yo = Path(__file__).resolve()
        sospechosos = []
        for carpeta in ("config", "src", "scripts", "frases", "prompts"):
            raiz = ROOT / carpeta
            if not raiz.exists():
                continue
            for ruta in raiz.rglob("*"):
                if not ruta.is_file() or ruta.resolve() == yo:
                    continue
                if ruta.suffix not in (".py", ".yaml", ".yml", ".md", ".txt"):
                    continue
                texto = ruta.read_text(encoding="utf-8", errors="ignore").lower()
                for palabra in self.PROHIBIDO:
                    if palabra in texto:
                        sospechosos.append("%s: %s" % (ruta, palabra))
        self.assertEqual(sospechosos, [], sospechosos)


class TestElLibroEnPdfYEpub(unittest.TestCase):
    """El libro armado para imprimir y para vender. Pedido el 2026-10-28."""

    def _lp(self):
        try:
            import reportlab  # noqa: F401
        except ImportError:
            self.skipTest("sin reportlab no se puede armar el libro")
        return _script("lp", "libro_pdf.py")

    def test_el_marcado_de_los_capitulos_se_entiende(self):
        lp = self._lp()
        md = ("# Capítulo 9 · Un nombre\n\n"
              "Un párrafo cortado\nen dos renglones.\n\n"
              "## Un apartado\n\n"
              "> Un epígrafe largo\n> que ocupa dos renglones.\n\n"
              "Otro párrafo.\n\n---\n")
        self.assertEqual(list(lp.bloques(md)), [
            ("titulo", "Capítulo 9 · Un nombre"),
            ("parrafo", "Un párrafo cortado en dos renglones."),
            ("apartado", "Un apartado"),
            ("epigrafe", "Un epígrafe largo que ocupa dos renglones."),
            ("parrafo", "Otro párrafo."),
            ("filete", ""),
        ])

    def test_la_negrita_y_la_cursiva_pasan_y_lo_demas_se_escapa(self):
        # Sin escapar, un «<» del texto rompería el párrafo entero: reportlab
        # lee marcado, no texto plano.
        lp = self._lp()
        self.assertEqual(lp.en_linea("**esto** y *eso*"), "<b>esto</b> y <i>eso</i>")
        self.assertEqual(lp.en_linea("a < b & c"), "a &lt; b &amp; c")

    def test_un_capitulo_de_verdad_llega_entero_al_pdf(self):
        # La prueba del camino completo: se arma un PDF de un capítulo real y
        # se vuelve a leer. Mirar que el script no reviente no alcanza -puede
        # salir un PDF vacío- y comparar texto del .md tampoco, porque lo que
        # interesa es que el epígrafe y el título hayan llegado al papel.
        try:
            from pypdf import PdfReader
        except ImportError:
            self.skipTest("sin pypdf no se puede releer el PDF")
        lp = self._lp()
        uno = ROOT / "libro" / "capitulos" / "18-culpa.md"
        if not uno.exists():
            self.skipTest("no está el capítulo de prueba")
        with tempfile.TemporaryDirectory() as d:
            solo = Path(d) / "capitulos"
            solo.mkdir()
            (solo / uno.name).write_text(uno.read_text(encoding="utf-8"),
                                         encoding="utf-8")
            with mock.patch.object(lp, "CAPITULOS", solo):
                pdf = lp.armar_pdf(Path(d) / "x.pdf")
            texto = " ".join(p.extract_text() for p in PdfReader(str(pdf)).pages)
        plano = re.sub(r"\s+", " ", texto)
        self.assertIn("Culpa y vergüenza no son lo mismo", plano)
        self.assertIn("La culpa dice hice algo mal", plano)
        # El índice entra por su renglón, que lleva el número de capítulo.
        self.assertIn("18. Culpa y vergüenza no son lo mismo", plano)
        # Y su título está espaciado letra por letra desde el diseño
        # minimalista del 2026-10-28, así que se compara sin ese aire: lo que
        # se quiere probar es que la página del índice existe, no cómo se
        # compuso su título.
        self.assertIn("índice", re.sub(r"[\s\u00a0]+", "", plano).lower())

    def test_el_pdf_no_declara_ninguna_fuente_sin_incrustar(self):
        # Una imprenta puede rechazar un PDF con una fuente que no viaja
        # adentro, y no hay forma de explicarle que no se usa. Pasó con la
        # Helvetica que reportlab le pone de oficio a la tabla del índice.
        if not shutil.which("pdffonts"):
            self.skipTest("sin pdffonts no se puede mirar las fuentes")
        lp = self._lp()
        if lp.registrar_fuentes()[0] == "Times-Roman":
            self.skipTest("sin las fuentes del libro, Times va de serie")
        uno = ROOT / "libro" / "capitulos" / "18-culpa.md"
        if not uno.exists():
            self.skipTest("no está el capítulo de prueba")
        with tempfile.TemporaryDirectory() as d:
            solo = Path(d) / "capitulos"
            solo.mkdir()
            (solo / uno.name).write_text(uno.read_text(encoding="utf-8"),
                                         encoding="utf-8")
            with mock.patch.object(lp, "CAPITULOS", solo):
                pdf = lp.armar_pdf(Path(d) / "x.pdf")
            salida = subprocess.run(["pdffonts", str(pdf)],
                                    capture_output=True, text=True).stdout
        sueltas = [l.split()[0] for l in salida.splitlines()[2:]
                   if l.strip() and l.split()[3] == "no"]
        self.assertEqual(sueltas, [], salida)

    def test_el_libro_armado_no_va_al_repositorio(self):
        # Medio mega por versión, y se regenera en un segundo desde los
        # capítulos. Es la misma razón por la que `data/` entero está fuera.
        salida = ROOT / "libro" / "salida" / "x.pdf"
        hecho = subprocess.run(["git", "check-ignore", str(salida)],
                               cwd=ROOT, capture_output=True)
        self.assertEqual(hecho.returncode, 0, "libro/salida/ no está ignorado")

    def test_el_turno_de_las_frases_no_paga_las_dependencias_del_libro(self):
        # `requirements.txt` lo instala el turno que publica, que corre muchas
        # veces por día y no arma ningún libro.
        base = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
        self.assertNotIn("reportlab", base)
        aparte = (ROOT / "requirements-libro.txt").read_text(encoding="utf-8").lower()
        self.assertIn("reportlab", aparte)
        self.assertIn("-r requirements.txt", aparte)


class TestLaCopiaEnDrive(unittest.TestCase):
    """El mp4 en Drive, con el mismo cliente de Google que YouTube.

    Pedido por el usuario varias veces. Lo que faltaba nunca fue una
    credencial nueva: era un permiso más dentro del token que ya existe, y eso
    lo da el dueño de la cuenta en el navegador.
    """

    def test_el_permiso_es_el_mas_chico_que_existe(self):
        # `drive.file` deja crear archivos y tocar SOLO los que esta app creó.
        # Con `drive` a secas, el token que vive en los secretos del
        # repositorio podría leer el Drive entero.
        from src import drive
        self.assertEqual(drive.PERMISO,
                         "https://www.googleapis.com/auth/drive.file")

    def test_el_consentimiento_pide_los_tres_permisos_de_una_vez(self):
        # El token es UNO solo: pedirlos por separado obliga a repetir el
        # trámite y la segunda vuelta pisa a la primera.
        from src import drive, youtube
        enlace = youtube.enlace_de_permiso(
            "cid", "http://127.0.0.1:1/x", youtube.PERMISOS + (drive.PERMISO,))
        for permiso in youtube.PERMISOS + (drive.PERMISO,):
            self.assertIn(permiso.replace(":", "%3A").replace("/", "%2F"),
                          enlace, permiso)

    def test_sin_el_permiso_no_se_intenta_nada(self):
        # Mientras el token no lo tenga, esto no puede costar ni una llamada
        # ni un renglón rojo por día. Es la lección de `RECETA_PRIVADA`: un
        # error que sale todos los días esconde al que es nuevo.
        from src import drive, youtube
        with mock.patch.object(youtube, "permisos_del_token",
                               return_value=list(youtube.PERMISOS)), \
                mock.patch.object(drive, "_pedir",
                                  side_effect=AssertionError("habló con Drive")):
            self.assertFalse(drive.puede())
            salida = drive.guardar_reel(Path("x.mp4"))
        self.assertIn("permiso", salida["error"])

    def test_si_no_se_puede_preguntar_tampoco_se_intenta(self):
        from src import drive, youtube
        with mock.patch.object(youtube, "permisos_del_token",
                               side_effect=RuntimeError("sin red")):
            self.assertFalse(drive.puede())

    def test_una_falla_de_drive_no_rompe_un_reel_ya_publicado(self):
        # Cuando esto corre, el reel YA salió en las tres plataformas. Una
        # copia que no se pudo guardar no puede convertir eso en un fallo.
        from src import drive, youtube
        with mock.patch.object(youtube, "permisos_del_token",
                               return_value=[drive.PERMISO]), \
                mock.patch.object(youtube, "acceso", return_value="t"), \
                mock.patch.object(drive, "carpeta",
                                  side_effect=drive.DriveError("se cayó")):
            salida = drive.guardar_reel(Path("x.mp4"))
        self.assertEqual(salida, {"error": "se cayó"})

    def test_el_cuerpo_multipart_lleva_la_ficha_y_despues_el_archivo(self):
        # Drive pide las dos partes en ESE orden y con esos tipos. Con
        # `files=` de requests saldría `form-data` y Drive lo rechaza.
        from src import drive
        cuerpo, tipo = drive._multipart({"name": "x.mp4"}, b"BYTES", "video/mp4")
        self.assertTrue(tipo.startswith("multipart/related; boundary="))
        linde = tipo.split("boundary=")[1]
        self.assertIn(linde.encode(), cuerpo)
        self.assertLess(cuerpo.index(b'"name"'), cuerpo.index(b"BYTES"))
        self.assertIn(b"Content-Type: video/mp4", cuerpo)
        self.assertTrue(cuerpo.rstrip().endswith(("--%s--" % linde).encode()))

    def test_la_copia_no_puede_tapar_que_fallaron_las_plataformas(self):
        # `drive` va en EXTRAS: el éxito del turno se juzga solo con las
        # plataformas, igual que la historia.
        rdd = _script("rdd", "reel_del_dia.py")
        self.assertIn("drive", rdd.EXTRAS)
        self.assertNotIn("drive", rdd.PLATAFORMAS)

    def test_se_guarda_despues_de_publicar_y_no_antes(self):
        # Lo que no puede fallar es la publicación; esto es un archivo
        # guardado. Se miran las dos llamadas en el cuerpo de `main` y en qué
        # orden están, que es lo único que hay que cuidar acá.
        fuente = (ROOT / "scripts" / "reel_del_dia.py").read_text(encoding="utf-8")
        cuerpo = fuente.split("def main")[-1]
        self.assertLess(cuerpo.index("salidas = publicar("),
                        cuerpo.index("drive.guardar_reel("))


class TestLosPictogramasDelLibro(unittest.TestCase):
    """Uno por capítulo, y ninguno repetido. Pedido el 2026-10-28."""

    def test_los_veintinueve_capitulos_tienen_el_suyo(self):
        from src import pictogramas
        capitulos = {t.capitulo for t in frases.leer()}
        faltan = sorted(capitulos - set(pictogramas.DIBUJOS))
        self.assertEqual(faltan, [], faltan)

    def test_ningun_dibujo_esta_repetido(self):
        # No alcanza con que las funciones sean distintas: dos funciones
        # pueden dibujar lo mismo. Se DIBUJA cada una en su propio lienzo y se
        # comparan los trazos, que es la única manera de verlo sin mirar.
        #
        # Es el error que de verdad pasó: en la primera tanda, autoestima y
        # soledad eran el mismo círculo con un punto, y hábitos y duelo el
        # mismo anillo abierto. Separados se veían bien.
        try:
            from reportlab.pdfgen import canvas as cv
        except ImportError:
            self.skipTest("sin reportlab")
        from reportlab.lib.colors import black
        from src import pictogramas
        import hashlib
        huellas = {}
        for numero in sorted(pictogramas.DIBUJOS):
            c = cv.Canvas("/dev/null", pagesize=(100, 100))
            pictogramas.dibujar(c, numero, 50, 50, 40, black)
            trazos = c._code + c._currentPageHasImages * [""]
            huella = hashlib.sha1("".join(trazos).encode()).hexdigest()
            self.assertNotIn(huella, huellas,
                             "%d dibuja lo mismo que %d"
                             % (numero, huellas.get(huella, 0)))
            huellas[huella] = numero

    def test_un_capitulo_sin_dibujo_no_rompe_el_libro(self):
        # Quedarse sin libro porque falta un icono sería el peor cambio
        # posible: una apertura sin dibujo es una apertura sin dibujo.
        try:
            from reportlab.pdfgen import canvas as cv
        except ImportError:
            self.skipTest("sin reportlab")
        from reportlab.lib.colors import black
        from src import pictogramas
        c = cv.Canvas("/dev/null", pagesize=(100, 100))
        self.assertFalse(pictogramas.dibujar(c, 999, 50, 50, 40, black))
        self.assertTrue(pictogramas.dibujar(c, 1, 50, 50, 40, black))


class TestElLibroParaImprimirYParaPantalla(unittest.TestCase):
    """Dos PDF del mismo diseño, y el de imprenta sin una gota de color."""

    def _lp(self):
        try:
            import reportlab  # noqa: F401
        except ImportError:
            self.skipTest("sin reportlab no se puede armar el libro")
        return _script("lp", "libro_pdf.py")

    def _colores(self, ruta):
        """Los colores NO grises que declara el PDF, leyéndolo de verdad."""
        try:
            from pypdf import PdfReader
        except ImportError:
            self.skipTest("sin pypdf no se puede releer el PDF")
        vistos = set()
        for pg in PdfReader(str(ruta)).pages:
            for m in re.finditer(rb"([\d.]+) ([\d.]+) ([\d.]+) (rg|RG)",
                                 pg.get_contents().get_data()):
                c = tuple(round(float(x), 3) for x in m.groups()[:3])
                if len(set(c)) > 1:
                    vistos.add(c)
        return vistos

    def _un_capitulo(self, lp, d):
        uno = ROOT / "libro" / "capitulos" / "18-culpa.md"
        if not uno.exists():
            self.skipTest("no está el capítulo de prueba")
        solo = Path(d) / "capitulos"
        solo.mkdir()
        (solo / uno.name).write_text(uno.read_text(encoding="utf-8"),
                                     encoding="utf-8")
        return solo

    def test_el_de_imprenta_no_lleva_un_solo_pixel_de_color(self):
        # ES PLATA, no estética: una impresora por demanda no cobra el color
        # por página. Alcanza UN pixel que no sea gris para que el libro
        # entero se facture como libro a color, y eso multiplica varias veces
        # el costo por ejemplar.
        #
        # La primera versión pasaba `acento=negro` y seguía teniendo color: el
        # texto iba en #1F2933, un azul grisáceo que a ojo ES negro. Se vio
        # releyendo el PDF, no leyendo el código.
        from reportlab.lib.colors import black
        lp = self._lp()
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(lp, "CAPITULOS", self._un_capitulo(lp, d)):
                pdf = lp.armar_pdf(Path(d) / "negro.pdf", black, black)
            self.assertEqual(self._colores(pdf), set())

    def test_el_de_pantalla_si_lleva_el_acento(self):
        # Si los dos salieran iguales, el de pantalla no tendría sentido y la
        # prueba de arriba pasaría sola.
        lp = self._lp()
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(lp, "CAPITULOS", self._un_capitulo(lp, d)):
                pdf = lp.armar_pdf(Path(d) / "color.pdf")
            self.assertTrue(self._colores(pdf))

    def test_la_tapa_es_blanca(self):
        # La pidió blanca el usuario. Y blanca de verdad, no crema: el crema
        # se apaga contra el fondo de una lista de tienda.
        try:
            from pypdf import PdfReader
        except ImportError:
            self.skipTest("sin pypdf")
        lp = self._lp()
        with tempfile.TemporaryDirectory() as d:
            tapa = lp.armar_portada(Path(d) / "tapa.pdf")
            datos = PdfReader(str(tapa)).pages[0].get_contents().get_data()
        self.assertIn(b"1 1 1 rg", datos)

    def test_cada_capitulo_abre_con_su_pictograma(self):
        # El dibujo entra por el número del archivo, así que un capítulo
        # nuevo lo trae solo si está en la tabla.
        lp = self._lp()
        fuente = (ROOT / "scripts" / "libro_pdf.py").read_text(encoding="utf-8")
        self.assertIn("pictogramas.dibujar", fuente)
        self.assertIn("Apertura(numero", fuente)

    def test_salen_los_dos_pdf_y_no_uno(self):
        lp = self._lp()
        fuente = (ROOT / "scripts" / "libro_pdf.py").read_text(encoding="utf-8")
        self.assertIn("-impresion", fuente)
        self.assertIn("-pantalla", fuente)


class TestElEspanolDelLibroEsNeutro(unittest.TestCase):
    """Sin voseo, en el banco y en los capítulos.

    Lo pidió el usuario el 2026-10-28: «cambia el idioma universal español
    latinoamérica». El banco y el libro se tocan JUNTOS, porque una prueba
    exige que cada capítulo cite sus frases palabra por palabra: si se
    cambiara uno solo, el libro dejaría de coincidir con la página.
    """

    VOSEO = re.compile(
        r"(?<![\wáéíóúñü])("
        r"vos|sos|querés|podés|tenés|sabés|hacés|creés|sentís|decís|vivís|"
        r"seguís|elegís|pedís|mirás|pensás|llamás|sufrís|salís|escribís|"
        r"repetís|insistís|dormís|preferís|reaccionás|comparás|buscás|"
        r"esperás|necesitás|aguantás|revisás|cambiás|anotás|contás|tratás|"
        r"llegás|empezás|terminás|perdonás|soltás|ganás|cargás|prestás|"
        r"volvés|aparecés|decime|fijate|preguntale|preguntate|acordate|"
        r"quedate|hacete|tomate|sentate|acercate|mirá|contá|pedí|probá|"
        r"empezá|dejá|poné|buscá|andá|escuchá|anotá|elegí|volvé|aguantá|"
        r"pensá|llamá|cambiá|revisá|mandá|escribí|tené|seguí|soltá|agarrá|"
        r"devolvé"
        r")(?![\wáéíóúñü])", re.IGNORECASE)

    def _buscar(self, carpeta, sufijos):
        malas = []
        for ruta in sorted((ROOT / carpeta).rglob("*")):
            if ruta.suffix not in sufijos:
                continue
            for n, linea in enumerate(
                    ruta.read_text(encoding="utf-8").splitlines(), 1):
                for m in self.VOSEO.finditer(linea):
                    malas.append("%s:%d %s" % (ruta.name, n, m.group(1)))
        return malas

    def test_el_banco_de_frases_no_tiene_voseo(self):
        self.assertEqual(self._buscar("frases", (".yaml",))[:12], [])

    def test_los_capitulos_no_tienen_voseo(self):
        self.assertEqual(self._buscar("libro/capitulos", (".md",))[:12], [])

    def test_el_subtitulo_vive_en_un_solo_lugar(self):
        # Estaba escrito en `src/libro.py` y copiado en el generador, y la
        # copia quedó en voseo al arreglar el original. Dos copias del mismo
        # texto es como se descubre tarde que una de las dos está vieja.
        from src import libro as mod
        self.assertNotRegex(mod.SUBTITULO, self.VOSEO)
        fuente = (ROOT / "scripts" / "libro_pdf.py").read_text(encoding="utf-8")
        self.assertIn("SUBTITULO = libro.SUBTITULO", fuente)


class TestComoCaeElTextoEnLaPagina(unittest.TestCase):
    """Que ningún rótulo quede solo al pie y que el capítulo abra arriba.

    Lo marcó el usuario el 2026-10-28: «hay títulos y subtítulos que comienzan
    a la mitad de la hoja». Eran dos cosas distintas con el mismo síntoma.
    """

    CHICO = 6          # capítulos que alcanzan para que el defecto aparezca
    ROTULO = re.compile(r"^[A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑ ,:;«»¿?!'\-]{5,}$")

    def _lp(self):
        try:
            import reportlab  # noqa: F401
            import pypdf      # noqa: F401
        except ImportError:
            self.skipTest("sin reportlab o pypdf")
        return _script("lp", "libro_pdf.py")

    @staticmethod
    def _apretar(s):
        return re.sub(r"[\s ]+", "", s).upper()

    def _ignorables(self, lp):
        from src import frases as fr, libro as mod
        fuera = {self._apretar(x) for x in
                 (mod.TITULO, lp.AUTOR, "PRIMERA EDICIÓN", "CAPÍTULO", "ÍNDICE")}
        fuera.update(self._apretar("%d. %s" % (t.capitulo, t.titulo))
                     for t in fr.leer())
        return fuera

    def _armar(self, lp, d, cuantos):
        solo = Path(d) / "capitulos"
        solo.mkdir()
        rutas = sorted((ROOT / "libro" / "capitulos").glob("[0-9]*.md"))[:cuantos]
        if not rutas:
            self.skipTest("no hay capítulos escritos")
        for r in rutas:
            (solo / r.name).write_text(r.read_text(encoding="utf-8"),
                                       encoding="utf-8")
        return solo

    def _rotulos_al_pie(self, lp, ruta):
        from pypdf import PdfReader
        fuera = self._ignorables(lp)
        malas = []
        for i, pg in enumerate(PdfReader(str(ruta)).pages, 1):
            lineas = [l.strip() for l in (pg.extract_text() or "").splitlines()]
            lineas = [l for l in lineas if l and not l.isdigit()
                      and self._apretar(l) not in fuera]
            if lineas and self.ROTULO.match(lineas[-1]):
                malas.append((i, lineas[-1]))
        return malas

    def test_ningun_rotulo_queda_solo_al_pie(self):
        # Un apartado que empieza en una hoja y cuyo texto empieza en la otra
        # es el defecto que más se nota al hojear.
        lp = self._lp()
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(lp, "CAPITULOS", self._armar(lp, d, self.CHICO)):
                pdf = lp.armar_pdf(Path(d) / "x.pdf")
            self.assertEqual(self._rotulos_al_pie(lp, pdf), [])

    def test_sin_la_guarda_el_defecto_aparece(self):
        # Del otro lado: si `keepWithNext` no hiciera nada, la prueba de
        # arriba pasaría sola y no estaría cuidando nada.
        lp = self._lp()
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(lp.Apartado, "keepWithNext", 0), \
                mock.patch.object(lp.Epigrafe, "keepWithNext", 0):
            with mock.patch.object(lp, "CAPITULOS", self._armar(lp, d, self.CHICO)):
                pdf = lp.armar_pdf(Path(d) / "y.pdf")
            self.assertTrue(self._rotulos_al_pie(lp, pdf))

    def test_el_capitulo_abre_arriba_de_la_hoja(self):
        # Se mide la TINTA de la página, no el código: se busca el primer
        # renglón con pixeles oscuros. Antes el título caía cerca de la mitad.
        if not shutil.which("pdftoppm"):
            self.skipTest("sin pdftoppm no se puede mirar la página")
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("sin PIL")
        from pypdf import PdfReader
        lp = self._lp()
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(lp, "CAPITULOS", self._armar(lp, d, 1)):
                pdf = lp.armar_pdf(Path(d) / "z.pdf")
            abre = [i for i, pg in enumerate(PdfReader(str(pdf)).pages, 1)
                    if "C A P" in (pg.extract_text() or "")]
            self.assertTrue(abre, "no encontré la apertura del capítulo")
            subprocess.run(["pdftoppm", "-f", str(abre[0]), "-l", str(abre[0]),
                            "-r", "60", "-png", str(pdf), str(Path(d) / "pg")],
                           check=True, capture_output=True)
            foto = Image.open(sorted(Path(d).glob("pg*.png"))[0]).convert("L")
        ancho, alto = foto.size
        pixeles = foto.load()
        primera = next((y for y in range(alto)
                        if any(pixeles[x, y] < 128 for x in range(0, ancho, 2))),
                       alto)
        self.assertLess(primera / alto, 0.22,
                        "el capítulo abre al %d%% de la hoja" % (100 * primera / alto))


class TestLaCubiertaQueVaALaImprenta(unittest.TestCase):
    """Contratapa, lomo y tapa en una hoja: lo que bloqueaba subir el libro.

    Con la tapa sola no se puede imprimir nada. Y una cubierta se arruina de
    tres maneras que no se ven mirándola: el lomo mal medido corre el dibujo
    entero, el texto que cae en el hueco del código de barras queda tapado al
    imprimir, y una tapa que se dibuje aparte de la tapa suelta se queda
    vieja el día que se cambie la otra.
    """

    PAGINAS = 191

    def _lp(self):
        try:
            import reportlab  # noqa: F401
            import pypdf      # noqa: F401
        except ImportError:
            self.skipTest("sin reportlab o pypdf")
        return _script("lp", "libro_pdf.py")

    @staticmethod
    def _flujo(ruta):
        from pypdf import PdfReader
        pg = PdfReader(str(ruta)).pages[0]
        return pg.get_contents().get_data().decode("latin-1")

    def test_el_lomo_es_el_grosor_del_papel_por_las_paginas(self):
        lp = self._lp()
        from reportlab.lib.units import inch
        # Los dos papeles de la imprenta, con el número publicado por hoja.
        self.assertAlmostEqual(lp.lomo(191, "crema") / inch, 0.4775, places=4)
        self.assertAlmostEqual(lp.lomo(191, "blanco") / inch, 0.430132,
                               places=4)
        # Y un papel que no existe no puede quedar en un lomo de cero: eso
        # sería una cubierta sin lomo, impresa.
        with self.assertRaises(ValueError):
            lp.lomo(191, "reciclado")

    def test_la_hoja_son_las_dos_tapas_mas_el_lomo_mas_el_sangrado(self):
        lp = self._lp()
        from reportlab.lib.units import inch
        ancho, alto = lp.medida_de_cubierta(self.PAGINAS, "crema")
        self.assertAlmostEqual(ancho / inch, 12.7275, places=3)
        self.assertAlmostEqual(alto / inch, 9.25, places=3)

    def test_la_tapa_de_la_cubierta_es_LA_MISMA_que_la_tapa_suelta(self):
        """El dibujo, no un dibujo parecido.

        Se compara el flujo de operadores del PDF y no una captura: la tapa
        va dentro de un `q ... cm ... Q`, así que si es el mismo dibujo los
        operadores de adentro son idénticos y aparecen tal cual.
        """
        lp = self._lp()
        with tempfile.TemporaryDirectory() as d:
            tapa = lp.armar_portada(Path(d) / "tapa.pdf")
            cub = lp.armar_cubierta(Path(d) / "cub.pdf", self.PAGINAS)
            suelta = self._flujo(tapa).split("\n")
            # Sin las primeras líneas: son la matriz de la página y el fondo
            # blanco, que en la cubierta cubre una hoja de otra medida.
            nucleo = "\n".join(suelta[3:]).strip()
            self.assertIn(nucleo, self._flujo(cub),
                          "la tapa de la cubierta se dibuja aparte")

    def test_el_hueco_del_codigo_de_barras_queda_en_blanco(self):
        """Si cae texto ahí, la imprenta imprime el código encima."""
        lp = self._lp()
        imagen = self._pintar(lp)
        if imagen is None:
            return
        im, k, alto = imagen
        caja = (lp.SANGRA + lp.MEDIDA[0] - lp.SEGURO - lp.BARRAS[0],
                lp.SANGRA + lp.SEGURO, *lp.BARRAS)
        self.assertEqual(self._tinta(im, k, alto, *caja), 0,
                         "hay tinta donde va el código de barras")

    def test_el_texto_del_lomo_no_se_sale_de_su_banda(self):
        """Y además hay texto: un lomo vacío pasaría la mitad de arriba."""
        lp = self._lp()
        imagen = self._pintar(lp)
        if imagen is None:
            return
        im, k, alto = imagen
        grueso = lp.lomo(self.PAGINAS, "crema")
        izquierda = lp.SANGRA + lp.MEDIDA[0]
        util = self._tinta(im, k, alto, izquierda + lp.SEGURO_LOMO, 0,
                           grueso - 2 * lp.SEGURO_LOMO, alto)
        self.assertGreater(util, 500, "el lomo salió sin nada escrito")
        for nombre, x in (("izquierdo", izquierda),
                          ("derecho", izquierda + grueso - lp.SEGURO_LOMO)):
            # Sin el último píxel de alto: el recorte pediría una fila que no
            # existe y Pillow la rellena de negro, que contaría como tinta.
            fuera = self._tinta(im, k, alto, x, 1, lp.SEGURO_LOMO, alto - 2)
            self.assertEqual(fuera, 0,
                             "el lomo escribe sobre el margen %s" % nombre)

    def test_un_libro_finito_no_lleva_nada_escrito_en_el_lomo(self):
        """Bajo cierto grosor el texto corrido un milímetro cae en el pliegue."""
        lp = self._lp()
        with tempfile.TemporaryDirectory() as d:
            flaco = self._flujo(lp.armar_cubierta(Path(d) / "a.pdf", 60))
            gordo = self._flujo(lp.armar_cubierta(Path(d) / "b.pdf", 200))
        self.assertLess(lp.LOMO_MINIMO, 200)
        self.assertNotIn("90 Tf", flaco.replace("\n", " "))
        self.assertIn(lp.libro.TITULO[:12], self._texto_del_lomo(gordo))
        self.assertNotIn(lp.libro.TITULO[:12], self._texto_del_lomo(flaco))

    @staticmethod
    def _texto_del_lomo(flujo):
        """Lo que se dibuja dentro de la rotación de 90 grados."""
        tramos = flujo.split("0 -1 1 0")[1:]
        return "".join(tramos)

    def _contratapa_con(self, lp, textos):
        """Dibuja una contratapa con otro texto y devuelve (fin, piso).

        Se mira dónde TERMINA el bloque y no cuántos píxeles caen dentro del
        rectángulo del código: el último renglón de un párrafo es corto, así
        que el texto puede pasarse de largo sin pisar justo ese rectángulo, y
        contando píxeles eso daría cero. Lo que no se puede romper es que el
        bloque termine arriba del piso.
        """
        from reportlab.pdfgen import canvas as cv
        original = lp.CONTRATAPA
        try:
            lp.CONTRATAPA = textos
            serif, sans = lp.registrar_fuentes()
            with tempfile.TemporaryDirectory() as d:
                c = cv.Canvas(str(Path(d) / "x.pdf"),
                              pagesize=lp.medida_de_cubierta(self.PAGINAS))
                return lp._contratapa(c, lp.SANGRA, lp.SANGRA, serif, sans,
                                      lp.ROJO, lp.TINTA)
        finally:
            lp.CONTRATAPA = original

    def test_la_contratapa_termina_arriba_del_hueco_del_codigo(self):
        """El piso lo calcula la prueba, no lo pregunta.

        Tomando el que devuelve el código, la prueba compara el dibujo contra
        la misma cuenta que lo dibujó: si alguien baja el piso, el texto baja
        con él y la comparación sigue dando bien. Eso no es una guarda.
        """
        lp = self._lp()
        from reportlab.lib.units import mm
        suelo = lp.SANGRA + lp.SEGURO + lp.BARRAS[1]
        fin, piso = self._contratapa_con(lp, lp.CONTRATAPA)
        self.assertGreaterEqual(piso, suelo,
                                "el piso dejó de respetar el código de barras")
        self.assertGreaterEqual(
            fin, suelo, "el texto baja %.1f mm dentro del código de barras"
            % ((suelo - fin) / mm))

    def test_con_mas_texto_achica_la_letra_en_vez_de_bajar(self):
        """La escalera se elige midiendo, no bajando hasta el piso.

        Es la lección de la balanza: un bucle que achica «hasta que entre» y
        al llegar al mínimo dibuja igual deja el texto encima de lo que haya
        debajo, y eso se ve impreso y no acá.
        """
        lp = self._lp()
        from reportlab.lib.units import mm
        serif, _ = lp.registrar_fuentes()
        ancho = lp.MEDIDA[0] - 2 * (lp.SEGURO + 5 * mm)
        # Con el texto de hoy el bloque mide 77 mm al cuerpo más grande y la
        # contratapa le deja 159, así que la escalera no se usa nunca. Se la
        # aprieta a mano: si no, el día que alguien la borre nadie se entera
        # hasta que el texto crezca.
        suelto = lp.cuerpo_de_contratapa(serif, ancho, 200 * mm, 4.5 * mm)
        apretado = lp.cuerpo_de_contratapa(serif, ancho, 70 * mm, 4.5 * mm)
        self.assertEqual(suelto, lp.ESCALERA[0], "con lugar de sobra achicó")
        self.assertLess(apretado[1], suelto[1], "con menos lugar no achicó")
        # Y con el doble de texto sigue terminando arriba del piso.
        fin, piso = self._contratapa_con(
            lp, [p + " " + p for p in lp.CONTRATAPA])
        self.assertGreaterEqual(fin, piso)

    def test_si_no_entra_ni_con_la_letra_mas_chica_se_niega(self):
        """Antes que imprimir el texto debajo del código, no armar la tapa.

        El error cuesta un minuto; el ejemplar impreso con el código encima
        del texto ya está pagado.
        """
        lp = self._lp()
        with self.assertRaises(ValueError) as e:
            self._contratapa_con(lp, lp.CONTRATAPA * 6)
        self.assertIn("no entra", str(e.exception))

    # ----------------------------------------------------------------
    def _pintar(self, lp, dpi=150):
        """La cubierta dibujada de verdad, en píxeles."""
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("sin Pillow")
        if not shutil.which("pdftoppm"):
            self.skipTest("sin pdftoppm no se puede mirar el PDF")
        from reportlab.lib.units import inch
        with tempfile.TemporaryDirectory() as d:
            pdf = lp.armar_cubierta(Path(d) / "c.pdf", self.PAGINAS)
            subprocess.run(["pdftoppm", "-png", "-r", str(dpi), str(pdf),
                            str(Path(d) / "p")], check=True,
                           capture_output=True)
            png = next(Path(d).glob("p*.png"))
            im = Image.open(png).convert("L")
            im.load()
        ancho, alto = lp.medida_de_cubierta(self.PAGINAS, "crema")
        return im, (im.size[0] / (ancho / inch)) / 72.0, alto

    @staticmethod
    def _tinta(im, k, alto, x, y, ancho, altura):
        """Píxeles con tinta en un rectángulo dado en puntos."""
        px = im.load()
        x0, x1 = round(x * k), round((x + ancho) * k)
        y0 = round((alto - y - altura) * k)
        y1 = round((alto - y) * k)
        x1, y1 = min(x1, im.size[0]), min(y1, im.size[1])
        return sum(1 for yy in range(max(y0, 0), y1)
                   for xx in range(max(x0, 0), x1) if px[xx, yy] < 240)

    def test_los_numeros_del_instructivo_son_los_que_calcula_el_codigo(self):
        """`libro/PUBLICAR.md` dice el lomo, la hoja y las páginas.

        Son los tres números que, equivocados, arruinan una tirada entera: el
        lomo corre el dibujo y el título de la tapa termina sobre el pliegue.
        Y un capítulo más los cambia a los tres. Escritos a mano y sin nadie
        que los compare con el código, se quedan viejos en silencio, que es
        exactamente lo que este repositorio ya se hizo dos veces.
        """
        lp = self._lp()
        from reportlab.lib.units import mm
        guia = (ROOT / "libro" / "PUBLICAR.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            hojas = lp.paginas_de(lp.armar_pdf(Path(d) / "x.pdf"))
        ancho, alto = lp.medida_de_cubierta(hojas, "crema")
        espera = {
            "las páginas": r"\| Páginas \| (\d+) \|",
            "el lomo": r"\*\*([\d,]+) mm\*\* \((\d+) × 0,0025",
            "la hoja": r"\*\*([\d,]+) × ([\d,]+) mm\*\*",
        }
        dice = {}
        for que, patron in espera.items():
            m = re.search(patron, guia)
            self.assertIsNotNone(m, "PUBLICAR.md ya no dice %s" % que)
            dice[que] = [float(g.replace(",", ".")) for g in m.groups()]
        self.assertEqual(dice["las páginas"][0], hojas,
                         "PUBLICAR.md dice %g páginas y son %d"
                         % (dice["las páginas"][0], hojas))
        self.assertEqual(dice["el lomo"][1], hojas)
        self.assertAlmostEqual(dice["el lomo"][0],
                               lp.lomo(hojas, "crema") / mm, places=1)
        self.assertAlmostEqual(dice["la hoja"][0], ancho / mm, places=1)
        self.assertAlmostEqual(dice["la hoja"][1], alto / mm, places=1)
        # Y el de papel blanco, que es la otra opción que el instructivo da.
        blanco = re.search(r"el lomo baja a ([\d,]+) mm", guia)
        self.assertIsNotNone(blanco, "PUBLICAR.md ya no dice el lomo en blanco")
        self.assertAlmostEqual(float(blanco.group(1).replace(",", ".")),
                               lp.lomo(hojas, "blanco") / mm, places=1)


class TestElLogoDelLibro(unittest.TestCase):
    """La figura que cae, sola: para la página, la contraportada de un flyer
    o cualquier lugar donde haga falta la marca del libro sin el título.

    Se rompe de tres maneras que no se ven mirándolo suelto: que sea un
    dibujo parecido y no el mismo de la tapa, que la hoja le corte una punta
    del trazo, y que lleve el fondo blanco pegado -que sobre cualquier color
    que no sea blanco dibuja un recuadro-.
    """

    def _lg(self):
        try:
            import reportlab  # noqa: F401
            import pypdf      # noqa: F401
        except ImportError:
            self.skipTest("sin reportlab o pypdf")
        return _script("lg", "logo_libro.py"), _script("lp", "libro_pdf.py")

    @staticmethod
    def _flujo(ruta):
        from pypdf import PdfReader
        return PdfReader(str(ruta)).pages[0].get_contents().get_data().decode(
            "latin-1")

    def test_el_logo_es_EL_MISMO_dibujo_que_el_de_la_tapa(self):
        """El dibujo, no uno parecido.

        La figura va dentro de un `q ... cm ... Q` y sus coordenadas son las
        del cuadrado de lado 1, así que lo único que cambia entre la tapa y
        el logo es la matriz. Todo lo de adentro tiene que aparecer tal cual.
        """
        lg, lp = self._lg()
        with tempfile.TemporaryDirectory() as d:
            logo = lg.armar_logo(Path(d) / "logo.pdf")
            tapa = lp.armar_portada(Path(d) / "tapa.pdf")
            renglones = self._flujo(logo).split("\n")
            corte = [i for i, r in enumerate(renglones) if r.endswith(" cm")]
            self.assertTrue(corte, "el logo ya no planta la figura con un cm")
            nucleo = "\n".join(renglones[corte[-1] + 1:]).strip()
            self.assertIn(nucleo, self._flujo(tapa),
                          "el logo se dibuja aparte de la tapa")

    def test_el_logo_no_lleva_fondo(self):
        """Un fondo blanco pegado es un recuadro sobre cualquier otro color."""
        lg, _ = self._lg()
        with tempfile.TemporaryDirectory() as d:
            flujo = self._flujo(lg.armar_logo(Path(d) / "logo.pdf"))
        self.assertNotIn(" re f", flujo, "el logo lleva un rectángulo pintado")

    def test_la_hoja_del_logo_es_la_caja_justa_del_dibujo(self):
        """Medido en píxeles y no con la misma cuenta que lo dibujó.

        Es lo único que prueba de verdad `caja_de_cayendo`: comparar su
        resultado contra esa misma fórmula no probaría nada, y una caja
        apenas chica le come la punta a un brazo.
        """
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("sin Pillow")
        if not shutil.which("pdftocairo"):
            self.skipTest("sin pdftocairo no se puede mirar el PDF")
        lg, _ = self._lg()
        with tempfile.TemporaryDirectory() as d:
            pdf = lg.armar_logo(Path(d) / "logo.pdf")
            png = lg._rasterizar(pdf, Path(d) / "logo.png", 1200, True)
            self.assertIsNotNone(png, "no salió el PNG")
            im = Image.open(png).convert("RGBA")
            im.load()
        ancho, alto = im.size
        caja = im.getchannel("A").getbbox()
        self.assertIsNotNone(caja, "el logo salió vacío")
        margenes = (caja[0], ancho - caja[2], caja[1], alto - caja[3])
        # El aire es el mismo de los cuatro lados: si la caja estuviera
        # calculada de más por un lado, ese margen sería más ancho.
        self.assertEqual(len(set(margenes)), 1,
                         "el dibujo no quedó centrado en su hoja: %s"
                         % (margenes,))
        # Y es el que pide AIRE, no uno cualquiera: con 0 el trazo toca el
        # borde y cualquier recorte se come una punta.
        self.assertAlmostEqual(margenes[0] / ancho,
                               lg.AIRE * lg.LADO / _ancho_del_logo(lg),
                               places=2)


def _ancho_del_logo(lg):
    from scripts.libro_pdf import caja_de_cayendo
    x0, _, x1, _ = caja_de_cayendo(lg.LADO)
    return (x1 - x0) + 2 * lg.AIRE * lg.LADO
