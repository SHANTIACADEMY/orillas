#!/usr/bin/env python3
"""Pruebas locales de los controles. Trabaja sobre una copia temporal del repositorio:
no toca los archivos reales, no usa claves y no publica nada.
Uso: python3 scripts/probar_controles.py      (necesita python3 y pyyaml; no baja fotos)"""
import os, re, shutil, subprocess, sys, tempfile
import json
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
            if len(re.findall(r'href="[^"]+"', pie.group(0))) != (13 if disponible else 12):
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
        # El build puede añadir una única guarda local (no un script externo).
        guarda = '<script src="/analitica-orillas-v1.js" defer></script>\n'
        esperada = 0 if archivo == "404.html" or re.fullmatch(r"google[0-9a-f]+\.html", archivo) else 1
        if salida.count(guarda) != esperada:
            return False
        salida = salida.replace(guarda, "")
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
prueba("08:59: pies de 12 enlaces, sin menú Blog ni cambios en el sitio",
       c == 0 and enlaces_blog_correctos(repo, False) and sitio_sin_otros_cambios(repo), s)
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
prueba("09:00 del mismo día: sale la primera nota",
       c == 0 and s.startswith("1 notas publicadas") and os.path.exists(os.path.join(repo, f"_salida/public/blog/{slug1}/index.html")), s)
prueba("09:00: menú Blog en español y pies de 13 enlaces con rótulos por idioma",
       c == 0 and enlaces_blog_correctos(repo, True), s)
prueba("la navegación generada preserva el resto de los HTML y el archivo de Google",
       c == 0 and sitio_sin_otros_cambios(repo), s)
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{ultima}T09:00")
prueba(f"09:00 del día de la última nota: salen las {total}", c == 0 and s.startswith(f"{total} notas publicadas"), s)
# La guarda debe existir en cada ruta pública canónica (incluido el blog generado),
# nunca en 404 ni la verificación Google. No se inserta código remoto directo.
def guarda_analitica_correcta(repo):
    for raiz, _, archivos in os.walk(os.path.join(repo, "_salida/public")):
        for archivo in archivos:
            if not archivo.endswith(".html"):
                continue
            texto = open(os.path.join(raiz, archivo), encoding="utf-8").read()
            n = 0 if archivo == "404.html" or re.fullmatch(r"google[0-9a-f]+\.html", archivo) else 1
            if texto.count('<script src="/analitica-orillas-v1.js" defer></script>') != n or "static.getclicky.com/js" in texto:
                return False
    return True

prueba("analítica: solo guarda local única en cada página y nota; 404 y archivo Google intactos",
       c == 0 and guarda_analitica_correcta(repo), s)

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

# --- Recursos y marca: el mismo verificador se ejecuta en cada build y en CI ---
marca_base = "/marca/orillas-v1/"
logo = marca_base + "orillas-blanco.svg"
css_marca = '<link rel="stylesheet" href="' + marca_base + 'marca.css">'
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
prueba("marca y recursos correctos en sitio, blog y 404", c == 0, s)
patron_marca = r'<a\b[^>]*class="brand"[^>]*>.*?</a>'
marca_html = re.search(patron_marca, leer_salida("index.html"), re.S).group(0)

# Borrar recursos reales de la copia de salida: no basta con que las referencias sean correctas.
for ruta, mensaje in [
    (logo, "imagen interna inexistente"),
    (marca_base + "marca.css", "recurso de marca inexistente"),
    ("/favicon.ico", "recurso de marca inexistente"),
    (marca_base + "favicon-32.png", "recurso de marca inexistente"),
    (marca_base + "favicon.svg", "recurso de marca inexistente"),
    ("/apple-touch-icon.png", "recurso de marca inexistente"),
]:
    p = os.path.join(salida, ruta.lstrip("/"))
    recurso = open(p, "rb").read()
    os.remove(p)
    c, s = verif(repo, f"{fecha1}T09:00")
    prueba(f"se detecta recurso de marca ausente: {ruta}",
           c != 0 and mensaje in s and ruta in s, s)
    open(p, "wb").write(recurso)

# Restaurar cada HTML después de verificar para aislar la causa de cada rechazo.
for nombre, archivo, transformar, mensaje in [
    ("portada con marca anterior", "index.html",
     lambda t: re.sub(patron_marca, '<a class="brand" href="/">Orillas</a>', t, count=1, flags=re.S), "marca debe ser"),
    ("logo sin nombre accesible", "index.html",
     lambda t: t.replace('alt="Orillas"', 'alt=""', 1), "marca debe ser"),
    ("logo oculto para lectores de pantalla", "index.html",
     lambda t: t.replace('alt="Orillas"', 'alt="Orillas" aria-hidden="true"', 1), "marca debe ser"),
    ("marca enlazada fuera del inicio", "index.html",
     lambda t: t.replace('<a class="brand" href="/">', '<a class="brand" href="/paquetes.html">', 1), "marca debe ser"),
    ("marca duplicada", "index.html",
     lambda t: t.replace(marca_html, marca_html + marca_html, 1), "marca debe ser"),
    ("marca fuera del encabezado", "index.html",
     lambda t: t.replace(marca_html, "", 1).replace("</body>", marca_html + "</body>", 1), "marca debe ser"),
    ("logo con src ambiguo", "index.html",
     lambda t: t.replace('src="' + logo + '"', 'src="/viejo.svg" src="' + logo + '"', 1), "atributos duplicados"),
    ("CSS de marca sin referencia", "index.html",
     lambda t: t.replace(css_marca, "", 1), "CSS de marca"),
    ("favicon sin referencia", "index.html",
     lambda t: re.sub(r'<link rel="icon" type="image/svg\+xml"[^>]*>', "", t, count=1), "iconos de marca"),
    ("índice de blog con marca anterior", "blog/index.html",
     lambda t: re.sub(patron_marca, '<a class="brand" href="/">Orillas</a>', t, count=1, flags=re.S), "marca debe ser"),
    ("artículo con marca anterior", f"blog/{slug1}/index.html",
     lambda t: re.sub(patron_marca, '<a class="brand" href="/">Orillas</a>', t, count=1, flags=re.S), "marca debe ser"),
    ("404 con marca anterior", "404.html",
     lambda t: re.sub(patron_marca, '<a class="brand" href="/">Orillas</a>', t, count=1, flags=re.S), "marca debe ser"),
    ("imagen interna ausente", "index.html",
     lambda t: t.replace("</main>", '<img src="/falta.png" alt="Prueba"></main>', 1), "imagen interna inexistente"),
    ("imagen relativa ausente en artículo", f"blog/{slug1}/index.html",
     lambda t: t.replace("</main>", '<img src="../../falta.png?v=1#foto" alt="Prueba"></main>', 1), "imagen interna inexistente"),
    ("candidato srcset ausente", "index.html",
     lambda t: t.replace("</main>", '<img src="' + marca_base + 'favicon-32.png" srcset="/falta.png 2x" alt="Prueba"></main>', 1), "imagen interna inexistente"),
    ("imagen absoluta del propio dominio con puerto HTTPS", "index.html",
     lambda t: t.replace("</main>", '<img src="https://orillas.app:443/falta.png" alt="Prueba"></main>', 1), "imagen interna inexistente"),
    ("imagen absoluta del propio dominio con puerto HTTP", "index.html",
     lambda t: t.replace("</main>", '<img src="http://orillas.app:80/falta.png" alt="Prueba"></main>', 1), "imagen interna inexistente"),
    ("segundo candidato srcset ausente", "index.html",
     lambda t: t.replace("</main>", '<img src="' + marca_base + 'favicon-32.png" srcset="' + marca_base + 'favicon-32.png 1x, /falta.png 2x" alt="Prueba"></main>', 1), "imagen interna inexistente"),
    ("favicon adicional fuera de head", "index.html",
     lambda t: t.replace("</body>", '<link rel="icon" href="/favicon.ico"></body>', 1), "deben aparecer sólo en head"),
    ("CSS de marca adicional fuera de head", "index.html",
     lambda t: t.replace("</body>", css_marca + "</body>", 1), "deben aparecer sólo en head"),
    ("nombre anterior en identidad del sitio", "index.html",
     lambda t: t.replace('property="og:site_name" content="Orillas"',
                         'property="og:site_name" content="Entre' + ' Orillas"', 1), "nombre anterior de marca"),
    ("nombre anterior como segmento de título", "index.html",
     lambda t: re.sub(r"<title>.*?</title>", "<title>Entre" + " Orillas · Krabi</title>", t, count=1),
     "nombre anterior de marca en metadatos de identidad"),
    ("nombre anterior en href interno codificado", "index.html",
     lambda t: t.replace("</main>", '<a href="/marca/entre%2Dorillas-v1/falta.svg">Prueba</a></main>', 1),
     "nombre anterior de marca en referencia de ruta pública"),
    ("nombre anterior en src interno absoluto", "index.html",
     lambda t: t.replace("</main>", '<img src="https://orillas.app/entre' + '-orillas/falta.png" alt="Prueba"></main>', 1),
     "nombre anterior de marca en referencia de ruta pública"),
    ("nombre anterior en srcset relativo", f"blog/{slug1}/index.html",
     lambda t: t.replace("</main>", '<img src="' + marca_base + 'favicon-32.png" srcset="../../entre' + '-orillas/falta.png 2x" alt="Prueba"></main>', 1),
     "nombre anterior de marca en referencia de ruta pública"),
    ("source de picture ausente", "index.html",
     lambda t: t.replace("</main>", '<picture><source srcset="/falta.webp 480w"><img src="' + marca_base + 'favicon-32.png" alt="Prueba"></picture></main>', 1), "imagen interna inexistente"),
]:
    p = os.path.join(salida, archivo)
    original = leer_salida(archivo)
    cambiado = transformar(original)
    assert cambiado != original, nombre
    open(p, "w", encoding="utf-8").write(cambiado)
    c, s = verif(repo, f"{fecha1}T09:00")
    prueba(f"se detecta: {nombre}", c != 0 and archivo + ":" in s and mensaje in s, s)
    open(p, "w", encoding="utf-8").write(original)

# Rutas válidas absolutas/relativas, parámetros y fragmentos; fuentes remotas no requieren red.
p = os.path.join(salida, "blog", slug1, "index.html")
original = leer_salida(f"blog/{slug1}/index.html")
imagenes_validas = (
    '<img src="../../marca/orillas-v1/favicon-32.png?v=1#foto" '
    'srcset="/marca/orillas-v1/favicon-32.png 1x, ../../marca/orillas-v1/favicon-32.png 2x" alt="Prueba">'
    '<img src="https://orillas.app/marca/orillas-v1/favicon-32.png" alt="Prueba">'
    '<img src="https://orillas.app:443/marca/orillas-v1/favicon-32.png" alt="Prueba">'
    '<img src="http://orillas.app:80/marca/orillas-v1/favicon-32.png" alt="Prueba">'
    '<img src="https://no-consultar.invalid/foto.png" alt="Prueba remota">'
    '<img src="data:image/png;base64,aGVsbG8=" srcset="data:image/png;base64,aGVsbG8= 1x, '
    '../../marca/orillas-v1/favicon-32.png 2x" alt="Prueba inline">'
)
open(p, "w", encoding="utf-8").write(original.replace("</main>", imagenes_validas + "</main>", 1))
c, s = verif(repo, f"{fecha1}T09:00")
prueba("imágenes locales relativas/absolutas y srcset válidos; externas sin consultar red", c == 0, s)
open(p, "w", encoding="utf-8").write(original)

# Los nombres internos y textos accesibles del arte publicable también dicen sólo Orillas.
for ruta, antes, despues in [
    (marca_base + "favicon.svg", "<title>Orillas</title>", "<title>Entre" + " orillas</title>"),
    (marca_base + "marca.css", "/*", "/* entre" + "-orillas "),
]:
    p = os.path.join(salida, ruta.lstrip("/"))
    original = open(p, encoding="utf-8").read()
    assert antes in original, ruta
    open(p, "w", encoding="utf-8").write(original.replace(antes, despues, 1))
    c, s = verif(repo, f"{fecha1}T09:00")
    prueba(f"se detecta nombre anterior en recurso textual: {ruta}",
           c != 0 and "nombre anterior de marca en contenido público" in s, s)
    open(p, "w", encoding="utf-8").write(original)
ruta_antigua = os.path.join(salida, "marca", "entre" + "-orillas-v1", "reserva.txt")
os.makedirs(os.path.dirname(ruta_antigua))
open(ruta_antigua, "w", encoding="utf-8").write("Recurso de prueba")
c, s = verif(repo, f"{fecha1}T09:00")
prueba("se detecta nombre anterior en ruta de archivo publicable",
       c != 0 and "nombre anterior de marca en ruta pública" in s, s)
shutil.rmtree(os.path.dirname(ruta_antigua))

# Una frase descriptiva puede aparecer en el cuerpo, fotos y metadatos editoriales.
p = os.path.join(salida, "blog", slug1, "index.html")
original = leer_salida(f"blog/{slug1}/index.html")
frase_editorial = "Cruzar entre" + " orillas es parte del recorrido."
datos_editoriales = []


def cambiar_editorial(valor):
    if isinstance(valor, dict):
        if valor.get("@type") in ("BlogPosting", "Article"):
            valor["headline"] = frase_editorial
            valor["description"] = frase_editorial
            datos_editoriales.append(True)
        for hijo in valor.values():
            cambiar_editorial(hijo)
    elif isinstance(valor, list):
        for hijo in valor:
            cambiar_editorial(hijo)


def json_editorial(m):
    valor = json.loads(m.group(1))
    cambiar_editorial(valor)
    return '<script type="application/ld+json">' + json.dumps(valor, ensure_ascii=False) + "</script>"


editorial, metas_cambiadas = re.subn(
    r'(<meta (?:name="description"|property="og:(?:title|description)") content=")[^"]*(">)',
    lambda m: m.group(1) + frase_editorial + m.group(2), original)
assert metas_cambiadas == 3
editorial = re.sub(r"<title>.*?</title>", "<title>" + frase_editorial + " · Orillas</title>", editorial, count=1)
editorial = re.sub(r'<script type="application/ld\+json">(.*?)</script>', json_editorial, editorial, flags=re.S)
assert datos_editoriales
editorial = editorial.replace("</article>",
    "<p>" + frase_editorial + "</p>" +
    '<img src="' + marca_base + 'favicon-32.png" alt="' + frase_editorial + '" title="' + frase_editorial + '">' +
    '<a href="https://fuente.example/cruzar-entre' + '-orillas">Fuente editorial</a></article>', 1)
open(p, "w", encoding="utf-8").write(editorial)
c, s = verif(repo, f"{fecha1}T09:00")
prueba("frase editorial permitida en cuerpo, foto, título, descripción y JSON-LD del artículo", c == 0, s)
open(p, "w", encoding="utf-8").write(original)

# La identidad del editor en JSON-LD sí debe seguir siendo Orillas.
editores_cambiados = []


def cambiar_editor(valor):
    if isinstance(valor, dict):
        if isinstance(valor.get("publisher"), dict):
            valor["publisher"]["name"] = "Entre" + " Orillas"
            editores_cambiados.append(True)
        for hijo in valor.values():
            cambiar_editor(hijo)
    elif isinstance(valor, list):
        for hijo in valor:
            cambiar_editor(hijo)


def json_editor_anterior(m):
    valor = json.loads(m.group(1))
    cambiar_editor(valor)
    return '<script type="application/ld+json">' + json.dumps(valor, ensure_ascii=False) + "</script>"


editor_anterior = re.sub(r'<script type="application/ld\+json">(.*?)</script>', json_editor_anterior, original, flags=re.S)
assert editores_cambiados
open(p, "w", encoding="utf-8").write(editor_anterior)
c, s = verif(repo, f"{fecha1}T09:00")
prueba("se detecta nombre anterior en publisher JSON-LD",
       c != 0 and "nombre anterior de marca en metadatos de identidad" in s, s)
open(p, "w", encoding="utf-8").write(original)

# El archivo HTML de Google no es una página del sitio ni necesita la marca.
google = os.path.join(salida, "google0123456789abcdef.html")
open(google, "w", encoding="utf-8").write("google-site-verification: google0123456789abcdef.html")
c, s = verif(repo, f"{fecha1}T09:00")
prueba("HTML de verificación Google queda exceptuado de marca y recursos", c == 0, s)
os.remove(google)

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
