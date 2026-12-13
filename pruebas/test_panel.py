"""Panel derecho del HUD en Edge sin ventana: pinta lo que llega, nunca como HTML, y «Aprobar todo» pide un segundo clic."""
import html
import json
import re
import subprocess

import pytest

import main
from test_markdown import EDGE, HOSTIL, MALO

# Lo que hace de pywebview: apunta lo que el HUD envía al cerebro
FALSO = """<base href="%(hud)s/"><script>
  window.enviados = [];
  window.pywebview = { api: new Proxy({}, { get: (_, k) => k === "enviar" ? async (m) => { enviados.push(m); } : async () => "listo" }) };
</script>"""

CASO = """<pre id="r"></pre><div id="control"></div><script>
  const pausa = (ms) => new Promise((r) => setTimeout(r, ms));
  const HOSTIL = %(hostil)s, r = {};
  (async () => { try {
    recibir({ tipo: "gasto", mensajes: 3, tope_mensajes: 40, tokens: 1, tope_tokens: 10 });
    recibir({ tipo: "escena", nombre: "ficha", datos: { entendido: HOSTIL, coste: { eur: 0.46, tokens: 120000,
      partes: [{ modelo: "opus", para: HOSTIL, eur: 0.21 }, { modelo: "sonnet", eur: 0.25 }] } } });
    r.ficha = { coste: !!document.querySelector("#panel .cost"), sub: document.querySelector("#panel .sub").textContent,
      tarjeta: $("cerebro").hasAttribute("data-tarjeta") };
    recibir({ tipo: "gasto", mensajes: 4, tope_mensajes: 40, tokens: 1, tope_tokens: 10 });
    r.ficha.sub2 = document.querySelector("#panel .sub").textContent;
    recibir({ tipo: "escena", nombre: "listo", datos: { titulo: HOSTIL, texto: "y", prueba: HOSTIL, salida: HOSTIL } });
    r.salida = document.querySelector("#panel .salida dd").textContent === HOSTIL;
    r.listoSinCoste = !document.querySelector("#panel .cost");
    recibir({ tipo: "escena", nombre: "construir" });
    recibir({ tipo: "progreso", porcentaje: 50, coste: { eur: 0.2 }, tareas: [
      { nombre: HOSTIL, estado: "hecho", agente: "Diseñador" }, { nombre: "b", estado: "en_curso", agente: "Programador" },
      { nombre: "c", estado: "pendiente", agente: "Programador" }, { nombre: "d", estado: "pendiente", agente: HOSTIL }] });
    r.progreso = { pct: $("pct").textContent, tareas: [...$("tareas").children].map((li) => li.className),
      gastado: $("gastado").textContent };
    const agentes = () => [...$("agentes").children].map((li) => [li.dataset.agente, li.querySelector("b").textContent,
      li.querySelector(".task").textContent, li.querySelector(".ab i").style.width, li.hasAttribute("data-sale")]);
    r.agentes = agentes();
    recibir({ tipo: "aprobaciones", proyecto: "p", items: [{ id: "a1", que: HOSTIL, por_que: HOSTIL, coste: null }, { id: 2, que: "dos" }] });
    document.querySelector('#apr li button[data-si="true"]').click();
    await pausa(50);
    document.querySelector('#apr li:last-child button[data-si="false"]').click();
    await pausa(50);
    r.una = enviados.splice(0);
    await pausa(1100);  // el bloque ya decidido termina de irse

    recibir({ tipo: "aprobaciones", proyecto: "p", items: [{ id: "a3", que: "tres" }, { id: "a4", que: "cuatro" }] });
    let todo = document.querySelector("[data-todo]");
    todo.click(); await pausa(50);
    r.unClic = { enviados: enviados.length, texto: todo.textContent };
    todo.click(); await pausa(50);
    r.dosClics = enviados.splice(0).map((m) => [m.tipo, m.id, m.si]);

    recibir({ tipo: "aprobaciones", proyecto: HOSTIL, items: [{ id: "a5", que: "cinco" }] });
    r.espera = document.querySelector("#apr li").dataset.id;  // todavía el anterior
    await pausa(1100);
    r.proyecto = document.querySelector("#apr p").textContent;
    todo = document.querySelector("[data-todo]");
    todo.click(); dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    r.esc = todo.textContent;
    todo.click(); await pausa(4500);  // sin segundo clic en 4 s, vuelve solo
    r.plazo = todo.textContent;
    todo.click(); await pausa(50);
    r.trasPlazo = enviados.length;

    r.agentesHtml = [...$("agentes").querySelectorAll("*")].map((n) => n.localName);
    const nodos = [...$("panel").querySelectorAll("*")];
    r.etiquetas = [...new Set(nodos.map((n) => n.localName))];
    r.texto = $("panel").textContent;
    recibir({ tipo: "escena", nombre: "listo", datos: {} });
    r.agentesListo = agentes().map((a) => a[4]);
    r.ejecutado = window.pwned || 0;
    $("control").innerHTML = '<img src="x" onerror="%(malo)s">';  // así sí se ejecutaría
    await pausa(300);
    r.control = window.pwned || 0;
    $("r").textContent = JSON.stringify(r);
  } catch (e) { $("r").textContent = JSON.stringify({ error: e.stack, r }); } })();
</script>"""


def abrir_hud(tmp_path, caso=CASO):
    hud = main.HUD.read_text(encoding="utf-8")
    hud = re.sub(r'<script src="(lib/[^"]+|cerebro3d\.js)"></script>\n', "", hud)  # sin 3D: aquí solo cuenta el panel
    hud = hud.replace("<head>", "<head>" + FALSO % {"hud": main.HUD.parent.as_uri()}, 1)
    hud = hud.replace("</body>", caso % {"hostil": json.dumps(HOSTIL).replace("<", "\\u003c"), "malo": MALO} + "</body>", 1)
    pagina = tmp_path / "panel.html"
    pagina.write_text(hud, encoding="utf-8")
    dom = subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", "--allow-file-access-from-files",
                          f"--user-data-dir={tmp_path / 'perfil'}", "--virtual-time-budget=20000", "--dump-dom", pagina.as_uri()],
                         capture_output=True, encoding="utf-8", timeout=90).stdout
    return json.loads(html.unescape(re.search(r'<pre id="r">(.*?)</pre>', dom, re.S).group(1)))


@pytest.mark.skipif(not EDGE, reason="sin Microsoft Edge")
def test_panel_pinta_lo_que_llega_y_aprobar_todo_pide_confirmar(tmp_path):
    r = abrir_hud(tmp_path)
    assert "error" not in r, r
    assert r["ejecutado"] == 0 and r["control"] == 1  # nada del cerebro se ejecuta, y la prueba sí lo detectaría
    assert "<img src=x" in r["texto"] and "<script>" in r["texto"]
    assert not {"img", "script", "svg", "iframe", "a"} & set(r["etiquetas"])
    assert r["ficha"] == {"coste": True, "tarjeta": True, "sub": "Con tu suscripción: incluido · 3 de tus 40 mensajes de hoy",
                          "sub2": "Con tu suscripción: incluido · 4 de tus 40 mensajes de hoy"}
    assert r["listoSinCoste"] and r["salida"]  # lo que escribe el programa, como texto
    assert r["progreso"] == {"pct": "50%", "tareas": ["done", "now", "", ""], "gastado": "Gastado si fuera por API: 0,20 € de 0,46 € previstos"}
    # el Diseñador ya acabó y no sale; el Programador va por la mitad de 1 de 2 tareas
    assert r["agentes"] == [["Programador", "Programador", "b", "25%", False], [HOSTIL, HOSTIL, "", "0%", False]]
    assert set(r["agentesHtml"]) == {"li", "b", "span", "i"}
    assert r["agentesListo"] == [True, True]  # con listo vuelven a la esfera
    assert r["una"] == [{"tipo": "aprobar", "id": "a1", "si": True}, {"tipo": "aprobar", "id": 2, "si": False}]
    assert r["unClic"] == {"enviados": 0, "texto": "¿Aprobar las 2? Pulsa otra vez"}
    assert r["espera"] == '"a3"' and r["proyecto"] == HOSTIL  # el nombre del proyecto, como texto
    assert r["dosClics"] == [["aprobar", "a3", True], ["aprobar", "a4", True]]
    assert r["esc"] == "Aprobar todo" and r["plazo"] == "Aprobar todo" and r["trasPlazo"] == 0


FICHA_B = """<pre id="r"></pre><script>
  const r = {};
  try {
    recibir({ tipo: "escena", nombre: "ficha", datos: { entendido: "<b>x</b>", supuesto: "<b>x</b>", ideas: "<b>x</b>",
      no_hare: "<b>x</b>", coste: { eur: 1, partes: [{ modelo: "<b>x</b>", para: "<b>x</b>", eur: 1 }] } } });
    r.dd = [...document.querySelectorAll("#panel dd")].map((n) => [n.textContent, n.children.length]);
    r.bs = [...document.querySelectorAll("#panel b")].map((n) => n.textContent);  // solo la cifra del coste
    r.leyenda = document.querySelector("#panel .legend").textContent;
    recibir({ tipo: "registro", hora: "10:00", texto: "Ficha aprobada" });
    r.antes = $("registro").children.length;
    recibir({ tipo: "escena", nombre: "ficha", datos: { entendido: "otra" } });
    r.despues = $("registro").children.length;
    recibir({ tipo: "registro", hora: "10:01", texto: "Ficha preparada" });
    r.nuevo = $("registro").textContent;
  } catch (e) { r.error = e.stack; }
  document.getElementById("r").textContent = JSON.stringify(r);
</script>"""


@pytest.mark.skipif(not EDGE, reason="sin Microsoft Edge")
def test_un_titulo_con_html_en_la_ficha_sale_como_texto(tmp_path):
    r = abrir_hud(tmp_path, FICHA_B)
    assert "error" not in r, r
    assert r["dd"] == [["<b>x</b>", 0]] * 4  # texto, no un <b> dentro
    assert (r["antes"], r["despues"], r["nuevo"]) == (1, 0, "10:01  Ficha preparada")  # la ficha nueva limpia el registro
    assert "x" not in r["bs"] and "<b>x</b>" in r["leyenda"].replace(" ", " ")


EQUIPO = """<pre id="r"></pre><script>
  const r = {};
  try {
    const hostil = '<img src=x onerror="window.pwned=1"><b>x</b>';
    recibir({ tipo: "escena", nombre: "equipo", datos: { texto: hostil, pregunta: true, agentes: [{ nombre: hostil, para: hostil, instrucciones: hostil }], reglas: hostil } });
    r.plegados = [...document.querySelectorAll("#panel details p")].map((n) => [n.textContent === hostil, n.children.length]);
    r.textos = [...document.querySelectorAll("#panel .texto, #panel .equipo li > :not(details)")].map((n) => [n.textContent === hostil, n.children.length]);
    r.botones = [...document.querySelectorAll("#panel button")].map((b) => b.textContent);
    recibir({ tipo: "escena", nombre: "equipo", datos: { texto: "hecho", agentes: [], pregunta: false } });
    r.despues = document.querySelectorAll("#panel button").length;
  } catch (e) { r.error = e.stack; }
  document.getElementById("r").textContent = JSON.stringify(r);
</script>"""


@pytest.mark.skipif(not EDGE, reason="sin Microsoft Edge")
def test_el_equipo_sale_como_texto_y_solo_pregunta_con_botones(tmp_path):
    r = abrir_hud(tmp_path, EQUIPO)
    assert "error" not in r, r
    assert r["plegados"] == [[True, 0]] * 2  # instrucciones y reglas, sin etiquetas dentro
    assert r["textos"] == [[True, 0]] * 3  # texto, nombre y para: sin etiquetas dentro
    assert r["botones"] == ["Crear y aprobar", "Ahora no"] and r["despues"] == 0


@pytest.mark.skipif(not EDGE, reason="sin Microsoft Edge")
def test_el_tope_de_fps_es_el_divisor_exacto_de_la_pantalla(tmp_path):
    js = (main.HUD.parent / "cerebro3d.js").read_text(encoding="utf-8")
    funcion = " ".join(re.search(rf"const {n} = .*;", js).group(0) for n in ("refresco", "cadaCuantos"))
    tope = re.search(r"FPS_MAX = (\d+)", js).group(1)
    pagina = tmp_path / "tope.html"
    pagina.write_text(f"""<meta charset="utf-8"><pre id="r"></pre><script>const FPS_MAX = {tope}; {funcion}
      const r = [280, 240, 165, 144, 60, 59.94].map((hz) => {{
        const ms = Array.from({{ length: 60 }}, (_, i) => i % 3 ? 1000 / hz : 2000 / hz);  // un tercio llega tarde
        return Math.round(hz / cadaCuantos(refresco(ms)));
      }});
      document.getElementById("r").textContent = JSON.stringify(r);</script>""", encoding="utf-8")
    dom = subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp_path / 'perfil'}",
                          "--dump-dom", pagina.as_uri()], capture_output=True, encoding="utf-8", timeout=60).stdout
    assert json.loads(re.search(r'<pre id="r">(.*?)</pre>', dom, re.S).group(1)) == [70, 60, 55, 72, 60, 60]
