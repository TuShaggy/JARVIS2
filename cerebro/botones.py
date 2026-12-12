"""Lo que pasa al pulsar en el HUD: la ficha, el equipo y la bandeja de aprobaciones, con lo que queda pendiente en disco."""
from datetime import datetime
import json
from pathlib import Path

from . import fabrica
from .bandeja import Bandeja, guardar_json

BASE = Path(__file__).parent.parent / "agentes"


class Botones:
    def __init__(self, historial, emitir, creados):
        self._historial, self._emitir, self.creados = historial, emitir, Path(creados)
        self._bandeja = Bandeja(historial.ruta.with_name("bandeja.json"))
        self._sin_aprobar = historial.ruta.with_name("ficha.json")  # la última ficha, hasta que se aprueba
        self._sin_decidir = historial.ruta.with_name("equipo.json")  # el equipo propuesto, hasta el sí o el no

    def nueva_ficha(self, datos, propuesta):
        """Guarda la ficha recién hecha y devuelve los mensajes que la enseñan."""
        if self._sin_decidir.exists():
            self._sin_decidir.unlink()
            self._historial.anotar("herramienta", "Equipo sin decidir descartado")
        guardar_json(self._sin_aprobar, {"datos": datos, **propuesta})
        return [{"tipo": "escena", "nombre": "ficha", "datos": datos},
                _registro("Ficha preparada")]

    def responder_ficha(self, opcion):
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

    def responder_equipo(self, opcion):
        """«Crear agentes» escribe los archivos; «Ahora no», nada. Sin equipo pendiente (doble clic) no hace nada."""
        guardado = _leer_json(self._sin_decidir)
        if not guardado:
            return
        agentes, creados = guardado["agentes"], []
        if opcion == "crear":
            for agente in agentes:
                base = fabrica.nombres(BASE)
                if fabrica.crear(self.creados, agente, guardado["proyecto"], base):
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

    def aprobaciones(self):
        """Lo pendiente del proyecto más antiguo, o None."""
        return self._bandeja.pendientes()

    def decidir(self, id, si):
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


def _equipo(texto, agentes, pregunta):
    return {"tipo": "escena", "nombre": "equipo",
            "datos": {"texto": texto, "agentes": [{"nombre": a["nombre"], "para": a["para"]} for a in agentes],
                      "pregunta": pregunta}}


def _leer_json(ruta):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None  # uno estropeado se puede volver a pedir


def _registro(texto):
    return {"tipo": "registro", "hora": datetime.now().strftime("%H:%M"), "texto": texto}
