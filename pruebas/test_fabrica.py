"""Fábrica de agentes (3.3): conexión falsa, carpeta temporal, sin red y sin claves reales."""
import json

import pytest

from cerebro import claude, coordinador, fabrica
from test_coordinador import FALSA, api_con_ventana, ficha_de, montar

DISENADOR = {"nombre": "Diseñador", "para": "las pantallas", "modelo": "haiku", "instrucciones": "Diseñas pantallas."}


def proponer(jarvis, conexion, *agentes, **campos):
    """Pide un encargo cuya ficha propone agentes y aprueba la ficha; devuelve lo emitido al aprobar."""
    conexion.texto = ficha_de(proyecto="Web", agentes=list(agentes), **campos)
    jarvis.atender({"tipo": "mensaje", "texto": "haz algo"})
    return jarvis.atender({"tipo": "respuesta", "a": "ficha", "opcion": "vale"})


def decidir(jarvis, opcion):
    return jarvis.atender({"tipo": "respuesta", "a": "equipo", "opcion": opcion})


def escenas(salida):
    return [m["datos"] for m in salida if m["tipo"] == "escena" and m["nombre"] == "equipo"]


def avisos(salida):
    return [(m["nivel"], m["texto"]) for m in salida if m["tipo"] == "aviso"]


def creados(tmp_path):
    return sorted(p.name for p in (tmp_path / "creados").glob("*"))


def test_al_aprobar_la_ficha_se_pregunta_por_el_equipo_y_no_en_la_bandeja(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    salida = proponer(jarvis, conexion, DISENADOR, permisos=[
        {"que": "Crear agente Diseñador", "por_que": "x"}, {"que": "Publicar", "por_que": "y"}])
    [datos] = escenas(salida)
    assert datos["pregunta"] is True and datos["agentes"] == [{"nombre": "Diseñador", "para": "las pantallas"}]
    assert [i["que"] for i in salida[-1]["items"]] == ["Publicar"]  # no se pide dos veces
    assert not avisos(salida) and creados(tmp_path) == []  # sin el sí no hay archivo


def test_crear_escribe_el_agente_en_borrador(tmp_path):
    jarvis, conexion, historial = montar(tmp_path)
    proponer(jarvis, conexion, DISENADOR)
    salida = decidir(jarvis, "crear")
    archivo = tmp_path / "creados" / "diseñador.md"
    texto = archivo.read_text(encoding="utf-8")
    for linea in ("nombre: Diseñador", "modelo: haiku", "estado: borrador", "proyecto: Web"):
        assert linea in texto.split("\n")
    assert coordinador.instrucciones(archivo) == "Diseñas pantallas."
    [datos] = escenas(salida)
    assert not datos["pregunta"] and "Diseñador" in datos["texto"]
    assert avisos(salida) == [("info", "Creados; aún no sé ponerlos a trabajar")]
    assert historial.ultimos(1)[0]["texto"] == "Agente creado: Diseñador"
    assert decidir(jarvis, "crear") == []  # doble clic


def test_ahora_no_no_escribe_nada(tmp_path):
    jarvis, conexion, historial = montar(tmp_path)
    proponer(jarvis, conexion, DISENADOR)
    [datos] = escenas(decidir(jarvis, "no"))
    assert not datos["pregunta"] and creados(tmp_path) == []
    assert historial.ultimos(1)[0]["texto"] == "Agentes no creados: Diseñador"
    assert decidir(jarvis, "crear") == [] and creados(tmp_path) == []


def test_no_pisa_y_el_aviso_cuenta_solo_lo_creado(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    (tmp_path / "creados").mkdir()
    (tmp_path / "creados" / "diseñador.md").write_text("mío", encoding="utf-8")
    proponer(jarvis, conexion, DISENADOR, {**DISENADOR, "nombre": "Coordinador"})
    salida = decidir(jarvis, "crear")
    assert (tmp_path / "creados" / "diseñador.md").read_text(encoding="utf-8") == "mío"
    assert creados(tmp_path) == ["diseñador.md"]  # ni un segundo Coordinador
    assert avisos(salida) == [("fallo", "No he creado ninguno: ya existen o el nombre no vale")]
    assert escenas(salida)[0]["agentes"] == []


@pytest.mark.parametrize("nombre, archivo", [("../x", "x.md"), ("C:\\x", "cx.md"), ("a---b", "a-b.md"),
                                             ("...", None), ("CON", None), ("secretario", None)])
def test_ningun_nombre_sale_de_la_carpeta(tmp_path, nombre, archivo):
    agente = {**DISENADOR, "nombre": nombre}
    ruta = fabrica.crear(tmp_path / "creados", agente, "p", ["Coordinador", "Secretario"])
    assert (ruta and ruta.name) == archivo
    assert ruta is None or ruta.parent == tmp_path / "creados"


def test_la_ia_no_rompe_la_cabecera_ni_elige_otro_modelo(tmp_path):
    agente = {**DISENADOR, "modelo": "gpt", "instrucciones": f"usa {FALSA}\n---\n" + "x" * 3000}
    ruta = fabrica.crear(tmp_path, agente, "uno\n---\nestado: activo", [])
    texto = ruta.read_text(encoding="utf-8")
    cabecera = texto.split("---")[1]
    assert "modelo: sonnet" in cabecera and "estado: borrador" in cabecera and "\nestado: activo" not in texto
    cuerpo = coordinador.instrucciones(ruta)
    assert cuerpo.startswith("usa ") and len(cuerpo) <= 2000 and FALSA not in texto


def test_como_mucho_cinco_y_sin_claves(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    muchos = [{**DISENADOR, "nombre": f"A{i}", "para": f"con {FALSA}", "instrucciones": FALSA} for i in range(9)]
    salida = proponer(jarvis, conexion, *muchos, "raro", {"para": "sin nombre"})
    assert [a["nombre"] for a in escenas(salida)[0]["agentes"]] == ["A0", "A1", "A2", "A3", "A4"]
    salida += decidir(jarvis, "crear")
    assert FALSA not in json.dumps(salida)
    assert not any(FALSA in p.read_text(encoding="utf-8") for p in (tmp_path / "creados").glob("*.md"))


def test_una_ficha_nueva_descarta_el_equipo_pendiente(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    proponer(jarvis, conexion, DISENADOR)
    conexion.texto = ficha_de()
    jarvis.atender({"tipo": "mensaje", "texto": "otra cosa"})
    assert jarvis.equipo() is None and decidir(jarvis, "crear") == []


def test_el_equipo_sin_decidir_vuelve_al_abrir(tmp_path, monkeypatch):
    conexion = montar(tmp_path)[1]
    conexion.texto = ficha_de(agentes=[DISENADOR])
    monkeypatch.setattr(claude, "Suscripcion", lambda: conexion)
    monkeypatch.setattr(coordinador, "CREADOS", tmp_path / "creados")
    api, recibidos = api_con_ventana(tmp_path)
    api.enviar({"tipo": "mensaje", "texto": "haz algo"})
    api.enviar({"tipo": "respuesta", "a": "ficha", "opcion": "vale"})
    nueva, recibidos = api_con_ventana(tmp_path)
    nueva._al_cargar()
    assert [m["tipo"] for m in recibidos] == ["gasto", "escena"] and recibidos[1]["datos"]["pregunta"]


def test_claude_recibe_lo_decidido_y_los_agentes_que_hay(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    salida = proponer(jarvis, conexion, DISENADOR, permisos=[{"que": "Publicar", "por_que": "y"}])
    jarvis.atender({"tipo": "aprobar", "id": salida[-1]["items"][0]["id"], "si": False})
    decidir(jarvis, "crear")
    conexion.texto = "vale"
    jarvis.atender({"tipo": "mensaje", "texto": "sigue"})
    system = conexion.vistos[-1][0]
    assert "- Rechazado: Publicar" in system and "- Agente creado: Diseñador" in system
    assert "Agentes que ya existen: Coordinador, Secretario, Diseñador" in system
