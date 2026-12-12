import inspect
import re

import main

CSS = ["base.css", "chat.css", "panel.css", "escenario.css", "movimiento.css", "configuracion.css", "fotogramas.css"]
JS = ["markdown.js", "comun.js", "configuracion.js", "panel.js", "aprobaciones.js", "chat.js", "ventana.js", "vistas.js",
      "lib/three.min.js", "lib/CopyShader.js", "lib/LuminosityHighPassShader.js", "lib/EffectComposer.js", "lib/RenderPass.js",
      "lib/ShaderPass.js", "lib/UnrealBloomPass.js", "cerebro3d.js"]  # Three antes que el cerebro


def hud_entero():
    """index.html y el texto de todo lo que enlaza (menos lib/): un archivo sin enlazar no cuenta."""
    index = main.HUD.read_text(encoding="utf-8")
    enlazados = re.findall(r'<(?:link rel="stylesheet" href|script src)="([^"]+)"', index)
    return "\n".join([index] + [(main.HUD.parent / r).read_text(encoding="utf-8") for r in enlazados if not r.startswith("lib/")])


def test_main_encuentra_el_hud():
    assert main.HUD.is_file()
    assert "J.A.R.V.I.S." in main.HUD.read_text(encoding="utf-8")


def test_hud_sin_internet_y_con_sus_fuentes():
    hud = main.HUD.parent
    for archivo in hud.rglob("*"):
        if archivo.suffix in {".html", ".css", ".js"} and "lib" not in archivo.relative_to(hud).parts[:1]:  # lib/: terceros, solo cadenas
            texto = archivo.read_text(encoding="utf-8")
            assert not re.search(r"""(https?:|wss?:|["'(]\s*)//""", texto), archivo
    fuentes = re.findall(r'url\("(fuentes/[^"]+)"\)', hud_entero())
    assert fuentes
    for ruta in fuentes:
        assert (hud / ruta).is_file(), ruta
    assert '<script src="cerebro3d.js">' in main.HUD.read_text(encoding="utf-8")
    assert (hud / "cerebro3d.js").is_file()
    assert not [f.name for f in (hud / "fuentes").iterdir() if f.suffix in {".otf", ".ttf"} and "SpaceGrotesk" not in f.name]  # una sola fuente


def test_todo_script_del_hud_es_local():
    texto = main.HUD.read_text(encoding="utf-8")
    scripts = re.findall(r'<script src="([^"]+)"', texto)
    hojas = re.findall(r'<link rel="stylesheet" href="([^"]+)"', texto)
    assert scripts == JS and hojas == CSS  # el orden importa: comparten nombres y la cascada
    for ruta in scripts + hojas:
        assert not re.match(r"[a-z]+:|//", ruta), ruta
        assert (main.HUD.parent / ruta).is_file(), ruta


def test_hud_oculto_hasta_que_arranca_la_esfera_y_con_red_de_seguridad():
    hud = main.HUD.read_text(encoding="utf-8")
    assert "html:not([data-listo]) body { opacity: 0; }" in hud
    assert 'setTimeout(() => document.documentElement.setAttribute("data-listo", ""), 3000)' in hud  # si un script falla
    assert hud.rindex('setAttribute("data-listo"') > hud.index('<script src="cerebro3d.js">')  # y si todo va bien, justo después de la esfera


def test_cerebro_se_importa():
    import cerebro  # noqa: F401


def test_hud_pinta_estado_y_respuesta():
    hud = hud_entero()
    for tipo in ("estado", "respuesta_chat", "aviso", "gasto", "escena", "pensamiento", "registro", "progreso", "aprobaciones", "vista"):
        assert f'msg.tipo === "{tipo}"' in hud
    assert 'id="frase"' in hud
    # la esfera: data-modo (reposo, pensando, trabajando, hablando) y data-chispa los lee cerebro3d.js
    assert 'TRABAJANDO: "trabajando"' in hud and "dataset.chispa" in hud and "hablar(" in hud
    assert "CLIC PARA CONFIGURAR" in hud and 'id="abrir"' in hud


def test_hud_reposo_con_cerebro_y_cabecera_que_arrastra():
    hud = hud_entero()
    assert 'class="cerebro' in hud and "<svg" in hud
    assert "{{" not in hud  # el SVG de la maqueta venía con plantillas
    assert 'class="arrastre"' in hud and "function ventanaMaximizada(" in hud
    for llamada in ("minimizar()", "alternar_maximizar()", "cerrar()", "restaurar_bajo_raton(", "mover("):
        assert f"api.{llamada}" in hud


def test_el_texto_se_puede_seleccionar_menos_en_cabecera_y_botones():
    assert "text_select=True" in inspect.getsource(main.abrir)
    hud = hud_entero()
    assert re.search(r"header \{[^}]*user-select: none", hud) and re.search(r"button \{ user-select: none", hud)


class VentanaFalsa:
    """Hace de la ventana de pywebview: apunta cada llamada (minimize, maximize, move, evaluate_js…)."""
    width = 1280

    def __init__(self):
        self.hecho = []

    def __getattr__(self, nombre):
        return lambda *datos: self.hecho.append((nombre, *datos))


def api_con_ventana(tmp_path):
    from cerebro import claves
    api = main.Api(claves.Almacen(tmp_path / "claves.json"))
    api._ventana = VentanaFalsa()
    return api


def test_maximizar_sigue_lo_que_dice_windows(tmp_path):
    api = api_con_ventana(tmp_path)
    api.minimizar()
    api.alternar_maximizar()
    api.alternar_maximizar()  # Windows aún no ha avisado: vuelve a pedir maximizar, no restaura a ciegas
    api._al_cambiar_ventana(True)
    api.alternar_maximizar()
    api.cerrar()
    assert api._ventana.hecho == [("minimize",), ("maximize",), ("maximize",),
                                  ("evaluate_js", "ventanaMaximizada(true)"), ("restore",), ("destroy",)]


def test_arrastrar_la_maximizada_la_restaura_bajo_el_raton(tmp_path):
    api = api_con_ventana(tmp_path)
    assert api.restaurar_bajo_raton(0.25, 1000, 3) == 320  # un cuarto de 1280
    assert api._ventana.hecho == [("restore",), ("move", 680, 3)]


def test_mover_descarta_lo_que_llega_tarde(tmp_path):
    api = api_con_ventana(tmp_path)
    api.mover(10, 10, 2.0)
    api.mover(5, 5, 1.0)  # más antiguo: llegó tarde por otro hilo
    api.mover(20, 20, 3.0)
    assert api._ventana.hecho == [("move", 10, 10), ("move", 20, 20)]


def test_simulador_hace_un_encargo_sin_ia_y_espera_a_los_botones(tmp_path, monkeypatch):
    import simulador
    from cerebro import claude, claves
    from test_coordinador import Ventana
    monkeypatch.setattr(claude, "Suscripcion", simulador.Falsa)
    monkeypatch.setattr(simulador.time, "sleep", lambda _: None)
    api = main.Api(claves.Almacen(tmp_path / "claves.json"))
    api._ventana = Ventana()
    api._coordinador = simulador.Encargo(api._emitir, api._coordinador.gasto)
    recibidos = api._ventana.recibidos

    def enviar(**mensaje):
        """Devuelve las escenas que provoca el mensaje."""
        antes = len(recibidos)
        api.enviar(mensaje)
        return [m["nombre"] for m in recibidos[antes:] if m["tipo"] == "escena"]

    for palabra, nombre in (("carpetas", "carpetas"), ("código", "codigo")):  # vistas de contenido, sin tocar el encargo
        antes = len(recibidos)
        assert enviar(tipo="mensaje", texto=palabra) == []
        vistas = [m["nombre"] for m in recibidos[antes:] if m["tipo"] == "vista"]
        assert vistas[0] == nombre and vistas[-1] == "ninguna" and nombre in vistas[:-1]
    antes = len(recibidos)
    assert enviar(tipo="mensaje", texto="fallo") == []  # la palabra sola: aviso de error y nada más
    assert [(m["tipo"], m.get("nivel")) for m in recibidos[antes:] if m["tipo"] == "aviso"] == [("aviso", "fallo")]
    antes = len(recibidos)
    assert enviar(tipo="mensaje", texto="arregla el fallo de la impresora") == ["pensar", "ficha"]  # es un encargo
    assert not any(m["tipo"] == "aviso" for m in recibidos[antes:])
    enviar(tipo="respuesta", a="ficha", opcion="cambiar")
    enviar(tipo="mensaje", texto="una lista")
    assert not any(m.get("etiqueta") == "TRABAJANDO" for m in recibidos[antes:])
    assert enviar(tipo="respuesta", a="equipo", opcion="crear") == []  # no es lo que espera
    assert enviar(tipo="respuesta", a="ficha", opcion="cambiar") == []
    assert enviar(tipo="mensaje", texto="en azul") == ["ficha"]
    assert enviar(tipo="respuesta", a="ficha", opcion="vale") == ["equipo"]
    antes = len(recibidos)
    assert enviar(tipo="respuesta", a="equipo", opcion="crear") == ["construir"]  # se para en las aprobaciones
    nuevos = recibidos[antes:]
    assert "TRABAJANDO" in [m.get("etiqueta") for m in nuevos]
    assert all(t["agente"] for m in nuevos if m["tipo"] == "progreso" for t in m["tareas"])
    orden = [m["nombre"] if m["tipo"] == "vista" else m["tipo"] for m in nuevos if m["tipo"] in ("vista", "aprobaciones")]
    assert orden[0] == "codigo" and orden[-1] == "aprobaciones"  # el código se escribe antes de pedir permisos
    assert [m["items"][0]["id"] for m in nuevos if m["tipo"] == "aprobaciones"] == ["a1"]
    assert enviar(tipo="mensaje", texto="otra cosa") == []  # no empieza otro encargo con aprobaciones pendientes
    assert enviar(tipo="aprobar", id="no-existe", si=True) == []
    assert enviar(tipo="aprobar", id="a1", si=True) == []
    assert enviar(tipo="aprobar", id="a1", si=True) == []  # repetida, no cuenta
    assert enviar(tipo="aprobar", id="a2", si=False) == []
    antes = len(recibidos)
    assert enviar(tipo="aprobar", id="a3", si=True) == ["listo"]
    final = [m["nombre"] if m["tipo"] == "vista" else m["tipo"] for m in recibidos[antes:] if m["tipo"] in ("vista", "escena", "aviso")]
    assert final[0] == "carpetas" and final[-2:] == ["escena", "aviso"]  # carpetas antes de listo y aviso al terminar
    assert [m for m in recibidos[antes:] if m["tipo"] == "aviso"][0]["nivel"] == "hecho"
    listo = [m for m in recibidos if m["tipo"] == "escena" and m["nombre"] == "listo"][-1]["datos"]
    assert listo["coste"]["eur"] and listo["previsto_eur"]
    assert enviar(tipo="respuesta", a="listo", opcion="cambios") == []
    assert enviar(tipo="mensaje", texto="más grande") == ["construir", "listo"]  # es un cambio, no otro encargo
    assert enviar(tipo="respuesta", a="listo", opcion="nuevo") == ["reposo"]
    assert enviar(tipo="mensaje", texto="agentes") == ["construir"]  # directo a construir, para ver los agentes
    for id in ("a1", "a2", "a3"):
        enviar(tipo="aprobar", id=id, si=True)
    assert [m["nombre"] for m in recibidos if m["tipo"] == "escena"][-1] == "listo"
    assert {m["tipo"] for m in recibidos} == {"estado", "escena", "pensamiento", "registro", "respuesta_chat", "gasto",
                                              "progreso", "aprobaciones", "vista", "aviso"}
    assert {m["nombre"] for m in recibidos if m["tipo"] == "escena"} == {"pensar", "ficha", "equipo", "construir", "listo", "reposo"}
    assert api.comprobar_conexion() == "listo"


def test_la_esfera_no_lleva_filamentos():
    js = (main.HUD.parent / "cerebro3d.js").read_text(encoding="utf-8")
    assert "LineSegments" not in js  # la fibra de los agentes es THREE.Line y se queda
