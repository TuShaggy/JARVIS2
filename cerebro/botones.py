"""Lo que pasa al pulsar en el HUD: la ficha, el equipo y la bandeja de aprobaciones, con lo que queda pendiente en disco."""
import json
from pathlib import Path

from . import fabrica
from .bandeja import Bandeja, guardar_json
from .encargo import registro, reglas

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
                registro("Ficha preparada")]

    def responder_ficha(self, opcion):
        """Los botones de la ficha. Devuelve el encargo si ya se puede empezar; None si falta decidir el equipo.
        `cambiar` no hace nada aquí: el cambio llega después como `mensaje`."""
        if opcion != "vale":
            return None
        self._historial.anotar("herramienta", "Ficha aprobada")
        self._emitir(registro("Ficha aprobada"))
        guardada = _leer_json(self._sin_aprobar)
        if not guardada:
            return None  # un segundo clic no duplica los permisos
        encargo = {c: guardada.get(c) for c in ("proyecto", "datos", "permisos")}
        if guardada.get("agentes"):
            guardar_json(self._sin_decidir, {**encargo, "agentes": guardada["agentes"]})
            self._emitir(self.equipo())
        if guardada["permisos"]:
            self._bandeja.anadir(guardada["proyecto"], guardada["permisos"])
            self._emitir(self.aprobaciones())
        self._sin_aprobar.unlink()  # al final: si algo falla, la ficha sigue ahí
        return None if guardada.get("agentes") else {**encargo, "agentes": []}

    def responder_equipo(self, opcion):
        """«Crear y aprobar» escribe los agentes y los pone a trabajar; «Ahora no», trabaja el coordinador.
        Devuelve el encargo, o None sin equipo pendiente (doble clic)."""
        guardado = _leer_json(self._sin_decidir)
        if not guardado:
            return None
        agentes, creados = guardado["agentes"], []
        if opcion == "crear":
            for agente in agentes:
                if fabrica.crear(self.creados, agente, guardado["proyecto"], fabrica.nombres(BASE)):
                    modelo, instrucciones = fabrica.preparar(agente)
                    creados.append({**agente, "modelo": modelo, "instrucciones": instrucciones})
                    self.apuntar(f"Agente creado: {agente['nombre']}")
                else:
                    self.apuntar(f"No he podido crear: {agente['nombre']} (ya existe o el nombre no vale)")
            if not creados:
                self._emitir({"tipo": "aviso", "nivel": "fallo",
                              "texto": "No he creado ninguno: ya existen o el nombre no vale. Lo hago yo."})
        else:
            self.apuntar(f"Agentes no creados: {', '.join(a['nombre'] for a in agentes)}")
        self._sin_decidir.unlink()
        aprobado = self._bandeja.aprobados(guardado["proyecto"])  # lo que ya tiene el sí no se le prohíbe
        permisos = [p for p in guardado.get("permisos") or [] if p[0] not in aprobado]
        return {**guardado, "permisos": permisos, "agentes": creados}

    def apuntar(self, texto):
        self._emitir(registro(self._historial.anotar("herramienta", texto)))

    def equipo(self):
        """La escena del equipo sin decidir, o None."""
        guardado = _leer_json(self._sin_decidir)
        return _equipo(guardado["agentes"]) if guardado else None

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
        self._emitir(registro(texto))
        siguiente = self.aprobaciones() if era_el_ultimo else None
        if siguiente:
            self._emitir(siguiente)


def _equipo(agentes):
    lista = []
    for agente in agentes:
        modelo, instrucciones = fabrica.preparar(agente)
        lista.append({"nombre": agente["nombre"], "para": agente["para"], "modelo": modelo,
                      "instrucciones": instrucciones})
    return {"tipo": "escena", "nombre": "equipo",
            "datos": {"texto": "Me vendrían bien estos ayudantes. Lee sus instrucciones antes de aprobarlos.",
                      "agentes": lista, "reglas": reglas(), "pregunta": True}}


def _leer_json(ruta):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None  # uno estropeado se puede volver a pedir
