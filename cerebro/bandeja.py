"""Bandeja de aprobaciones: los permisos de cada proyecto y lo que el usuario decidió. Se guarda en bandeja.json."""
import json
import os
from pathlib import Path
import uuid

from . import tapar


def guardar_json(ruta, dato):
    """Escritura atómica: un cierre brusco no deja el archivo a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(dato, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)


class Bandeja:
    """Lista de proyectos, el más antiguo primero: {proyecto, items: [{id, que, por_que, si}]}; `si` None = pendiente.
    Si el archivo no se entiende, falla en vez de pisarlo."""

    def __init__(self, ruta):
        self.ruta = Path(ruta)

    def _leer(self):
        try:
            return json.loads(self.ruta.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []

    def anadir(self, proyecto, permisos):
        """permisos: lista de (que, por_que). Todo se tapa antes de escribirse."""
        items = [{"id": uuid.uuid4().hex, "que": tapar.tapar(que)[0], "por_que": tapar.tapar(por_que)[0], "si": None}
                 for que, por_que in permisos]
        guardar_json(self.ruta, self._leer() + [{"proyecto": tapar.tapar(proyecto)[0], "items": items}])

    def decidir(self, id, si):
        """Apunta la decisión. Devuelve (qué era, si al proyecto no le queda nada), o None si no estaba pendiente."""
        proyectos = self._leer()
        for proyecto in proyectos:
            for item in proyecto["items"]:
                if item["id"] == id and item["si"] is None:
                    item["si"] = si
                    guardar_json(self.ruta, proyectos)
                    return item["que"], all(i["si"] is not None for i in proyecto["items"])
        return None

    def aprobados(self, proyecto):
        """Lo que se aprobó en la última tanda de ese proyecto."""
        for grupo in reversed(self._leer()):
            if grupo["proyecto"] == tapar.tapar(proyecto)[0]:
                return {i["que"] for i in grupo["items"] if i["si"]}
        return set()

    def pendientes(self):
        """El mensaje `aprobaciones` del proyecto más antiguo con algo pendiente, o None."""
        for proyecto in self._leer():
            items = [{"id": i["id"], "que": i["que"], "por_que": i["por_que"], "coste": None}
                     for i in proyecto["items"] if i["si"] is None]
            if items:
                return {"tipo": "aprobaciones", "proyecto": proyecto["proyecto"], "items": items}
        return None
