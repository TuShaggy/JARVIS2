"""Arranque de JARVIS 2: abre la ventana de escritorio con el HUD."""
import json
import logging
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
        self._maximizada = False  # la mantienen al día los eventos de la ventana (ver abrir)
        historial = coordinador.Historial(almacen.ruta.with_name("historial.jsonl"))
        self._coordinador = coordinador.Coordinador(self._conexion, historial, self._emitir)

    def _emitir(self, mensaje):
        """Lleva un mensaje del contrato al HUD. json.dumps da un literal de JS seguro."""
        self._ventana.evaluate_js(f"recibir({json.dumps(mensaje)})")

    def _al_cargar(self):
        """Enseña el gasto de hoy nada más abrir."""
        self._emitir(self._coordinador.gasto())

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
        """Maximiza o restaura. Devuelve si queda maximizada, para el icono del HUD."""
        if self._maximizada:
            self._ventana.restore()
        else:
            self._ventana.maximize()
        self._maximizada = not self._maximizada
        return self._maximizada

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
        frameless=True, easy_drag=False,  # sin barra de Windows; se arrastra solo desde la cabecera del HUD
    )
    # los botones dentro de la cabecera (pywebview-drag-region) no arrastran
    webview.settings["DRAG_REGION_DIRECT_TARGET_ONLY"] = True
    api._ventana.events.loaded += api._al_cargar
    api._ventana.events.maximized += lambda: setattr(api, "_maximizada", True)
    api._ventana.events.restored += lambda: setattr(api, "_maximizada", False)
    webview.start()


if __name__ == "__main__":
    main()
