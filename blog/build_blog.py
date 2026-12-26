#!/usr/bin/env python3
"""Genera el blog de Orillas como HTML estático.

Uso:
  python3 build_blog.py SALIDA [--ahora AAAA-MM-DDTHH:MM] [--borradores] [--fotos remoto|local] [--cache CARPETA]
                        [--pie ARCHIVO] [--nav ARCHIVO] [--estilos /styles-vX.css]

- Lee las notas de ./notas/*.md (encabezado "clave: valor", línea "---", cuerpo).
- Publica solo las notas cuya fecha ya llegó a las 09:00 de Argentina (UTC-3) y con foto completa:
  una nota con fecha 2027-01-05 sale recién desde el 05/01/2027 a las 09:00. Antes de esa hora,
  ni un push ni una ejecución manual la incluyen. --ahora fija el momento (solo para ensayos locales;
  en producción scripts/armar.sh --produccion no lo acepta).
  Con --borradores incluye también las futuras y las incompletas (para revisar).
- Usa el mismo menú y el mismo pie del sitio: el pie sale de sitio/parciales/pie.html
  (el mismo archivo con el que se arma el sitio), así es idéntico en todas las secciones.
- Escribe SALIDA/blog/..., SALIDA/sitemap.xml (sitio + blog) y SALIDA/blog/feed.xml.
"""
import html, json, os, re, sys, datetime, unicodedata

BASE = "https://orillas.app"
AQUI = os.path.dirname(os.path.abspath(__file__))
ESTILOS = "/styles-v3.1.3.css"  # se reemplaza con --estilos (armar.sh lo toma del sitio)
ESTILOS_BLOG = "/blog/blog-v1.css"
ESTILO_NAV_BLOG = """<style id="orillas-blog-nav">
@media (max-width:600px){
.nav.blog-disponible{gap:5px}
.nav.blog-disponible .brand{flex-shrink:0}
.nav.blog-disponible nav{display:flex;align-items:center;flex-wrap:nowrap;gap:5px;white-space:nowrap}
.nav.blog-disponible nav a{margin-left:0;font-size:12.5px;line-height:1.5;display:inline-flex;align-items:center;min-height:44px;margin-block:calc((1.5em - 44px)/2)}
}
</style>"""
TZ = datetime.timezone(datetime.timedelta(hours=-3))
HORA_SALIDA = datetime.time(9, 0)


def sale(n):
    """Momento en que la nota puede publicarse: su fecha a las 09:00 de Argentina."""
    return datetime.datetime.combine(n["fecha_d"], HORA_SALIDA, TZ)


def leer_ahora(texto):
    """AAAA-MM-DDTHH:MM en hora de Argentina."""
    return datetime.datetime.strptime(texto, "%Y-%m-%dT%H:%M").replace(tzinfo=TZ)
REVISOR = "Juan Ignacio Amodeo"  # firma de cada nota: «Orillas, revisado por Juan Ignacio Amodeo»

DESTINOS = {
    "Krabi": {"slug": "krabi", "cta": ("Ver paquetes para Krabi", "/paquetes.html"),
              "cta_txt": "En Orillas armamos viajes privados a Krabi para grupos de 4 a 6, con operadores con licencia y un anfitrión que habla español."},
    "Phuket": {"slug": "phuket", "cta": ("Anotarme en la lista de espera", "/phuket.html"),
               "cta_txt": "Estamos preparando viajes a Phuket con el mismo modelo que Krabi."},
    "Koh Samui": {"slug": "koh-samui", "cta": ("Anotarme en la lista de espera", "/koh-samui.html"),
                  "cta_txt": "Estamos preparando viajes a Koh Samui con el mismo modelo que Krabi."},
    "Chiang Mai": {"slug": "chiang-mai", "cta": ("Anotarme en la lista de espera", "/chiang-mai.html"),
                   "cta_txt": "Estamos preparando viajes a Chiang Mai con el mismo modelo que Krabi."},
    "Bangkok": {"slug": "bangkok", "cta": ("Anotarme en la lista de espera", "/bangkok.html"),
                "cta_txt": "Estamos preparando viajes a Bangkok con el mismo modelo que Krabi."},
}
PAGINAS_SITIO = ["/", "/paquetes.html", "/partners.html", "/phuket.html", "/koh-samui.html",
                 "/chiang-mai.html", "/bangkok.html", "/creditos.html", "/privacidad.html"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]

e = lambda s: html.escape(s, quote=True)


def fecha_larga(d):
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def leer_nota(ruta):
    txt = open(ruta, encoding="utf-8").read()
    cab, cuerpo = txt.split("\n---\n", 1)
    meta = {"fuentes": []}
    for linea in cab.strip().splitlines():
        k, v = linea.split(":", 1)
        k, v = k.strip(), v.strip()
        if k == "fuente":
            nombre, url = [x.strip() for x in v.split("|", 1)]
            meta["fuentes"].append((nombre, url))
        else:
            meta[k] = v
    meta["fecha_d"] = datetime.date.fromisoformat(meta["fecha"])
    meta["verificado_d"] = datetime.date.fromisoformat(meta["verificado"])
    meta["cuerpo"] = cuerpo.strip()
    meta["completa"] = "PENDIENTE" not in cab
    meta["palabras"] = len(re.findall(r"\w+", cuerpo))
    return meta


def inline(t):
    t = e(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[(.+?)\]\((/[^)\s]*|https://[^)\s]+)\)", r'<a href="\2">\1</a>', t)
    return t


def md(cuerpo):
    out, lista = [], False
    for bloque in re.split(r"\n\s*\n", cuerpo):
        lineas = bloque.strip().splitlines()
        if not lineas:
            continue
        if lineas[0].startswith("## "):
            out.append(f"<h2>{inline(lineas[0][3:])}</h2>")
            lineas = lineas[1:]
            if not lineas:
                continue
        if all(l.startswith("- ") for l in lineas):
            out.append("<ul>" + "".join(f"<li>{inline(l[2:])}</li>" for l in lineas) + "</ul>")
        else:
            out.append(f"<p>{inline(' '.join(lineas))}</p>")
    return "\n".join(out)


def foto(url, w, h=None):
    q = f"?auto=format&fit=crop&w={w}&q=70"
    if h:
        q += f"&h={h}"
    return url + q


ANCHOS = (800, 1200, 1600)
RECORTES = {"16x9": (1200, 675), "4x3": (1200, 900), "1x1": (1200, 1200), "og": (1200, 630), "card": (640, 400)}


def _recortar(img, w, h):
    from PIL import Image
    r = max(w / img.width, h / img.height)
    im = img.resize((max(w, round(img.width * r)), max(h, round(img.height * r))), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def preparar_fotos(n, salida, modo, cache):
    """Devuelve las direcciones de la foto de una nota.
    modo "remoto": usa la foto desde su origen (Unsplash con recortes por parámetros).
    modo "local": baja la original una vez a la carpeta cache, la achica y la guarda en /blog/img/
    (más rápido para Google y sin depender del otro sitio)."""
    url = n["foto"]
    if modo == "remoto":
        if "images.unsplash.com" in url:
            return {"src": foto(url, 1600), "srcset": ", ".join(f"{foto(url, w)} {w}w" for w in (800, 1200, 1600, 2000)),
                    "w": 1600, "h": 1067, "card": foto(url, 640, 400), "og": foto(url, 1200, 630),
                    "ld": [foto(url, 1600, 900), foto(url, 1200, 900), foto(url, 1200, 1200)]}
        return {"src": url, "srcset": "", "w": 1600, "h": 1200, "card": url, "og": url, "ld": [url]}
    import hashlib, urllib.request
    from PIL import Image
    os.makedirs(cache, exist_ok=True)
    orig = os.path.join(cache, hashlib.sha1(url.encode()).hexdigest()[:16] + ".jpg")
    if not os.path.exists(orig):
        bajar = url + ("?w=2400&q=85&fm=jpg" if "images.unsplash.com" in url else "")
        req = urllib.request.Request(bajar, headers={"User-Agent": "OrillasBlog/1.0 (+https://orillas.app/blog/)"})
        with urllib.request.urlopen(req, timeout=60) as r, open(orig + ".tmp", "wb") as f:
            f.write(r.read())
        os.replace(orig + ".tmp", orig)
    img = Image.open(orig).convert("RGB")
    carpeta = os.path.join(salida, "blog", "img")
    os.makedirs(carpeta, exist_ok=True)
    base = f"/blog/img/{n['slug']}"
    srcset = []
    for w in ANCHOS:
        if w > img.width and w != ANCHOS[0]:
            continue
        h = round(img.height * min(w, img.width) / img.width)
        im = img.resize((min(w, img.width), h), Image.LANCZOS)
        im.save(os.path.join(carpeta, f"{n['slug']}-{w}.webp"), "WEBP", quality=72)
        srcset.append((f"{base}-{w}.webp", im.width, im.height))
    out = {}
    for k, (w, h) in RECORTES.items():
        ext = "webp" if k == "card" else "jpg"
        im = _recortar(img, w, h)
        destino = os.path.join(carpeta, f"{n['slug']}-{k}.{ext}")
        im.save(destino, "WEBP" if ext == "webp" else "JPEG", quality=72 if ext == "webp" else 80)
        out[k] = f"{BASE}{base}-{k}.{ext}" if k != "card" else f"{base}-{k}.{ext}"
    grande = srcset[-1]
    return {"src": grande[0], "srcset": ", ".join(f"{u} {w}w" for u, w, _ in srcset), "w": grande[1], "h": grande[2],
            "card": out["card"], "og": out["og"], "ld": [out["16x9"], out["4x3"], out["1x1"]]}


def head(titulo, desc, canon, imagen=None, extra="", tipo="article"):
    og_img = f'<meta property="og:image" content="{e(imagen)}">' if imagen else ""
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{BASE}{canon}">
<meta property="og:type" content="{e(tipo)}"><meta property="og:site_name" content="Orillas"><meta property="og:locale" content="es_AR">
<meta property="og:title" content="{e(titulo)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{BASE}{canon}">
{og_img}<meta name="twitter:card" content="summary_large_image">
<link rel="alternate" type="application/rss+xml" title="Blog de Orillas" href="/blog/feed.xml">
<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" type="image/png" sizes="32x32" href="/marca/orillas-v1/favicon-32.png">
<link rel="icon" type="image/svg+xml" sizes="any" href="/marca/orillas-v1/favicon.svg">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@600;800&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{ESTILOS}">
<link rel="stylesheet" href="/marca/orillas-v1/marca.css">
<link rel="stylesheet" href="{ESTILOS_BLOG}">
{ESTILO_NAV_BLOG}
{extra}</head>
<body>
"""


def cierre(nav, pie):
    return f"{pie}</body>\n</html>\n"


def tarjeta(n):
    img = (f'<img src="{e(n["img"]["card"])}" alt="{e(n["foto_alt"])}" width="640" height="400" loading="lazy">'
           if n["completa"] else '<div class="ph" aria-hidden="true"></div>')
    return (f'<a class="bcard" href="/blog/{n["slug"]}/">{img}<span class="bk">{e(n["destino"])} · {e(n["tipo"])}</span>'
            f'<span class="bt">{e(n["titulo"])}</span><span class="bd">{e(n["descripcion"])}</span>'
            f'<time datetime="{n["fecha"]}">{fecha_larga(n["fecha_d"])}</time></a>')


def pagina_nota(n, todas, nav, pie):
    canon = f"/blog/{n['slug']}/"
    d = DESTINOS[n["destino"]]
    minutos = max(1, round(n["palabras"] / 200))
    imgs = n["img"]["ld"] if n["completa"] else []
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "BlogPosting", "headline": n["titulo"], "description": n["descripcion"],
             "image": imgs, "datePublished": f"{n['fecha']}T09:00:00-03:00",
             "dateModified": f"{n.get('modificado', n['fecha'])}T09:00:00-03:00",
             "inLanguage": "es", "mainEntityOfPage": BASE + canon,
             "author": {"@type": "Organization", "name": "Orillas", "url": BASE + "/"},
             "editor": {"@type": "Person", "name": REVISOR, "url": BASE + "/partners.html"},
             "publisher": {"@type": "Organization", "name": "Orillas", "url": BASE + "/"},
             "about": {"@type": "Place", "name": n["destino"] + ", Tailandia"}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Orillas", "item": BASE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Blog", "item": BASE + "/blog/"},
                {"@type": "ListItem", "position": 3, "name": n["destino"], "item": f"{BASE}/blog/{d['slug']}/"},
                {"@type": "ListItem", "position": 4, "name": n["titulo"]}]},
        ]}
    extra = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    if n["completa"]:
        im = n["img"]
        if im["srcset"]:
            extra = (f'<link rel="preload" as="image" imagesrcset="{e(im["srcset"])}" imagesizes="100vw" fetchpriority="high">\n') + extra
        else:
            extra = (f'<link rel="preload" as="image" href="{e(im["src"])}" fetchpriority="high">\n') + extra
        srcset_attr = f' srcset="{e(im["srcset"])}" sizes="100vw"' if im["srcset"] else ""
        fondo = (f'<img class="bimg" src="{e(im["src"])}"{srcset_attr} '
                 f'alt="{e(n["foto_alt"])}" width="{im["w"]}" height="{im["h"]}" fetchpriority="high">')
        lic = n["foto_licencia"]
        if n.get("foto_licencia_url"):
            lic = f'<a href="{e(n["foto_licencia_url"])}">{e(n["foto_licencia"])}</a>'
        else:
            lic = e(lic)
        credito = (f'Foto: <a href="{e(n["foto_pagina"])}">{e(n["foto_autor"])}</a>, {lic}.')
    else:
        fondo = '<div class="bimg ph" aria-hidden="true"></div>'
        credito = "<strong>Borrador: falta la foto con licencia libre verificada. Esta nota no se publica hasta tenerla.</strong>"
    rel = [x for x in todas if x["destino"] == n["destino"] and x["slug"] != n["slug"]][:3]
    rel_html = ("<section class=\"brel\"><h2>Más sobre " + e(n["destino"]) + "</h2><div class=\"bgrid\">" +
                "".join(tarjeta(x) for x in rel) + "</div></section>") if rel else ""
    fuentes = "".join(f'<li><a href="{e(u)}">{e(t)}</a></li>' for t, u in n["fuentes"])
    return (head(f"{n['titulo']} · Orillas", n["descripcion"], canon,
                 n["img"]["og"] if n["completa"] else None, extra) + nav +
            f"""<header class="hero bhero">{fondo}<div class="shade" aria-hidden="true"></div>
<div class="wrap bhero-in">
<nav class="miga" aria-label="Ruta"><a href="/blog/">Blog</a> › <a href="/blog/{d['slug']}/">{e(n['destino'])}</a></nav>
<p class="eyebrow">{e(n['destino'])}, Tailandia · {e(n['tipo'])}</p>
<h1>{e(n['titulo'])}</h1>
<p class="lead">{e(n['descripcion'])}</p>
<p class="bmeta">Orillas, revisado por {e(REVISOR)} · <time datetime="{n['fecha']}">{fecha_larga(n['fecha_d'])}</time> · {minutos} min de lectura</p>
</div></header>
<main class="wrap barticle">
<article>
{md(n['cuerpo'])}
<aside class="bcta"><p>{e(d['cta_txt'])}</p><a class="cta" href="{d['cta'][1]}">{e(d['cta'][0])}</a></aside>
<section class="bfuentes"><h2>Fuentes y verificación</h2>
<p>Datos revisados el {fecha_larga(n['verificado_d'])} en estas fuentes:</p><ul>{fuentes}</ul>
<p class="small">Cómo hacemos estas notas: las redactamos con ayuda de inteligencia artificial a partir de las fuentes de arriba, y {REVISOR} revisa cada nota antes de publicarla. Si ves algo desactualizado, escribinos.</p>
<p class="small">{credito}</p></section>
</article>
{rel_html}
</main>
""" + cierre(nav, pie))


def pagina_lista(titulo, h1, intro, canon, notas, nav, pie, filtros=True):
    chips = ""
    if filtros:
        chips = '<p class="chips">' + "".join(
            f'<a href="/blog/{d["slug"]}/">{e(k)}</a>' for k, d in DESTINOS.items()
            if any(n["destino"] == k for n in notas)) + "</p>"
    tarjetas = "".join(tarjeta(n) for n in notas) or '<p class="muted">Muy pronto, la primera nota.</p>'
    # notas ya está filtrada por fecha: no usar imágenes de artículos futuros.
    imagen = next((n["img"]["og"] for n in notas if n["completa"]), None)
    return (head(titulo, intro, canon, imagen=imagen, tipo="website") + nav +
            f"""<main class="page wrap">
<p class="eyebrow dark">Blog de Orillas</p>
<h1>{e(h1)}</h1>
<p class="lead dark">{e(intro)}</p>
{chips}
<div class="bgrid">{tarjetas}</div>
</main>
""" + cierre(nav, pie))


def rss(notas):
    items = "".join(
        f"<item><title>{e(n['titulo'])}</title><link>{BASE}/blog/{n['slug']}/</link>"
        f"<guid>{BASE}/blog/{n['slug']}/</guid><description>{e(n['descripcion'])}</description>"
        f"<pubDate>{datetime.datetime.combine(n['fecha_d'], datetime.time(9), TZ).strftime('%a, %d %b %Y %H:%M:%S %z')}</pubDate></item>"
        for n in notas[:30])
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Blog de Orillas</title>'
            f"<link>{BASE}/blog/</link><description>Notas cortas para viajar a Tailandia en español.</description>"
            f"<language>es</language>{items}</channel></rss>\n")


def sitemap(notas, hoy):
    # Pages redirige los HTML a sus URLs sin extensión; el sitemap usa esos destinos.
    urls = [(BASE + (p[:-5] if p.endswith(".html") else p), None) for p in PAGINAS_SITIO]
    urls.append((BASE + "/blog/", notas[0]["fecha"] if notas else None))
    for k, d in DESTINOS.items():
        de = [n for n in notas if n["destino"] == k]
        if de:
            urls.append((f"{BASE}/blog/{d['slug']}/", de[0]["fecha"]))
    for n in notas:
        urls.append((f"{BASE}/blog/{n['slug']}/", n.get("modificado", n["fecha"])))
    cuerpo = "".join(f"<url><loc>{u}</loc>" + (f"<lastmod>{m}</lastmod>" if m else "") + "</url>" for u, m in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{cuerpo}</urlset>\n'


def escribir(ruta, txt):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    open(ruta, "w", encoding="utf-8").write(txt)


def pie_con_blog(pie, en_ingles=False):
    ancla = '<a href="/partners.html">Partners</a>'
    assert pie.count(ancla) == 1 and 'href="/blog/"' not in pie, "pie base inesperado"
    texto = "Blog (Spanish)" if en_ingles else "Blog"
    return pie.replace(ancla, ancla + f' · <a href="/blog/">{texto}</a>', 1)


def nav_con_blog(nav):
    assert nav.count("</nav>") == 1 and 'href="/blog/"' not in nav, "menú base inesperado"
    return nav.replace('class="nav"', 'class="nav blog-disponible"', 1).replace(
        "</nav>", '<a href="/blog/">Blog</a></nav>', 1)


def enlazar_blog_en_sitio(salida, pie, pie_en):
    """Solo modifica la copia de salida; no enlaza un blog todavía inexistente."""
    # La página de error comparte navegación, pero nunca entra al sitemap.
    for pagina in PAGINAS_SITIO + ["/404.html"]:
        ruta = os.path.join(salida, pagina.lstrip("/") or "index.html")
        texto = open(ruta, encoding="utf-8").read()
        en_ingles = re.search(r'<html[^>]*lang="en"', texto) is not None
        texto, cantidad = re.subn(r'<footer class="foot">.*?</footer>',
                                 lambda _: (pie_en if en_ingles else pie).strip(),
                                 texto, count=1, flags=re.S)
        assert cantidad == 1, f"{pagina}: falta el pie"
        if not en_ingles:
            texto, cantidad = re.subn(r'<header class="nav">.*?</header>',
                                     lambda m: nav_con_blog(m.group(0)),
                                     texto, count=1, flags=re.S)
            assert cantidad == 1, f"{pagina}: falta el menú"
            assert texto.count("</head>") == 1, f"{pagina}: cabecera inesperada"
            texto = texto.replace("</head>", ESTILO_NAV_BLOG + "\n</head>", 1)
        escribir(ruta, texto)


def main():
    args = sys.argv[1:]
    salida = args[0]
    if "--hoy" in args:
        sys.exit("--hoy ya no existe: usar --ahora AAAA-MM-DDTHH:MM (hora de Argentina)")
    ahora = datetime.datetime.now(TZ).replace(second=0, microsecond=0)
    if "--ahora" in args:
        ahora = leer_ahora(args[args.index("--ahora") + 1])
    hoy = ahora.date()
    borradores = "--borradores" in args
    modo = "remoto"
    cache = os.path.join(AQUI, ".cache-fotos")
    if "--fotos" in args:
        modo = args[args.index("--fotos") + 1]
        assert modo in ("remoto", "local"), "--fotos remoto | local"
    if "--cache" in args:
        cache = args[args.index("--cache") + 1]
    global ESTILOS
    if "--estilos" in args:
        ESTILOS = args[args.index("--estilos") + 1]
    raiz = os.path.dirname(AQUI)
    ruta_pie = args[args.index("--pie") + 1] if "--pie" in args else os.path.join(raiz, "sitio/parciales/pie.html")
    ruta_nav = args[args.index("--nav") + 1] if "--nav" in args else None
    pie = open(ruta_pie, encoding="utf-8").read().strip() + "\n"
    if ruta_nav:
        nav = open(ruta_nav, encoding="utf-8").read().strip() + "\n"
    else:  # el menú en español del sitio, tomado de una página del sitio
        import re as _re
        html_ref = open(os.path.join(raiz, "sitio/public/paquetes.html"), encoding="utf-8").read()
        nav = _re.search(r'<header class="nav">.*?</header>', html_ref, _re.S).group(0) + "\n"
    todas = sorted((leer_nota(os.path.join(AQUI, "notas", f)) for f in os.listdir(os.path.join(AQUI, "notas")) if f.endswith(".md")),
                   key=lambda n: n["fecha"], reverse=True)
    slugs = [n["slug"] for n in todas]
    assert len(slugs) == len(set(slugs)), "hay dos notas con el mismo slug"
    publicadas = [n for n in todas if borradores or (sale(n) <= ahora and n["completa"])]
    for n in publicadas:
        if n["completa"]:
            n["img"] = preparar_fotos(n, salida, modo, cache)
    if publicadas:
        pie = pie_con_blog(pie)
        ruta_pie_en = os.path.join(os.path.dirname(ruta_pie), "pie-en.html")
        pie_en = pie_con_blog(open(ruta_pie_en, encoding="utf-8").read(), en_ingles=True)
        nav = nav_con_blog(nav)
        enlazar_blog_en_sitio(salida, pie, pie_en)
    for n in publicadas:
        escribir(f"{salida}/blog/{n['slug']}/index.html", pagina_nota(n, publicadas, nav, pie))
    if not publicadas:
        # sin notas publicadas todavía: no se arma /blog/ (evita una página vacía en Google)
        escribir(f"{salida}/sitemap.xml", sitemap([], hoy).replace(f"<url><loc>{BASE}/blog/</loc></url>", ""))
        print(f"0 notas publicadas de {len(todas)}; ahora={ahora:%Y-%m-%d %H:%M} (Argentina); el blog todavía no se arma")
        for n in todas:
            print(f"  {n['fecha']} {'futura' if sale(n) > ahora else 'incompleta':10} {n['slug']}")
        return
    escribir(f"{salida}/blog/index.html", pagina_lista(
        "Blog de Orillas · Tailandia en español", "Notas para viajar a Tailandia",
        "Notas cortas y verificadas sobre Krabi, Phuket, Koh Samui, Chiang Mai y Bangkok: cómo llegar, cuánto cuesta, dónde dormir y cuándo ir.",
        "/blog/", publicadas, nav, pie))
    for k, d in DESTINOS.items():
        de = [n for n in publicadas if n["destino"] == k]
        if not de:
            continue  # sin notas no hay página de destino (evita páginas vacías)
        escribir(f"{salida}/blog/{d['slug']}/index.html", pagina_lista(
            f"{k}: notas para viajar · Orillas", f"{k}, Tailandia",
            f"Notas cortas sobre {k}: cómo llegar, cuánto cuesta, dónde dormir y cuándo ir.",
            f"/blog/{d['slug']}/", de, nav, pie))
    escribir(f"{salida}/blog/feed.xml", rss(publicadas))
    escribir(f"{salida}/sitemap.xml", sitemap(publicadas, hoy))
    escribir(f"{salida}/blog/blog-v1.css", open(os.path.join(AQUI, "assets/blog-v1.css"), encoding="utf-8").read())
    print(f"{len(publicadas)} notas publicadas de {len(todas)}; ahora={ahora:%Y-%m-%d %H:%M} (Argentina); borradores={borradores}")
    for n in todas:
        estado = "publica" if n in publicadas else ("futura" if sale(n) > ahora else "incompleta")
        print(f"  {n['fecha']} {estado:10} {n['palabras']:4} palabras  {n['slug']}")


if __name__ == "__main__":
    main()
