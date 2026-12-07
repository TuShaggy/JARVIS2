"""Conexión con Claude: con tu suscripción (por defecto) o con una clave de API (de pago, solo si la eliges).

Las dos ofrecen comprobar() -> estado, que no gasta, y responder(system, mensajes) -> (texto, usage)."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

from . import guardado

MODELO = "claude-sonnet-5-5"
PROVEEDORES = ("suscripcion", "api")
ESPERA = 300  # segundos como mucho por respuesta
_turno = threading.Lock()  # nunca dos llamadas a la vez
_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

MENSAJES = {
    "sin_claude_code": "No encuentro Claude Code en este PC.",
    "sin_sesion": "Claude Code no tiene la sesión iniciada: abre «claude» y escribe /login.",
    "no_es_suscripcion": "Claude Code no está entrando con tu suscripción, y JARVIS no la sustituye por algo de pago.",
    "falta_clave": "No hay clave de API de Anthropic guardada.",
    "clave_no_valida": "La clave de API de Anthropic no es válida.",
    "sin_conexion": "No hay conexión con Anthropic.",
    "limite": "Has llegado al límite de uso por ahora.",
    "rechazo": "Claude no ha querido responder a esto.",
    "error": "Claude ha devuelto un error.",
}


class ErrorClaude(Exception):
    def __init__(self, estado, detalle=""):
        super().__init__(f"{MENSAJES[estado]} {detalle}".strip())
        self.estado = estado


def leer_proveedor(ruta):
    try:
        nombre = json.loads(Path(ruta).read_text(encoding="utf-8"))["proveedor"]
    except (OSError, ValueError, KeyError, TypeError):
        return "suscripcion"
    return nombre if nombre in PROVEEDORES else "suscripcion"


def guardar_proveedor(ruta, nombre):
    if nombre not in PROVEEDORES:
        raise ValueError("Proveedor desconocido")
    guardado.write_text(ruta, json.dumps({"proveedor": nombre}))


def buscar_claude_code():
    for candidata in (Path.home() / ".local" / "bin" / "claude.exe",
                      Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd"):
        if candidata.is_file():
            return str(candidata)
    return shutil.which("claude")


def _entorno():
    """Sin nada que haga a Claude Code cobrar por API o salir por otro proveedor."""
    return {k: v for k, v in os.environ.items()
            if not k.upper().startswith(("ANTHROPIC_", "CLAUDE_CODE_USE_"))}


class Suscripcion:
    """Claude con la sesión que ya tienes en Claude Code, usando `claude -p`. Nunca lee sus credenciales."""

    def __init__(self, buscar=buscar_claude_code, ejecutar=subprocess.run, popen=subprocess.Popen):
        self._buscar, self._ejecutar, self._popen = buscar, ejecutar, popen

    def comprobar(self):
        programa = self._buscar()
        if not programa:
            return "sin_claude_code"
        try:
            with tempfile.TemporaryDirectory(prefix="jarvis-claude-") as carpeta:
                salida = self._ejecutar([programa, "auth", "status"], cwd=carpeta, env=_entorno(),
                                        capture_output=True, timeout=30, creationflags=_SIN_VENTANA).stdout
            datos = json.loads(salida)  # lleva tu correo: ni se guarda ni se registra
            metodo = datos.get("authMethod")
        except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
            return "error"
        if metodo == "none":
            return "sin_sesion"
        if metodo != "claude.ai" or datos.get("apiProvider", "firstParty") != "firstParty":
            return "no_es_suscripcion"
        return "listo"

    def responder(self, system, mensajes, modelo=MODELO, al_escribir=None):
        with _turno:
            estado = self.comprobar()  # antes de cada uso, para no cobrar nunca sin querer
            if estado != "listo":
                raise ErrorClaude(estado)
            with tempfile.TemporaryDirectory(prefix="jarvis-claude-", ignore_cleanup_errors=True) as carpeta:
                return self._lanzar(carpeta, system, mensajes, modelo, al_escribir)

    def _lanzar(self, carpeta, system, mensajes, modelo, al_escribir):
        instrucciones = Path(carpeta) / "system.md"
        instrucciones.write_text(system, encoding="utf-8")
        # Sin tus ajustes, CLAUDE.md, hooks, herramientas ni conectores MCP. Sin --bare: ignora la suscripción.
        orden = [self._buscar(), "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
                 "--system-prompt-file", str(instrucciones), "--no-session-persistence", "--disable-slash-commands",
                 "--setting-sources", "", "--tools", "", "--strict-mcp-config", "--model", modelo]
        try:
            proceso = self._popen(orden, cwd=carpeta, env=_entorno(), stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=_SIN_VENTANA)
        except OSError as exc:
            raise ErrorClaude("error", str(exc)) from exc
        # shortcut: con claude.cmd (npm) esto mata cmd.exe y no su hijo; con claude.exe basta. Matar el árbol si pasa.
        vigilante = threading.Timer(ESPERA, proceso.kill)
        vigilante.daemon = True
        vigilante.start()
        try:
            return self._leer(proceso, mensajes, al_escribir)
        finally:
            vigilante.cancel()
            if proceso.poll() is None:
                proceso.kill()
            proceso.wait()

    def _leer(self, proceso, mensajes, al_escribir):
        quien = {"user": "Usuario", "assistant": "JARVIS"}
        conversacion = "\n\n".join(f"[{quien[m['role']]}]\n{m['content']}" for m in mensajes)
        try:
            proceso.stdin.write(f"{conversacion}\n\nResponde ahora como JARVIS, en tu siguiente turno.".encode("utf-8"))
            proceso.stdin.close()
        except OSError:
            pass  # el proceso ya ha muerto: lo que dijera se lee abajo
        texto, final, otras = "", {}, []
        for cruda in proceso.stdout:
            linea = cruda.decode("utf-8", errors="replace").strip()
            try:
                evento = json.loads(linea)
                tipo = evento.get("type")
            except (ValueError, AttributeError):
                otras.append(linea)
                continue
            if tipo == "stream_event":
                delta = (evento.get("event") or {}).get("delta") or {}
                if delta.get("type") == "text_delta" and delta.get("text"):
                    texto += delta["text"]
                    if al_escribir:
                        al_escribir(delta["text"])
            elif tipo == "result":
                final = evento
        if not final or final.get("is_error"):
            raise _error_de_claude_code(str(final.get("result") or " ".join(otras[-3:])))
        return texto or str(final.get("result") or ""), _gasto(final.get("usage") or {})


def _error_de_claude_code(detalle):
    bajo = detalle.casefold()
    if "/login" in bajo or "not logged" in bajo or "authenticat" in bajo:
        return ErrorClaude("sin_sesion")
    if "limit" in bajo or "quota" in bajo:
        return ErrorClaude("limite", detalle[:300])
    return ErrorClaude("error", detalle[:300])


def _gasto(usage):
    campos = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    return {c: usage.get(c) or 0 for c in campos}


class Api:
    """Claude con clave de API: cuesta dinero por uso."""

    def __init__(self, clave, cliente=None):
        self._cliente = cliente
        if cliente is None and clave:
            import anthropic
            # dirección fija: la clave no puede acabar en otro servidor por una variable de entorno
            self._cliente = anthropic.Anthropic(api_key=clave, base_url="https://api.anthropic.com", max_retries=2)

    def comprobar(self, modelo=MODELO):
        if not self._cliente:
            return "falta_clave"
        try:
            self._cliente.models.retrieve(modelo)  # no gasta tokens
        except Exception as exc:
            return _error_de_api(exc).estado
        return "listo"

    def responder(self, system, mensajes, modelo=MODELO, al_escribir=None):
        if not self._cliente:
            raise ErrorClaude("falta_clave")
        with _turno:
            try:
                with self._cliente.messages.stream(model=modelo, max_tokens=16000, system=system, messages=mensajes,
                                                   cache_control={"type": "ephemeral"}) as flujo:
                    for trozo in flujo.text_stream:
                        if al_escribir:
                            al_escribir(trozo)
                    final = flujo.get_final_message()
            except Exception as exc:
                raise _error_de_api(exc) from exc
        if final.stop_reason == "refusal":
            raise ErrorClaude("rechazo")
        texto = "".join(b.text for b in final.content if b.type == "text")
        return texto, _gasto(final.usage.model_dump())


def _error_de_api(exc):
    import anthropic
    if isinstance(exc, anthropic.AuthenticationError):
        return ErrorClaude("clave_no_valida")
    if isinstance(exc, anthropic.APIConnectionError):
        return ErrorClaude("sin_conexion")
    if isinstance(exc, anthropic.RateLimitError):
        return ErrorClaude("limite")
    if isinstance(exc, anthropic.APIStatusError):
        if "credit balance" in str(exc):
            return ErrorClaude("error", "Tu cuenta de API no tiene saldo.")
        return ErrorClaude("error", f"Código {exc.status_code}.")
    return ErrorClaude("error", type(exc).__name__)
