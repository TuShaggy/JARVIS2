"""Simulador del cerebro: abre el HUD de verdad y reproduce un encargo inventado. Sin IA, sin gasto y sin tus claves.

Uso: python pruebas/simulador.py
Escribe algo en el chat: pasa por pensar, ficha, equipo, construir y listo con los mensajes de docs/CONTRATO.md,
y espera a que pulses los botones de la ficha y del equipo, y a mitad de construir a que apruebes o rechaces lo pendiente.
Escribe «agentes» para ir directo a construir, con los agentes y las aprobaciones.
Escribe «carpetas» o «código» para ver esas vistas de contenido; a los pocos segundos vuelve a la esfera.
Escribe «formato» para ver una respuesta con Markdown, código y texto malicioso que debe salir como texto.
Escribe solo «fallo» para ver un aviso de error y la esfera en espera.
El encargo entero pasa por todas las escenas y vistas: el código se escribe al crear el equipo y las carpetas se ordenan
al aprobar lo último."""
from pathlib import Path
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).parent.parent))

import main  # noqa: E402
from cerebro import claude, claves  # noqa: E402
from cerebro import encargo as cerebro_encargo  # noqa: E402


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


COSTE = {"eur": 0.46, "tokens": 120000, "partes": [{"modelo": "opus", "para": "planifica", "eur": 0.21},
                                                   {"modelo": "sonnet", "para": "construye", "eur": 0.22},
                                                   {"modelo": "haiku", "para": "revisa", "eur": 0.03}]}
REAL = 0.41
TAREAS = [("Pensar las pantallas", "Diseñador"), ("Escribir el programa", "Programador"),
          ("Probarlo", "Revisor"), ("Entregarlo", "Revisor")]
APROBACIONES = [{"id": "a1", "que": "Crear la carpeta del proyecto", "por_que": "Ahí va el programa", "coste": None},
                {"id": "a2", "que": "Instalar una librería de imágenes", "por_que": "Gratuita", "coste": None},
                {"id": "a3", "que": "Leer tu carpeta Imágenes", "por_que": "Solo lectura", "coste": None}]


def ficha(peticion, cambio=""):
    return escena("ficha", entendido=f"Quieres: {peticion}" + (f". Cambio: {cambio}" if cambio else ""),
                  supuesto="Es para ti y para este PC.", ideas="Guardar lo anterior para no perderlo.",
                  no_hare="No publico ni gasto nada sin preguntarte.", coste=COSTE)


def progreso(hechas):
    """Las tareas con su agente: las `hechas` primeras terminadas y la siguiente en curso."""
    tareas = [{"nombre": nombre, "agente": agente, "estado": "hecho" if i < hechas else "en_curso" if i == hechas else "pendiente"}
              for i, (nombre, agente) in enumerate(TAREAS)]
    parte = hechas / len(TAREAS)
    return {"tipo": "progreso", "porcentaje": round(parte * 100), "tareas": tareas,
            "coste": {"eur": round(REAL * parte, 2), "tokens": round(105000 * parte)}}


HOSTIL = "<img src=x onerror=alert(1)>"  # un nombre que debe salir como texto
BLOQUES = [("Buscar tus fotos", "Mira en Imágenes y se queda con las fotos.",
            ["from pathlib import Path", "import shutil", "", "def buscar_fotos(carpeta):",
             '    return [f for f in carpeta.rglob("*") if f.suffix.lower() == ".jpg"]']),
           (HOSTIL, "Lee la fecha que la cámara guarda dentro de cada foto.",
            ["", "def fecha_de(foto):", "    texto = datos.get(36867) or datos.get(306)",
             "    return texto[:4], texto[5:7]   # año, mes"]),
           ("Copiar a su carpeta", "Deja una copia en su año y mes. El original no se toca.",
            ["", "def ordenar():", "    for foto in buscar_fotos(ORIGEN):", "        año, mes = fecha_de(foto)",
             "        shutil.copy2(foto, DESTINO / año / mes / foto.name)"])]
MESES = ["2023/05", "2023/08", "2024/02", "2024/06", f"2024/{HOSTIL.replace('/', '')}"]


def vista(nombre, titulo="", por_que="", **datos):
    return {"tipo": "vista", "nombre": nombre, "titulo": titulo, "por_que": por_que, "datos": datos}


def carpetas(copiados):
    """`copiados` fotos de 40, repartidas por turnos entre los meses."""
    cada = [copiados // len(MESES) + (i < copiados % len(MESES)) for i in range(len(MESES))]
    return vista("carpetas", "Tus fotos, ordenándose", "el Revisor está copiando las fotos.",
                 origen={"nombre": "Imágenes", "archivos": 40},
                 carpetas=[{"ruta": f"ordenadas/{m}", "archivos": n} for m, n in zip(MESES, cada)],
                 agente={"nombre": "Revisor", "en": f"ordenadas/{MESES[copiados % len(MESES)]}" if copiados else "origen"})


def codigo(hechos, lineas):
    """Los `hechos` primeros bloques escritos y del siguiente, `lineas` líneas."""
    return vista("codigo", "ordenar.py", "el Programador está escribiendo el código.", bloques=[
        {"nombre": nombre, "nota": nota, "estado": "hecho" if i < hechos else "en_curso" if i == hechos else "pendiente",
         "lineas": todas if i < hechos else todas[:lineas] if i == hechos else []}
        for i, (nombre, nota, todas) in enumerate(BLOQUES)])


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
        self._pendientes = set()  # ids de las aprobaciones que se esperan
        self._candado = threading.Lock()  # un mensaje cada vez, como el coordinador

    def atender(self, mensaje):
        with self._candado:
            if mensaje["tipo"] == "mensaje":
                self._mensaje(mensaje["texto"])
            elif mensaje["tipo"] == "respuesta" and mensaje["a"] == self._espera:
                self._boton(mensaje["opcion"])
            elif mensaje["tipo"] == "aprobar" and mensaje.get("id") in self._pendientes:
                self._aprobar(mensaje["id"], mensaje.get("si") is True)

    def _seguir(self, *mensajes):
        for mensaje in mensajes:
            time.sleep(0.9)
            self._emitir(mensaje)

    def _vista(self, pasos):
        """Reproduce una vista paso a paso y vuelve a la esfera; los botones que se esperaban siguen igual."""
        self._emitir(estado("TRABAJANDO", "Trabajando"))
        for mensaje in pasos:
            self._emitir(mensaje)
            time.sleep(1.8)
        time.sleep(6)
        self._emitir(vista("ninguna"))
        self._parar(self._espera, "")

    def _ver(self, pasos):
        """Reproduce una vista dentro del encargo; la siguiente escena o aprobaciones la cierran."""
        for mensaje in pasos:
            self._emitir(mensaje)
            time.sleep(1.8)

    def _parar(self, en, frase):
        self._espera = en
        self._emitir(self.gasto())
        self._emitir(estado("EN ESPERA", frase))

    def _empezar(self):
        """Primera mitad de la construcción; luego espera a que apruebes o rechaces lo pendiente."""
        self._seguir(estado("TRABAJANDO", "Construyendo"), escena("construir"), registro("Equipo creado"), progreso(0),
                     progreso(1), registro("Pantallas diseñadas"))
        self._ver(codigo(h, n) for h, n in ((0, 3), (0, 5), (1, 2), (1, 4), (2, 3), (2, 5), (3, 0)))
        self._seguir(progreso(2), {"tipo": "aprobaciones", "proyecto": self._peticion, "items": APROBACIONES})
        self._pendientes = {a["id"] for a in APROBACIONES}
        self._parar("aprobaciones", "Esperando tus aprobaciones")

    def _aprobar(self, id, si):
        self._pendientes.discard(id)
        que = next(a["que"] for a in APROBACIONES if a["id"] == id)
        self._emitir(registro(f"{'Aprobado' if si else 'Rechazado'}: {que}"))
        if not self._pendientes:
            self._espera = None
            self._seguir(estado("TRABAJANDO", "Construyendo"), registro("Programa escrito"))
            self._ver(map(carpetas, (0, 11, 27, 40)))
            self._acabar()

    def _acabar(self):
        self._seguir(progreso(3), registro("Pruebas superadas"), progreso(4),
                     escena("listo", titulo="Tu programa está listo",
                            texto="Es de mentira: lo ha inventado el simulador.\nArchivos:\nordenar.py",
                            prueba="Funciona.", salida="40 fotos encontradas\n  2023/05: 11\n  2023/06: 29\nHecho.",
                            coste={"eur": REAL, "tokens": 105000}, previsto_eur=COSTE["eur"]),
                     {"tipo": "aviso", "nivel": "hecho", "texto": "Tu programa está listo"})
        self._parar("listo", "Terminado")

    def _mensaje(self, texto):
        if texto.strip().lower() == "fallo":  # solo la palabra suelta: «arregla el fallo de…» es un encargo
            self._emitir({"tipo": "aviso", "nivel": "fallo", "texto": "Algo ha fallado (de mentira, del simulador)."})
            self._parar(self._espera, "Fallo")
            return
        if texto.strip().lower() == "formato":
            self._emitir({"tipo": "respuesta_chat", "texto": MUESTRA})
            return
        if texto.strip().lower() == "carpetas":
            self._vista(map(carpetas, (0, 4, 11, 18, 27, 34, 40)))
            return
        if texto.strip().lower() in ("código", "codigo"):
            self._vista(codigo(h, n) for h, n in ((0, 3), (0, 5), (1, 2), (1, 4), (2, 3), (2, 5), (3, 0)))
            return
        if self._espera == "aprobaciones":
            self._emitir({"tipo": "respuesta_chat", "texto": "Antes aprueba o rechaza lo pendiente, a la derecha."})
            return
        if texto.strip().lower() == "agentes":
            self._peticion = "Prueba de agentes"
            self._empezar()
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
                         escena("equipo", texto="Para esto me hacen falta tres ayudantes.", pregunta=True,
                                agentes=[{"nombre": n, "para": p, "modelo": "sonnet",
                                          "instrucciones": f"Eres el {n}. {p}. (Instrucciones de mentira.)"}
                                         for n, p in (("Diseñador", "Pensar las pantallas"), ("Programador", "Construirlo"),
                                                      ("Revisor", "Probarlo y entregarlo"))],
                                reglas=cerebro_encargo.reglas()))
            self._parar("equipo", "¿Creo el equipo?")
        elif pedido == ("equipo", "crear"):
            self._empezar()
        elif pedido == ("ficha", "cambiar"):
            self._espera = "ficha"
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
