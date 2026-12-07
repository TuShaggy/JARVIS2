"""Claves cifradas con DPAPI de Windows: solo las descifra la misma cuenta en este PC.

El archivo vive en %LOCALAPPDATA%\\JARVIS2, fuera del repositorio."""
import base64
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import time

from . import guardado, tapar

# Claves que JARVIS sabe guardar (nombre: etiqueta del HUD). Una nueva se añade aquí y sale sola en Configuración.
PROVEEDORES = {"anthropic": "Anthropic", "proton": "Proton"}


def carpeta_datos():
    return Path(os.environ["LOCALAPPDATA"]) / "JARVIS2"


class _Bloque(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(datos, *, cifrar):
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    buffer = ctypes.create_string_buffer(datos, len(datos))
    origen = _Bloque(len(datos), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    destino = _Bloque()
    funcion = crypt32.CryptProtectData if cifrar else crypt32.CryptUnprotectData
    # 0x01 = sin ventanas de Windows
    if not funcion(ctypes.byref(origen), None, None, None, None, 0x01, ctypes.byref(destino)):
        raise OSError(f"Windows no pudo {'cifrar' if cifrar else 'descifrar'} ({ctypes.get_last_error()})")
    try:
        return ctypes.string_at(destino.pbData, destino.cbData)
    finally:
        kernel32.LocalFree(destino.pbData)


class Almacen:
    def __init__(self, ruta=None):
        self.ruta = Path(ruta) if ruta else carpeta_datos() / "claves.json"

    def _leer_todo(self):
        # Un archivo estropeado da error en vez de sobrescribirse.
        try:
            datos = json.loads(self.ruta.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        if not isinstance(datos, dict):
            raise ValueError("El archivo de claves no tiene el formato esperado")
        return datos

    def guardar(self, proveedor, clave):
        """Guarda la clave cifrada. Vacía = borrarla."""
        if proveedor not in PROVEEDORES:
            raise ValueError("Proveedor desconocido")
        clave = clave.strip()
        datos = self._leer_todo()
        if clave:
            # Una contraseña puede llevar espacios; algo muy corto o de varias líneas no vale, y taparlo
            # destrozaría el registro.
            if len(clave) < 8 or len(clave.splitlines()) != 1:
                raise ValueError("Eso no parece una clave")
            tapar.recordar(clave)
            datos[proveedor] = base64.b64encode(_dpapi(clave.encode("utf-8"), cifrar=True)).decode("ascii")
        else:
            datos.pop(proveedor, None)
        guardado.write_text(self.ruta, json.dumps(datos))

    def hay(self, proveedor):
        """Dice si hay clave sin descifrarla."""
        return bool(self._leer_todo().get(proveedor))

    def leer(self, proveedor):
        """La clave descifrada, solo para el cerebro. Nunca se devuelve al HUD."""
        cifrada = self._leer_todo().get(proveedor)
        if not cifrada:
            return ""
        clave = _dpapi(base64.b64decode(cifrada), cifrar=False).decode("utf-8")
        tapar.recordar(clave)
        return clave


def vaciar_portapapeles():
    """Vacía el portapapeles de Windows. No toca el historial de Win+V."""
    user32 = ctypes.WinDLL("user32")
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    for _ in range(5):  # otro programa puede tenerlo abierto un instante
        if user32.OpenClipboard(None):
            try:
                return bool(user32.EmptyClipboard())
            finally:
                user32.CloseClipboard()
        time.sleep(0.05)
    return False
