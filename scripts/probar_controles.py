#!/usr/bin/env python3
"""Pruebas locales de los controles. Trabaja sobre una copia temporal del repositorio:
no toca los archivos reales, no usa claves y no publica nada.
Uso: python3 scripts/probar_controles.py      (necesita python3 y pyyaml; no baja fotos)"""
import os, re, shutil, subprocess, sys, tempfile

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


repo = copia()
fecha1, slug1 = primera(repo)
total = len(notas(repo))
ultima = notas(repo)[-1][:10]

# --- Hora de salida: 09:00 de Argentina ---
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T08:59")
prueba("08:59 del día de la primera nota: no sale ninguna y no hay /blog/",
       c == 0 and "0 notas publicadas" in s and not os.path.exists(os.path.join(repo, "_salida/public/blog")), s)
c, s = correr(repo, "scripts/armar.sh", "--ahora", f"{fecha1}T09:00")
prueba("09:00 del mismo día: sale la primera nota",
       c == 0 and s.startswith("1 notas publicadas") and os.path.exists(os.path.join(repo, f"_salida/public/blog/{slug1}/index.html")), s)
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
c, s = correr(r4, "python3", "scripts/fechar.py", "2099-03-01")
fechas = [f[:10] for f in notas(r4)]
prueba("fechar.py corre las notas en orden, una por día",
       c == 0 and fechas == [f"2099-03-{d:02d}" for d in range(1, total + 1)], s)

shutil.rmtree(os.path.dirname(repo), ignore_errors=True)
shutil.rmtree(os.path.dirname(r2), ignore_errors=True)
shutil.rmtree(os.path.dirname(r4), ignore_errors=True)
malas = [n for n, ok in resultados if not ok]
print(f"\n{len(resultados) - len(malas)} de {len(resultados)} pruebas pasan.")
sys.exit(1 if malas else 0)
