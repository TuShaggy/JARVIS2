"""Simulador del cerebro: abre el HUD de verdad con una conexión falsa. Sin IA, sin gasto y sin tus claves.

Uso: python pruebas/simulador.py
Escribe algo en el chat: se ve PENSANDO, la respuesta inventada y EN ESPERA, con los mensajes de docs/CONTRATO.md."""
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).parent.parent))

import main  # noqa: E402
from cerebro import claude, claves  # noqa: E402


class Falsa:
    """Hace de Claude: tarda un poco y contesta con lo último que escribiste."""

    def comprobar(self):
        return "listo"

    def responder(self, system, mensajes, **_):
        time.sleep(1.5)
        return f"Simulador: recibí «{mensajes[-1]['content']}»", {"input_tokens": 1200, "output_tokens": 300}


def arrancar():
    claude.Suscripcion = Falsa  # la conexión que usa la Api pasa a ser la falsa
    claude.Api = lambda clave: Falsa()  # también si en Configuración eliges la API: nunca hay gasto
    carpeta = Path(tempfile.mkdtemp(prefix="jarvis-simulador-"))  # historial y claves aparte de los de verdad
    main.abrir(main.Api(claves.Almacen(carpeta / "claves.json")))


if __name__ == "__main__":
    arrancar()
