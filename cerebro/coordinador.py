"""Coordinador: recibe los mensajes del chat, contesta con Claude y lo apunta todo en el historial.

Habla solo con mensajes de docs/CONTRATO.md: entran `mensaje`, `respuesta` (de la ficha y del equipo) y `aprobar`, y salen
`estado`, `respuesta_chat`, `escena` (ficha y equipo), `registro`, `aviso`, `aprobaciones` y `gasto`."""
from pathlib import Path
import threading

from . import claude, fabrica
from .botones import BASE, Botones
from .ficha import leer as leer_ficha
from .historial import Historial

AGENTE = BASE / "coordinador.md"
CREADOS = BASE / "creados"  # los agentes que crea JARVIS: fuera de git
DECIDIDO = ("Aprobado", "Rechazado", "Agente creado", "Agentes no creados")  # líneas «herramienta» que Claude recibe
CONTEXTO = 20  # mensajes que se envían a Claude: `claude -p` reenvía la conversación entera en cada llamada
ROLES = {"usuario": "user", "jarvis": "assistant"}
TOPE_MENSAJES, TOPE_TOKENS = 50, 500_000  # al día; provisionales hasta ver el uso real


def instrucciones(ruta=AGENTE):
    """El texto del agente sin su cabecera `---`."""
    texto = Path(ruta).read_text(encoding="utf-8")
    if texto.startswith("---"):
        texto = texto.split("---", 2)[2]
    return texto.strip()


PENSANDO = {"tipo": "estado", "etiqueta": "PENSANDO", "frase": "Pensando lo que me pides"}
EN_ESPERA = {"tipo": "estado", "etiqueta": "EN ESPERA", "frase": ""}


class Coordinador:
    def __init__(self, conexion, historial, emitir, sistema=instrucciones, carpeta_agentes=None):
        """emitir(mensaje) lleva cada mensaje del contrato al HUD en cuanto ocurre."""
        self._conexion, self._historial, self._emitir, self._sistema = conexion, historial, emitir, sistema
        self._candado = threading.Lock()  # un mensaje cada vez, para que el historial no se cruce
        self._botones = Botones(historial, emitir, carpeta_agentes or CREADOS)
        # lo que main.py manda al abrir: la ficha o el equipo sin decidir, y la bandeja
        self.ficha, self.equipo, self.aprobaciones = self._botones.ficha, self._botones.equipo, self._botones.aprobaciones

    def atender(self, mensaje):
        if isinstance(mensaje, dict) and mensaje.get("tipo") == "respuesta":
            botones = {"ficha": (self._botones.responder_ficha, ("vale", "cambiar")),
                       "equipo": (self._botones.responder_equipo, ("crear", "no"))}
            responder, opciones = botones.get(str(mensaje.get("a")), (None, ()))
            if mensaje.get("opcion") in opciones:
                with self._candado:
                    responder(mensaje["opcion"])
                return
        if isinstance(mensaje, dict) and mensaje.get("tipo") == "aprobar" and isinstance(mensaje.get("id"), str) \
                and isinstance(mensaje.get("si"), bool):
            with self._candado:
                self._botones.decidir(mensaje["id"], mensaje["si"])
            return
        if not (isinstance(mensaje, dict) and mensaje.get("tipo") == "mensaje"
                and isinstance(mensaje.get("texto"), str) and mensaje["texto"].strip()):
            self._emitir(_fallo("No he entendido ese mensaje."))
            return
        with self._candado:
            self._emitir(PENSANDO)
            try:
                for saliente in self._responder(mensaje):
                    self._emitir(saliente)
            finally:
                try:
                    self._emitir(self.gasto())
                finally:
                    self._emitir(EN_ESPERA)

    def gasto(self):
        mensajes, tokens = self._historial.hoy()
        return {"tipo": "gasto", "mensajes": mensajes, "tokens": tokens,
                "tope_mensajes": TOPE_MENSAJES, "tope_tokens": TOPE_TOKENS}

    def _responder(self, mensaje):
        mensajes, tokens = self._historial.hoy()
        if mensajes >= TOPE_MENSAJES or tokens >= TOPE_TOKENS:  # ni se mira qué conexión hay: nadie gasta
            return [_fallo(self._historial.anotar(
                "error", f"Has llegado al tope de hoy ({mensajes} mensajes, {tokens} tokens). Vuelvo mañana.",
                estado="tope"))]
        self._historial.anotar("usuario", mensaje["texto"].strip(), por_voz=bool(mensaje.get("por_voz")))
        try:
            texto, gasto = self._conexion().responder(self._sistema_con_contexto(), self._conversacion())
        except claude.ErrorClaude as exc:
            return [_fallo(self._historial.anotar("error", str(exc), estado=exc.estado))]
        except Exception as exc:
            self._historial.anotar("error", type(exc).__name__)  # para que no quede una pregunta sin rastro
            raise
        texto = self._historial.anotar("jarvis", texto, modelo=claude.MODELO, gasto=gasto)
        datos, propuesta = leer_ficha(texto)
        if datos:
            return self._botones.nueva_ficha(datos, propuesta)
        return [{"tipo": "respuesta_chat", "texto": texto}]

    def _sistema_con_contexto(self):
        """El agente, más lo que el usuario ya decidió y los agentes que hay: así no lo vuelve a pedir."""
        decidido = [h["texto"] for h in self._historial.ultimos(CONTEXTO * 5)
                    if h.get("rol") == "herramienta" and h.get("texto", "").startswith(DECIDIDO)][-10:]
        existen = fabrica.nombres(BASE, self._botones.creados)
        return "\n".join([self._sistema(), "", "## Lo que ya está decidido", *(f"- {d}" for d in decidido),
                          f"Agentes que ya existen: {', '.join(existen)}"])

    def _conversacion(self):
        """Lo último de la charla, ya tapado: ninguna clave llega a Claude."""
        charla = [h for h in self._historial.ultimos(CONTEXTO * 5) if h.get("rol") in ROLES][-CONTEXTO:]
        while charla and charla[0]["rol"] != "usuario":  # Claude pide empezar por el usuario
            charla.pop(0)
        return [{"role": ROLES[h["rol"]], "content": h["texto"]} for h in charla]


def _fallo(texto):
    return {"tipo": "aviso", "nivel": "fallo", "texto": texto}
