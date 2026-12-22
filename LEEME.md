# orillas.app

Código del sitio orillas.app y de su blog de viajes a Tailandia. El sitio se publica en Cloudflare Pages.
Las claves no están en este repositorio: viven en GitHub, en el environment `produccion`, y solo se
entregan a la publicación desde la rama `main`.

## Qué hay
- `sitio/public/`, `sitio/functions/`: las páginas del sitio y la función del formulario.
- `sitio/parciales/pie.html` y `pie-en.html`: el pie único del sitio, en español y en inglés.
- `blog/notas/`: una nota por archivo. Cada nota sale el día de su fecha a las 09:00 de Argentina.
- `blog/build_blog.py`: arma el blog, el sitemap y el feed.
- `scripts/armar.sh`: arma todo en `_salida/` y corre los controles.
- `scripts/verificar.py`: frena la publicación si una página tiene otro pie, hay un enlace roto, una nota
  sin foto o con datos mal armados, o aparece una nota antes de su hora de salida.
- `scripts/verificar_flujos.py`: revisa que los flujos de GitHub Actions no puedan usar la clave fuera de `main`.
- `scripts/probar_controles.py`: prueba todos los controles en una copia temporal, sin claves.
- `scripts/fechar.py`: reprograma las notas pendientes para que la primera salga el día elegido.
- `.github/workflows/publicar.yml`: publicación todos los días a las 09:00 de Argentina (12:00 UTC),
  al fusionar en `main` y a mano en `main`.
- `.github/workflows/verificar.yml`: verificación de cada cambio propuesto, sin claves.
- `pruebas/aislamiento-secretos.yml`: prueba única para confirmar que una rama no recibe la clave.

## Cómo se publica
1. Cada cambio entra por un pedido de cambios (PR) hacia `main`.
2. El control «verificar» corre sin claves; sin ese control y sin la aprobación del dueño, no se fusiona.
3. Desde `main`, la publicación arma el sitio con la hora real de Argentina, revisa todo y lo sube.
   Una nota nunca sale antes de su día a las 09:00, aunque alguien publique antes.

## Probar en una compu
    python3 scripts/probar_controles.py                      # todas las pruebas de los controles
    FOTOS=remoto scripts/armar.sh --ahora 2027-01-07T09:00   # qué saldría en ese momento
    FOTOS=remoto scripts/armar.sh --ensayo                   # todas las notas, para revisar (no se publica)

## Fotos y textos
Cada nota cita sus fuentes y el autor y la licencia de su foto. Las notas se redactan con ayuda de
inteligencia artificial y Juan Ignacio Amodeo revisa cada una antes de publicarla.
<!-- Prueba temporal autorizada de reglas de main; no fusionar. -->
