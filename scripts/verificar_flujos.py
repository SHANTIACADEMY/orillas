#!/usr/bin/env python3
"""Revisa los flujos de GitHub Actions del repositorio antes de usar la clave de Cloudflare.
Falla (y no se publica) si:
  - algún flujo usa pull_request_target o workflow_run (corren con permisos de la rama base);
  - algún flujo que no sea publicar.yml menciona secretos que no sean GITHUB_TOKEN o el environment produccion;
  - publicar.yml se dispara por pull_request, no limita el trabajo a main, no usa el environment
    produccion, no arma con --produccion, no publica en la rama main de Pages o cambia la hora (12:00 UTC);
  - verificar.yml (el control de los PR) deja de existir o pide permisos de escritura.
Antes de todo valida la sintaxis (YAML y bash de cada run) de los flujos activos y de las plantillas de
pruebas/ (por ejemplo pruebas/aislamiento-secretos.yml), y que la plantilla de aislamiento solo informe
si recibió la clave, sin mostrar su valor ni publicar.
Esto evita errores de buena fe. La protección de fondo es la de GitHub: la clave vive solo en el
environment produccion, que solo entrega secretos a la rama main (ver LEEME.md)."""
import os, re, subprocess, sys, tempfile
import yaml

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
AQUI = os.path.join(RAIZ, ".github", "workflows")
PRUEBAS = os.path.join(RAIZ, "pruebas")
errores = []


def disparadores(flujo):
    # PyYAML lee la clave "on" como True
    on = flujo.get("on", flujo.get(True, {}))
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {k: None for k in on}
    return on or {}


# 0. sintaxis: flujos activos y plantillas de pruebas/
def ymls(carpeta):
    if not os.path.isdir(carpeta):
        return []
    return sorted(os.path.join(carpeta, f) for f in os.listdir(carpeta) if f.endswith((".yml", ".yaml")))


plantillas = ymls(PRUEBAS)
validados = 0
for ruta in ymls(AQUI) + plantillas:
    rel = os.path.relpath(ruta, RAIZ)
    try:
        flujo = yaml.safe_load(open(ruta, encoding="utf-8"))
    except yaml.YAMLError as ex:
        errores.append(f"{rel}: YAML inválido ({str(ex).splitlines()[0]}; {getattr(ex, 'problem_mark', '')})".replace("\n", " "))
        continue
    if not isinstance(flujo, dict) or not isinstance(flujo.get("jobs"), dict) or not disparadores(flujo):
        errores.append(f"{rel}: le faltan on: o jobs:")
        continue
    for nombre_t, t in flujo["jobs"].items():
        for i, paso in enumerate((t or {}).get("steps") or []):
            if "run" not in paso:
                continue
            if not isinstance(paso["run"], str):
                errores.append(f"{rel}/{nombre_t} paso {i + 1}: run no es texto")
                continue
            guion = re.sub(r"\$\{\{.*?\}\}", "X", paso["run"])  # las expresiones de GitHub no son bash
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as f:
                f.write(guion)
            r = subprocess.run(["bash", "-n", f.name], capture_output=True, text=True)
            os.unlink(f.name)
            if r.returncode != 0:
                errores.append(f"{rel}/{nombre_t} paso {i + 1}: bash inválido ({r.stderr.strip()})")
    validados += 1

# 0b. la plantilla de aislamiento solo informa si recibió la clave
ais = os.path.join(PRUEBAS, "aislamiento-secretos.yml")
if os.path.exists(ais):
    try:
        flujo = yaml.safe_load(open(ais, encoding="utf-8"))
        on = disparadores(flujo)
        if set(on) != {"push"} or (on.get("push") or {}).get("branches") != ["prueba/aislamiento"]:
            errores.append("pruebas/aislamiento-secretos.yml: tiene que correr solo con push a prueba/aislamiento")
        trabajos = flujo.get("jobs") or {}
        if set(trabajos) != {"sin_environment", "con_environment"}:
            errores.append("pruebas/aislamiento-secretos.yml: tiene que tener los trabajos sin_environment y con_environment")
        if "environment" in (trabajos.get("sin_environment") or {}):
            errores.append("pruebas/aislamiento-secretos.yml: sin_environment no puede usar environment")
        if (trabajos.get("con_environment") or {}).get("environment") != "produccion":
            errores.append("pruebas/aislamiento-secretos.yml: con_environment tiene que pedir el environment produccion")
        for nombre_t, t in trabajos.items():
            for paso in (t or {}).get("steps") or []:
                run = paso.get("run", "")
                if "uses" in paso:
                    errores.append(f"pruebas/aislamiento-secretos.yml/{nombre_t}: no puede usar acciones")
                if "${{" in run or "secrets." in run:
                    errores.append(f"pruebas/aislamiento-secretos.yml/{nombre_t}: el run no puede leer secretos directo")
                if "pages deploy" in run or "wrangler" in run:
                    errores.append(f"pruebas/aislamiento-secretos.yml/{nombre_t}: no puede publicar")
                usos = re.findall(r"[^\n]*\$\{?CLAVE\b[^\n]*", run)
                if not usos or any(u.strip() != 'if [ -n "$CLAVE" ]; then' for u in usos):
                    errores.append(f"pruebas/aislamiento-secretos.yml/{nombre_t}: la clave solo puede usarse en [ -n \"$CLAVE\" ] (nunca mostrarse)")
                for linea in run.splitlines():
                    if linea.strip().startswith("echo") and "CLAVE" in linea:
                        errores.append(f"pruebas/aislamiento-secretos.yml/{nombre_t}: un echo menciona la clave")
    except yaml.YAMLError:
        pass  # ya informado arriba

if any("YAML inválido" in e or "faltan on:" in e for e in errores):
    print("NO SE PUBLICA. Problemas en los flujos:")
    for e in errores:
        print("  -", e)
    sys.exit(1)

archivos = sorted(f for f in os.listdir(AQUI) if f.endswith((".yml", ".yaml")))
for nombre in archivos:
    texto = open(os.path.join(AQUI, nombre), encoding="utf-8").read()
    try:
        flujo = yaml.safe_load(texto)
    except yaml.YAMLError:
        continue  # ya informado en la sintaxis
    on = disparadores(flujo)
    for malo in ("pull_request_target", "workflow_run"):
        if malo in on:
            errores.append(f"{nombre}: usa {malo}")
    secretos = set(re.findall(r"secrets\.([A-Za-z0-9_]+)", texto))
    if nombre != "publicar.yml":
        if secretos - {"GITHUB_TOKEN"}:
            errores.append(f"{nombre}: usa secretos {sorted(secretos - {'GITHUB_TOKEN'})}")
        for nombre_t, t in (flujo.get("jobs") or {}).items():
            if "environment" in t:
                errores.append(f"{nombre}/{nombre_t}: usa un environment (solo publicar.yml puede)")

if "publicar.yml" not in archivos:
    errores.append("falta publicar.yml")
else:
    texto = open(os.path.join(AQUI, "publicar.yml"), encoding="utf-8").read()
    flujo = yaml.safe_load(texto)
    on = disparadores(flujo)
    if set(on) - {"schedule", "push", "workflow_dispatch"}:
        errores.append(f"publicar.yml: disparadores no permitidos {sorted(set(on) - {'schedule', 'push', 'workflow_dispatch'})}")
    if (on.get("push") or {}).get("branches") != ["main"]:
        errores.append("publicar.yml: el push tiene que ser solo de main")
    crons = [c.get("cron") for c in (on.get("schedule") or [])]
    if crons != ["0 12 * * *"]:
        errores.append(f"publicar.yml: el horario tiene que ser 0 12 * * * (09:00 Argentina), es {crons}")
    trabajos = flujo.get("jobs", {})
    for nombre_t, t in trabajos.items():
        cuerpo = yaml.safe_dump(t, allow_unicode=True)
        usa_clave = "CLOUDFLARE" in cuerpo
        env = t.get("environment")
        env_nombre = env.get("name") if isinstance(env, dict) else env
        if usa_clave and env_nombre != "produccion":
            errores.append(f"publicar.yml/{nombre_t}: usa la clave fuera del environment produccion")
        if usa_clave and t.get("if") != "github.ref == 'refs/heads/main'":
            errores.append(f"publicar.yml/{nombre_t}: el trabajo no está limitado a main")
        pasos = " ".join(str(p.get("run", "")) + " " + str((p.get("with") or {}).get("command", "")) for p in t.get("steps", []))
        if "pages deploy" in pasos:
            if "scripts/armar.sh --produccion" not in pasos:
                errores.append(f"publicar.yml/{nombre_t}: publica sin armar con --produccion")
            if "--ahora" in pasos or "--ensayo" in pasos or "AHORA_ENSAYO" in pasos:
                errores.append(f"publicar.yml/{nombre_t}: publica un ensayo o con hora fijada a mano")
            if "--branch=main" not in pasos:
                errores.append(f"publicar.yml/{nombre_t}: no publica en la rama main de Pages")
            if not usa_clave or env_nombre != "produccion":
                errores.append(f"publicar.yml/{nombre_t}: publica fuera del environment produccion")

if "verificar.yml" not in archivos:
    errores.append("falta verificar.yml (el control obligatorio de los PR)")
else:
    flujo = yaml.safe_load(open(os.path.join(AQUI, "verificar.yml"), encoding="utf-8"))
    if "pull_request" not in disparadores(flujo):
        errores.append("verificar.yml: no corre en los PR")
    permisos = flujo.get("permissions")
    if permisos != {"contents": "read"}:
        errores.append(f"verificar.yml: los permisos tienen que ser solo contents: read, son {permisos}")
    for nombre_t, t in flujo.get("jobs", {}).items():
        if "environment" in t or "permissions" in t:
            errores.append(f"verificar.yml/{nombre_t}: no puede usar environment ni ampliar permisos")

if errores:
    print("NO SE PUBLICA. Problemas en los flujos:")
    for e in errores:
        print("  -", e)
    sys.exit(1)
print(f"OK: sintaxis válida en {validados} archivos ({len(archivos)} flujos activos y {len(plantillas)} plantilla de pruebas); "
      f"la clave solo se usa en main, con el environment produccion; la prueba de aislamiento no muestra la clave.")
