#!/usr/bin/env bash
# Arma el sitio completo de orillas.app en _salida/: las páginas del sitio + el blog del momento.
#
# Modos (uno solo):
#   scripts/armar.sh --produccion        lo usa la publicación (Actions, rama main). Toma la hora real
#                                        de Argentina y NO acepta ninguna otra opción: nadie puede
#                                        adelantar una nota desde la línea de comandos.
#   scripts/armar.sh                     igual que producción, para mirar en local.
#   scripts/armar.sh --ahora 2027-01-05T09:00   ensayo local: "qué saldría en ese momento".
#   scripts/armar.sh --ensayo            todas las notas, también las futuras (revisión de un PR).
#                                        Nunca se publica: la publicación solo corre --produccion.
set -euo pipefail
cd "$(dirname "$0")/.."

MODO=normal
AHORA=""
while [ $# -gt 0 ]; do
  case "$1" in
    --produccion) MODO=produccion ;;
    --ensayo) MODO=ensayo ;;
    --ahora) AHORA="${2:?falta AAAA-MM-DDTHH:MM}"; shift ;;
    *) echo "Opción desconocida: $1" >&2; exit 2 ;;
  esac
  shift
done
if [ "$MODO" = produccion ] && [ -n "$AHORA" ]; then
  echo "NO SE PUBLICA: --produccion no acepta --ahora (la hora la pone el reloj)." >&2; exit 2
fi
if [ "$MODO" = produccion ] && [ -n "${AHORA_ENSAYO:-}" ]; then
  echo "NO SE PUBLICA: --produccion no acepta AHORA_ENSAYO." >&2; exit 2
fi
if [ "$MODO" = produccion ]; then FOTOS=local; fi   # en producción las fotos siempre se sirven desde orillas.app
AHORA="${AHORA:-${AHORA_ENSAYO:-}}"
if [ -z "$AHORA" ]; then
  # un solo instante para armar y para verificar (hora de Argentina, UTC-3, sin horario de verano)
  AHORA=$(python3 -c 'import datetime as d; print(d.datetime.now(d.timezone(d.timedelta(hours=-3))).strftime("%Y-%m-%dT%H:%M"))')
fi

rm -rf _salida
mkdir -p _salida
cp -r sitio/public _salida/public
cp -r sitio/functions _salida/functions
# la hoja de estilos vigente del sitio (por ejemplo /styles-v3.1.3.css), para que el blog use la misma
ESTILOS=$(grep -o 'href="/styles[^"]*\.css"' sitio/public/index.html | head -1 | cut -d'"' -f2)
EXTRA=()
VERIF=()
if [ "$MODO" = ensayo ]; then EXTRA=(--borradores); VERIF=(--ensayo); fi
python3 blog/build_blog.py _salida/public --fotos "${FOTOS:-local}" --cache .cache-fotos \
  --pie sitio/parciales/pie.html --estilos "$ESTILOS" --ahora "$AHORA" ${EXTRA[@]+"${EXTRA[@]}"}
# Añadir únicamente la guarda local de consentimiento a páginas públicas, incluido el blog.
python3 scripts/integrar_analitica.py _salida/public
# robots.txt: que Google encuentre el sitemap (solo en la salida; el archivo del sitio no se toca)
grep -q '^Sitemap:' _salida/public/robots.txt || printf '\nSitemap: https://orillas.app/sitemap.xml\n' >> _salida/public/robots.txt
python3 scripts/verificar.py _salida/public sitio/parciales/pie.html sitio/parciales/pie-en.html \
  --notas blog/notas --ahora "$AHORA" ${VERIF[@]+"${VERIF[@]}"}
if [ "$MODO" = ensayo ]; then
  echo "ENSAYO: incluye notas futuras. Esta salida no se publica." > _salida/ENSAYO-NO-PUBLICAR.txt
fi
