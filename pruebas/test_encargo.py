"""Pruebas del trabajo (3.4): conexión falsa, carpetas temporales, sin red y sin claves reales."""
import json

import pytest

from cerebro import claude, coordinador, encierro
from test_coordinador import cumple, ficha_de

DISENADOR = {"nombre": "Diseñador", "para": "las pantallas", "modelo": "haiku", "instrucciones": "Diseñas pantallas."}
USO = {"input_tokens": 1000, "output_tokens": 1000, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}


def plan(n=1, agente="Coordinador"):
    return "<plan>" + json.dumps([{"nombre": f"Paso {i}", "agente": agente, "que": "escribir"} for i in range(n)]) + "</plan>"


def archivo(nombre, texto="hola"):
    return f'<archivo nombre="{nombre}">\n{texto}\n</archivo>'


class Guion:
    """Contesta lo que toque, en orden. Un Exception se lanza."""

    def __init__(self, *respuestas):
        self.respuestas, self.llamadas, self.antes = list(respuestas), [], lambda: None

    def responder(self, system, mensajes, modelo=None):
        self.antes()
        self.llamadas.append((system, mensajes[-1]["content"], modelo))
        respuesta = self.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta, dict(USO)


def montar(tmp_path, *respuestas):
    conexion, emitidos = Guion(*respuestas), []
    historial = coordinador.Historial(tmp_path / "historial.jsonl")
    jarvis = coordinador.Coordinador(lambda: conexion, historial, emitidos.append)
    return jarvis, conexion, historial, emitidos


def pedir(jarvis, opcion=None):
    jarvis.atender({"tipo": "mensaje", "texto": "haz una web"})
    jarvis.atender({"tipo": "respuesta", "a": "ficha", "opcion": "vale"})
    if opcion:
        jarvis.atender({"tipo": "respuesta", "a": "equipo", "opcion": opcion})


def escena(emitidos, nombre):
    return [m["datos"] for m in emitidos if m["tipo"] == "escena" and m["nombre"] == nombre][-1]


def test_un_encargo_entrega_archivos_con_su_progreso_y_coste(tmp_path):
    jarvis, conexion, historial, emitidos = montar(
        tmp_path, ficha_de(proyecto="Web", tamano="pequeno"), plan(2), archivo("index.html"), archivo("index.html", "mejor"))
    pedir(jarvis)
    assert all(map(cumple, emitidos))
    assert (tmp_path / "proyectos" / "web" / "index.html").read_text(encoding="utf-8") == "mejor\n"
    assert [m["porcentaje"] for m in emitidos if m["tipo"] == "progreso"] == [0, 0, 50, 67, 100]
    listo = escena(emitidos, "listo")
    assert "index.html" in listo["texto"] and str(tmp_path) in listo["texto"]
    assert listo["coste"] == {"eur": 0.03, "tokens": 6000} and listo["previsto_eur"] > 0
    assert [m["nivel"] for m in emitidos if m["tipo"] == "aviso"] == ["hecho"]
    assert emitidos[-1]["etiqueta"] == "EN ESPERA"
    assert historial.hoy() == (4, 6000 + 2000)  # la ficha y las tres del trabajo cuentan para el tope
    assert "hola" in conexion.llamadas[-1][1] and "Reglas" in conexion.llamadas[-1][0]
    emitidos.clear()
    jarvis.atender({"tipo": "respuesta", "a": "listo", "opcion": "nuevo"})
    assert emitidos == [{"tipo": "escena", "nombre": "reposo", "datos": {}}]


def test_trabaja_el_agente_aprobado_con_su_modelo(tmp_path):
    jarvis, conexion, _, emitidos = montar(
        tmp_path, ficha_de(agentes=[DISENADOR]), plan(1, "Diseñador"), archivo("a.txt"))
    pedir(jarvis, "crear")
    assert [c[2] for c in conexion.llamadas[1:]] == ["claude-sonnet-5-5", "claude-haiku-5-5"]
    assert "Diseñas pantallas." in conexion.llamadas[-1][0]
    assert any(t.get("agente") == "Diseñador" for m in emitidos if m["tipo"] == "progreso" for t in m["tareas"])


def test_sin_aprobarlo_el_agente_no_trabaja(tmp_path):
    jarvis, conexion, _, _ = montar(tmp_path, ficha_de(agentes=[DISENADOR]), plan(1, "Diseñador"), archivo("a.txt"))
    pedir(jarvis, "no")
    assert "Diseñas pantallas." not in conexion.llamadas[-1][0] and conexion.llamadas[-1][2] == "claude-sonnet-5-5"


def test_como_mucho_cuatro_pasos(tmp_path):
    jarvis, conexion, _, _ = montar(tmp_path, ficha_de(), plan(9), *[archivo("a.txt")] * 9)
    pedir(jarvis)
    assert len(conexion.llamadas) == 1 + 5  # la ficha, repartir y cuatro pasos


def test_un_fallo_a_medias_conserva_lo_hecho(tmp_path):
    jarvis, _, _, emitidos = montar(tmp_path, ficha_de(proyecto="Web"), plan(3), archivo("a.txt"),
                                    claude.ErrorClaude("limite"))
    pedir(jarvis)
    assert (tmp_path / "proyectos" / "web" / "a.txt").exists()
    assert escena(emitidos, "listo")["titulo"] == "Me he quedado a medias"
    assert [m["nivel"] for m in emitidos if m["tipo"] == "aviso"] == ["fallo"]
    assert emitidos[-1]["etiqueta"] == "EN ESPERA"


def test_sin_plan_no_deja_carpeta_vacia(tmp_path):
    jarvis, _, _, emitidos = montar(tmp_path, ficha_de(), "no sé")
    pedir(jarvis)
    assert list((tmp_path / "proyectos").iterdir()) == []
    assert "repartir" in escena(emitidos, "listo")["texto"]


def test_el_tope_diario_para_el_trabajo(tmp_path, monkeypatch):
    monkeypatch.setattr(coordinador, "TOPE_MENSAJES", 3)
    jarvis, conexion, _, emitidos = montar(tmp_path, ficha_de(), plan(3), archivo("a.txt"))
    pedir(jarvis)
    assert len(conexion.llamadas) == 3 and "tope" in escena(emitidos, "listo")["texto"]


def test_hablar_mientras_trabaja_no_para_la_esfera_ni_abre_otro_encargo(tmp_path):
    jarvis, conexion, _, emitidos = montar(tmp_path, ficha_de(), plan(1), ficha_de(), archivo("a.txt"))
    hablado = []

    def hablar():  # el mensaje llega con el encargo en marcha; el candado es del trabajo, así que se atiende aparte
        if len(conexion.llamadas) == 2 and not hablado:
            hablado.append(True)
            jarvis._candado.release()
            try:
                jarvis.atender({"tipo": "mensaje", "texto": "hazme otra"})
                hablado.append(emitidos[-1]["etiqueta"])
            finally:
                jarvis._candado.acquire()

    conexion.antes = hablar
    pedir(jarvis)
    assert hablado == [True, "TRABAJANDO"]
    assert any("otro encargo" in m.get("texto", "") for m in emitidos if m["tipo"] == "respuesta_chat")


def test_un_archivo_cortado_o_rechazado_no_se_da_por_hecho(tmp_path):
    for i, mala in enumerate(['<archivo nombre="b.txt">\nsin final', archivo("../b.txt")]):
        jarvis, _, _, emitidos = montar(tmp_path / str(i), ficha_de(), plan(2), archivo("a.txt"), mala)
        pedir(jarvis)
        assert escena(emitidos, "listo")["titulo"] == "Me he quedado a medias"


def test_lo_ya_aprobado_no_se_le_prohibe_al_agente(tmp_path):
    permisos = [{"que": "Publicar", "por_que": "x"}, {"que": "Comprar", "por_que": "y"}]
    jarvis, conexion, _, emitidos = montar(
        tmp_path, ficha_de(agentes=[DISENADOR], permisos=permisos), plan(1), archivo("a.txt"))
    pedir(jarvis)
    [bandeja] = [m for m in emitidos if m["tipo"] == "aprobaciones"]
    jarvis.atender({"tipo": "aprobar", "id": bandeja["items"][0]["id"], "si": True})
    jarvis.atender({"tipo": "respuesta", "a": "equipo", "opcion": "crear"})
    assert "- Comprar" in conexion.llamadas[-1][1] and "- Publicar" not in conexion.llamadas[-1][1]


def resultados(monkeypatch, *estados):
    """encierro.probar contesta estos estados, en orden; devuelve la lista de lo que se le pidió."""
    pedidos, cola = [], list(estados)

    def probar(carpeta, nombres, programa):
        pedidos.append((programa, sorted(nombres)))
        estado = cola.pop(0)
        return {"estado": estado, "motivo": f"motivo {estado}", "salida": f"salida {estado}", "bajado": ["rich-1.0"]}

    monkeypatch.setattr(encierro, "probar", probar)
    return pedidos


def probado(tmp_path, monkeypatch, estados, *respuestas, archivos=archivo("main.py")):
    pedidos = resultados(monkeypatch, *estados)
    jarvis, conexion, _, emitidos = montar(tmp_path, ficha_de(), plan(1), archivos, *respuestas)
    pedir(jarvis)
    assert all(map(cumple, emitidos))
    return escena(emitidos, "listo"), conexion.llamadas[3:], pedidos


def test_si_falla_se_corrige_y_se_vuelve_a_probar(tmp_path, monkeypatch):
    listo, correcciones, pedidos = probado(tmp_path, monkeypatch, ["falla", "funciona"], archivo("main.py", "bien"))
    [(_, texto, modelo)] = correcciones
    assert modelo == "claude-sonnet-5-5" and "salida falla" in texto and len(pedidos) == 2
    assert listo["titulo"] == "Tu encargo está listo"
    assert "Funciona" in listo["prueba"] and "rich-1.0" in listo["prueba"] and listo["salida"] == "salida funciona"


def test_dos_correcciones_como_mucho(tmp_path, monkeypatch):
    listo, correcciones, pedidos = probado(tmp_path, monkeypatch, ["falla"] * 3, *[archivo("main.py")] * 2)
    assert len(correcciones) == 2 and len(pedidos) == 3
    assert listo["titulo"] == "Me he quedado a medias" and listo["salida"] == "salida falla"


@pytest.mark.parametrize("estado", ["sigue", "sin_probar"])
def test_si_no_se_puede_probar_no_se_corrige(tmp_path, monkeypatch, estado):
    listo, correcciones, _ = probado(tmp_path, monkeypatch, [estado])
    assert not correcciones and f"motivo {estado}" in listo["prueba"]
    assert listo["titulo"] == "Tu encargo está listo"


def test_una_correccion_sin_archivos_no_es_un_fallo(tmp_path, monkeypatch):
    listo, correcciones, pedidos = probado(tmp_path, monkeypatch, ["falla"], "Necesita internet.")
    assert len(correcciones) == 1 and len(pedidos) == 1 and listo["titulo"] == "Tu encargo está listo"
    assert "No se puede comprobar solo" in listo["prueba"]


def test_sin_programa_ni_pagina_no_se_prueba(tmp_path, monkeypatch):
    listo, _, pedidos = probado(tmp_path, monkeypatch, [], archivos=archivo("notas.txt"))
    assert not pedidos and "prueba" not in listo and "salida" not in listo


def test_con_dos_programas_sin_main_no_se_elige(tmp_path, monkeypatch):
    listo, _, pedidos = probado(tmp_path, monkeypatch, [], archivos=archivo("a.py") + archivo("b.py"))
    assert not pedidos and "main.py" in listo["prueba"]
