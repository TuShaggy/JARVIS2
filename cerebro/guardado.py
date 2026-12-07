"""Guardado seguro: se escribe en un temporal de la misma carpeta y se cambia de golpe por el archivo de verdad.

Si el PC se cuelga a mitad, queda el archivo viejo entero (nunca uno a medias)."""
import os
from pathlib import Path
import tempfile


def write_text(path, text, encoding="utf-8"):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile("w", encoding=encoding, newline="\n", dir=path.parent,
                                         prefix=f".{path.name}-", suffix=".tmp", delete=False)
    try:
        with stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(stream.name, path)
    except BaseException:
        Path(stream.name).unlink(missing_ok=True)
        raise
