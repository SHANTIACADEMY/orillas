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
    return os.path.join(p, "index.html") if ruta.endswith("/") else p

paginas = []
for raiz, _, archivos in os.walk(pub):
    for a in archivos:
        if a.endswith(".html") and not re.fullmatch(r"google[0-9a-f]+\.html", a):  # archivo de Search Console
            paginas.append(os.path.join(raiz, a))

for p in sorted(paginas):
    nombre = os.path.relpath(p, pub)
    s = open(p, encoding="utf-8").read()
    # 1. mismo pie en todas las páginas
    m = re.search(r'<footer class="foot">.*?</footer>', s, re.S)
    en_ingles = re.search(r'<html[^>]*lang="en"', s) is not None
    esperado = pie_en if en_ingles else pie
    if not m:
        errores.append(f"{nombre}: no tiene pie")
    elif m.group(0).strip() != esperado:
        errores.append(f"{nombre}: el pie es distinto al pie único ({'pie-en.html' if en_ingles else 'pie.html'})")
    if m and len(re.findall(r'href="[^"]+"', m.group(0))) != (12 if hay_blog else 11):
        errores.append(f"{nombre}: el pie debe tener {12 if hay_blog else 11} enlaces")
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
        if not os.path.exists(archivo_de(href)):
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
        for loc in doc.getElementsByTagName("loc"):
            ruta = loc.firstChild.data.replace("https://orillas.app", "") or "/"
            if not os.path.exists(archivo_de(ruta)):
                errores.append(f"sitemap.xml: {ruta} no existe")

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
