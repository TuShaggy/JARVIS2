"""JARVIS de verdad (ventana, coordinador y prueba en Linux) con respuestas inventadas en vez de Claude: no gasta nada.
`python pruebas/sin_gastar.py`, pide algo y aprueba la ficha; el programa falla a propósito y se «corrige».
Si lo que pides lleva la palabra «web», lo que construye es una web."""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).parent.parent))

import main
from cerebro import claude, claves, coordinador, encargo

FICHA = {"proyecto": "Prueba sin gastar", "entendido": "Algo pequeño, inventado para probar.", "tamano": "pequeno"}
PLAN = [{"nombre": "Escribir", "agente": "Coordinador", "que": "el programa"}]
MALO = {"py": "print(sum(range(1, 101)) + falta)", "web": "<!doctype html><h1>Hola</h1><script>noExiste()</script>"}
BUENO = {"py": "print('La suma es', sum(range(1, 101)))",
         "web": "<!doctype html><h1>Hola</h1><script>console.log('cargada')</script>"}


class Falsa:
    tipo = "py"

    def responder(self, system, mensajes, modelo=None):
        nombre = "index.html" if Falsa.tipo == "web" else "main.py"
        if encargo.REPARTIR in system:
            texto = f"<plan>{json.dumps(PLAN)}</plan>"
        elif encargo.ESCRIBIR in system:
            codigo = (BUENO if encargo.CORREGIR in system else MALO)[Falsa.tipo]
            texto = f'<archivo nombre="{nombre}">\n{codigo}\n</archivo>'
        else:
            Falsa.tipo = "web" if "web" in mensajes[-1]["content"].lower() else "py"
            texto = f"<ficha>{json.dumps(FICHA)}</ficha>"
        return texto, {"input_tokens": 0, "output_tokens": 0}

    def comprobar(self):
        return "listo"


def preparar(carpeta):
    """La Api de verdad con Claude cambiado por Falsa y todo lo que escribe en una carpeta temporal."""
    claude.Suscripcion = Falsa
    claude.Api = lambda clave: Falsa()  # tampoco si en Configuración eliges la API
    coordinador.PROYECTOS, coordinador.CREADOS = carpeta / "proyectos", carpeta / "creados"
    return main.Api(claves.Almacen(carpeta / "claves.json"))


if __name__ == "__main__":
    main.abrir(preparar(Path(tempfile.mkdtemp(prefix="jarvis-sin-gastar-"))))
