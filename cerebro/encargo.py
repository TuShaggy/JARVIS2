"""Hace un encargo aprobado: una llamada reparte el trabajo y una por paso escribe los archivos. Claude va sin
herramientas: devuelve texto y aquí se guarda. Sale con mensajes de docs/CONTRATO.md."""
from datetime import datetime
import json
from pathlib import Path
import re

from . import claude, encierro, entrega, fabrica, precios, tapar

REGLAS = Path(__file__).parent.parent / "agentes" / "comun" / "reglas.md"
MODELOS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}
TOPE_PASOS = 4
TOPE_CORRECCIONES = 2
TOPE_CONTEXTO = 60_000  # letras de archivos ya escritos que se reenvían en cada paso
PLAN = re.compile(r"<plan>(.*?)</plan>", re.S)
ARCHIVO = re.compile(r'<archivo nombre="([^"\n]+)">\n?(.*?)</archivo>', re.S)

REPARTIR = """Eres el coordinador. Reparte el encargo en 1 a 4 pasos, los menos posibles. Cada paso escribe o corrige
archivos de texto. Contesta solo con:
<plan>[{"nombre": "pocas palabras", "agente": "quién lo hace", "que": "qué tiene que escribir"}]</plan>"""
ESCRIBIR = """Escribe cada archivo entero, así, con su ruta relativa:
<archivo nombre="index.html">
contenido
</archivo>
Para corregir uno que ya existe, devuélvelo entero. Fuera de los bloques, una frase como mucho.
En Python: el programa entra por main.py y se prueba sin red y sin ventana. Si pide datos por teclado, pon respuestas
de ejemplo en entrada.txt. Si usa librerías, apúntalas en requirements.txt (solo nombre y versión).
En una web: la página principal es index.html y no carga nada de internet (ni librerías ni fuentes de fuera)."""
CORREGIR = """Eres el coordinador. El programa ha fallado al probarlo: corrige lo que haga falta. Si solo falla porque
necesita internet o una pantalla, no devuelvas ningún archivo."""


class Parar(Exception):
    """El trabajo no puede seguir; el texto lo ve el usuario."""


def reglas():
    return REGLAS.read_text(encoding="utf-8").strip()


def registro(texto):
    return {"tipo": "registro", "hora": datetime.now().strftime("%H:%M"), "texto": texto}


class Trabajo:
    """encargo: {proyecto, datos, permisos, agentes aprobados}. llamar(system, texto, modelo, tarea) -> (texto, gasto);
    apuntar(texto) deja una línea en el historial y en el registro."""

    def __init__(self, encargo, llamar, emitir, apuntar, base):
        self._llamar, self._emitir, self._apuntar, self._base = llamar, emitir, apuntar, base
        self._proyecto = encargo["proyecto"]
        self._datos = encargo.get("datos") or {}
        self._permisos = encargo.get("permisos") or []
        self._agentes = {a["nombre"]: a for a in encargo.get("agentes") or []}
        self._pasos, self._hechos, self._gastos, self._archivos = [], 0, [], {}
        self._carpeta = None
        self._prueba, self._salida = "", ""

    def hacer(self):
        self._emitir({"tipo": "estado", "etiqueta": "TRABAJANDO", "frase": "Construyendo"})
        self._emitir({"tipo": "escena", "nombre": "construir", "datos": {}})
        try:
            self._carpeta = entrega.carpeta_nueva(self._base, self._proyecto)
            self._repartir()
            for paso in self._pasos:
                self._progreso()
                self._hacer_paso(paso)
                self._hechos += 1
            self._probar()
            self._progreso()
            if not self._archivos:
                raise Parar("Ningún paso ha entregado un archivo.")
        except (Parar, claude.ErrorClaude) as exc:
            self._final(str(exc))
        except Exception as exc:
            self._final(f"Algo ha fallado ({type(exc).__name__}).")
            raise
        else:
            self._final()

    def _pedir(self, system, texto, modelo, tarea):
        respuesta, gasto = self._llamar(system, texto, MODELOS[modelo], tarea)
        self._gastos.append((modelo, gasto))
        return respuesta

    def _encargo(self):
        lineas = ["## El encargo", f"Proyecto: {self._proyecto}"]
        lineas += [f"{c}: {self._datos[c]}" for c in ("entendido", "supuesto", "ideas", "no_hare") if self._datos.get(c)]
        if self._permisos:
            lineas += ["Sin permiso todavía (no lo hagas):", *(f"- {que}" for que, _ in self._permisos)]
        return "\n".join(lineas)

    def _repartir(self):
        self._emitir({"tipo": "progreso", "porcentaje": 0,
                      "tareas": [{"nombre": "Repartir el trabajo", "estado": "en_curso"}]})
        quienes = [f"- {a['nombre']}: {a.get('para', '')}" for a in self._agentes.values()] or ["- Coordinador"]
        texto = "\n".join([self._encargo(), "", "## Quién puede hacerlo", *quienes])
        respuesta = self._pedir(f"{reglas()}\n\n{REPARTIR}", texto, "sonnet", "repartir")
        encontrado = PLAN.search(respuesta)
        try:
            crudo = json.loads(encontrado.group(1)) if encontrado else None
        except ValueError:
            crudo = None
        for paso in crudo if isinstance(crudo, list) else []:
            if not isinstance(paso, dict) or not str(paso.get("nombre") or "").strip():
                continue
            quien = fabrica.limpiar(paso.get("agente"))
            self._pasos.append({"nombre": tapar.tapar(str(paso["nombre"]).strip())[0][:80],
                                "agente": quien if quien in self._agentes else None,
                                "que": tapar.tapar(str(paso.get("que") or ""))[0][:1000]})
        del self._pasos[TOPE_PASOS:]
        if not self._pasos:
            raise Parar("No he sabido repartir el trabajo.")
        self._apuntar(f"Trabajo repartido en {len(self._pasos)} pasos")

    def _hacer_paso(self, paso):
        agente = self._agentes.get(paso["agente"])
        quien = agente["instrucciones"] if agente else "Eres el coordinador y haces este paso tú."
        partes = [self._encargo(), "", "## Pasos", *(f"{i}. {p['nombre']}" for i, p in enumerate(self._pasos, 1)),
                  "", f"## Tu paso: {paso['nombre']}", paso["que"], *self._escrito()]
        respuesta = self._pedir(f"{reglas()}\n\n{quien}\n\n{ESCRIBIR}", "\n".join(partes),
                                agente["modelo"] if agente else "sonnet", paso["nombre"])
        self._guardar(respuesta, f"del paso «{paso['nombre']}»")

    def _escrito(self):
        """Los archivos que ya hay, para que Claude los vea."""
        partes, sitio = [], TOPE_CONTEXTO
        for nombre, texto in self._archivos.items():
            sitio -= len(texto)
            partes += ["", f'<archivo nombre="{nombre}">', texto if sitio >= 0 else "(no cabe aquí; no lo cambies)",
                       "</archivo>"]
        return partes

    def _guardar(self, respuesta, de_donde):
        bloques, perdidos = ARCHIVO.findall(respuesta), False
        for nombre, texto in bloques:
            guardado = entrega.escribir(self._carpeta, nombre.strip(), texto)
            if guardado:
                self._archivos[guardado] = tapar.tapar(texto)[0]
                self._apuntar(f"Escrito: {guardado}")
            else:
                self._apuntar("No he guardado un archivo: su nombre o su tamaño no valen")
                perdidos = True
        if perdidos or respuesta.count("<archivo ") > len(bloques):  # p. ej. una respuesta cortada
            raise Parar(f"Un archivo {de_donde} no ha llegado entero o no vale.")

    def _tarea(self, nombre):
        self._pasos.append({"nombre": nombre, "agente": None})
        self._progreso()

    def _probar(self):
        """Ejecuta el programa entregado y, si falla, pide que lo corrijan (con tope)."""
        if not any(n.endswith((".py", ".html")) for n in self._archivos):
            return
        programa = encierro.principal(list(self._archivos))
        if not programa:
            self._prueba = "No se ha probado: hay varios programas o páginas y ninguno es main.py ni index.html."
            return
        for intento in range(TOPE_CORRECCIONES + 1):
            self._tarea("Probarlo otra vez" if intento else "Probarlo")
            nombres = list(self._archivos)
            programa = encierro.principal(nombres) or programa  # si la corrección añade otro .py, sigue siendo el mismo
            resultado = encierro.probar(self._carpeta, nombres, programa)
            self._hechos += 1
            self._apuntar_prueba(resultado, programa.endswith(".html"))
            if resultado["estado"] != "falla":
                return
            if intento == TOPE_CORRECCIONES:
                break
            self._tarea("Corregir")
            texto = [self._encargo(), "", "## Ha fallado al probarlo", resultado["motivo"], resultado["salida"],
                     *self._escrito()]
            respuesta = self._pedir(f"{reglas()}\n\n{CORREGIR}\n\n{ESCRIBIR}", "\n".join(texto), "sonnet", "corregir")
            if "<archivo " not in respuesta:  # no es un fallo del código (ver CORREGIR)
                self._hechos += 1
                self._prueba = "No se puede comprobar solo: necesita internet o una pantalla."
                return
            self._guardar(respuesta, "de la corrección")
            self._hechos += 1
        self._progreso()
        raise Parar("El programa falla al probarlo.")

    def _apuntar_prueba(self, resultado, web):
        estado, motivo = resultado["estado"], resultado["motivo"]
        bien = "La página carga sin errores. Cómo se ve, míralo tú." if web else "Funciona."
        self._prueba = {"funciona": bien, "falla": f"Falla. {motivo}", "sigue": f"{motivo} No se puede comprobar solo.",
                        "sin_probar": f"No se ha probado. {motivo}"}[estado]
        self._apuntar(f"Prueba: {self._prueba}")
        if resultado["bajado"]:
            self._prueba += f" Librerías bajadas: {', '.join(resultado['bajado'])}."
        self._salida = resultado["salida"]

    def _coste(self):
        return precios.real(self._gastos)

    def _progreso(self):
        tareas = []
        for i, paso in enumerate(self._pasos):
            estado = "hecho" if i < self._hechos else "en_curso" if i == self._hechos else "pendiente"
            tareas.append({"nombre": paso["nombre"], "estado": estado,
                           **({"agente": paso["agente"]} if paso["agente"] else {})})
        self._emitir({"tipo": "progreso", "tareas": tareas, "coste": self._coste(),
                      "porcentaje": round(100 * self._hechos / len(self._pasos))})

    def _final(self, fallo=""):
        lineas = [fallo] if fallo else []
        if self._archivos:
            lineas += ["Archivos:", *self._archivos, "", f"Carpeta: {self._carpeta}"]
            self._apuntar(f"Encargo {'a medias' if fallo else 'entregado'}: {self._proyecto} "
                          f"({', '.join(self._archivos)}) en {self._carpeta}")
        elif self._carpeta:
            try:
                self._carpeta.rmdir()  # solo si está vacía
            except OSError:
                pass
        datos = {"titulo": "Me he quedado a medias" if fallo else "Tu encargo está listo", "texto": "\n".join(lineas)}
        datos.update({c: v for c, v in (("prueba", self._prueba), ("salida", self._salida)) if v})
        if self._gastos:
            datos["coste"] = self._coste()
            previsto = (self._datos.get("coste") or {}).get("eur")
            if previsto is not None:
                datos["previsto_eur"] = previsto
        self._emitir({"tipo": "escena", "nombre": "listo", "datos": datos})
        self._emitir({"tipo": "aviso", "nivel": "fallo" if fallo else "hecho", "texto": fallo or "Tu encargo está listo"})
