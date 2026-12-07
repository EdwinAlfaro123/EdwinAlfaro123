"""Genera lenguajes.svg con el porcentaje de cada lenguaje en todos los
repositorios en los que ha trabajado un usuario de GitHub: los suyos, los de
equipos en los que es colaborador, los de sus organizaciones y cualquier otro
en el que tenga commits. Lo ejecuta la Action .github/workflows/lenguajes.yml.

Con el secreto PERFIL_TOKEN (token personal) cuenta también los repos privados
y los de organizaciones. Sin él, solo puede contar los repos públicos propios.

Solo usa la librería estándar de Python.
"""
import json
import math
import os
import urllib.request
from datetime import date

# ---- Ajustes ---------------------------------------------------------------
USUARIO = "EdwinAlfaro123"
# Repos que no quieres contar: el nombre ("14-02") o dueño/nombre ("org/repo").
EXCLUIR = {"EdwinAlfaro123"}
SALIDA = "lenguajes.svg"
# ---------------------------------------------------------------------------

# Colores de GitHub (Linguist). Con token se usan los que da la API.
COLORES = {
    "HTML": "#e34c26", "JavaScript": "#f1e05a", "CSS": "#663399", "Java": "#b07219",
    "TypeScript": "#3178c6", "Python": "#3572A5", "C#": "#178600", "PLSQL": "#dad8d8",
    "Procfile": "#3B2F63", "SCSS": "#c6538c", "Kotlin": "#A97BFF", "Dart": "#00B4AB",
    "PHP": "#4F5D95", "C": "#555555", "C++": "#f34b7d", "Shell": "#89e051",
    "Dockerfile": "#384d54", "Vue": "#41b883", "TSQL": "#e38c00", "Batchfile": "#C1F12E",
}
COLOR_OTROS = "#8b949e"
MAX_LENGUAJES = 6

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

LANGS = "languages(first: 30) { edges { size node { name color } } }"
CAMPOS = f"nameWithOwner name isFork {LANGS}"


def peticion(url, token, datos=None):
    req = urllib.request.Request(url, data=datos, headers={"Accept": "application/vnd.github+json"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def graphql(token, consulta, variables=None):
    cuerpo = json.dumps({"query": consulta, "variables": variables or {}}).encode()
    res = peticion("https://api.github.com/graphql", token, cuerpo)
    if res.get("errors"):
        raise RuntimeError(res["errors"])
    return res["data"]


def excluido(repo):
    return repo["isFork"] or repo["name"] in EXCLUIR or repo["nameWithOwner"] in EXCLUIR


def recoger_con_token(token):
    repos = {}

    def guardar(r):
        if r and not excluido(r):
            repos[r["nameWithOwner"]] = r

    # 1. Repos propios, de equipo (colaborador) y de organizaciones.
    cursor = None
    while True:
        d = graphql(token, f"""query($c: String) {{ viewer {{
            repositories(first: 100, after: $c,
              ownerAffiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER]) {{
              pageInfo {{ hasNextPage endCursor }} nodes {{ {CAMPOS} }} }} }} }}""", {"c": cursor})
        bloque = d["viewer"]["repositories"]
        for r in bloque["nodes"]:
            guardar(r)
        if not bloque["pageInfo"]["hasNextPage"]:
            break
        cursor = bloque["pageInfo"]["endCursor"]

    # 2. Cualquier otro repo con commits suyos, año por año.
    anios = graphql(token, "query { viewer { contributionsCollection { contributionYears } } }")
    for anio in anios["viewer"]["contributionsCollection"]["contributionYears"]:
        d = graphql(token, f"""query($desde: DateTime, $hasta: DateTime) {{ viewer {{
            contributionsCollection(from: $desde, to: $hasta) {{
              commitContributionsByRepository(maxRepositories: 100) {{
                repository {{ {CAMPOS} }} }} }} }} }}""",
                    {"desde": f"{anio}-01-01T00:00:00Z", "hasta": f"{anio}-12-31T23:59:59Z"})
        for c in d["viewer"]["contributionsCollection"]["commitContributionsByRepository"]:
            guardar(c["repository"])

    # 3. Repos a los que ha contribuido con pull requests.
    d = graphql(token, f"""query {{ viewer {{
        repositoriesContributedTo(first: 100, includeUserRepositories: true,
          contributionTypes: [COMMIT, PULL_REQUEST, REPOSITORY]) {{ nodes {{ {CAMPOS} }} }} }} }}""")
    for r in d["viewer"]["repositoriesContributedTo"]["nodes"]:
        guardar(r)

    totales, contados = {}, 0
    for r in repos.values():
        aristas = r["languages"]["edges"]
        if not aristas:
            continue
        contados += 1
        for e in aristas:
            nombre = e["node"]["name"]
            totales[nombre] = totales.get(nombre, 0) + e["size"]
            if e["node"]["color"]:
                COLORES[nombre] = e["node"]["color"]
    return totales, contados


def recoger_sin_token(token):
    repos, pagina = [], 1
    while True:
        lote = peticion(f"https://api.github.com/users/{USUARIO}/repos?per_page=100&page={pagina}", token)
        repos += lote
        if len(lote) < 100:
            break
        pagina += 1
    totales, contados = {}, 0
    for r in repos:
        if r["fork"] or r["name"] in EXCLUIR or r["full_name"] in EXCLUIR or r["size"] == 0:
            continue
        langs = peticion(r["languages_url"], token)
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
    datos = [(k, v, COLORES.get(k, COLOR_OTROS)) for k, v in orden[:MAX_LENGUAJES]]
    resto = orden[MAX_LENGUAJES:]
    if resto:
        datos.append(("Otros", sum(v for _, v in resto), COLOR_OTROS))
    total = sum(v for _, v, _ in datos)

    # Barra al estilo de GitHub
    W, x0, ancho, yb, alto = 900, 0, 900, 46, 10
    segmentos, x = [], x0
    for i, (nombre, v, col) in enumerate(datos):
        w = ancho * v / total
        hueco = 2 if i < len(datos) - 1 else 0
        segmentos.append(f'<rect x="{x:.2f}" y="{yb}" width="{max(w - hueco, 0):.2f}" height="{alto}" fill="{col}"/>')
        x += w

    # Leyenda en tres columnas
    leyenda, col_w = [], 300
    for i, (nombre, v, col) in enumerate(datos):
        cx = (i % 3) * col_w
        cy = 92 + (i // 3) * 30
        leyenda.append(
            f'<circle cx="{cx + 6}" cy="{cy - 5}" r="6" fill="{col}"/>'
            f'<text x="{cx + 20}" y="{cy}" font-size="15"><tspan class="t1" font-weight="600">{nombre}</tspan>'
            f'<tspan class="t2" dx="8">{num(100 * v / total)} %</tspan></text>')
    filas = (len(datos) + 2) // 3
    ypie = 92 + (filas - 1) * 30 + 36
    H = ypie + 26
    fecha = f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif">
<style>
.t1 {{ fill:#1f2328; }} .t2 {{ fill:#59636e; }}
@media (prefers-color-scheme: dark) {{ .t1 {{ fill:#f0f6fc; }} .t2 {{ fill:#9198a1; }} }}
</style>
<clipPath id="redondo"><rect x="{x0}" y="{yb}" width="{ancho}" height="{alto}" rx="5"/></clipPath>
<text x="0" y="22" font-size="18" font-weight="600" class="t1">Lenguajes en mis repositorios</text>
<g clip-path="url(#redondo)">{''.join(segmentos)}</g>
{''.join(leyenda)}
<text x="0" y="{ypie}" font-size="12" class="t2">Bytes de código por lenguaje, como los cuenta GitHub. {contados} repositorios en los que he trabajado, sin contar forks.</text>
<text x="0" y="{ypie + 18}" font-size="12" class="t2">Actualizado el {fecha}.</text>
</svg>
'''


if __name__ == "__main__":
    token_perfil = os.environ.get("PERFIL_TOKEN")
    if token_perfil:
        totales, contados = recoger_con_token(token_perfil)
    else:
        print("Sin PERFIL_TOKEN: solo se cuentan los repos públicos propios.")
        totales, contados = recoger_sin_token(os.environ.get("GITHUB_TOKEN"))
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(dibujar(totales, contados, date.today()))
    print(f"{SALIDA} generado con {contados} repositorios")
