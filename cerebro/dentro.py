"""Corre DENTRO de Linux (encierro.py lo manda con `python3 -c`): ejecuta un programa escrito por la IA sin Windows,
sin red y con topes. Su única salida es un JSON. Tres fases, cada una relanza este mismo código:

entrar   -> espacio de usuario y de montajes propios
preparar -> disco temporal de 512 MB, los archivos y las librerías (aquí aún hay red)
encerrar -> sin red, procesos propios, carpetas tapadas, y el programa sin poder deshacerlo
"""
import ctypes
import json
import os
from pathlib import Path
import resource
import select
import signal
import subprocess
import sys
import tarfile
import time

SEGUNDOS, SEGUNDOS_PIP = 30, 120
MEMORIA = 512 * 1024 * 1024
TOPE_SALIDA = 4000
OBRA, LIBS, CASA = "/tmp/obra", "/tmp/libs", "/tmp/casa"
# así falla un programa con ventana: aquí no hay pantalla ni tkinter
CON_VENTANA = ("no display name", "cannot connect to display", "No module named 'tkinter'", "No module named '_tkinter'",
               "No available video device")


def responder(estado, motivo="", salida="", bajado=()):
    print(json.dumps({"estado": estado, "motivo": motivo, "salida": salida, "bajado": list(bajado)}))


def otra(fase, *argumentos):
    return ["python3", "-c", sys.orig_argv[2], fase, *argumentos]


def montar(donde, opciones):
    subprocess.run(["mount", "-t", "tmpfs", "-o", opciones, "tmpfs", donde], check=True)


def entrar(programa, piden):
    return subprocess.run(["unshare", "--user", "--map-root-user", "--mount", *otra("preparar", programa, piden)]).returncode


def preparar(programa, piden):
    montar("/tmp", "size=512m,nr_inodes=20k,nosuid,nodev")
    for carpeta in (OBRA, CASA):
        os.mkdir(carpeta)
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as tar:
        tar.extractall(OBRA, filter="data")
    bajado = []
    if json.loads(piden):
        try:
            pip = subprocess.run(
                ["python3", "-m", "pip", "install", "--only-binary=:all:", "--no-cache-dir", "--break-system-packages",
                 "--disable-pip-version-check", "--target", LIBS, "--", *json.loads(piden)],
                capture_output=True, timeout=SEGUNDOS_PIP, env={"PATH": "/usr/bin:/bin", "HOME": CASA, "TMPDIR": "/tmp"})
        except subprocess.TimeoutExpired:
            return responder("sin_probar", "Las librerías tardan demasiado en bajar.")
        if pip.returncode:
            error = pip.stderr.decode("utf-8", "replace")
            # solo se corrige si la librería no existe; un fallo de red o de PyPI no es culpa del programa
            no_existe = "No matching distribution" in error and "Retrying" not in error
            return responder("falla" if no_existe else "sin_probar", "No se han podido bajar las librerías.",
                             error[-TOPE_SALIDA:])
        bajado = sorted(p.name.removesuffix(".dist-info") for p in Path(LIBS).glob("*.dist-info"))
    subprocess.run(["unshare", "--net", "--pid", "--fork", "--kill-child", "--mount", "--mount-proc",
                    *otra("encerrar", programa, json.dumps(bajado))], check=True)


class _Instruccion(ctypes.Structure):
    _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte), ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]


class _Filtro(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filtro", ctypes.POINTER(_Instruccion))]


def filtrar():
    """seccomp: `unshare --net` no corta AF_VSOCK, el canal de WSL con Windows. Solo x86-64; lo demás se mata."""
    LEER, IGUAL, MAYOR, DEVOLVER = 0x20, 0x15, 0x35, 0x06
    MATAR, PERMITIR, PROHIBIR = 0x80000000, 0x7FFF0000, 0x00050001  # PROHIBIR = error EPERM
    pasos = [(LEER, 0, 0, 4),               # arquitectura
             (IGUAL, 1, 0, 0xC000003E),     # x86-64
             (DEVOLVER, 0, 0, MATAR),
             (LEER, 0, 0, 0),               # número de la llamada
             (MAYOR, 0, 1, 0x40000000),     # x32
             (DEVOLVER, 0, 0, MATAR),
             (IGUAL, 4, 0, 425),            # io_uring_setup: crea sockets sin pasar por socket()
             (IGUAL, 0, 2, 41),             # socket()
             (LEER, 0, 0, 16),              # su familia
             (IGUAL, 1, 0, 40),             # AF_VSOCK
             (DEVOLVER, 0, 0, PERMITIR),
             (DEVOLVER, 0, 0, PROHIBIR)]
    instrucciones = (_Instruccion * len(pasos))(*pasos)
    filtro = _Filtro(len(pasos), instrucciones)
    libc = ctypes.CDLL(None, use_errno=True)
    cero = ctypes.c_ulong(0)
    if libc.prctl(38, ctypes.c_ulong(1), cero, cero, cero) or libc.prctl(22, ctypes.c_ulong(2), ctypes.byref(filtro), cero, cero):
        raise OSError(ctypes.get_errno(), "no se puede poner el filtro")


def limites(memoria, procesos):
    # shortcut: la memoria se limita por proceso; con cgroups si hiciera falta un tope total
    if memoria:
        resource.setrlimit(resource.RLIMIT_AS, (memoria, memoria))
    resource.setrlimit(resource.RLIMIT_NPROC, (procesos, procesos))
    resource.setrlimit(resource.RLIMIT_FSIZE, (100 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    filtrar()  # si falla, Popen lanza y no se ejecuta nada


def encerrar(programa, bajado):
    for carpeta in ("/mnt", "/home", "/var/tmp", "/run", "/usr/lib/wsl"):
        if os.path.isdir(carpeta):
            montar(carpeta, "ro,size=4k")
    montar("/dev/shm", "size=16m,nosuid,nodev")
    if os.path.exists("/dev/dxg"):  # la gráfica: un canal hacia Windows que sobra
        subprocess.run(["mount", "--bind", "/dev/null", "/dev/dxg"], check=True)
    # solo queda sitio para el espacio de usuario del programa: no puede abrir otro y montarse más disco
    Path("/proc/sys/user/max_user_namespaces").write_text("1")
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # así el programa no puede interrumpir esta fase
    web = programa.endswith(".html")
    if web:
        # el encierro es este de fuera: el de Chromium necesita justo lo que aquí está cortado
        orden = ["chromium", "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", "--no-first-run",
                 "--enable-logging=stderr", "--virtual-time-budget=5000", "--dump-dom",
                 Path(OBRA, programa).as_uri()]
    else:
        orden = ["python3", "-u", "./" + programa]
    # Chromium reserva mucha memoria virtual y abre muchos hilos
    memoria, procesos = (0, 512) if web else (MEMORIA, 64)
    entrada = os.path.join(OBRA, "entrada.txt")
    with open(entrada if os.path.isfile(entrada) else os.devnull, "rb") as teclado:
        # otro espacio de usuario: desde él no se puede desmontar lo de arriba
        proceso = subprocess.Popen(
            ["unshare", "--user", "--map-user=1000", "--map-group=1000", "--", *orden],
            stdin=teclado, stdout=subprocess.DEVNULL if web else subprocess.PIPE,
            stderr=subprocess.PIPE if web else subprocess.STDOUT, cwd=OBRA, start_new_session=True,
            preexec_fn=lambda: limites(memoria, procesos),
            env={"PATH": "/usr/bin:/bin", "HOME": CASA, "TMPDIR": "/tmp", "PYTHONPATH": LIBS, "LANG": "C.UTF-8"})
    salida, fin, agotado, tubo = b"", time.monotonic() + SEGUNDOS, False, (proceso.stderr if web else proceso.stdout).fileno()
    while True:
        if time.monotonic() > fin:
            agotado = True
            break
        if select.select([tubo], [], [], 0.1)[0]:
            trozo = os.read(tubo, 65536)
            if not trozo:
                break
            salida = (salida + trozo)[-(200_000 if web else TOPE_SALIDA):]
        elif proceso.poll() is not None:
            break  # un hijo que se queda con la tubería no alarga la prueba
    if not agotado:
        try:
            proceso.wait(max(0.0, fin - time.monotonic()))
        except subprocess.TimeoutExpired:
            agotado = True
    if agotado:
        os.killpg(proceso.pid, signal.SIGKILL)  # y al salir de esta fase muere todo lo que quede
    texto, bajado = salida.decode("utf-8", "replace"), json.loads(bajado)
    if web and not agotado and proceso.returncode == 0:
        # de todo lo que escribe Chromium solo interesa la consola de la página
        consola = [l.split("] ", 1)[-1] for l in texto.splitlines() if ":CONSOLE" in l]
        texto = "\n".join(consola)[-TOPE_SALIDA:]
        errores = any("Uncaught" in l for l in consola)
        return responder("falla" if errores else "funciona", "La página da errores al cargar." if errores else "", texto)
    texto = texto[-TOPE_SALIDA:]
    if agotado:
        responder("sigue", f"Seguía en marcha a los {SEGUNDOS} s.", texto, bajado)
    elif proceso.returncode == 0:
        responder("funciona", "", texto, bajado)
    elif any(t in texto for t in CON_VENTANA):
        responder("sin_probar", "Tiene ventana propia.", texto, bajado)
    else:
        responder("falla", f"Ha salido con error ({proceso.returncode}).", texto, bajado)


if __name__ == "__main__":
    fase, *resto = sys.argv[1:]
    sys.exit({"entrar": entrar, "preparar": preparar, "encerrar": encerrar}[fase](*resto))
