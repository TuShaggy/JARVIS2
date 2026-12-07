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


def montar(tmp_path, **opciones):
    conexion = Conexion(**opciones)
    historial = coordinador.Historial(tmp_path / "historial.jsonl")
    return coordinador.Coordinador(lambda: conexion, historial), conexion, historial


def lineas(historial):
    return [json.loads(l) for l in historial.ruta.read_text(encoding="utf-8").splitlines()]


def test_responde_y_lo_apunta_todo(tmp_path):
    jarvis, conexion, historial = montar(tmp_path)
    assert jarvis.atender({"tipo": "mensaje", "texto": "buenas", "por_voz": False}) == [
        {"tipo": "respuesta_chat", "texto": "Hola"}]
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
    [aviso] = jarvis.atender({"tipo": "mensaje", "texto": "hola"})
    assert aviso == {"tipo": "aviso", "nivel": "fallo", "texto": claude.MENSAJES["limite"]}
    assert lineas(historial)[-1]["rol"] == "error"


def test_mensaje_raro_no_llama_a_claude(tmp_path):
    jarvis, conexion, historial = montar(tmp_path)
    for raro in (None, "hola", {"tipo": "aprobar"}, {"tipo": "mensaje", "texto": "  "}, {"tipo": "mensaje", "texto": 3}):
        assert jarvis.atender(raro)[0]["tipo"] == "aviso"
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


def test_enviar_desde_el_hud(tmp_path, monkeypatch):
    monkeypatch.setattr(claude, "Suscripcion", lambda: Conexion("Aquí estoy"))
    api = main.Api(claves.Almacen(tmp_path / "claves.json"))
    assert api.enviar({"tipo": "mensaje", "texto": "hola"}) == [{"tipo": "respuesta_chat", "texto": "Aquí estoy"}]
    assert (tmp_path / "historial.jsonl").is_file()
