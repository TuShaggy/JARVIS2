"""markdown.js en Edge sin ventana (el motor de la app): una respuesta maliciosa no ejecuta nada."""
import html
import json
import os
from pathlib import Path
import re
import subprocess

import pytest

import main

EDGE = next((p for v in ("ProgramFiles(x86)", "ProgramFiles") if os.environ.get(v)
             for p in [Path(os.environ[v]) / "Microsoft/Edge/Application/msedge.exe"] if p.is_file()), None)

MALO = 'window.pwned=(window.pwned||0)+1'
HOSTIL = f"""<img src=x onerror="{MALO}"> <script>{MALO}</script>
**<img src=x onerror={MALO}>** *<svg onload={MALO}>* `<script>{MALO}</script>`
[pulsa](javascript:{MALO}) <a href="javascript:{MALO}">aquí</a> <javascript:{MALO}>

- <iframe src="javascript:{MALO}"></iframe>
1. <b onmouseover="{MALO}">x</b>

```"><img/src=x/onerror={MALO}>
</code></pre><script>{MALO}</script> "<img src=x onerror={MALO}>"
```"""

PAGINA = """<!DOCTYPE html><meta charset="utf-8"><div id="salida"></div><div id="control"></div><pre id="r"></pre>
<script src="%(js)s"></script>
<script>
  const salida = document.getElementById("salida"), caso = %(caso)s;
  Markdown.pintar(salida, caso, (donde, trozo) => donde.append(trozo));
  for (const boton of salida.querySelectorAll("button")) boton.click();
  setTimeout(() => {
    const nodos = [...salida.querySelectorAll("*")];
    const r = { ejecutado: window.pwned || 0, etiquetas: [...new Set(nodos.map((n) => n.localName))],
      atributos: [...new Set(nodos.flatMap((n) => n.getAttributeNames()))], texto: salida.textContent };
    document.getElementById("control").innerHTML = '<img src="x" onerror="%(malo)s">';  // así sí se ejecutaría
    setTimeout(() => { r.control = window.pwned || 0; document.getElementById("r").textContent = JSON.stringify(r); }, 500);
  }, 500);
</script>"""


def pintar(tmp_path, caso):
    pagina = tmp_path / "caso.html"
    pagina.write_text(PAGINA % {"js": (main.HUD.parent / "markdown.js").as_uri(), "malo": MALO,
                                "caso": json.dumps(caso).replace("<", "\\u003c")}, encoding="utf-8")
    dom = subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", "--allow-file-access-from-files",
                          f"--user-data-dir={tmp_path / 'perfil'}", "--virtual-time-budget=5000", "--dump-dom", pagina.as_uri()],
                         capture_output=True, encoding="utf-8", timeout=60).stdout
    return json.loads(html.unescape(re.search(r'<pre id="r">(.*?)</pre>', dom, re.S).group(1)))


@pytest.mark.skipif(not EDGE, reason="sin Microsoft Edge")
def test_una_respuesta_maliciosa_no_ejecuta_nada(tmp_path):
    r = pintar(tmp_path, HOSTIL)
    assert r["ejecutado"] == 0
    assert r["control"] == 1  # la prueba sí detecta una ejecución
    assert set(r["etiquetas"]) <= {"p", "br", "strong", "em", "code", "pre", "ul", "ol", "li", "span", "div", "button"}
    assert set(r["atributos"]) <= {"class", "type", "aria-expanded", "tabindex", "hidden", "data-tipo"}
    for visible in ("<img src=x", "<script>", "[pulsa](javascript:"):
        assert visible in r["texto"]


@pytest.mark.skipif(not EDGE, reason="sin Microsoft Edge")
def test_markdown_basico(tmp_path):
    r = pintar(tmp_path, "**a** *b* `c` snake_case_x 2 * 3 * 4\n\n- d\n- e\n\n1. f\n\nentre\n\n3. g\n\n```py\nh = 1\n```")
    assert set(r["etiquetas"]) == {"p", "strong", "em", "code", "ul", "li", "ol", "div", "span", "button", "pre"}
    assert "snake_case_x 2 * 3 * 4" in r["texto"] and "3. g" in r["texto"]
    assert "Código · py · 1 línea" in r["texto"]


@pytest.mark.skipif(not EDGE, reason="sin Microsoft Edge")
def test_no_se_come_texto_ni_se_cuelga(tmp_path):
    intacto = ["2*3*4 = 24", "2**10 y 3**2", "src/*.js y dist/*", "src/**/*.py y *.md", "__init__", "```npm i``` y listo",
               "a" + "`" * 20000 + "b"]
    sueltos = intacto[:5] + intacto[6:]
    r = pintar(tmp_path, "\n\n".join(sueltos))
    assert r["etiquetas"] == ["p"]
    assert r["texto"] == "".join(sueltos)
    r = pintar(tmp_path, intacto[5] + "\nsigue el texto")
    assert "pre" not in r["etiquetas"] and r["texto"] == "npm i y listosigue el texto"
    r = pintar(tmp_path, "````md\n```\ndentro\n```\n````\nfuera")
    assert "Código · md · 3 líneas" in r["texto"] and r["texto"].endswith("fuera")
