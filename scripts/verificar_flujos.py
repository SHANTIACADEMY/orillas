#!/usr/bin/env python3
"""Revisa los flujos de GitHub Actions del repositorio antes de usar la clave de Cloudflare.
Falla (y no se publica) si:
  - algún flujo usa pull_request_target o workflow_run (corren con permisos de la rama base);
  - algún flujo que no sea publicar.yml menciona secretos que no sean GITHUB_TOKEN o el environment produccion;
  - publicar.yml se dispara por pull_request, no limita el trabajo a main, no usa el environment
    produccion, no arma con --produccion, no publica en la rama main de Pages o cambia la hora (12:00 UTC);
  - verificar.yml (el control de los PR) deja de existir o pide permisos de escritura.
Esto evita errores de buena fe. La protección de fondo es la de GitHub: la clave vive solo en el
environment produccion, que solo entrega secretos a la rama main (ver LEEME.md)."""
import os, re, sys
import yaml

AQUI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".github", "workflows")
errores = []


def disparadores(flujo):
    # PyYAML lee la clave "on" como True
    on = flujo.get("on", flujo.get(True, {}))
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {k: None for k in on}
    return on or {}


archivos = sorted(f for f in os.listdir(AQUI) if f.endswith((".yml", ".yaml")))
for nombre in archivos:
    texto = open(os.path.join(AQUI, nombre), encoding="utf-8").read()
    flujo = yaml.safe_load(texto)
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
print(f"OK: {len(archivos)} flujos revisados; la clave solo se usa en main, con el environment produccion.")
