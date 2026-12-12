"""Coordinador: recibe los mensajes del chat, contesta con Claude y lo apunta todo en el historial.

Habla solo con mensajes de docs/CONTRATO.md: entran `mensaje` y `respuesta` (de la ficha) y salen `estado`, `respuesta_chat`,
`escena` (ficha), `registro`, `aviso` y `gasto`."""
from datetime import datetime
import json
import re
from pathlib import Path
import threading

from . import claude, precios, tapar

AGENTE = Path(__file__).parent.parent / "agentes" / "coordinador.md"
CONTEXTO = 20  # mensajes que se envían a Claude: `claude -p` reenvía la conversación entera en cada llamada
ROLES = {"usuario": "user", "jarvis": "assistant"}
TOPE_MENSAJES, TOPE_TOKENS = 50, 500_000  # al día; provisionales hasta ver el uso real
FICHA = re.compile(r"<ficha>(.*?)</ficha>", re.S)
CAMPOS_FICHA = ("entendido", "supuesto", "ideas", "no_hare")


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
        return self._hechos()[-n:]

    def hoy(self):
        """(respuestas, tokens) de hoy. Los tokens incluyen los de caché, para no quedarse corto."""
        dia = datetime.now().date().isoformat()
        gastos = [h.get("gasto") or {} for h in self._hechos()
                  if h.get("rol") == "jarvis" and h.get("hora", "").startswith(dia)]
        return len(gastos), sum(sum(g.values()) for g in gastos)

    def _hechos(self):
        # shortcut: lee el archivo entero; si crece a muchos MB, leer solo el final
        try:
            lineas = self.ruta.read_text(encoding="utf-8").split("\n")  # splitlines() parte también por U+2028
        except FileNotFoundError:
            return []
        hechos = []
        for linea in lineas:
            try:
                hechos.append(json.loads(linea))
            except ValueError:
                continue  # una línea a medias de un cierre brusco
        return hechos


PENSANDO = {"tipo": "estado", "etiqueta": "PENSANDO", "frase": "Pensando lo que me pides"}
EN_ESPERA = {"tipo": "estado", "etiqueta": "EN ESPERA", "frase": ""}


class Coordinador:
    def __init__(self, conexion, historial, emitir, sistema=instrucciones):
        """emitir(mensaje) lleva cada mensaje del contrato al HUD en cuanto ocurre."""
        self._conexion, self._historial, self._emitir, self._sistema = conexion, historial, emitir, sistema
        self._candado = threading.Lock()  # un mensaje cada vez, para que el historial no se cruce

    def atender(self, mensaje):
        if isinstance(mensaje, dict) and mensaje.get("tipo") == "respuesta" and mensaje.get("a") == "ficha"                 and mensaje.get("opcion") in ("vale", "cambiar"):
            with self._candado:
                self._responder_ficha(mensaje["opcion"])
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
            texto, gasto = self._conexion().responder(self._sistema(), self._conversacion())
        except claude.ErrorClaude as exc:
            return [_fallo(self._historial.anotar("error", str(exc), estado=exc.estado))]
        except Exception as exc:
            self._historial.anotar("error", type(exc).__name__)  # para que no quede una pregunta sin rastro
            raise
        texto = self._historial.anotar("jarvis", texto, modelo=claude.MODELO, gasto=gasto)
        ficha = _ficha(texto)
        if ficha:
            return [{"tipo": "escena", "nombre": "ficha", "datos": ficha},
                    {"tipo": "registro", "hora": datetime.now().strftime("%H:%M"), "texto": "Ficha preparada"}]
        return [{"tipo": "respuesta_chat", "texto": texto}]

    def _responder_ficha(self, opcion):
        """Los botones de la ficha. `cambiar` no hace nada aquí: el cambio llega después como `mensaje`."""
        if opcion != "vale":
            return
        self._historial.anotar("herramienta", "Ficha aprobada")
        self._emitir({"tipo": "registro", "hora": datetime.now().strftime("%H:%M"), "texto": "Ficha aprobada"})
        self._emitir({"tipo": "aviso", "nivel": "info", "texto": "Ficha aprobada; aún no sé construirla"})

    def _conversacion(self):
        """Lo último de la charla, ya tapado: ninguna clave llega a Claude."""
        charla = [h for h in self._historial.ultimos(CONTEXTO * 5) if h.get("rol") in ROLES][-CONTEXTO:]
        while charla and charla[0]["rol"] != "usuario":  # Claude pide empezar por el usuario
            charla.pop(0)
        return [{"role": ROLES[h["rol"]], "content": h["texto"]} for h in charla]


def _ficha(texto):
    """Los `datos` de la escena ficha si la respuesta trae un bloque <ficha>{json}</ficha> válido; si no, None (es charla).
    Los textos van tal cual: el HUD los pinta con textContent. El coste lo calcula precios.py, no la IA."""
    encontrada = FICHA.search(texto)
    try:
        crudo = json.loads(encontrada.group(1)) if encontrada else None
    except ValueError:
        return None
    if not isinstance(crudo, dict):
        return None
    datos = {c: crudo[c].strip() for c in CAMPOS_FICHA if isinstance(crudo.get(c), str) and crudo[c].strip()}
    if not datos:
        return None
    try:
        datos["coste"] = precios.estimar(crudo.get("tamano"))
    except ValueError:
        pass  # sin tamaño válido el HUD no pinta el bloque de coste
    return datos


def _fallo(texto):
    return {"tipo": "aviso", "nivel": "fallo", "texto": texto}
