"""Modo contenido en Edge sin ventana: pinta lo que llega por `vista`, nunca como HTML, y se cierra cuando toca."""
import pytest

from test_markdown import EDGE
from test_panel import abrir_hud

CASO = """<pre id="r"></pre><div id="control"></div><script>
  const pausa = (ms) => new Promise((r) => setTimeout(r, ms));
  const HOSTIL = %(hostil)s, r = {};
  const RUTA = HOSTIL.replaceAll("/", "");
  const abierta = () => [$("cerebro").hasAttribute("data-contenido"), $("escenario").classList.contains("on")];
  const carpetas = (n) => recibir({ tipo: "vista", nombre: "carpetas", titulo: HOSTIL, por_que: HOSTIL, datos: {
    origen: { nombre: HOSTIL, archivos: 40 }, agente: { nombre: HOSTIL, en: "ordenadas/" + RUTA },
    carpetas: [{ ruta: "ordenadas/2024", archivos: n }, { ruta: "ordenadas/" + RUTA, archivos: 2 }] } });
  const codigo = (bloques) => recibir({ tipo: "vista", nombre: "codigo", titulo: "a.py", datos: { bloques } });
  const contadores = () => [...document.querySelectorAll(".fv text.sm")].map((t) => t.textContent);
  const lineas = () => document.querySelectorAll(".fuente .ln").length;
  const clases = () => [...document.querySelectorAll(".bloques li")].map((li) => li.className);
  (async () => { try {
    carpetas(1);
    r.abre = abierta();
    r.porque = $("porque").textContent;
    await pausa(2000);
    r.antes = contadores();
    carpetas(7);
    await pausa(2000);
    r.despues = contadores();
    r.nodos = document.querySelectorAll(".fv .nodos > g").length;

    const uno = { nombre: HOSTIL, estado: "en_curso", nota: HOSTIL, lineas: [HOSTIL, "x = 1"] };
    const dos = { nombre: "b", estado: "pendiente" };
    codigo([uno, dos]);
    r.cambiaSolo = [$("vista-tipo").textContent, clases(), lineas()];
    const primera = document.querySelector(".fuente .ln");
    codigo([{ ...uno, estado: "hecho", lineas: [...uno.lineas, "y = 2"] }, { ...dos, estado: "en_curso", lineas: ["z"] }]);
    r.sigue = [clases(), lineas(), primera === document.querySelector(".fuente .ln")];

    r.etiquetas = [...new Set([...$("escenario").querySelectorAll("*")].map((n) => n.localName))];
    r.texto = $("escenario").textContent;

    document.querySelector('#vistas button[data-v="carpetas"]').click();
    r.boton = [$("vista-tipo").textContent, $("porque").textContent];
    codigo([uno, dos]);
    r.noPisa = $("vista-tipo").textContent;  // el cerebro sigue en código: no le quita al usuario lo que eligió
    document.querySelector("#vistas .x").click();
    r.equis = abierta();
    codigo([uno, dos]);
    r.sigueCerrada = abierta();
    carpetas(8);
    r.otraAbre = abierta();
    recibir({ tipo: "vista", nombre: "ninguna" });
    r.ninguna = abierta();
    carpetas(8);
    recibir({ tipo: "escena", nombre: "construir" });
    r.escena = abierta();
    carpetas(8);
    recibir({ tipo: "aprobaciones", proyecto: "p", items: [{ id: "a1", que: "uno" }] });
    r.aprobaciones = abierta();
    recibir({ tipo: "escena", nombre: "reposo" });
    r.olvida = $("vista-cuerpo").children.length;
    r.enviados = enviados.length;

    r.ejecutado = window.pwned || 0;
    $("control").innerHTML = '<img src="x" onerror="%(malo)s">';  // así sí se ejecutaría
    await pausa(300);
    r.control = window.pwned || 0;
    $("r").textContent = JSON.stringify(r);
  } catch (e) { $("r").textContent = JSON.stringify({ error: e.stack, r }); } })();
</script>"""


@pytest.mark.skipif(not EDGE, reason="sin Microsoft Edge")
def test_las_vistas_pintan_lo_que_llega_y_se_cierran_cuando_toca(tmp_path):
    r = abrir_hud(tmp_path, CASO)
    assert "error" not in r, r
    assert r["ejecutado"] == 0 and r["control"] == 1
    assert "<img src=x" in r["texto"] and "<script>" in r["texto"]
    assert not {"img", "script", "iframe", "a", "foreignObject"} & set(r["etiquetas"])
    assert r["abre"] == [True, True]
    assert r["porque"].startswith("He cambiado aquí solo: <img")
    assert "1 ARCHIVO" in r["antes"] and "40 ARCHIVOS" in r["antes"] and "7 ARCHIVOS" in r["despues"]
    assert r["nodos"] == 4  # origen, ordenadas y sus dos carpetas
    assert r["cambiaSolo"] == ["CÓDIGO", ["now", ""], 2]
    assert r["sigue"] == [["done", "now"], 4, True]  # solo se escriben las líneas nuevas
    assert r["boton"] == ["CARPETAS", "Lo has abierto tú."] and r["noPisa"] == "CARPETAS"
    assert r["equis"] == r["sigueCerrada"] == [False, False]
    assert r["otraAbre"] == [True, True]
    assert r["ninguna"] == r["escena"] == r["aprobaciones"] == [False, False]
    assert r["olvida"] == 0 and r["enviados"] == 0
