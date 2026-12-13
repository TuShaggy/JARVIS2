"""El lado de Windows del encierro (3.5): sin WSL."""
import json
import subprocess

import pytest

from cerebro import encierro


def test_principal():
    assert encierro.principal(["a.py", "main.py"]) == "main.py"
    assert encierro.principal(["juego.py", "x.txt"]) == "juego.py"
    assert encierro.principal(["a.py", "b.py"]) is None
    assert encierro.principal(["index.html", "x.html", "app.js"]) == "index.html"
    assert encierro.principal(["juego.py", "index.html"]) == "juego.py"


@pytest.mark.parametrize("mala", ["-r otro.txt", "--index-url http://x", "git+https://x", "../paquete", "a @ http://x",
                                  "\n".join(f"p{i}" for i in range(21))])
def test_librerias_rechaza(mala):
    with pytest.raises(ValueError):
        encierro.librerias(mala)


def test_librerias_vale():
    assert encierro.librerias("# nota\nrequests>=2,<3\n\nrich  # tablas\n") == ["requests>=2,<3", "rich"]


def falso(monkeypatch, salida=b"", error=None):
    visto = {}

    def run(argumentos, **opciones):
        visto.update(opciones, argumentos=argumentos)
        if error:
            raise error
        return subprocess.CompletedProcess(argumentos, 0, salida, b"")

    monkeypatch.setattr(subprocess, "run", run)
    return visto


@pytest.mark.parametrize("error", [FileNotFoundError(), subprocess.TimeoutExpired("wsl", 1)])
def test_sin_wsl_no_lanza(tmp_path, monkeypatch, error):
    falso(monkeypatch, error=error)
    assert encierro.probar(tmp_path, [], "main.py")["estado"] == "sin_probar"


def test_respuesta_rara_es_sin_probar(tmp_path, monkeypatch):
    for salida in (b"no hay distribucion", b"[1]", b'{"estado": "otro"}'):
        falso(monkeypatch, salida)
        assert encierro.probar(tmp_path, [], "main.py")["estado"] == "sin_probar"


def test_no_pasa_wslenv_y_tapa_la_salida(tmp_path, monkeypatch):
    clave = "sk-" + "a" * 20  # inventada
    (tmp_path / "main.py").write_text("print(1)", encoding="utf-8")
    monkeypatch.setenv("WSLENV", "ALGO")
    visto = falso(monkeypatch, json.dumps({"estado": "falla", "salida": clave}).encode())
    resultado = encierro.probar(tmp_path, ["main.py"], "main.py")
    assert resultado["estado"] == "falla" and resultado["salida"] == "[oculto]"
    assert "WSLENV" not in visto["env"] and b"print(1)" in visto["input"]


def test_una_libreria_mala_falla_sin_llamar_a_linux(tmp_path, monkeypatch):
    (tmp_path / "requirements.txt").write_text("--index-url http://x", encoding="utf-8")
    visto = falso(monkeypatch)
    assert encierro.probar(tmp_path, ["requirements.txt"], "main.py")["estado"] == "falla" and not visto
