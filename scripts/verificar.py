#!/usr/bin/env python3
"""Controles antes de publicar. Si algo falla, no se publica nada.
Uso: verificar.py CARPETA_PUBLIC PIE.html PIE-EN.html --notas blog/notas --ahora AAAA-MM-DDTHH:MM [--ensayo]
Además, sin --ensayo: ninguna nota cuya hora de salida (su fecha a las 09:00 de Argentina) sea
posterior a --ahora puede aparecer en la salida (ni su página, ni el sitemap, ni el feed), y ninguna
nota publicada puede tener datePublished posterior a --ahora. Es un control independiente del
armador: si el armador se equivoca, esto frena la publicación.
El pie tiene que ser exactamente el pie único: pie.html en las páginas en español y
pie-en.html en las páginas en inglés (lang="en", hoy solo Partners). Los dos pies tienen que
tener la misma estructura, los mismos estilos y los mismos enlaces en el mismo orden."""
import datetime, json, os, re, sys, xml.dom.minidom
from html.parser import HTMLParser
from html import unescape
from urllib.parse import unquote, urljoin, urlsplit

TZ = datetime.timezone(datetime.timedelta(hours=-3))
args = sys.argv[1:]
pub, pie_ruta, pie_en_ruta = args[0], args[1], args[2]
ensayo = "--ensayo" in args
if "--ahora" not in args or "--notas" not in args:
    sys.exit("NO SE PUBLICA: faltan --notas y --ahora")
ahora = datetime.datetime.strptime(args[args.index("--ahora") + 1], "%Y-%m-%dT%H:%M").replace(tzinfo=TZ)
carpeta_notas = args[args.index("--notas") + 1]
pie = open(pie_ruta, encoding="utf-8").read().strip()
pie_en = open(pie_en_ruta, encoding="utf-8").read().strip()
errores = []
calendario = []
for archivo in sorted(os.listdir(carpeta_notas)):
    if not archivo.endswith(".md"):
        continue
    cab = open(os.path.join(carpeta_notas, archivo), encoding="utf-8").read().split("\n---\n", 1)[0]
    fecha = re.search(r"^fecha:\s*(\d{4}-\d{2}-\d{2})\s*$", cab, re.M)
    slug = re.search(r"^slug:\s*(\S+)\s*$", cab, re.M)
    if not fecha or not slug:
        errores.append(f"{archivo}: falta fecha o slug")
        continue
    sale = datetime.datetime.combine(datetime.date.fromisoformat(fecha.group(1)), datetime.time(9, 0), TZ)
    calendario.append((fecha.group(1), slug.group(1), sale, "PENDIENTE" not in cab))
# Derivado de las notas y el reloj, no de lo que haya generado el armador.
hay_blog = any(ensayo or (sale <= ahora and completa) for _, _, sale, completa in calendario)

def esqueleto(html):
    """Etiquetas, clases y enlaces del pie, sin el texto (que cambia por idioma)."""
    return re.findall(r'<(/?[a-z]+)((?:\s+(?:class|href)="[^"]*")*)[^>]*>', html)

if esqueleto(pie) != esqueleto(pie_en):
    errores.append("pie.html y pie-en.html no tienen la misma estructura, estilos y enlaces")

if hay_blog:
    ancla = '<a href="/partners.html">Partners</a>'
    if pie.count(ancla) != 1 or pie_en.count(ancla) != 1:
        errores.append("los pies base no tienen un único enlace a Partners")
    pie = pie.replace(ancla, ancla + ' · <a href="/blog/">Blog</a>', 1)
    pie_en = pie_en.replace(ancla, ancla + ' · <a href="/blog/">Blog (Spanish)</a>', 1)

def archivo_de(href):
    ruta = href.split("#")[0].split("?")[0]
    if not ruta or ruta == "/":
        return os.path.join(pub, "index.html")
    p = os.path.join(pub, ruta.lstrip("/"))
    if ruta.endswith("/") or os.path.isdir(p):
        return os.path.join(p, "index.html")
    if os.path.isfile(p):
        return p
    # Resolver sólo HTML reales; 404.html nunca vuelve válido un enlace roto.
    if not os.path.splitext(ruta)[1] and os.path.isfile(p + ".html"):
        return p + ".html"
    return p


class Metadatos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.en_head = False
        self.canonicas, self.og_urls, self.robots = [], [], []
        self.duplicados = []

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self.en_head = True
        if not self.en_head:
            return
        if tag in ("link", "meta"):
            nombres = [k for k, _ in attrs]
            if len(nombres) != len(set(nombres)):
                self.duplicados.append(tag)
        a = dict(attrs)
        if tag == "link" and "canonical" in (a.get("rel") or "").lower().split():
            self.canonicas.append(a.get("href"))
        if tag == "meta" and (a.get("property") or "").lower() == "og:url":
            self.og_urls.append(a.get("content"))
        if tag == "meta" and (a.get("name") or "").lower() == "robots":
            self.robots.append((a.get("content") or "").lower())

    def handle_endtag(self, tag):
        if tag == "head":
            self.en_head = False



MARCA = "/marca/orillas-v1/"
LOGO = MARCA + "orillas-blanco.svg"
CSS_MARCA = MARCA + "marca.css"
ICONOS = ["/favicon.ico", MARCA + "favicon-32.png", MARCA + "favicon.svg"]
ICONO_IOS = "/apple-touch-icon.png"


def urls_srcset(valor):
    """Separar candidatos sin partir las comas que forman parte de una URL data:."""
    resto = valor
    while resto:
        resto = resto.lstrip(" \t\r\n\f,")
        if not resto:
            return
        m = re.match(r"\S+", resto)
        url = m.group(0)
        resto = resto[len(url):]
        if url.endswith(","):
            url = url.rstrip(",")
        else:
            # Lo que sigue a la URL son descriptores (480w, 2x), hasta la próxima coma.
            coma = resto.find(",")
            resto = resto[coma + 1:] if coma >= 0 else ""
        if url:
            yield url


def recurso_interno(ref, pagina):
    """Resolver recursos contra la URL de la página, sólo en disco y sin consultar la red."""
    if not ref or not ref.strip():
        return ""
    try:
        url = urlsplit(urljoin("https://orillas.app/" + pagina.replace(os.sep, "/"), ref.strip()))
        propio = (url.scheme in ("http", "https") and url.hostname == "orillas.app" and
                  url.port in (None, 443 if url.scheme == "https" else 80))
    except ValueError:
        return ""
    if not propio:
        return None  # Imágenes externas o data: quedan fuera de esta comprobación local.
    ruta = os.path.realpath(os.path.join(pub, unquote(url.path).lstrip("/")))
    raiz = os.path.realpath(pub)
    if os.path.commonpath([raiz, ruta]) != raiz:
        return ""
    return ruta


class RecursosMarca(HTMLParser):
    def __init__(self):
        super().__init__()
        self.en_head = False
        self.cabeceras, self.picture = [], 0
        self.enlaces, self.imagenes, self.marcas, self.ambiguos = [], [], [], []
        self.marca = None
        self.identidades, self.titulos, self.datos_ld, self.rutas = [], [], [], []
        self.titulo, self.json_ld = None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "head":
            self.en_head = True
        if tag == "title" and self.en_head:
            self.titulo = []
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self.json_ld = []
        if tag == "meta" and self.en_head:
            campo = (a.get("property") or a.get("name") or "").lower()
            if campo in ("og:site_name", "application-name", "apple-mobile-web-app-title"):
                self.identidades.append(a.get("content") or "")
        self.rutas.extend(a[k] for k in ("href", "src") if a.get(k))
        if tag == "header":
            self.cabeceras.append("nav" in (a.get("class") or "").split())
        if tag == "picture":
            self.picture += 1
        es_marca = tag == "a" and "brand" in (a.get("class") or "").split()
        if tag in ("img", "source", "link") or es_marca:
            nombres = [k for k, _ in attrs]
            if len(nombres) != len(set(nombres)):
                self.ambiguos.append(tag)
        if tag == "link":
            self.enlaces.append((self.en_head, a))
        if es_marca:
            self.marca = {"atributos": a, "en_nav": any(self.cabeceras), "imagenes": [], "texto": []}
            self.marcas.append(self.marca)
        if tag == "img":
            if "src" in a:
                self.imagenes.append(a.get("src"))
            if self.marca is not None:
                self.marca["imagenes"].append(a)
        if tag == "img" or (tag == "source" and self.picture):
            candidatos = list(urls_srcset(a.get("srcset") or ""))
            self.imagenes.extend(candidatos)
            self.rutas.extend(candidatos)

    def handle_data(self, texto):
        if self.titulo is not None:
            self.titulo.append(texto)
        if self.json_ld is not None:
            self.json_ld.append(texto)
        if self.marca is not None and texto.strip():
            self.marca["texto"].append(texto.strip())

    def handle_endtag(self, tag):
        if tag == "title" and self.titulo is not None:
            self.titulos.append("".join(self.titulo))
            self.titulo = None
        if tag == "script" and self.json_ld is not None:
            self.datos_ld.append("".join(self.json_ld))
            self.json_ld = None
        if tag == "head":
            self.en_head = False
        if tag == "header" and self.cabeceras:
            self.cabeceras.pop()
        if tag == "picture":
            self.picture = max(0, self.picture - 1)
        if tag == "a":
            self.marca = None


def nombres_de_identidad_json(valor):
    """Identidad del sitio/editor, sin inspeccionar titulares o descripciones del artículo."""
    nombres = []
    if isinstance(valor, dict):
        tipos = valor.get("@type", [])
        if isinstance(tipos, str):
            tipos = [tipos]
        if any(t in ("Organization", "WebSite") for t in tipos) and isinstance(valor.get("name"), str):
            nombres.append(valor["name"])
        editor = valor.get("publisher")
        if isinstance(editor, str):
            nombres.append(editor)
        elif isinstance(editor, dict) and isinstance(editor.get("name"), str):
            nombres.append(editor["name"])
        for hijo in valor.values():
            nombres.extend(nombres_de_identidad_json(hijo))
    elif isinstance(valor, list):
        for hijo in valor:
            nombres.extend(nombres_de_identidad_json(hijo))
    return nombres


def verificar_recursos_y_marca(texto, nombre):
    datos = RecursosMarca()
    datos.feed(texto)
    if datos.ambiguos:
        errores.append(f"{nombre}: recursos o marca con atributos duplicados")
    identidades = list(datos.identidades)
    for bloque in datos.datos_ld:
        try:
            identidades.extend(nombres_de_identidad_json(json.loads(bloque)))
        except (ValueError, TypeError):
            pass  # El control de datos estructurados informa el JSON inválido más abajo.
    # Un título editorial puede decir "cruzar entre" + " orillas"; sólo un segmento
    # que sea exactamente el nombre descartado representa la identidad de la marca.
    titulo_anterior = any(
        re.fullmatch(r"entre(?:\s+|-)orillas", unescape(parte).strip(), re.I)
        for titulo in datos.titulos for parte in re.split(r"[·|–—]", titulo))
    if titulo_anterior or any(contiene_nombre_anterior(x) for x in identidades):
        errores.append(f"{nombre}: nombre anterior de marca en metadatos de identidad")
    for ref in datos.rutas:
        archivo = recurso_interno(ref, nombre)
        if archivo and contiene_nombre_anterior(os.path.relpath(archivo, pub)):
            errores.append(f"{nombre}: nombre anterior de marca en referencia de ruta pública")
    for ref in datos.imagenes:
        archivo = recurso_interno(ref, nombre)
        if archivo is not None and (not archivo or not os.path.isfile(archivo)):
            errores.append(f"{nombre}: imagen interna inexistente {ref!r}")

    def visible(a):
        return ("hidden" not in a and (a.get("aria-hidden") or "").lower() != "true" and
                (a.get("role") or "").lower() not in ("none", "presentation"))

    marca_ok = len(datos.marcas) == 1
    if marca_ok:
        marca = datos.marcas[0]
        a = marca["atributos"]
        marca_ok = (marca["en_nav"] and a.get("href") == "/" and visible(a) and
                    a.get("aria-label", "Orillas") == "Orillas" and
                    not marca["texto"] and len(marca["imagenes"]) == 1)
        if marca_ok:
            img = marca["imagenes"][0]
            marca_ok = (img.get("src") == LOGO and img.get("alt") == "Orillas" and visible(img) and
                        img.get("aria-label", "Orillas") == "Orillas")
    if not marca_ok:
        errores.append(f"{nombre}: marca debe ser un único logo accesible Orillas en el encabezado, enlazado a /")

    def hrefs(rel):
        return [a.get("href") for en_head, a in datos.enlaces
                if en_head and rel in (a.get("rel") or "").lower().split()]

    for en_head, a in datos.enlaces:
        rel = (a.get("rel") or "").lower().split()
        if not en_head and ("icon" in rel or "apple-touch-icon" in rel or
                            ("stylesheet" in rel and a.get("href") == CSS_MARCA)):
            errores.append(f"{nombre}: iconos y CSS de marca deben aparecer sólo en head")
    if hrefs("stylesheet").count(CSS_MARCA) != 1:
        errores.append(f"{nombre}: falta CSS de marca único en head")
    if hrefs("icon") != ICONOS or hrefs("apple-touch-icon") != [ICONO_IOS]:
        errores.append(f"{nombre}: iconos de marca incorrectos, ausentes o duplicados en head")
    for ref in [CSS_MARCA] + ICONOS + [ICONO_IOS]:
        archivo = recurso_interno(ref, nombre)
        if not archivo or not os.path.isfile(archivo):
            errores.append(f"{nombre}: recurso de marca inexistente {ref}")


def contiene_nombre_anterior(texto):
    # También evita referencias antiguas en rutas y nombres accesibles de SVG.
    return re.search(r"entre(?:\s+|-)orillas", unescape(texto), re.I) is not None


def url_canonica(nombre):
    if nombre == "index.html":
        return "https://orillas.app/"
    if nombre.endswith("/index.html"):
        return "https://orillas.app/" + nombre[:-len("index.html")]
    return "https://orillas.app/" + nombre[:-len(".html")]


if not os.path.isfile(os.path.join(pub, "404.html")):
    errores.append("falta 404.html en la raíz de la salida")
urls_esperadas = set()
paginas = []
for raiz, _, archivos in os.walk(pub):
    for a in archivos:
        ruta = os.path.join(raiz, a)
        relativa = os.path.relpath(ruta, pub).replace(os.sep, "/")
        if contiene_nombre_anterior(relativa):
            errores.append(f"{relativa}: nombre anterior de marca en ruta pública")
        # El cuerpo y los metadatos editoriales no son nombres de marca.
        # HTML se analiza por contexto en verificar_recursos_y_marca.
        if (relativa.startswith("marca/") and
                os.path.splitext(a)[1].lower() in (".svg", ".css", ".txt", ".json")):
            contenido = open(ruta, encoding="utf-8", errors="replace").read()
            if contiene_nombre_anterior(contenido):
                errores.append(f"{relativa}: nombre anterior de marca en contenido público")
        if a.endswith(".html") and not re.fullmatch(r"google[0-9a-f]+\.html", a):  # archivo de Search Console
            paginas.append(ruta)

for p in sorted(paginas):
    nombre = os.path.relpath(p, pub)
    s = open(p, encoding="utf-8").read()
    verificar_recursos_y_marca(s, nombre)
    metas = Metadatos()
    metas.feed(s)
    if metas.duplicados:
        errores.append(f"{nombre}: metadatos con atributos duplicados")
    if nombre == "404.html":
        if len(metas.robots) != 1 or set(re.split(r"[\s,]+", metas.robots[0])) != {"noindex", "follow"}:
            errores.append("404.html: debe tener robots noindex,follow")
        if metas.canonicas or metas.og_urls:
            errores.append("404.html: no debe declarar canonical ni og:url")
    else:
        esperada = url_canonica(nombre)
        urls_esperadas.add(esperada)
        if metas.canonicas != [esperada]:
            errores.append(f"{nombre}: canonical debe ser única y apuntar a {esperada}")
        if metas.og_urls != [esperada]:
            errores.append(f"{nombre}: og:url debe ser única y apuntar a {esperada}")
    # 1. mismo pie en todas las páginas
    m = re.search(r'<footer class="foot">.*?</footer>', s, re.S)
    en_ingles = re.search(r'<html[^>]*lang="en"', s) is not None
    esperado = pie_en if en_ingles else pie
    if not m:
        errores.append(f"{nombre}: no tiene pie")
    elif m.group(0).strip() != esperado:
        errores.append(f"{nombre}: el pie es distinto al pie único ({'pie-en.html' if en_ingles else 'pie.html'})")
    if m and len(re.findall(r'href="[^"]+"', m.group(0))) != (13 if hay_blog else 12):
        errores.append(f"{nombre}: el pie debe tener {13 if hay_blog else 12} enlaces")
    # El menú español enlaza el blog solo cuando hay alguna nota elegible.
    menu = re.search(r'<header class="nav(?: blog-disponible)?">.*?</header>', s, re.S)
    enlaces_blog = re.findall(r'<a\b[^>]*href="/blog/"[^>]*>(.*?)</a>', menu.group(0), re.S) if menu else []
    esperado_menu = ["Blog"] if hay_blog and not en_ingles else []
    if not menu or enlaces_blog != esperado_menu:
        errores.append(f"{nombre}: menú Blog incorrecto (esperado {len(esperado_menu)})")
    if esperado_menu and ('class="nav blog-disponible"' not in menu.group(0) or
                          s.count('<style id="orillas-blog-nav">') != 1):
        errores.append(f"{nombre}: menú Blog sin ajuste móvil único")
    # 2. enlaces internos que existan
    for href in re.findall(r'href="(/[^"]*)"', s):
        if href.startswith("//"):
            continue
        if not os.path.isfile(archivo_de(href)):
            errores.append(f"{nombre}: enlace roto {href}")
    # 3. datos estructurados válidos
    for bloque in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
        try:
            json.loads(bloque)
        except Exception as ex:
            errores.append(f"{nombre}: datos estructurados inválidos ({ex})")
    # 4. notas del blog: descripción, canónica y texto alternativo de la foto
    if nombre.startswith("blog/") and nombre.count("/") == 2 and "BlogPosting" in s:
        if 'name="description"' not in s: errores.append(f"{nombre}: falta descripción")
        if 'rel="canonical"' not in s: errores.append(f"{nombre}: falta dirección canónica")
        for alt in re.findall(r'<img class="bimg"[^>]*alt="([^"]*)"', s):
            if len(alt) < 10: errores.append(f"{nombre}: texto alternativo de la foto demasiado corto")
        if "Borrador:" in s and not ensayo: errores.append(f"{nombre}: es un borrador")
        if not ensayo:
            for fp in re.findall(r'"datePublished":\s*"([^"]+)"', s):
                if datetime.datetime.fromisoformat(fp) > ahora:
                    errores.append(f"{nombre}: datePublished {fp} es posterior a ahora ({ahora:%Y-%m-%d %H:%M})")

# 5. sitemap y feed bien formados, y cada dirección del sitemap existe
for f in ("sitemap.xml",) + (("blog/feed.xml",) if os.path.exists(os.path.join(pub, "blog/feed.xml")) else ()):
    try:
        doc = xml.dom.minidom.parse(os.path.join(pub, f))
    except Exception as ex:
        errores.append(f"{f}: no se puede leer ({ex})"); continue
    if f == "sitemap.xml":
        urls = ["".join(n.data for n in loc.childNodes if n.nodeType == n.TEXT_NODE).strip()
                for loc in doc.getElementsByTagName("loc")]
        if len(urls) != len(set(urls)):
            errores.append("sitemap.xml: hay URLs duplicadas")
        if set(urls) != urls_esperadas:
            errores.append("sitemap.xml: debe contener exactamente las URLs canónicas de las páginas indexables (sin 404 ni archivo de Google)")
        for url in urls:
            if not url.startswith("https://orillas.app/"):
                errores.append(f"sitemap.xml: URL fuera del dominio {url}")
                continue
            ruta = url[len("https://orillas.app"):]
            if not os.path.isfile(archivo_de(ruta)):
                errores.append(f"sitemap.xml: {ruta} no existe")
    else:
        for link in doc.getElementsByTagName("link"):
            url = "".join(n.data for n in link.childNodes if n.nodeType == n.TEXT_NODE).strip()
            if url.rstrip("/") in ("https://orillas.app/404", "https://orillas.app/404.html"):
                errores.append("blog/feed.xml: no debe incluir la página 404")

# 6. hora de salida: ninguna nota futura en la salida (control independiente del armador)
futuras = 0
if not ensayo:
    textos = {}
    for f in ("sitemap.xml", "blog/feed.xml"):
        ruta = os.path.join(pub, f)
        textos[f] = open(ruta, encoding="utf-8").read() if os.path.exists(ruta) else ""
    for fecha, s_, sale, _ in calendario:
        if sale <= ahora:
            continue
        futuras += 1
        if os.path.exists(os.path.join(pub, "blog", s_)):
            errores.append(f"blog/{s_}/: la nota sale el {fecha} a las 09:00 y ya está en la salida")
        for f, t in textos.items():
            if f"/blog/{s_}/" in t:
                errores.append(f"{f}: menciona blog/{s_}/ antes de su hora de salida")

if errores:
    print("NO SE PUBLICA. Problemas encontrados:")
    for e in errores:
        print("  -", e)
    sys.exit(1)
if ensayo:
    print(f"OK (ensayo, no se publica): {len(paginas)} páginas revisadas, mismo pie en todas, sin enlaces rotos.")
else:
    print(f"OK: {len(paginas)} páginas revisadas, mismo pie en todas, sin enlaces rotos; "
          f"{futuras} notas todavía no salen (ahora {ahora:%Y-%m-%d %H:%M} Argentina).")
