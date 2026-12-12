"""Arranque de JARVIS 2: abre la ventana de escritorio con el HUD."""
import json
import logging
import threading
from pathlib import Path

import webview

from cerebro import claude, claves, coordinador, tapar

HUD = Path(__file__).parent / "hud" / "index.html"
registro = logging.getLogger("jarvis")


def preparar_registro(carpeta):
    """Registro en jarvis.log; todo lo que se escribe pasa antes por el filtro de claves."""
    carpeta.mkdir(parents=True, exist_ok=True)
    manejador = logging.FileHandler(carpeta / "jarvis.log", encoding="utf-8")
    manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    manejador.addFilter(tapar.FiltroClaves())
    raiz = logging.getLogger()
    raiz.addHandler(manejador)
    raiz.setLevel(logging.INFO)
    # pywebview escribe además en la consola con su propio manejador
    for propio in logging.getLogger("pywebview").handlers:
        propio.addFilter(tapar.FiltroClaves())
    return manejador


class Api:
    """Lo único que el HUD puede llamar: claves, conexión, ventana y `enviar`. Solo `enviar` lleva mensajes del contrato;
    lo demás no, porque las claves no viajan en mensajes (ver CONTRATO.md, «Excepción: canal de claves»).

    pywebview expone todo atributo sin «_», así que el almacén y la ventana tienen que ser privados.
    Ningún método devuelve la clave."""

    def __init__(self, almacen):
        self._almacen = almacen
        self._ajustes = almacen.ruta.with_name("ajustes.json")
        self._ventana = None  # la pone abrir()
        self._maximizada = False  # solo la cambian los avisos de Windows (_al_cambiar_ventana)
        self._candado_mover = threading.Lock()
        self._ultimo_movimiento = 0.0
        historial = coordinador.Historial(almacen.ruta.with_name("historial.jsonl"))
        self._coordinador = coordinador.Coordinador(self._conexion, historial, self._emitir)

    def _emitir(self, mensaje):
        """Lleva un mensaje del contrato al HUD. json.dumps da un literal de JS seguro."""
        self._ventana.evaluate_js(f"recibir({json.dumps(mensaje)})")

    def _al_cargar(self):
        """Enseña el gasto de hoy nada más abrir, y lo que quedó sin decidir: ficha o equipo, y los permisos."""
        self._emitir(self._coordinador.gasto())
        for mensaje in (self._coordinador.ficha() or self._coordinador.equipo(), self._coordinador.aprobaciones()):
            if mensaje:
                self._emitir(mensaje)

    def conexion(self):
        return {"proveedor": claude.leer_proveedor(self._ajustes),
                "hay_clave": self._estado("anthropic") == "guardada"}

    def elegir_proveedor(self, nombre):
        try:
            if nombre != "api" or self._almacen.hay("anthropic"):
                claude.guardar_proveedor(self._ajustes, nombre)
        except Exception:
            registro.exception("No se pudo cambiar de conexión")
        return self.conexion()

    def _conexion(self):
        if claude.leer_proveedor(self._ajustes) == "api":
            return claude.Api(self._almacen.leer("anthropic"))
        return claude.Suscripcion()

    def comprobar_conexion(self):
        """Estado de la conexión activa. No gasta nada."""
        try:
            return self._conexion().comprobar()
        except Exception:
            registro.exception("No se pudo comprobar la conexión")
            return "error"

    def enviar(self, mensaje):
        """Un mensaje del contrato hacia el cerebro. No devuelve nada: lo que contesta llega por `recibir`."""
        try:
            self._coordinador.atender(mensaje)
        except Exception:
            registro.exception("El coordinador no pudo atender el mensaje")
            self._emitir({"tipo": "aviso", "nivel": "fallo", "texto": "Algo ha fallado. Está en el registro."})

    # Controles de la ventana sin barra de título. Llamadas locales, fuera del contrato (ver CONTRATO.md).
    def minimizar(self):
        self._ventana.minimize()

    def alternar_maximizar(self):
        """Maximiza o restaura. El icono del HUD cambia cuando Windows avisa, no aquí."""
        if self._maximizada:
            self._ventana.restore()
        else:
            self._ventana.maximize()

    def _al_cambiar_ventana(self, maximizada):
        """Windows avisa de que la ventana se maximizó o se restauró (también con Win+flechas o desde la barra de tareas).
        Es la única fuente del estado: antes se invertía también al pulsar, y como pywebview avisa desde otro hilo,
        los dos cambios se pisaban y hacían falta varios clics."""
        self._maximizada = maximizada
        self._ventana.evaluate_js(f"ventanaMaximizada({json.dumps(maximizada)})")

    def restaurar_bajo_raton(self, proporcion, x_raton, y):
        """Arrastrar la ventana maximizada la restaura, como en Windows: queda bajo el ratón en la misma
        proporción del ancho. Devuelve a cuántos píxeles del borde izquierdo queda el ratón."""
        self._ventana.restore()
        x = round(proporcion * self._ventana.width)
        self._ventana.move(x_raton - x, y)
        return x

    def mover(self, x, y, cuando):
        """Mueve la ventana al arrastrar la cabecera. Cada llamada del HUD llega en su propio hilo y pueden
        adelantarse: se descarta la que sea más antigua (`cuando`, hora del evento) que la última aplicada."""
        with self._candado_mover:
            if cuando < self._ultimo_movimiento:
                return
            self._ultimo_movimiento = cuando
            self._ventana.move(x, y)

    def cerrar(self):
        self._ventana.destroy()

    def lista_claves(self):
        return [{"nombre": nombre, "etiqueta": etiqueta, "estado": self._estado(nombre)}
                for nombre, etiqueta in claves.PROVEEDORES.items()]

    def _estado(self, proveedor):
        try:
            return "guardada" if self._almacen.hay(proveedor) else "falta"
        except Exception:
            registro.exception("No se pudo leer el almacén de claves")
            return "error"

    def guardar_clave(self, proveedor, texto):
        try:
            # al quitar la clave (o poner la primera) se vuelve a la suscripción: la API solo se activa eligiéndola
            if proveedor == "anthropic" and (not texto.strip() or not self._almacen.hay(proveedor)):
                claude.guardar_proveedor(self._ajustes, "suscripcion")
            self._almacen.guardar(proveedor, texto)
            if texto.strip() and not claves.vaciar_portapapeles():
                return "guardada_sin_vaciar"
        except Exception:
            registro.exception("No se pudo guardar la clave")
            return "error"
        return self._estado(proveedor)


def main():
    preparar_registro(claves.carpeta_datos())
    almacen = claves.Almacen()
    for proveedor in claves.PROVEEDORES:
        try:
            almacen.leer(proveedor)  # para que el registro tape su valor exacto desde el principio
        except Exception:  # una estropeada no deja sin tapar las demás
            registro.exception("No se pudo leer la clave «%s»", proveedor)
    abrir(Api(almacen))


def abrir(api):
    """Abre la ventana del HUD con esta Api y se queda en ella hasta que se cierra."""
    api._ventana = webview.create_window(
        "J.A.R.V.I.S.", HUD.as_uri(), js_api=api,
        width=1280, height=800, min_size=(900, 600),
        background_color="#04070D",  # evita el destello blanco al abrir
        frameless=True, easy_drag=False,  # sin barra de Windows; el HUD arrastra desde su cabecera (ver mover)
        text_select=True,  # pywebview la bloquea por defecto; el HUD ya la quita en cabecera y botones
    )
    api._ventana.events.loaded += api._al_cargar
    # maximized=True en create_window la deja desplazada y en parte fuera de la pantalla: se maximiza ya mostrada
    api._ventana.events.shown += api._ventana.maximize
    api._ventana.events.maximized += lambda: api._al_cambiar_ventana(True)
    api._ventana.events.restored += lambda: api._al_cambiar_ventana(False)
    webview.start()


if __name__ == "__main__":
    main()
