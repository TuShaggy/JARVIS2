"""Arranque de JARVIS 2: abre la ventana de escritorio con el HUD."""
import logging
from pathlib import Path

import webview

from cerebro import claves, tapar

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
    """Lo único que el HUD puede llamar. No es parte del contrato: las claves no viajan en mensajes.

    pywebview expone todo atributo sin «_», así que el almacén tiene que ser privado.
    Ningún método devuelve la clave."""

    def __init__(self, almacen):
        self._almacen = almacen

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
    webview.create_window(
        "J.A.R.V.I.S.", HUD.as_uri(), js_api=Api(almacen),
        width=1280, height=800, min_size=(900, 600),
        background_color="#04070D",  # evita el destello blanco al abrir
    )
    webview.start()


if __name__ == "__main__":
    main()
