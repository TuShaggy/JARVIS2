import pytest

from cerebro import coordinador


@pytest.fixture(autouse=True)
def _sin_tocar_el_proyecto(tmp_path, monkeypatch):
    """Ninguna prueba escribe encargos ni agentes en la carpeta de JARVIS."""
    monkeypatch.setattr(coordinador, "PROYECTOS", tmp_path / "proyectos")
    monkeypatch.setattr(coordinador, "CREADOS", tmp_path / "creados")
