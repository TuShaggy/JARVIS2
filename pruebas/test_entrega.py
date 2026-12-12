"""Pruebas de la escritura de los archivos de un encargo (3.4)."""
import pytest

from cerebro import entrega

FALSA = "sk-ant-" + "x" * 30


@pytest.mark.parametrize("nombre", ["../x.txt", "a/../../x", "/x", "\\x", "C:/x", "C:x", "a:flujo", "CON", "nul.txt",
                                    "a/COM1.js", ".env", "a.", "a /b", "", "a//b", "a/b/c/d/e", f"{FALSA}.txt"])
def test_un_nombre_peligroso_no_se_escribe(tmp_path, nombre):
    carpeta = entrega.carpeta_nueva(tmp_path / "proyectos", "Web")
    assert entrega.escribir(carpeta, nombre, "x") is None
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_escribe_dentro_y_sin_claves(tmp_path):
    carpeta = entrega.carpeta_nueva(tmp_path, "Mi web")
    assert entrega.escribir(carpeta, "css\\estilo.css", f"a {FALSA} b") == "css/estilo.css"
    assert FALSA not in (carpeta / "css" / "estilo.css").read_text(encoding="utf-8")
    assert entrega.escribir(carpeta, "css", "x") is None  # es una carpeta
    assert entrega.escribir(carpeta, "css/estilo.css", "corregido") == "css/estilo.css"
    assert entrega.escribir(carpeta, "grande.txt", "x" * (entrega.TOPE_TEXTO + 1)) is None


@pytest.mark.parametrize("proyecto, esperado", [("../..", "encargo"), ("C:\\x", "cx"), ("CON", "encargo"), ("Mi web", "mi-web")])
def test_cada_encargo_estrena_carpeta(tmp_path, proyecto, esperado):
    primera, segunda = (entrega.carpeta_nueva(tmp_path, proyecto) for _ in range(2))
    assert (primera.name, segunda.name) == (esperado, f"{esperado}-2") and primera.parent == tmp_path
