"""Simulador del cerebro: abre el HUD de verdad y reproduce un encargo inventado. Sin IA, sin gasto y sin tus claves.

Uso: python pruebas/simulador.py
Escribe algo en el chat: pasa por pensar, ficha, equipo, construir y listo con los mensajes de docs/CONTRATO.md,
y espera a que pulses los botones de la ficha y del equipo.
Escribe «formato» para ver una respuesta con Markdown, código y texto malicioso que debe salir como texto."""
from pathlib import Path
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).parent.parent))

import main  # noqa: E402
from cerebro import claude, claves  # noqa: E402


class Falsa:
    """Hace de Claude para «Comprobar» en Configuración."""

    def comprobar(self):
        return "listo"


def estado(etiqueta, frase):
    return {"tipo": "estado", "etiqueta": etiqueta, "frase": frase}


def escena(nombre, **datos):
    return {"tipo": "escena", "nombre": nombre, "datos": datos}


def pensamiento(texto):
    return {"tipo": "pensamiento", "texto": texto}


def registro(texto):
    return {"tipo": "registro", "hora": time.strftime("%H:%M"), "texto": texto}


def ficha(peticion, cambio=""):
    return escena("ficha", entendido=f"Quieres: {peticion}" + (f". Cambio: {cambio}" if cambio else ""),
                  supuesto="Es para ti y para este PC.", ideas="Guardar lo anterior para no perderlo.",
                  no_hare="No publico ni gasto nada sin preguntarte.")


MUESTRA = """Esto es **negrita**, esto *cursiva* y esto `código en línea`.

- Primer punto
- Segundo, con **negrita** dentro

1. Uno
2. Dos

```python
# suma los números pares
def pares(numeros):
    total = 0
    for n in numeros:
        if n % 2 == 0:
            total += n
    return total, "listo"
```

Nada de esto se ejecuta: <img src=x onerror=alert(1)> <script>alert(2)</script> [enlace](javascript:alert(3))"""


class Encargo:
    """Hace del coordinador: un guion fijo que se para en cada botón."""

    def __init__(self, emitir, gasto):
        self._emitir, self.gasto = emitir, gasto
        self._espera = None  # la escena cuyos botones se esperan
        self._peticion = ""
        self._candado = threading.Lock()  # un mensaje cada vez, como el coordinador

    def atender(self, mensaje):
        with self._candado:
            if mensaje["tipo"] == "mensaje":
                self._mensaje(mensaje["texto"])
            elif mensaje["tipo"] == "respuesta" and mensaje["a"] == self._espera:
                self._boton(mensaje["opcion"])

    def _seguir(self, *mensajes):
        for mensaje in mensajes:
            time.sleep(0.9)
            self._emitir(mensaje)

    def _parar(self, en, frase):
        self._espera = en
        self._emitir(self.gasto())
        self._emitir(estado("EN ESPERA", frase))

    def _construir(self, *registros):
        self._seguir(estado("TRABAJANDO", "Construyendo"), escena("construir"), *map(registro, registros),
                     escena("listo", titulo="Tu programa está listo", texto="Es de mentira: lo ha inventado el simulador."))
        self._parar("listo", "Terminado")

    def _mensaje(self, texto):
        if texto.strip().lower() == "formato":
            self._emitir({"tipo": "respuesta_chat", "texto": MUESTRA})
            return
        if self._espera == "listo":
            self._construir(f"Cambio pedido: {texto}", "Pruebas superadas")
            return
        if self._espera == "ficha":
            self._seguir(estado("PENSANDO", "Cambiando la ficha"), ficha(self._peticion, texto),
                         registro("Ficha cambiada"), {"tipo": "respuesta_chat", "texto": "Cambiado. Mira la ficha."})
        else:
            self._peticion = texto
            self._emitir(estado("PENSANDO", "Analizando lo que me pides"))
            self._seguir(escena("pensar", peticion=texto), registro("Encargo recibido"),
                         pensamiento("Primero entiendo qué quieres conseguir."),
                         pensamiento("No me has dicho para quién: supongo que para ti."),
                         pensamiento("Miro si ya hay algo hecho que sirva."), registro("Ficha preparada"),
                         pensamiento("Te lo enseño antes de empezar."), ficha(texto))
        self._parar("ficha", "Dime si la ficha está bien")

    def _boton(self, opcion):
        pedido = (self._espera, opcion)
        self._espera = None
        if pedido == ("ficha", "vale"):
            self._seguir(registro("Ficha aprobada"),
                         escena("equipo", texto="Para esto me hacen falta dos ayudantes.", pregunta=True,
                                agentes=[{"nombre": "Diseñador", "para": "Pensar las pantallas"},
                                         {"nombre": "Programador", "para": "Construirlo y probarlo"}]))
            self._parar("equipo", "¿Creo el equipo?")
        elif pedido == ("equipo", "crear"):
            self._construir("Equipo creado", "Pantallas diseñadas", "Programa escrito", "Pruebas superadas")
        elif pedido in (("ficha", "cambiar"), ("listo", "cambios")):
            self._espera = pedido[0]
            self._emitir({"tipo": "respuesta_chat", "texto": "Escribe abajo qué quieres cambiar."})
        else:  # "Ahora no" y "Nuevo encargo"
            self._seguir(escena("reposo"))
            self._parar(None, "")


def arrancar():
    claude.Suscripcion = Falsa  # la conexión que usa la Api pasa a ser la falsa
    claude.Api = lambda clave: Falsa()  # también si en Configuración eliges la API: nunca hay gasto
    carpeta = Path(tempfile.mkdtemp(prefix="jarvis-simulador-"))  # historial y claves aparte de los de verdad
    api = main.Api(claves.Almacen(carpeta / "claves.json"))
    api._coordinador = Encargo(api._emitir, api._coordinador.gasto)
    main.abrir(api)


if __name__ == "__main__":
    arrancar()
