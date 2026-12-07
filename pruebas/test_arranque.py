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
