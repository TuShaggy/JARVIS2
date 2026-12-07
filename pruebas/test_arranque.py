import re

import main


def test_main_encuentra_el_hud():
    assert main.HUD.is_file()
    assert "J.A.R.V.I.S." in main.HUD.read_text(encoding="utf-8")


def test_hud_sin_internet_y_con_sus_fuentes():
    hud = main.HUD.parent
    for archivo in hud.rglob("*"):
        if archivo.suffix in {".html", ".css", ".js"}:
            texto = archivo.read_text(encoding="utf-8")
            assert not re.search(r"""(https?:|wss?:|["'(]\s*)//""", texto), archivo
    fuentes = re.findall(r'url\("(fuentes/[^"]+)"\)', main.HUD.read_text(encoding="utf-8"))
    assert fuentes
    for ruta in fuentes:
        assert (hud / ruta).is_file(), ruta


def test_cerebro_se_importa():
    import cerebro  # noqa: F401


def test_hud_pinta_estado_y_respuesta():
    hud = main.HUD.read_text(encoding="utf-8")
    for tipo in ("estado", "respuesta_chat", "aviso", "gasto"):
        assert f'msg.tipo === "{tipo}"' in hud
    assert 'id="frase"' in hud


def test_hud_reposo_con_cerebro_y_cabecera_que_arrastra():
    hud = main.HUD.read_text(encoding="utf-8")
    assert 'class="cerebro' in hud and "<svg" in hud
    assert "{{" not in hud  # el SVG de la maqueta venía con plantillas
    assert 'class="arrastre"' in hud and "function ventanaMaximizada(" in hud
    for llamada in ("minimizar()", "alternar_maximizar()", "cerrar()", "restaurar_bajo_raton(", "mover("):
        assert f"api.{llamada}" in hud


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


def test_simulador_hace_el_ciclo_sin_ia(tmp_path, monkeypatch):
    import simulador
    from cerebro import claude, claves, coordinador
    from test_coordinador import Ventana
    monkeypatch.setattr(claude, "Suscripcion", simulador.Falsa)
    monkeypatch.setattr(simulador.time, "sleep", lambda _: None)
    api = main.Api(claves.Almacen(tmp_path / "claves.json"))
    api._ventana = Ventana()
    api.enviar({"tipo": "mensaje", "texto": "hola"})
    assert api._ventana.recibidos == [coordinador.PENSANDO,
                                      {"tipo": "respuesta_chat", "texto": "Simulador: recibí «hola»"},
                                      api._coordinador.gasto(), coordinador.EN_ESPERA]
    assert api.comprobar_conexion() == "listo"
