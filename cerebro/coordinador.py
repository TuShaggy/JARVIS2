"""Coordinador: recibe los mensajes del chat, contesta con Claude y lo apunta todo en el historial.

Habla solo con mensajes de docs/CONTRATO.md: entran `mensaje`, `respuesta` (de la ficha y del equipo) y `aprobar`, y salen
`estado`, `respuesta_chat`, `escena` (ficha y equipo), `registro`, `aviso`, `aprobaciones` y `gasto`."""
from datetime import datetime
import json
import re
from pathlib import Path
import threading

from . import claude, fabrica, precios, tapar
from .bandeja import Bandeja, guardar_json

AGENTE = Path(__file__).parent.parent / "agentes" / "coordinador.md"
CREADOS = AGENTE.parent / "creados"  # los agentes que crea JARVIS: fuera de git
TOPE_AGENTES = 5
DECIDIDO = ("Aprobado", "Rechazado", "Agente creado", "Agentes no creados")  # líneas «herramienta» que Claude recibe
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
    def __init__(self, conexion, historial, emitir, sistema=instrucciones, carpeta_agentes=None):
        """emitir(mensaje) lleva cada mensaje del contrato al HUD en cuanto ocurre."""
        self._conexion, self._historial, self._emitir, self._sistema = conexion, historial, emitir, sistema
        self._candado = threading.Lock()  # un mensaje cada vez, para que el historial no se cruce
        self._bandeja = Bandeja(historial.ruta.with_name("bandeja.json"))
        self._sin_aprobar = historial.ruta.with_name("ficha.json")  # la última ficha, hasta que se aprueba
        self._sin_decidir = historial.ruta.with_name("equipo.json")  # el equipo propuesto, hasta el sí o el no
        self._creados = Path(carpeta_agentes or CREADOS)

    def atender(self, mensaje):
        if isinstance(mensaje, dict) and mensaje.get("tipo") == "respuesta":
            botones = {"ficha": (self._responder_ficha, ("vale", "cambiar")),
                       "equipo": (self._responder_equipo, ("crear", "no"))}
            responder, opciones = botones.get(str(mensaje.get("a")), (None, ()))
            if mensaje.get("opcion") in opciones:
                with self._candado:
                    responder(mensaje["opcion"])
                return
        if isinstance(mensaje, dict) and mensaje.get("tipo") == "aprobar" and isinstance(mensaje.get("id"), str) \
                and isinstance(mensaje.get("si"), bool):
            with self._candado:
                self._decidir(mensaje["id"], mensaje["si"])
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
        ficha, propuesta = _ficha(texto)
        if ficha:
            if self._sin_decidir.exists():
                self._sin_decidir.unlink()
                self._historial.anotar("herramienta", "Equipo sin decidir descartado")
            guardar_json(self._sin_aprobar, {"datos": ficha, **propuesta})
            return [{"tipo": "escena", "nombre": "ficha", "datos": ficha},
                    _registro("Ficha preparada")]
        return [{"tipo": "respuesta_chat", "texto": texto}]

    def _responder_ficha(self, opcion):
        """Los botones de la ficha. `cambiar` no hace nada aquí: el cambio llega después como `mensaje`."""
        if opcion != "vale":
            return
        self._historial.anotar("herramienta", "Ficha aprobada")
        self._emitir(_registro("Ficha aprobada"))
        guardada = _leer_json(self._sin_aprobar)
        agentes = (guardada or {}).get("agentes")
        if not agentes:
            self._emitir({"tipo": "aviso", "nivel": "info", "texto": "Ficha aprobada; aún no sé construirla"})
        if not guardada:
            return  # un segundo clic no duplica los permisos
        if agentes:
            guardar_json(self._sin_decidir, {"proyecto": guardada["proyecto"], "agentes": agentes})
            self._emitir(self.equipo())
        if guardada["permisos"]:
            self._bandeja.anadir(guardada["proyecto"], guardada["permisos"])
            self._emitir(self.aprobaciones())
        self._sin_aprobar.unlink()  # al final: si algo falla, la ficha sigue ahí

    def _responder_equipo(self, opcion):
        """«Crear agentes» escribe los archivos; «Ahora no», nada. Sin equipo pendiente (doble clic) no hace nada."""
        guardado = _leer_json(self._sin_decidir)
        if not guardado:
            return
        agentes, creados = guardado["agentes"], []
        if opcion == "crear":
            for agente in agentes:
                base = fabrica.nombres(AGENTE.parent)
                if fabrica.crear(self._creados, agente, guardado["proyecto"], base):
                    creados.append(agente)
                    self._apuntar(f"Agente creado: {agente['nombre']}")
                else:
                    self._apuntar(f"No he podido crear: {agente['nombre']} (ya existe o el nombre no vale)")
            texto = (f"He creado: {', '.join(a['nombre'] for a in creados)}. Quedan en borrador."
                     if creados else "No he creado ninguno.")
            aviso = ("info", "Creados; aún no sé ponerlos a trabajar") if creados \
                else ("fallo", "No he creado ninguno: ya existen o el nombre no vale")
        else:
            self._apuntar(f"Agentes no creados: {', '.join(a['nombre'] for a in agentes)}")
            texto, aviso = "Vale, no creo ningún agente.", None
        self._sin_decidir.unlink()
        self._emitir(_equipo(texto, creados, False))
        if aviso:
            self._emitir({"tipo": "aviso", "nivel": aviso[0], "texto": aviso[1]})

    def _apuntar(self, texto):
        self._emitir(_registro(self._historial.anotar("herramienta", texto)))

    def equipo(self):
        """La escena del equipo sin decidir, o None."""
        guardado = _leer_json(self._sin_decidir)
        return _equipo("Para este encargo me vendrían bien estos ayudantes.", guardado["agentes"], True) \
            if guardado else None

    def ficha(self):
        """La escena de la ficha sin aprobar, o None."""
        guardada = _leer_json(self._sin_aprobar)
        return {"tipo": "escena", "nombre": "ficha", "datos": guardada["datos"]} if guardada else None

    def _sistema_con_contexto(self):
        """El agente, más lo que el usuario ya decidió y los agentes que hay: así no lo vuelve a pedir."""
        decidido = [h["texto"] for h in self._historial.ultimos(CONTEXTO * 5)
                    if h.get("rol") == "herramienta" and h.get("texto", "").startswith(DECIDIDO)][-10:]
        existen = fabrica.nombres(AGENTE.parent, self._creados)
        return "\n".join([self._sistema(), "", "## Lo que ya está decidido", *(f"- {d}" for d in decidido),
                          f"Agentes que ya existen: {', '.join(existen)}"])

    def aprobaciones(self):
        """Lo pendiente del proyecto más antiguo, o None."""
        return self._bandeja.pendientes()

    def _decidir(self, id, si):
        decidido = self._bandeja.decidir(id, si)
        if not decidido:
            return
        que, era_el_ultimo = decidido
        texto = f"{'Aprobado' if si else 'Rechazado'}: {que}"
        self._historial.anotar("herramienta", texto)
        self._emitir(_registro(texto))
        siguiente = self.aprobaciones() if era_el_ultimo else None
        if siguiente:
            self._emitir(siguiente)

    def _conversacion(self):
        """Lo último de la charla, ya tapado: ninguna clave llega a Claude."""
        charla = [h for h in self._historial.ultimos(CONTEXTO * 5) if h.get("rol") in ROLES][-CONTEXTO:]
        while charla and charla[0]["rol"] != "usuario":  # Claude pide empezar por el usuario
            charla.pop(0)
        return [{"role": ROLES[h["rol"]], "content": h["texto"]} for h in charla]


def _ficha(texto):
    """Si la respuesta trae un bloque <ficha>{json}</ficha> válido, (`datos` de la escena ficha, {proyecto, permisos, agentes});
    si no, (None, None): es charla.
    Los textos van tal cual: el HUD los pinta con textContent. El coste lo calcula precios.py, no la IA."""
    encontrada = FICHA.search(texto)
    try:
        crudo = json.loads(encontrada.group(1)) if encontrada else None
    except ValueError:
        return None, None
    if not isinstance(crudo, dict):
        return None, None
    datos = {c: _texto(crudo.get(c)) for c in CAMPOS_FICHA if _texto(crudo.get(c))}
    if not datos:
        return None, None
    try:
        datos["coste"] = precios.estimar(crudo.get("tamano"))
    except ValueError:
        pass  # sin tamaño válido el HUD no pinta el bloque de coste
    lista = crudo.get("permisos") if isinstance(crudo.get("permisos"), list) else []
    permisos = [(_texto(p.get("que")), _texto(p.get("por_que"))) for p in lista if isinstance(p, dict)]
    proyecto = _texto(crudo.get("proyecto")) or datos.get("entendido", "Encargo")
    agentes = _agentes(crudo.get("agentes"))
    if agentes:  # el sí del equipo ya es el permiso para crearlos: no se pide también en la bandeja
        permisos = [p for p in permisos if not re.match(r"crear (\w+ )?agentes?\b", p[0], re.I)]
    return datos, {"proyecto": proyecto[:60], "permisos": [p for p in permisos if p[0]], "agentes": agentes}


def _agentes(lista):
    """Los agentes propuestos, con el nombre ya limpio: lo que se enseña es lo que se crea."""
    agentes = []
    for crudo in lista if isinstance(lista, list) else []:
        nombre = fabrica.limpiar(crudo.get("nombre")) if isinstance(crudo, dict) else ""
        if nombre:
            agentes.append({"nombre": nombre, **{c: _texto(crudo.get(c)) for c in ("para", "modelo", "instrucciones")}})
    return agentes[:TOPE_AGENTES]


def _equipo(texto, agentes, pregunta):
    return {"tipo": "escena", "nombre": "equipo",
            "datos": {"texto": texto, "agentes": [{"nombre": a["nombre"], "para": a["para"]} for a in agentes],
                      "pregunta": pregunta}}


def _leer_json(ruta):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None  # uno estropeado se puede volver a pedir


def _texto(valor):
    return tapar.tapar(valor.strip())[0] if isinstance(valor, str) else ""


def _registro(texto):
    return {"tipo": "registro", "hora": datetime.now().strftime("%H:%M"), "texto": texto}


def _fallo(texto):
    return {"tipo": "aviso", "nivel": "fallo", "texto": texto}
