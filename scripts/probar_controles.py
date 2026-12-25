#!/usr/bin/env python3
"""Pruebas locales de los controles. Trabaja sobre una copia temporal del repositorio:
no toca los archivos reales, no usa claves y no publica nada.
Uso: python3 scripts/probar_controles.py      (necesita python3 y pyyaml; no baja fotos)"""
import os, re, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
resultados = []


def copia():
    d = tempfile.mkdtemp(prefix="orillas-prueba-")
    destino = os.path.join(d, "repo")
    shutil.copytree(RAIZ, destino, ignore=shutil.ignore_patterns("_salida", ".cache-fotos", "__pycache__", ".git"))
    return destino


def correr(repo, *cmd, env_extra=None):
    env = dict(os.environ, FOTOS="remoto")
    env.pop("AHORA_ENSAYO", None)
    env.update(env_extra or {})
    r = subprocess.run(list(cmd), cwd=repo, env=env, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def prueba(nombre, ok, detalle=""):
    resultados.append((nombre, ok))
    print(("PASA " if ok else "FALLA") + "  " + nombre + ("" if ok else "\n" + detalle))


def notas(repo):
    return sorted(f for f in os.listdir(os.path.join(repo, "blog/notas")) if f.endswith(".md"))


def primera(repo):
    """fecha y slug de la primera nota del calendario"""
    f = notas(repo)[0]
    cab = open(os.path.join(repo, "blog/notas", f), encoding="utf-8").read()
    return (re.search(r"^fecha: (\S+)", cab, re.M).group(1), re.search(r"^slug: (\S+)", cab, re.M).group(1))


def verif(repo, ahora, *extra):
    return correr(repo, "python3", "scripts/verificar.py", "_salida/public", "sitio/parciales/pie.html",
                  "sitio/parciales/pie-en.html", "--notas", "blog/notas", "--ahora", ahora, *extra)


def enlaces_blog_correctos(repo, disponible):
    for raiz, _, archivos in os.walk(os.path.join(repo, "_salida/public")):
        for archivo in archivos:
            if not archivo.endswith(".html") or re.fullmatch(r"google[0-9a-f]+\.html", archivo):
                continue
            s = open(os.path.join(raiz, archivo), encoding="utf-8").read()
            menu = re.search(r'<header class="nav(?: blog-disponible)?">.*?</header>', s, re.S)
            pie = re.search(r'<footer class="foot">.*?</footer>', s, re.S)
            if not menu or not pie:
                return False
            ingles = '<html lang="en">' in s
            links_menu = re.findall(r'<a\b[^>]*href="/blog/"[^>]*>(.*?)</a>', menu.group(0))
            links_pie = re.findall(r'<a\b[^>]*href="/blog/"[^>]*>(.*?)</a>', pie.group(0))
            if links_menu != (["Blog"] if disponible and not ingles else []):
                return False
            if links_pie != (["Blog (Spanish)" if ingles else "Blog"] if disponible else []):
                return False
            if len(re.findall(r'href="[^"]+"', pie.group(0))) != (12 if disponible else 11):
                return False
            if s.count('<style id="orillas-blog-nav">') != (1 if disponible and not ingles else 0):
                return False
    return True


def sitio_sin_otros_cambios(repo):
    """Quitar solo las adiciones autorizadas debe recuperar cada HTML fuente."""
    for archivo in os.listdir(os.path.join(repo, "sitio/public")):
        if not archivo.endswith(".html"):
            continue
        fuente = open(os.path.join(repo, "sitio/public", archivo), encoding="utf-8").read()
        salida = open(os.path.join(repo, "_salida/public", archivo), encoding="utf-8").read()
        salida = re.sub(r'<style id="orillas-blog-nav">.*?</style>\n', "", salida, flags=re.S)
        salida = salida.replace(' · <a href="/blog/">Blog (Spanish)</a>', "")
        salida = salida.replace(' · <a href="/blog/">Blog</a>', "")
        salida = salida.replace('<a href="/blog/">Blog</a>', "")
        salida = salida.replace('class="nav blog-disponible"', 'class="nav"')
        if salida != fuente:
            return False
    return True


repo = copia()
fecha1, slug1 = primera(repo)
total = len(notas(repo))
ultima = notas(repo)[-1][:10]

# --- Hora de salida: 09:00 de Argentina ---
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T08:59")
prueba("08:59 del día de la primera nota: no sale ninguna y no hay /blog/",
       c == 0 and "0 notas publicadas" in s and not os.path.exists(os.path.join(repo, "_salida/public/blog")), s)
prueba("08:59: pies de 11 enlaces, sin menú Blog ni cambios en el sitio",
       c == 0 and enlaces_blog_correctos(repo, False) and sitio_sin_otros_cambios(repo), s)
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
prueba("09:00 del mismo día: sale la primera nota",
       c == 0 and s.startswith("1 notas publicadas") and os.path.exists(os.path.join(repo, f"_salida/public/blog/{slug1}/index.html")), s)
prueba("09:00: menú Blog en español y pies de 12 enlaces con rótulos por idioma",
       c == 0 and enlaces_blog_correctos(repo, True), s)
prueba("la navegación generada preserva el resto de los HTML y el archivo de Google",
       c == 0 and sitio_sin_otros_cambios(repo), s)
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{ultima}T09:00")
prueba(f"09:00 del día de la última nota: salen las {total}", c == 0 and s.startswith(f"{total} notas publicadas"), s)
c, s = correr(repo, "scripts/armar.sh", "--produccion", "--ahora", f"{ultima}T09:00")
prueba("--produccion no acepta --ahora", c != 0 and "NO SE PUBLICA" in s, s)
c, s = correr(repo, "scripts/armar.sh", "--produccion", env_extra={"AHORA_ENSAYO": f"{ultima}T09:00"})
prueba("--produccion no acepta AHORA_ENSAYO", c != 0 and "NO SE PUBLICA" in s, s)
c, s = correr(repo, "python3", "blog/build_blog.py", "_salida/x", "--hoy", ultima)
prueba("la opción vieja --hoy se rechaza", c != 0 and "--hoy ya no existe" in s, s)
c, s = correr(repo, "scripts/armar.sh", "--ensayo")
prueba("--ensayo arma todas las notas y deja la marca ENSAYO-NO-PUBLICAR",
       c == 0 and f"{total} notas publicadas" in s and os.path.exists(os.path.join(repo, "_salida/ENSAYO-NO-PUBLICAR.txt")), s)

# --- Control independiente: una nota futura en la salida frena la publicación ---
correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
c, s = verif(repo, f"{fecha1}T08:59")
prueba("si la salida trae una nota antes de su hora, verificar.py frena (página, sitemap y fecha)",
       c != 0 and "ya está en la salida" in s and "datePublished" in s and "sitemap.xml: menciona" in s, s)

# --- Pie único y enlaces ---
correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
p = os.path.join(repo, "_salida/public/bangkok.html")
t = open(p, encoding="utf-8").read()
open(p, "w", encoding="utf-8").write(t.replace('<footer class="foot">', '<footer class="foot"><p>distinto</p>', 1))
c, s = verif(repo, f"{fecha1}T09:00")
prueba("un pie distinto frena la publicación", c != 0 and "bangkok.html: el pie es distinto" in s, s)
correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
p = os.path.join(repo, "_salida/public/index.html")
t = open(p, encoding="utf-8").read()
open(p, "w", encoding="utf-8").write(t.replace("</main>", '<a href="/no-existe.html">x</a></main>', 1))
c, s = verif(repo, f"{fecha1}T09:00")
prueba("un enlace roto frena la publicación", c != 0 and "enlace roto /no-existe.html" in s, s)
r2 = copia()
p = os.path.join(r2, "sitio/parciales/pie-en.html")
t = open(p, encoding="utf-8").read()
open(p, "w", encoding="utf-8").write(re.sub(r'href="/[^"]*"', 'href="/otro.html"', t, count=1))
c, s = correr(r2, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
prueba("pie en inglés con otros enlaces frena la publicación", c != 0 and "misma estructura" in s, s)

# --- Blog condicional: ausencia, duplicados y nota todavía incompleta ---
for nombre, archivo, viejo, nuevo, error in [
    ("menú Blog ausente", "index.html", '<a href="/blog/">Blog</a>', "", "menú Blog incorrecto"),
    ("menú Blog duplicado", "index.html", '<a href="/blog/">Blog</a>',
     '<a href="/blog/">Blog</a><a href="/blog/" class="extra">Blog</a>', "menú Blog incorrecto"),
    ("Blog ausente en el pie inglés", "partners.html", ' · <a href="/blog/">Blog (Spanish)</a>', "", "el pie es distinto"),
    ("Blog duplicado en el pie inglés", "partners.html", ' · <a href="/blog/">Blog (Spanish)</a>',
     ' · <a href="/blog/">Blog (Spanish)</a> · <a href="/blog/">Blog (Spanish)</a>', "el pie es distinto"),
    ("Blog sin indicación Spanish en Partners", "partners.html", 'href="/blog/">Blog (Spanish)</a>',
     'href="/blog/">Blog</a>', "el pie es distinto"),
    ("menú Blog sin estilo móvil", "index.html", '<style id="orillas-blog-nav">',
     '<style id="otro-estilo">', "menú Blog sin ajuste móvil"),
]:
    correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
    p = os.path.join(repo, "_salida/public", archivo)
    t = open(p, encoding="utf-8").read()
    assert viejo in t, nombre
    open(p, "w", encoding="utf-8").write(t.replace(viejo, nuevo, 1))
    c, s = verif(repo, f"{fecha1}T09:00")
    prueba(f"se detecta: {nombre}", c != 0 and error in s, s)

correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T08:59")
p = os.path.join(repo, "_salida/public/index.html")
t = open(p, encoding="utf-8").read()
open(p, "w", encoding="utf-8").write(t.replace("</nav>", '<a href="/blog/">Blog</a></nav>', 1))
c, s = verif(repo, f"{fecha1}T08:59")
prueba("un enlace Blog antes de la primera publicación frena la salida",
       c != 0 and "menú Blog incorrecto" in s and "enlace roto /blog/" in s, s)

r6 = copia()
p = os.path.join(r6, "blog/notas", notas(r6)[0])
t = open(p, encoding="utf-8").read()
open(p, "w", encoding="utf-8").write(t.replace("\n---\n", "\ncontrol_prueba: PENDIENTE\n---\n", 1))
c, s = correr(r6, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
prueba("una nota incompleta no habilita Blog aunque ya haya llegado su hora",
       c == 0 and "0 notas publicadas" in s and enlaces_blog_correctos(r6, False) and
       not os.path.exists(os.path.join(r6, "_salida/public/blog")), s)
shutil.rmtree(os.path.dirname(r6), ignore_errors=True)

# --- Canónicas y contrato estático de errores (no simula Cloudflare) ---
base = "https://orillas.app"
rutas_base = {
    "index.html": "/", "paquetes.html": "/paquetes", "partners.html": "/partners",
    "creditos.html": "/creditos", "privacidad.html": "/privacidad", "phuket.html": "/phuket",
    "koh-samui.html": "/koh-samui", "chiang-mai.html": "/chiang-mai", "bangkok.html": "/bangkok",
}
salida = os.path.join(repo, "_salida/public")


def leer_salida(archivo):
    return open(os.path.join(salida, archivo), encoding="utf-8").read()


def metadatos_correctos(archivo, url):
    texto = leer_salida(archivo)
    return (re.findall(r'<link rel="canonical" href="([^"]+)">', texto) == [url] and
            re.findall(r'<meta property="og:url" content="([^"]+)">', texto) == [url])


c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T08:59")
prueba("las nueve páginas declaran canonical y og:url finales antes del blog",
       c == 0 and all(metadatos_correctos(a, base + u) for a, u in rutas_base.items()), s)
urls = [n.text for n in ET.fromstring(leer_salida("sitemap.xml")).findall("{*}url/{*}loc")]
prueba("sitemap previo: nueve URLs finales, sin 404 ni archivo de Google",
       len(urls) == 9 and set(urls) == {base + u for u in rutas_base.values()})
error404 = leer_salida("404.html")
prueba("404 raíz con noindex y contenido propio antes de la primera nota",
       '<meta name="robots" content="noindex,follow">' in error404 and
       '<h1>No encontramos esta página</h1>' in error404 and
       'rel="canonical"' not in error404 and 'property="og:url"' not in error404 and
       'href="/blog/"' not in error404 and error404 != leer_salida("index.html"))

c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
prueba("blog y primera nota conservan sus canónicas con barra final",
       c == 0 and metadatos_correctos("blog/index.html", base + "/blog/") and
       metadatos_correctos(f"blog/{slug1}/index.html", base + f"/blog/{slug1}/"), s)
error404 = leer_salida("404.html")
prueba("404 recibe Blog y pie común sin entrar en sitemap ni RSS",
       enlaces_blog_correctos(repo, True) and
       error404.count('href="/blog/"') == 2 and
       base + "/404" not in leer_salida("sitemap.xml") and
       base + "/404" not in leer_salida("blog/feed.xml"))
# El chequeo interpreta HTML, no depende del orden de atributos ni de comillas dobles.
p = os.path.join(salida, "index.html")
t = leer_salida("index.html")
open(p, "w", encoding="utf-8").write(t.replace(
    '<link rel="canonical" href="https://orillas.app/">',
    "<link href='https://orillas.app/' rel='canonical'>").replace(
    '<meta property="og:url" content="https://orillas.app/">',
    "<meta content='https://orillas.app/' property='og:url'>"))
c, s = verif(repo, f"{fecha1}T09:00")
prueba("canónicas válidas con otro orden de atributos y comillas simples", c == 0, s)

for nombre, archivo, viejo, nuevo, error in [
    ("canonical con atributo ambiguo", "index.html", '<link rel="canonical" href="https://orillas.app/">',
     '<link rel="canonical" href="https://otro.example/" href="https://orillas.app/">', "metadatos con atributos duplicados"),
    ("canonical ausente", "index.html", '<link rel="canonical" href="https://orillas.app/">', "", "canonical debe ser única"),
    ("canonical duplicada", "index.html", '<link rel="canonical" href="https://orillas.app/">',
     '<link rel="canonical" href="https://orillas.app/"><link rel="canonical" href="https://orillas.app/">', "canonical debe ser única"),
    ("canonical con extensión", "paquetes.html", 'rel="canonical" href="https://orillas.app/paquetes"',
     'rel="canonical" href="https://orillas.app/paquetes.html"', "canonical debe ser única"),
    ("og:url incorrecta", "partners.html", 'property="og:url" content="https://orillas.app/partners"',
     'property="og:url" content="https://orillas.app/"', "og:url debe ser única"),
    ("og:url ausente", "privacidad.html", '<meta property="og:url" content="https://orillas.app/privacidad">', "", "og:url debe ser única"),
    ("og:url duplicada", "index.html", '<meta property="og:url" content="https://orillas.app/">',
     '<meta property="og:url" content="https://orillas.app/"><meta property="og:url" content="https://orillas.app/">', "og:url debe ser única"),
    ("404 indexable", "404.html", 'content="noindex,follow"', 'content="index,follow"', "404.html: debe tener robots"),
    ("404 canónica hacia portada", "404.html", "</head>",
     '<link rel="canonical" href="https://orillas.app/"></head>', "404.html: no debe declarar canonical"),
    ("404 sin menú Blog", "404.html", '<a href="/blog/">Blog</a></nav>', "</nav>", "menú Blog incorrecto"),
    ("sitemap con 404", "sitemap.xml", "</urlset>",
     "<url><loc>https://orillas.app/404</loc></url></urlset>", "sitemap.xml: debe contener exactamente"),
    ("sitemap con archivo Google", "sitemap.xml", "</urlset>",
     "<url><loc>https://orillas.app/google0123456789abcdef.html</loc></url></urlset>", "sitemap.xml: debe contener exactamente"),
    ("sitemap con URL redirigida", "sitemap.xml", "<loc>https://orillas.app/paquetes</loc>",
     "<loc>https://orillas.app/paquetes.html</loc>", "sitemap.xml: debe contener exactamente"),
    ("sitemap con URL duplicada", "sitemap.xml", "</urlset>",
     "<url><loc>https://orillas.app/</loc></url></urlset>", "sitemap.xml: hay URLs duplicadas"),
    ("RSS con 404", "blog/feed.xml", "</channel>",
     "<item><title>Error</title><link>https://orillas.app/404</link></item></channel>", "blog/feed.xml: no debe incluir"),
    ("enlace sin extensión inexistente aunque haya 404", "index.html", "</main>",
     '<a href="/no-existe">x</a></main>', "enlace roto /no-existe"),
]:
    c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
    assert c == 0, s
    p = os.path.join(salida, archivo)
    t = leer_salida(archivo)
    assert viejo in t, nombre
    open(p, "w", encoding="utf-8").write(t.replace(viejo, nuevo, 1))
    c, s = verif(repo, f"{fecha1}T09:00")
    prueba(f"se detecta: {nombre}", c != 0 and error in s, s)

correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
os.mkdir(os.path.join(salida, "carpeta-vacia"))
p = os.path.join(salida, "index.html")
t = leer_salida("index.html")
open(p, "w", encoding="utf-8").write(t.replace(
    "</main>", '<a href="/carpeta-vacia">x</a></main>', 1))
c, s = verif(repo, f"{fecha1}T09:00")
prueba("un directorio sin index.html no valida un enlace roto",
       c != 0 and "enlace roto /carpeta-vacia" in s, s)

correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
os.remove(os.path.join(salida, "404.html"))
c, s = verif(repo, f"{fecha1}T09:00")
prueba("falta 404 raíz se detecta antes de publicar", c != 0 and "falta 404.html" in s, s)

# Índice y categorías: website y la imagen de la nota elegible más reciente.
# Contrastar la imagen del listado con la del artículo, no con el algoritmo de fotos.
def og(archivo, propiedad):
    return re.findall(r'<meta property="' + re.escape(propiedad) + r'" content="([^"]*)">', leer_salida(archivo))


c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
primera_img = og(f"blog/{slug1}/index.html", "og:image")
listas = [os.path.relpath(os.path.join(raiz, "index.html"), salida)
          for raiz, _, archivos in os.walk(os.path.join(salida, "blog"))
          if "index.html" in archivos and
          "BlogPosting" not in open(os.path.join(raiz, "index.html"), encoding="utf-8").read()]
prueba("índice y categorías usan website con imagen de la primera nota elegible",
       c == 0 and len(primera_img) == 1 and
       all(og(a, "og:type") == ["website"] and og(a, "og:image") == primera_img for a in listas), s)
prueba("las notas mantienen og:type article", og(f"blog/{slug1}/index.html", "og:type") == ["article"])

segunda_cab = open(os.path.join(repo, "blog/notas", notas(repo)[1]), encoding="utf-8").read().split("\n---\n", 1)[0]
fecha2 = re.search(r"^fecha: (\S+)", segunda_cab, re.M).group(1)
slug2 = re.search(r"^slug: (\S+)", segunda_cab, re.M).group(1)
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha2}T08:59")
prueba("la imagen del índice no se adelanta a una nota futura",
       c == 0 and og("blog/index.html", "og:image") == primera_img and
       not os.path.exists(os.path.join(salida, "blog", slug2)), s)
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha2}T09:00")
prueba("la imagen del índice cambia cuando se publica la siguiente nota",
       c == 0 and og("blog/index.html", "og:image") == og(f"blog/{slug2}/index.html", "og:image") and
       len(og(f"blog/{slug2}/index.html", "og:image")) == 1, s)

# --- Flujos de GitHub Actions ---
c, s = correr(repo, "python3", "scripts/verificar_flujos.py")
prueba("los flujos actuales y la plantilla de aislamiento pasan (sintaxis y reglas)", c == 0 and "1 plantilla de pruebas" in s, s)
cambios = {
    "publicar.yml se dispara en un PR": ("publicar.yml", "  workflow_dispatch:\n", "  workflow_dispatch:\n  pull_request:\n"),
    "publicar.yml sin environment produccion": ("publicar.yml", "    environment:\n      name: produccion\n      url: https://orillas.app\n", ""),
    "publicar.yml sin el límite a main": ("publicar.yml", "    if: github.ref == 'refs/heads/main'\n", ""),
    "publicar.yml con hora fijada a mano": ("publicar.yml", "scripts/armar.sh --produccion", "scripts/armar.sh --ahora 2099-01-01T09:00"),
    "publicar.yml con otro horario": ("publicar.yml", '"0 12 * * *"', '"0 11 * * *"'),
    "verificar.yml pide la clave": ("verificar.yml", "      - name: Pruebas de los controles\n",
                                    "      - run: echo ${{ secrets.CLOUDFLARE_API_TOKEN }}\n      - name: Pruebas de los controles\n"),
    "verificar.yml con pull_request_target": ("verificar.yml", "  pull_request:\n", "  pull_request_target:\n  pull_request:\n"),
    "verificar.yml con permisos de escritura": ("verificar.yml", "permissions:\n  contents: read\n", "permissions:\n  contents: write\n"),
}
for nombre, (archivo, viejo, nuevo) in cambios.items():
    r3 = copia()
    p = os.path.join(r3, ".github/workflows", archivo)
    t = open(p, encoding="utf-8").read()
    assert viejo in t, nombre
    open(p, "w", encoding="utf-8").write(t.replace(viejo, nuevo, 1))
    c, s = correr(r3, "python3", "scripts/verificar_flujos.py")
    prueba(f"se detecta: {nombre}", c != 0, s)
    shutil.rmtree(os.path.dirname(r3), ignore_errors=True)

# --- Plantilla de la prueba de aislamiento (pruebas/aislamiento-secretos.yml) ---
bloque = '''        run: |
          if [ -n "$CLAVE" ]; then
            echo "clave: RECIBIDA (MAL)"
            exit 1
          else
            echo "clave: NO recibida (bien)"
          fi
'''
cambios_plantilla = {
    "run en una línea con «clave: …» (YAML inválido, el error del 22/12)": (bloque,
        '        run: if [ -n "$CLAVE" ]; then echo "clave: RECIBIDA (MAL)"; exit 1; else echo "clave: NO recibida (bien)"; fi\n'),
    "un echo que muestra la clave": ('echo "clave: NO recibida (bien)"', 'echo "clave: $CLAVE"'),
    "el run lee el secreto directo": ('if [ -n "$CLAVE" ]; then\n            echo "clave: RECIBIDA (MAL)"',
                                      'if [ -n "${{ secrets.CLOUDFLARE_API_TOKEN }}" ]; then\n            echo "clave: RECIBIDA (MAL)"'),
    "con_environment sin el environment produccion": ("    environment: produccion\n", ""),
    "bash inválido en el run": ("          fi\n  con_environment:", "          fi fi\n  con_environment:"),
    "la prueba corre en otra rama": ('branches: ["prueba/aislamiento"]', 'branches: ["main"]'),
}
for nombre, (viejo, nuevo) in cambios_plantilla.items():
    r5 = copia()
    p5 = os.path.join(r5, "pruebas/aislamiento-secretos.yml")
    t = open(p5, encoding="utf-8").read()
    assert viejo in t, nombre
    open(p5, "w", encoding="utf-8").write(t.replace(viejo, nuevo, 1))
    c, s = correr(r5, "python3", "scripts/verificar_flujos.py")
    prueba(f"se detecta en la plantilla de aislamiento: {nombre}", c != 0 and "NO SE PUBLICA" in s, s)
    shutil.rmtree(os.path.dirname(r5), ignore_errors=True)

# --- fechar.py ---
r4 = copia()
c, s = correr(r4, "python3", "scripts/fechar.py", "2000-01-01")
prueba("fechar.py rechaza una fecha que ya salió", c != 0 and "ya pasó" in s, s)
# Calendario de prueba estable: una publicada y el resto todavía pendientes.
originales = notas(r4)
for i, archivo in enumerate(originales):
    fecha = "2000-01-01" if i == 0 else f"2098-01-{i:02d}"
    p = os.path.join(r4, "blog/notas", archivo)
    t = open(p, encoding="utf-8").read()
    open(p, "w", encoding="utf-8").write(re.sub(r"^fecha: \d{4}-\d{2}-\d{2}$", f"fecha: {fecha}", t, count=1, flags=re.M))
    os.rename(p, os.path.join(r4, "blog/notas", fecha + archivo[10:]))
publicada = os.path.join(r4, "blog/notas", "2000-01-01" + originales[0][10:])
texto_publicada = open(publicada, encoding="utf-8").read()
c, s = correr(r4, "python3", "scripts/fechar.py", "2099-03-01")
fechas = [f[:10] for f in notas(r4)]
prueba("fechar.py conserva la publicada y corre las pendientes en orden, una por día",
       c == 0 and fechas == ["2000-01-01"] + [f"2099-03-{d:02d}" for d in range(1, total)] and
       [f[10:] for f in notas(r4)] == [f[10:] for f in originales] and
       open(publicada, encoding="utf-8").read() == texto_publicada, s)

shutil.rmtree(os.path.dirname(repo), ignore_errors=True)
shutil.rmtree(os.path.dirname(r2), ignore_errors=True)
shutil.rmtree(os.path.dirname(r4), ignore_errors=True)
malas = [n for n, ok in resultados if not ok]
print(f"\n{len(resultados) - len(malas)} de {len(resultados)} pruebas pasan.")
sys.exit(1 if malas else 0)
