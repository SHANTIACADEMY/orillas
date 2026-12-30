"""Incluye únicamente la guarda local en las páginas públicas construidas, también en notas futuras."""
import re
import sys
from pathlib import Path

INCLUSION = '<script src="/analitica-orillas-v1.js" defer></script>'
root = Path(sys.argv[1])
for path in sorted(root.rglob("*.html")):
    if path.name == "404.html" or re.fullmatch(r"google[0-9a-f]+\.html", path.name):
        continue
    source = path.read_text(encoding="utf-8")
    if source.count("</body>") != 1 or INCLUSION in source:
        raise SystemExit(f"Analítica: no se pudo incluir una sola guarda local en {path}")
    path.write_text(source.replace("</body>", INCLUSION + "\n</body>", 1), encoding="utf-8")
