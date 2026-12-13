"""Instala el encierro, una vez: `python -m cerebro.instalar_linux`. Lo ejecuta el usuario."""
from pathlib import Path
import subprocess
import sys
import tempfile

from . import encierro

WSL_CONF = """[automount]
enabled=false
mountFsTab=false
[interop]
enabled=false
appendWindowsPath=false
[user]
default=jarvis
"""


def wsl(*argumentos, **opciones):
    return subprocess.run(["wsl.exe", *argumentos], **opciones)


def como_root(*argumentos, **opciones):
    return wsl("-d", encierro.DISTRO, "-u", "root", "--exec", *argumentos, **opciones)


def existe():
    lista = wsl("--list", "--quiet", capture_output=True).stdout.decode("utf-16-le", "replace")
    return encierro.DISTRO in [l.strip("﻿ \r") for l in lista.split("\n")]


def main():
    si = "--si" in sys.argv  # ya dijo que sí: no se pregunta
    print("Voy a crear en WSL2 un Linux aparte, «jarvis», donde se prueba lo que escriben los agentes.\n"
          "Descarga Debian (unos 90 MB) y luego Python, pip y el navegador Chromium; antes de bajar esos, apt te dirá cuánto ocupan.\n"
          "No toca la distribución de Docker.")
    if not si and input("¿Sigo? [s/n] ").strip().lower() != "s":
        return
    if not existe():
        wsl("--install", "-d", "Debian", "--name", encierro.DISTRO, "--no-launch", check=True)
    como_root("apt-get", "update", check=True)
    como_root("apt-get", "install", "--no-install-recommends", *(["--yes"] if si else []), "python3", "python3-pip", "ca-certificates",
             "chromium", check=True)
    como_root("sh", "-c", "id jarvis >/dev/null 2>&1 || useradd --create-home jarvis", check=True)
    como_root("tee", "/etc/wsl.conf", input=WSL_CONF.encode(), stdout=subprocess.DEVNULL, check=True)
    wsl("--terminate", encierro.DISTRO, check=True)  # para que lea wsl.conf
    with tempfile.TemporaryDirectory() as carpeta:
        (Path(carpeta) / "main.py").write_text("print('hola desde el encierro')\n", encoding="utf-8")
        resultado = encierro.probar(carpeta, ["main.py"], "main.py")
    print(f"\nPrueba: {resultado['estado']} {resultado['motivo']}\n{resultado['salida']}")
    print("Listo." if resultado["estado"] == "funciona" else "Algo no va: copia este resultado y pásaselo a Claude.")


if __name__ == "__main__":
    main()
