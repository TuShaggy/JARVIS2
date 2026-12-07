"""Pruebas del coordinador: conexión falsa, sin red, sin Claude real y sin claves reales."""
import json

import main
from cerebro import claude, claves, coordinador

FALSA = "sk-ant-" + "x" * 30  # clave inventada con forma de clave


class Conexion:
    def __init__(self, texto="Hola", error=None):
        self.texto, self.error, self.vistos = texto, error, []

    def responder(self, system, mensajes):
        self.vistos.append((system, mensajes))
        if self.error:
            raise self.error
        return self.texto, {"input_tokens": 5, "output_tokens": 2}


# Del cerebro al HUD, según docs/CONTRATO.md: tipo → campos obligatorios
CONTRATO = {"estado": {"etiqueta", "frase"}, "pensamiento": {"texto"}, "respuesta_chat": {"texto"},
            "escena": {"nombre", "datos"}, "progreso": {"tareas", "porcentaje"}, "registro": {"hora", "texto"},
            "aprobaciones": {"proyecto", "items"}, "aviso": {"texto", "nivel"}}


def cumple(mensaje):
    return mensaje.get("tipo") in CONTRATO and set(mensaje) == CONTRATO[mensaje["tipo"]] | {"tipo"}


class Jarvis(coordinador.Coordinador):
    """El coordinador de verdad; `atender` devuelve lo que emitió, comprobando que cumple el contrato."""

    def atender(self, mensaje):
        self.emitidos.clear()
        super().atender(mensaje)
        assert all(map(cumple, self.emitidos)), self.emitidos
        return list(self.emitidos)


def montar(tmp_path, **opciones):
    conexion = Conexion(**opciones)
    historial = coordinador.Historial(tmp_path / "historial.jsonl")
    emitidos = []
    jarvis = Jarvis(lambda: conexion, historial, emitidos.append)
    jarvis.emitidos = emitidos
    return jarvis, conexion, historial


def lineas(historial):
    return [json.loads(l) for l in historial.ruta.read_text(encoding="utf-8").splitlines()]


def test_responde_y_lo_apunta_todo(tmp_path):
    jarvis, conexion, historial = montar(tmp_path)
    assert jarvis.atender({"tipo": "mensaje", "texto": "buenas", "por_voz": False}) == [
        coordinador.PENSANDO, {"tipo": "respuesta_chat", "texto": "Hola"}, coordinador.EN_ESPERA]
    system, mensajes = conexion.vistos[0]
    assert "Eres JARVIS" in system and mensajes == [{"role": "user", "content": "buenas"}]
    usuario, respuesta = lineas(historial)
    assert (usuario["rol"], usuario["texto"]) == ("usuario", "buenas")
    assert (respuesta["rol"], respuesta["gasto"]["output_tokens"]) == ("jarvis", 2)


def test_solo_envia_lo_ultimo_y_empezando_por_el_usuario(tmp_path):
    jarvis, conexion, historial = montar(tmp_path)
    for i in range(30):
        historial.anotar("usuario", f"p{i}")
        historial.anotar("herramienta", "algo")
        historial.anotar("jarvis", f"r{i}")
    jarvis.atender({"tipo": "mensaje", "texto": "última"})
    mensajes = conexion.vistos[0][1]
    assert len(mensajes) <= coordinador.CONTEXTO and mensajes[0]["role"] == "user"
    assert mensajes[-1] == {"role": "user", "content": "última"}


def test_ninguna_clave_llega_al_historial_ni_a_claude(tmp_path):
    jarvis, conexion, historial = montar(tmp_path, texto=f"tu clave es {FALSA}")
    respuesta = jarvis.atender({"tipo": "mensaje", "texto": f"guarda {FALSA}"})
    assert FALSA not in historial.ruta.read_text(encoding="utf-8")
    assert FALSA not in json.dumps(conexion.vistos) and FALSA not in json.dumps(respuesta)


def test_un_fallo_de_claude_es_un_aviso(tmp_path):
    jarvis, _, historial = montar(tmp_path, error=claude.ErrorClaude("limite"))
    assert jarvis.atender({"tipo": "mensaje", "texto": "hola"}) == [
        coordinador.PENSANDO, {"tipo": "aviso", "nivel": "fallo", "texto": claude.MENSAJES["limite"]},
        coordinador.EN_ESPERA]
    assert lineas(historial)[-1]["rol"] == "error"


def test_si_algo_explota_vuelve_a_en_espera(tmp_path):
    jarvis, _, historial = montar(tmp_path, error=RuntimeError("roto"))
    try:
        jarvis.atender({"tipo": "mensaje", "texto": "hola"})
    except RuntimeError:
        pass
    assert jarvis.emitidos == [coordinador.PENSANDO, coordinador.EN_ESPERA]
    assert lineas(historial)[-1] == {**lineas(historial)[-1], "rol": "error", "texto": "RuntimeError"}


def test_mensaje_raro_no_llama_a_claude(tmp_path):
    jarvis, conexion, historial = montar(tmp_path)
    for raro in (None, "hola", {"tipo": "aprobar"}, {"tipo": "mensaje", "texto": "  "}, {"tipo": "mensaje", "texto": 3}):
        [aviso] = jarvis.atender(raro)
        assert aviso["tipo"] == "aviso"
    assert not conexion.vistos and not historial.ruta.exists()


def test_una_linea_rota_se_salta(tmp_path):
    historial = coordinador.Historial(tmp_path / "historial.jsonl")
    historial.anotar("usuario", "uno")
    with historial.ruta.open("a", encoding="utf-8") as archivo:
        archivo.write('{"rol": "jarv')
    assert [h["texto"] for h in historial.ultimos(10)] == ["uno"]


def test_instrucciones_sin_cabecera():
    texto = coordinador.instrucciones()
    assert texto.startswith("Eres JARVIS") and "modelo:" not in texto


class Ventana:
    """Hace de la ventana de pywebview: guarda lo que el cerebro manda a `recibir` del HUD."""

    def __init__(self):
        self.recibidos = []

    def evaluate_js(self, codigo):
        assert codigo.startswith("recibir(") and codigo.endswith(")")
        self.recibidos.append(json.loads(codigo[len("recibir("):-1]))


def api_con_ventana(tmp_path):
    api = main.Api(claves.Almacen(tmp_path / "claves.json"))
    api._ventana = Ventana()
    return api, api._ventana.recibidos


def test_enviar_desde_el_hud(tmp_path, monkeypatch):
    monkeypatch.setattr(claude, "Suscripcion", lambda: Conexion("Aquí «estoy»   </script>"))
    api, recibidos = api_con_ventana(tmp_path)
    assert api.enviar({"tipo": "mensaje", "texto": "hola"}) is None
    assert recibidos == [coordinador.PENSANDO, {"tipo": "respuesta_chat", "texto": "Aquí «estoy»   </script>"},
                         coordinador.EN_ESPERA]
    assert (tmp_path / "historial.jsonl").is_file()


def test_si_el_coordinador_explota_el_hud_recibe_un_aviso(tmp_path, monkeypatch):
    monkeypatch.setattr(claude, "Suscripcion", lambda: Conexion(error=RuntimeError("roto")))
    api, recibidos = api_con_ventana(tmp_path)
    api.enviar({"tipo": "mensaje", "texto": "hola"})
    assert recibidos[:2] == [coordinador.PENSANDO, coordinador.EN_ESPERA]
    assert recibidos[2]["tipo"] == "aviso" and all(map(cumple, recibidos))
