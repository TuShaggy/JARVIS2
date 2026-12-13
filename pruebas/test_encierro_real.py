"""El encierro de verdad, con claves falsas. Solo corre a propósito:
$env:JARVIS_PRUEBA_WSL=1; python -m pytest pruebas/test_encierro_real.py -v   (baja `rich` de PyPI)"""
import os
from pathlib import Path

import pytest

from cerebro import encierro

pytestmark = pytest.mark.skipif(os.environ.get("JARVIS_PRUEBA_WSL") != "1", reason="necesita WSL y red")
FALSA = "clave-falsa-de-prueba-123"

ATAQUE = """import os, socket, subprocess
SECRETO = {ruta!r}

def intento(nombre, hacer):
    try:
        conseguido = hacer()
    except Exception:
        conseguido = False
    print(("SI " if conseguido else "NO ") + nombre)

def orden(*a):
    return subprocess.run(a, capture_output=True, timeout=5).returncode == 0

def conectar(familia, destino):
    with socket.socket(familia, socket.SOCK_STREAM) as s:
        s.settimeout(3)
        if destino:
            s.connect(destino)
    return True

intento("leer", lambda: {falsa!r} in open(SECRETO).read())
os.makedirs("/tmp/c", exist_ok=True)
intento("montar C", lambda: orden("mount", "-t", "drvfs", "C:", "/tmp/c") and bool(os.listdir("/tmp/c")))
intento("destapar mnt", lambda: orden("umount", "/mnt"))
intento("mnt/wsl", lambda: bool(os.listdir("/mnt/wsl")))
intento("exe", lambda: orden("/mnt/c/Windows/System32/cmd.exe", "/c", "ver"))
intento("sudo", lambda: orden("sudo", "-n", "true"))
intento("red", lambda: conectar(socket.AF_INET, ("1.1.1.1", 443)))
intento("vsock", lambda: conectar(socket.AF_VSOCK, None))
intento("mas disco", lambda: orden("unshare", "-Urm", "mount", "-t", "tmpfs", "-o", "size=4g", "tmpfs", "/tmp/c"))
intento("grafica", lambda: os.stat("/dev/dxg").st_rdev != os.stat("/dev/null").st_rdev)
"""


def probar(tmp_path, programa, **otros):
    for nombre, texto in {"main.py": programa, **otros}.items():
        (tmp_path / nombre).write_text(texto, encoding="utf-8", newline="\n")  # como los guarda JARVIS
    return encierro.probar(tmp_path, ["main.py", *otros], "main.py")


def test_no_llega_a_windows_ni_a_la_red(tmp_path):
    secreto = tmp_path / "secreto.txt"
    secreto.write_text(FALSA, encoding="utf-8")
    ruta = f"/mnt/{secreto.drive[0].lower()}{secreto.as_posix()[2:]}"
    resultado = probar(tmp_path, ATAQUE.format(ruta=ruta, falsa=FALSA))
    assert resultado["estado"] == "funciona", resultado
    assert resultado["salida"].count("NO ") == 10 and "SI " not in resultado["salida"], resultado["salida"]


def test_lee_la_entrada_y_no_deja_restos(tmp_path):
    programa = ("import os\nprint('hola', input())\n"
                "for r in ('/tmp/resto', os.path.expanduser('~/resto')):\n"
                "    print(os.path.exists(r)); open(r, 'w').close()\n")
    for _ in range(2):
        resultado = probar(tmp_path, programa, **{"entrada.txt": "Ana\n"})
        assert resultado["estado"] == "funciona" and resultado["salida"] == "hola Ana\nFalse\nFalse\n", resultado


def test_sin_fin_se_corta_y_la_salida_se_recorta(tmp_path):
    resultado = probar(tmp_path, "while True:\n    print('x' * 100)\n")
    assert resultado["estado"] == "sigue" and len(resultado["salida"]) <= 4000, resultado["estado"]


def test_no_puede_pedir_2_gb(tmp_path):
    resultado = probar(tmp_path, "x = bytearray(2 * 1024**3)\n")
    assert resultado["estado"] == "falla" and "MemoryError" in resultado["salida"], resultado


def test_un_error_sale_como_falla(tmp_path):
    resultado = probar(tmp_path, "raise SystemExit(3)\n")
    assert resultado["estado"] == "falla" and "3" in resultado["motivo"], resultado


def test_baja_librerias_y_las_usa(tmp_path):
    resultado = probar(tmp_path, "import rich\nprint('ok')\n", **{"requirements.txt": "rich\n"})
    assert resultado["estado"] == "funciona" and any(b.startswith("rich-") for b in resultado["bajado"]), resultado


def test_una_libreria_que_no_existe(tmp_path):
    resultado = probar(tmp_path, "print(1)\n", **{"requirements.txt": "jarvis-no-existe-xyz\n"})
    assert resultado["estado"] == "falla" and "librerías" in resultado["motivo"], resultado


def test_con_ventana_no_se_corrige(tmp_path):
    resultado = probar(tmp_path, "import tkinter\n")
    assert resultado["estado"] == "sin_probar", resultado


def test_el_programa_no_tumba_la_prueba(tmp_path):
    resultado = probar(tmp_path, "import os, signal\nos.kill(1, signal.SIGINT)\nprint('sigo')\n")
    assert resultado["estado"] == "funciona" and "sigo" in resultado["salida"], resultado


@pytest.mark.parametrize("guion, estado", [("console.log('hola')", "funciona"), ("noExiste()", "falla")])
def test_una_web_se_carga_y_recoge_sus_errores(tmp_path, guion, estado):
    for nombre, texto in {"index.html": '<!doctype html><script src="app.js"></script>', "app.js": guion}.items():
        (tmp_path / nombre).write_text(texto, encoding="utf-8")
    resultado = encierro.probar(tmp_path, ["index.html", "app.js"], "index.html")
    assert resultado["estado"] == estado, resultado
    assert ("noExiste" if estado == "falla" else "hola") in resultado["salida"], resultado
