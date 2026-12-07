"""Genera lenguajes.svg con el porcentaje de cada lenguaje en los repositorios
públicos de un usuario de GitHub. Lo ejecuta la Action .github/workflows/lenguajes.yml.

Solo usa la librería estándar de Python.
"""
import json
import math
import os
import urllib.request
from datetime import date

# ---- Ajustes ---------------------------------------------------------------
USUARIO = "EdwinAlfaro123"
# Repositorios que no quieres contar (por nombre exacto).
EXCLUIR = {"EdwinAlfaro123"}
# Cuántos lenguajes salen con su propio trozo; el resto va a "Otros".
MAX_LENGUAJES = 4
SALIDA = "lenguajes.svg"
# ---------------------------------------------------------------------------

# Cada lenguaje tiene siempre el mismo color, aunque cambie su posición.
COLORES = {
    "HTML": "#338ced",
    "JavaScript": "#e76624",
    "CSS": "#00a888",
    "Java": "#d28e05",
    "TypeScript": "#9887ef",
    "Python": "#0aac23",
    "C#": "#eb6263",
}
COLOR_OTROS = "#e24d8b"
COLOR_SIN_ASIGNAR = "#8a8590"

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def api(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def recoger():
    repos, pagina = [], 1
    while True:
        lote = api(f"https://api.github.com/users/{USUARIO}/repos?per_page=100&page={pagina}")
        repos += lote
        if len(lote) < 100:
            break
        pagina += 1
    totales, contados = {}, 0
    for r in repos:
        if r["fork"] or r["name"] in EXCLUIR or r["size"] == 0:
            continue
        langs = api(r["languages_url"])
        if not langs:
            continue
        contados += 1
        for k, v in langs.items():
            totales[k] = totales.get(k, 0) + v
    return totales, contados


def num(p):
    if 0 < p < 0.1:
        return "&lt;0,1"
    return f"{p:.1f}".replace(".", ",")


def dibujar(totales, contados, hoy):
    orden = sorted(totales.items(), key=lambda x: -x[1])
    datos = [(k, v, COLORES.get(k, COLOR_SIN_ASIGNAR)) for k, v in orden[:MAX_LENGUAJES]]
    resto = orden[MAX_LENGUAJES:]
    if resto:
        nombres = ", ".join(k for k, _ in resto[:3]) + ("..." if len(resto) > 3 else "")
        datos.append((f"Otros ({nombres})", sum(v for _, v in resto), COLOR_OTROS))
    total = sum(v for _, v, _ in datos)

    cx, cy, r = 190, 175, 120
    ang = -math.pi / 2
    trozos, etiquetas = [], []
    for nombre, v, col in datos:
        a = 2 * math.pi * v / total
        p = 100 * v / total
        if a >= 2 * math.pi - 1e-9:
            trozos.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{col}"/>')
        else:
            x1, y1 = cx + r * math.cos(ang), cy + r * math.sin(ang)
            x2, y2 = cx + r * math.cos(ang + a), cy + r * math.sin(ang + a)
            grande = 1 if a > math.pi else 0
            trozos.append(
                f'<path d="M{cx},{cy} L{x1:.2f},{y1:.2f} A{r},{r} 0 {grande} 1 {x2:.2f},{y2:.2f} Z" '
                f'fill="{col}" stroke="#1f1d22" stroke-width="2" stroke-linejoin="round"/>')
        if p >= 8:
            mid = ang + a / 2
            lx, ly = cx + r * 0.62 * math.cos(mid), cy + r * 0.62 * math.sin(mid)
            etiquetas.append(
                f'<text x="{lx:.1f}" y="{ly + 6:.1f}" text-anchor="middle" font-size="17" '
                f'font-weight="700" fill="#ffffff">{num(p)} %</text>')
        ang += a

    leyenda, y = [], 105
    for nombre, v, col in datos:
        leyenda.append(
            f'<rect x="390" y="{y - 13}" width="16" height="16" rx="4" fill="{col}"/>'
            f'<text x="418" y="{y}" font-size="17" fill="#e6e1dc">{nombre}</text>'
            f'<text x="840" y="{y}" text-anchor="end" font-size="17" font-weight="700" '
            f'fill="#e6e1dc">{num(100 * v / total)} %</text>')
        y += 36

    fecha = f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="350" viewBox="0 0 900 350" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif">
<rect width="900" height="350" rx="16" fill="#1f1d22"/>
<text x="390" y="52" font-size="20" font-weight="700" fill="#e6e1dc">Lenguajes en mis repositorios</text>
{''.join(trozos)}
{''.join(etiquetas)}
{''.join(leyenda)}
<text x="390" y="290" font-size="13" fill="#9c958f">Porcentaje de código por lenguaje, medido en bytes como lo cuenta GitHub.</text>
<text x="390" y="309" font-size="13" fill="#9c958f">{contados} repositorios propios, sin forks ni repos vacíos.</text>
<text x="390" y="328" font-size="13" fill="#9c958f">Actualizado el {fecha}.</text>
</svg>
'''


if __name__ == "__main__":
    totales, contados = recoger()
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(dibujar(totales, contados, date.today()))
    print(f"{SALIDA} generado con {contados} repositorios")
