"""Los archivos que entrega un encargo: una carpeta nueva por encargo y nada fuera de ella.
Los nombres y los textos los escribe la IA."""
from pathlib import Path
import re

from . import fabrica, guardado, tapar

PARTE = re.compile(r"\w[\w .\-]{0,79}")  # sin «..», «:», ni nada que empiece por punto, barra o espacio
TOPE_TEXTO = 200_000


def carpeta_nueva(base, proyecto):
    """Crea y devuelve una carpeta que no existía."""
    nombre = fabrica.limpiar(proyecto).lower().replace(" ", "-")
    if not nombre or nombre in fabrica.RESERVADOS:
        nombre = "encargo"
    Path(base).mkdir(parents=True, exist_ok=True)
    n = 1
    while True:
        carpeta = Path(base) / (nombre if n == 1 else f"{nombre}-{n}")
        try:
            carpeta.mkdir()
            return carpeta
        except FileExistsError:
            n += 1


def escribir(carpeta, nombre, texto):
    """Guarda el archivo y devuelve su nombre relativo; None si el nombre no vale o no se puede escribir."""
    partes = nombre.strip().replace("\\", "/").split("/")
    if len(partes) > 4 or len(texto) > TOPE_TEXTO or tapar.tapar(nombre)[0] != nombre:
        return None
    for parte in partes:
        if not PARTE.fullmatch(parte) or parte[-1] in " ." or parte.split(".")[0].strip().casefold() in fabrica.RESERVADOS:
            return None
    ruta = Path(carpeta).joinpath(*partes)
    try:
        if not ruta.resolve().is_relative_to(Path(carpeta).resolve()):
            return None
        guardado.write_text(ruta, tapar.tapar(texto)[0])
    except OSError:
        return None  # p. ej. un archivo donde hace falta una carpeta
    return "/".join(partes)
