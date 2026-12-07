"""Pruebas de la conexión con Claude: procesos y clientes falsos. Sin red, sin Claude real y sin claves reales."""
import io
import json
import threading
from types import SimpleNamespace
import uuid

import anthropic
import httpx2
import pytest

import main
from cerebro import claude, claves

SESION = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"}


def estado_falso(datos):
    return lambda orden, **_: SimpleNamespace(stdout=json.dumps(datos).encode())


class Proceso:
    def __init__(self, eventos):
        self.stdin = io.BytesIO()
        self.stdin.close = lambda: None
        self.stdout = [(e if isinstance(e, str) else json.dumps(e)).encode() + b"\n" for e in eventos]

    def poll(self):
        return 0

    def wait(self):
        return 0

    def kill(self):
        pass


def suscripcion(eventos=(), datos=SESION, visto=None):
    def popen(orden, **opciones):
        proceso = Proceso(eventos)
        if visto is not None:
            visto.update(orden=orden, env=opciones["env"], proceso=proceso)
        return proceso
    return claude.Suscripcion(buscar=lambda: "claude", ejecutar=estado_falso(datos), popen=popen)


def delta(texto):
    return {"type": "stream_event", "event": {"delta": {"type": "text_delta", "text": texto}}}


def test_responde_aislado_y_sin_nada_que_cobre(monkeypatch):
    for nombre in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_USE_BEDROCK"):
        monkeypatch.setenv(nombre, "x")
    visto, trozos = {}, []
    eventos = [delta("Ho"), delta("la"), {"type": "result", "result": "Hola", "usage": {"output_tokens": 3}}]
    texto, gasto = suscripcion(eventos, visto=visto).responder(
        "Eres JARVIS", [{"role": "user", "content": "buenas"}], al_escribir=trozos.append)
    assert (texto, trozos, gasto["output_tokens"], gasto["input_tokens"]) == ("Hola", ["Ho", "la"], 3, 0)
    orden = visto["orden"]
    assert orden[orden.index("--tools") + 1] == "" and orden[orden.index("--setting-sources") + 1] == ""
    assert "--strict-mcp-config" in orden and "--bare" not in orden
    assert not [k for k in visto["env"] if k.startswith(("ANTHROPIC_", "CLAUDE_CODE_USE_"))]
    assert b"[Usuario]\nbuenas" in visto["proceso"].stdin.getvalue()


@pytest.mark.parametrize("datos, estado", [
    (SESION, "listo"),
    ({"authMethod": "none"}, "sin_sesion"),
    ({"authMethod": "api_key"}, "no_es_suscripcion"),
    ({"authMethod": "oauth_token"}, "no_es_suscripcion"),
    ({"authMethod": "claude.ai", "apiProvider": "bedrock"}, "no_es_suscripcion"),
    ("no es un objeto", "error"),
])
def test_solo_vale_la_suscripcion(datos, estado):
    assert suscripcion(datos=datos).comprobar() == estado


def test_si_no_es_la_suscripcion_no_lanza_nada():
    visto = {}
    with pytest.raises(claude.ErrorClaude) as error:
        suscripcion(datos={"authMethod": "api_key"}, visto=visto).responder("s", [])
    assert error.value.estado == "no_es_suscripcion" and not visto
    assert claude.Suscripcion(buscar=lambda: None).comprobar() == "sin_claude_code"


@pytest.mark.parametrize("eventos, estado", [
    ([{"type": "result", "is_error": True, "result": "Invalid API key · Please run /login"}], "sin_sesion"),
    ([{"type": "result", "is_error": True, "result": "You've hit your usage limit"}], "limite"),
    (["error: unknown option. Usage: claude [options]"], "error"),
    ([delta("a medias")], "error"),
])
def test_errores_de_claude_code(eventos, estado):
    with pytest.raises(claude.ErrorClaude) as error:
        suscripcion(eventos).responder("s", [{"role": "user", "content": "x"}])
    assert error.value.estado == estado


class Cliente:
    """Imita lo que se usa del SDK."""

    def __init__(self, fallo=None, stop="end_turn"):
        self.fallo, self.stop, self.pedido = fallo, stop, None
        self.models = SimpleNamespace(retrieve=self._fallar)
        self.messages = SimpleNamespace(stream=self._stream)

    def _fallar(self, *_):
        if self.fallo:
            raise self.fallo

    def _stream(self, **pedido):
        self._fallar()
        self.pedido = pedido
        final = SimpleNamespace(stop_reason=self.stop, content=[SimpleNamespace(type="text", text="Hola")],
                                usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 5}))
        flujo = SimpleNamespace(text_stream=["Hola"], get_final_message=lambda: final)

        class Contexto:
            __enter__ = lambda s: flujo
            __exit__ = lambda s, *a: False
        return Contexto()


def test_la_api_pide_con_cache_y_devuelve_el_gasto():
    cliente = Cliente()
    texto, gasto = claude.Api("", cliente).responder("s", [{"role": "user", "content": "x"}])
    assert texto == "Hola" and gasto["input_tokens"] == 5
    assert cliente.pedido["model"] == claude.MODELO and cliente.pedido["cache_control"] == {"type": "ephemeral"}
    with pytest.raises(claude.ErrorClaude):
        claude.Api("", Cliente(stop="refusal")).responder("s", [])


def error_http(clase, codigo):
    respuesta = httpx2.Response(codigo, request=httpx2.Request("GET", "http://prueba"))
    return clase("fallo", response=respuesta, body=None)


@pytest.mark.parametrize("fallo, estado", [
    (error_http(anthropic.AuthenticationError, 401), "clave_no_valida"),
    (error_http(anthropic.RateLimitError, 429), "limite"),
    (error_http(anthropic.InternalServerError, 500), "error"),
    (anthropic.APIConnectionError(request=httpx2.Request("GET", "http://prueba")), "sin_conexion"),
])
def test_errores_de_la_api(fallo, estado):
    assert claude.Api("", Cliente(fallo)).comprobar() == estado
    with pytest.raises(claude.ErrorClaude) as error:
        claude.Api("", Cliente(fallo)).responder("s", [])
    assert error.value.estado == estado
    assert claude.Api("").comprobar() == "falta_clave"


def test_nunca_dos_llamadas_a_la_vez():
    dentro, soltar, orden = threading.Event(), threading.Event(), []

    def escribir(_):
        dentro.set()
        soltar.wait(5)
        orden.append("fin primera")

    primera = threading.Thread(target=lambda: claude.Api("", Cliente()).responder("s", [], al_escribir=escribir))
    segunda = threading.Thread(target=lambda: suscripcion(
        [{"type": "result", "result": "ok"}]).responder("s", []) and orden.append("fin segunda"))
    primera.start()
    assert dentro.wait(5)
    segunda.start()
    segunda.join(0.2)
    assert segunda.is_alive()
    soltar.set()
    primera.join(5)
    segunda.join(5)
    assert orden == ["fin primera", "fin segunda"]


def test_la_api_esta_apagada_salvo_que_la_elijas(tmp_path, monkeypatch):
    monkeypatch.setattr(claves, "vaciar_portapapeles", lambda: True)
    api = main.Api(claves.Almacen(tmp_path / "claves.json"))
    assert api.conexion() == {"proveedor": "suscripcion", "hay_clave": False}
    assert api.elegir_proveedor("api")["proveedor"] == "suscripcion"  # sin clave no se puede
    clave = "sk-ant-" + uuid.uuid4().hex
    api.guardar_clave("anthropic", clave)
    assert api.conexion() == {"proveedor": "suscripcion", "hay_clave": True}  # guardarla no la activa
    assert api.elegir_proveedor("api")["proveedor"] == "api"
    vistas = []
    monkeypatch.setattr(claude.Api, "comprobar", lambda self: vistas.append(1) or "listo")
    assert api.comprobar_conexion() == "listo" and vistas
    assert clave not in str([api.conexion(), api.elegir_proveedor("otro")])
    api.guardar_clave("anthropic", "sk-ant-" + uuid.uuid4().hex)
    assert api.conexion()["proveedor"] == "api"  # cambiar una clave por otra no toca tu elección
    api.guardar_clave("anthropic", "")
    assert api.conexion()["proveedor"] == "suscripcion"
    claude.guardar_proveedor(tmp_path / "ajustes.json", "api")  # un «api» que quedara de antes
    api.guardar_clave("anthropic", clave)
    assert api.conexion()["proveedor"] == "suscripcion"  # una clave nueva no reactiva el pago
    (tmp_path / "ajustes.json").write_text("{roto", encoding="utf-8")
    assert api.conexion()["proveedor"] == "suscripcion"
