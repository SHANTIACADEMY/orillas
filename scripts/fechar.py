#!/usr/bin/env python3
"""Corre las fechas de las notas que todavía no salieron para que la primera salga el día indicado
y las demás, una por día, en el mismo orden. Renombra cada archivo con su fecha nueva.
Uso: python3 scripts/fechar.py AAAA-MM-DD   (por ejemplo, el día siguiente a crear el repositorio)"""
import datetime, os, re, sys
inicio = datetime.date.fromisoformat(sys.argv[1])
carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blog", "notas")
TZ = datetime.timezone(datetime.timedelta(hours=-3))
ahora = datetime.datetime.now(TZ)
def sale(d):  # una nota sale el día de su fecha a las 09:00 de Argentina
    return datetime.datetime.combine(d, datetime.time(9, 0), TZ)
if sale(inicio) <= ahora:
    sys.exit(f"La fecha {inicio} ya pasó las 09:00 de Argentina: elegí un día que todavía no haya salido.")
notas = sorted(f for f in os.listdir(carpeta) if f.endswith(".md"))
pendientes = [f for f in notas if sale(datetime.date.fromisoformat(f[:10])) > ahora]
for i, f in enumerate(pendientes):
    nueva = inicio + datetime.timedelta(days=i)
    ruta = os.path.join(carpeta, f)
    txt = open(ruta, encoding="utf-8").read()
    txt = re.sub(r"^fecha: \d{4}-\d{2}-\d{2}$", f"fecha: {nueva.isoformat()}", txt, count=1, flags=re.M)
    open(ruta, "w", encoding="utf-8").write(txt)
    nuevo_nombre = nueva.isoformat() + f[10:]
    os.rename(ruta, os.path.join(carpeta, nuevo_nombre))
    print(f"{f} -> {nuevo_nombre}")
