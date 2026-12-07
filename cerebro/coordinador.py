"""Coordinador: recibe los mensajes del chat, contesta con Claude y lo apunta todo en el historial.

Habla solo con mensajes de docs/CONTRATO.md: entra `mensaje` y salen `estado`, `respuesta_chat` o `aviso`."""
from datetime import datetime
import json
from pathlib import Path
import threading

from . import claude, tapar

AGENTE = Path(__file__).parent.parent / "agentes" / "coordinador.md"
CONTEXTO = 20  # mensajes que se envían a Claude: `claude -p` reenvía la conversación entera en cada llamada
ROLES = {"usuario": "user", "jarvis": "assistant"}


def instrucciones(ruta=AGENTE):
    """El texto del agente sin su cabecera `---`."""
    texto = Path(ruta).read_text(encoding="utf-8")
    if texto.startswith("---"):
        texto = texto.split("---", 2)[2]
    return texto.strip()


class Historial:
    """Todo lo que pasa, una línea JSON por hecho. Solo se añade. Ninguna línea se escribe sin pasar por tapar."""

    def __init__(self, ruta):
        self.ruta = Path(ruta)

    def anotar(self, rol, texto, **extra):
        """rol: usuario, jarvis, herramienta o error. Devuelve el texto ya tapado."""
        texto = tapar.tapar(texto)[0]
        linea = {"hora": datetime.now().isoformat(timespec="seconds"), "rol": rol, "texto": texto, **extra}
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        with self.ruta.open("a", encoding="utf-8", newline="\n") as archivo:
            archivo.write(json.dumps(linea, ensure_ascii=False) + "\n")
        return texto

    def ultimos(self, n):
        # shortcut: lee el archivo entero; si crece a muchos MB, leer solo el final
        try:
            lineas = self.ruta.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []
        hechos = []
        for linea in lineas:
            try:
                hechos.append(json.loads(linea))
            except ValueError:
                continue  # una línea a medias de un cierre brusco
        return hechos[-n:]


PENSANDO = {"tipo": "estado", "etiqueta": "PENSANDO", "frase": "Pensando lo que me pides"}
EN_ESPERA = {"tipo": "estado", "etiqueta": "EN ESPERA", "frase": ""}


class Coordinador:
    def __init__(self, conexion, historial, emitir, sistema=instrucciones):
        """emitir(mensaje) lleva cada mensaje del contrato al HUD en cuanto ocurre."""
        self._conexion, self._historial, self._emitir, self._sistema = conexion, historial, emitir, sistema
        self._candado = threading.Lock()  # un mensaje cada vez, para que el historial no se cruce

    def atender(self, mensaje):
        if not (isinstance(mensaje, dict) and mensaje.get("tipo") == "mensaje"
                and isinstance(mensaje.get("texto"), str) and mensaje["texto"].strip()):
            self._emitir(_fallo("No he entendido ese mensaje."))
            return
        with self._candado:
            self._emitir(PENSANDO)
            try:
                self._emitir(self._responder(mensaje))
            finally:
                self._emitir(EN_ESPERA)

    def _responder(self, mensaje):
        self._historial.anotar("usuario", mensaje["texto"].strip(), por_voz=bool(mensaje.get("por_voz")))
        try:
            texto, gasto = self._conexion().responder(self._sistema(), self._conversacion())
        except claude.ErrorClaude as exc:
            return _fallo(self._historial.anotar("error", str(exc), estado=exc.estado))
        except Exception as exc:
            self._historial.anotar("error", type(exc).__name__)  # para que no quede una pregunta sin rastro
            raise
        texto = self._historial.anotar("jarvis", texto, modelo=claude.MODELO, gasto=gasto)
        return {"tipo": "respuesta_chat", "texto": texto}

    def _conversacion(self):
        """Lo último de la charla, ya tapado: ninguna clave llega a Claude."""
        charla = [h for h in self._historial.ultimos(CONTEXTO * 5) if h.get("rol") in ROLES][-CONTEXTO:]
        while charla and charla[0]["rol"] != "usuario":  # Claude pide empezar por el usuario
            charla.pop(0)
        return [{"role": ROLES[h["rol"]], "content": h["texto"]} for h in charla]


def _fallo(texto):
    return {"tipo": "aviso", "nivel": "fallo", "texto": texto}
