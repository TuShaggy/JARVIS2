"""El historial: todo lo que pasa, en disco y ya tapado."""
from datetime import datetime
import json
from pathlib import Path

from . import tapar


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
        """(respuestas, tokens) de hoy: toda línea con gasto, de la charla o del trabajo. Los tokens incluyen los de caché, para no quedarse corto."""
        dia = datetime.now().date().isoformat()
        gastos = [h.get("gasto") or {} for h in self._hechos()
                  if (h.get("rol") == "jarvis" or "gasto" in h) and h.get("hora", "").startswith(dia)]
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
