"""Fábrica de agentes: escribe en una carpeta los agentes que el usuario aprobó.
Todo lo que llega lo escribe la IA: ni el nombre sale de la carpeta ni se pisa un archivo."""
from datetime import date
from pathlib import Path
import re

from . import tapar

MODELOS = ("haiku", "sonnet", "opus")
RESERVADOS = {"con", "prn", "aux", "nul"} | {f"{p}{n}" for p in ("com", "lpt") for n in range(1, 10)}
TOPE_INSTRUCCIONES = 2000


def limpiar(nombre):
    """Solo letras, números, espacios y guiones, 40 como mucho; sin `---`, que partiría la cabecera. Puede quedar vacío."""
    if not isinstance(nombre, str):
        return ""
    nombre = "".join(c for c in tapar.tapar(nombre)[0] if c.isalnum() or c in " -")
    return re.sub("-{2,}", "-", " ".join(nombre.split()))[:40].strip(" -")


def nombres(*carpetas):
    """El `nombre` de cada agente que hay en esas carpetas."""
    hallados = []
    for carpeta in carpetas:
        for ruta in sorted(Path(carpeta).glob("*.md")):
            linea = re.search(r"^nombre:(.*)$", ruta.read_text(encoding="utf-8"), re.M)
            hallados.append(linea.group(1).strip() if linea else ruta.stem)
    return hallados


def preparar(agente):
    """(modelo, instrucciones) tal como se guardan: lo que el usuario ve es lo que aprueba."""
    modelo = agente.get("modelo") if agente.get("modelo") in MODELOS else "sonnet"
    return modelo, tapar.tapar(agente.get("instrucciones") or "")[0][:TOPE_INSTRUCCIONES]


def crear(carpeta, agente, proyecto, ocupados):
    """Escribe el agente en borrador y devuelve su ruta; None si el nombre no vale o ya existe."""
    nombre = limpiar(agente.get("nombre"))
    clave = nombre.casefold()
    if not nombre or clave in RESERVADOS or clave in {o.casefold() for o in ocupados}:
        return None
    modelo, instrucciones = preparar(agente)
    proyecto = re.sub("-{2,}", "-", " ".join(tapar.tapar(proyecto)[0].split()))
    ruta = Path(carpeta) / f"{nombre.lower().replace(' ', '-')}.md"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        with ruta.open("x", encoding="utf-8", newline="\n") as archivo:
            archivo.write(f"---\nnombre: {nombre}\nmodelo: {modelo}\nestado: borrador\nproyecto: {proyecto}\n"
                          f"creado: {date.today().isoformat()}\n---\n\n{instrucciones}\n")
    except FileExistsError:
        return None
    return ruta
