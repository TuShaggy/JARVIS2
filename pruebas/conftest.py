import pytest

from cerebro import coordinador, encierro


@pytest.fixture(autouse=True)
def _sin_tocar_el_proyecto(tmp_path, monkeypatch):
    """Ninguna prueba escribe encargos ni agentes en la carpeta de JARVIS."""
    monkeypatch.setattr(coordinador, "PROYECTOS", tmp_path / "proyectos")
    monkeypatch.setattr(coordinador, "CREADOS", tmp_path / "creados")


@pytest.fixture(autouse=True)
def _sin_wsl(request, monkeypatch):
    """Ningún encargo de las pruebas ejecuta nada en Linux; las del encierro usan el de verdad."""
    if not request.path.name.startswith("test_encierro"):
        monkeypatch.setattr(encierro, "probar", lambda *a: {"estado": "sin_probar", "motivo": "Prueba sin Linux.",
                                                            "salida": "", "bajado": []})
