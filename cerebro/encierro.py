"""Prueba lo que escriben los agentes dentro de la distribución `jarvis` de WSL2. Aquí solo se empaqueta, se manda
por la entrada estándar y se lee el resultado; el encierro está en dentro.py, que corre en Linux."""
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

from . import tapar

DISTRO = "jarvis"
DENTRO = Path(__file__).with_name("dentro.py")
TOPE_LIBRERIAS = 20
TOPE_SALIDA = 4000
_VERSION = r"(?:==|>=|<=|~=|!=|<|>)\s*[\w.*]+"
_LIBRERIA = re.compile(rf"[A-Za-z0-9][A-Za-z0-9._-]*\s*(?:{_VERSION}(?:\s*,\s*{_VERSION})*)?")
SIN_ENCIERRO = "No tengo el encierro listo (python -m cerebro.instalar_linux)."


def principal(nombres):
    """Lo que se prueba: main.py o el único .py; sin Python, index.html o la única página. None si no se sabe."""
    for fin, primero in ((".py", "main.py"), (".html", "index.html")):
        hay = [n for n in nombres if n.endswith(fin)]
        if hay:
            return primero if primero in hay else hay[0] if len(hay) == 1 else None
    return None


def librerias(texto):
    """Las líneas de requirements.txt. Solo nombre y versión: ni direcciones ni opciones de pip."""
    lineas = [l.split("#", 1)[0].strip() for l in texto.splitlines()]
    lineas = [l for l in lineas if l]
    mala = next((l for l in lineas if not _LIBRERIA.fullmatch(l)), None)
    if mala is not None:
        raise ValueError(f"En requirements.txt solo valen nombres con versión, y hay esto: {mala[:80]}")
    if len(lineas) > TOPE_LIBRERIAS:
        raise ValueError(f"requirements.txt pide más de {TOPE_LIBRERIAS} librerías.")
    return lineas


def _resultado(estado, motivo="", salida="", bajado=()):
    return {"estado": estado, "motivo": tapar.tapar(motivo)[0], "salida": tapar.tapar(salida)[0][-TOPE_SALIDA:],
            "bajado": [tapar.tapar(str(b))[0][:80] for b in bajado][:100]}


def probar(carpeta, nombres, programa):
    """Ejecuta `programa` encerrado. Devuelve {estado, motivo, salida, bajado}; nunca lanza."""
    try:
        piden = []
        if "requirements.txt" in nombres:
            try:
                piden = librerias((Path(carpeta) / "requirements.txt").read_text(encoding="utf-8"))
            except ValueError as exc:
                return _resultado("falla", str(exc))
        paquete = io.BytesIO()
        with tarfile.open(fileobj=paquete, mode="w") as tar:
            for nombre in nombres:
                tar.add(Path(carpeta) / nombre, arcname=nombre, recursive=False)
        hecho = subprocess.run(
            ["wsl.exe", "-d", DISTRO, "--exec", "python3", "-c", DENTRO.read_text(encoding="utf-8"), "entrar",
             programa, json.dumps(piden)],
            input=paquete.getvalue(), capture_output=True, timeout=200,
            env={c: v for c, v in os.environ.items() if c.upper() != "WSLENV"},  # ninguna variable de Windows
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        leido = json.loads(hecho.stdout.decode("utf-8", "replace"))
        if leido["estado"] not in ("funciona", "falla", "sigue", "sin_probar"):
            raise ValueError
        return _resultado(leido["estado"], str(leido.get("motivo") or ""), str(leido.get("salida") or ""),
                          leido.get("bajado") or ())
    except subprocess.TimeoutExpired:
        return _resultado("sin_probar", "Linux no ha contestado a tiempo.")
    except Exception:  # sin WSL, sin la distribución o respuesta rara: el encargo se entrega igual
        return _resultado("sin_probar", SIN_ENCIERRO)
