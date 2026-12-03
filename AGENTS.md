# AGENTS.md

Instrucciones para agentes de código (OpenAI Codex y similares) en este
repositorio. Equivalente de `CLAUDE.md` para Claude Code: léelo antes de
tocar nada.

## El proyecto, en una línea

Un banco de frases de psicología (amor propio y vínculos) que alimenta a
la vez los posts diarios de una página de Facebook y el manuscrito de un
libro: cada frase se escribe una sola vez y de ahí salen el flyer, el
caption y el capítulo.

## Dónde está cada cosa

- `README.md` — cómo está armado el banco de frases y el pipeline.
- `LINEA_EDITORIAL.md` — el tono y las reglas editoriales: léelo antes de
  escribir o tocar una frase.
- `frases/`, `frases_mayores/`, `textos/` — el contenido.
- `libro/` — el manuscrito.
- `src/`, `scripts/` — el código que genera flyers, posts y capítulos.

## Cómo correr las pruebas

    python3 -m unittest tests.test_core

Es una sola suite, sin fixtures externas para la mayoría: no hace falta
ninguna clave del `.env` para que corran. Las pocas que sí llaman a una API
(OpenAI, ElevenLabs) la inyectan con un parámetro `pedir=` o `cache=` que
apunta a un directorio temporal -nunca a los datos reales del repo-, así que
correr la suite completa no debería dejar ningún archivo de `data/` tocado.
Si después de correrla `git status` muestra algo en `data/` que no tocaste a
mano, es una prueba que no mockeó bien una ruta (pasó una vez con
`historias.ESTADO`, ver el commit "Aisla historias.ESTADO en los tests").

Al día de hoy (2026-12-03) quedan 3 fallas preexistentes, sin relación entre
sí ni con el código que las rodea -se verificaron aparte, no son nuevas-:
dos en `TestElMenuDelBot` sobre los horarios de "qué sale hoy" (quedaron
desactualizadas cuando cambió la parrilla de horas de Josdelcarpio) y una en
`TestLaCubiertaQueVaALaImprenta` sobre el conteo de páginas de
`libro/PUBLICAR.md`. No son nuevas: antes de tocar algo que toque esas tres,
conviene correr la prueba sola primero para no perseguir un fantasma.

## Qué pide cada `requirements*.txt`

- `requirements.txt`: lo único que instala el turno automático de GitHub
  (`.github/workflows/publicar.yml`), que corre varias veces por hora. Todo
  lo que se agregue acá se paga en cada corrida: pensarlo dos veces.
- `requirements-libro.txt`: solo para armar el PDF/EPUB del libro
  (`scripts/libro_pdf.py`), a mano.
- `requirements-video.txt`: solo para los reels armados a mano en la Mac
  (`scripts/reel.py`).

## Qué revisa el workflow de GitHub

`.github/workflows/publicar.yml` publica la frase (o curiosidad) que toca,
para las dos páginas (Josdelcarpio y Luis Del Carpio), varias veces por hora.
No corre la suite de tests -no hay CI que lo haga hoy-, así que un cambio que
rompe algo no se entera hasta que falla en producción o alguien corre los
tests a mano. El propio script se encarga de no publicar dos veces en la
misma hora y de no pisarse con otra corrida en paralelo (ver los comentarios
del propio archivo, que explican cada guarda con su fecha y su motivo).

## El repositorio tiene más de un agente trabajando en paralelo

Codex (u otro agente, o el usuario a mano) empuja commits directo a esta
misma rama desde fuera de esta sesión -se lo reconoce en `git log` por el
autor, hoy `Iancollapse` o `Actualización editorial`-, al mismo tiempo que
una sesión de Claude Code puede estar trabajando acá. Ya pasó una vez
(2026-11-30) que los dos lados cambiaron el mismo archivo (`src/ilustraciones.py`,
el dibujo de IA de los flyers) en direcciones distintas el mismo día, y hubo
que fusionar a mano preguntándole al usuario cuál versión quería.

Por eso, antes de tocar un archivo que ya viene cambiando seguido
(`src/diseno.py`, `src/ilustraciones.py`, `config/pagina.yaml`,
`config/mayores.yaml`), conviene `git fetch` y mirar `git log --oneline -10`
del remoto antes de asumir que el archivo dice lo que decía al empezar la
sesión. Si aparece un cambio de otro autor en el mismo archivo que se está por
tocar, mejor leerlo entero antes de pisarlo: puede ser la respuesta a un
pedido que el usuario hizo en otro lado, no un accidente a descartar.
