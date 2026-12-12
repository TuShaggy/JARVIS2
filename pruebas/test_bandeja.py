"""Bandeja de aprobaciones por proyecto: conexión falsa, sin red y sin claves reales."""
import json

from cerebro import claude
from test_coordinador import FALSA, api_con_ventana, ficha_de, montar


def permisos(*que):
    return [{"que": q, "por_que": f"para {q}"} for q in que]


def encargo(jarvis, conexion, proyecto, *que):
    """Pide un encargo y aprueba su ficha; devuelve lo emitido al aprobar."""
    conexion.texto = ficha_de(proyecto=proyecto, permisos=permisos(*que))
    jarvis.atender({"tipo": "mensaje", "texto": "haz algo"})
    return jarvis.atender({"tipo": "respuesta", "a": "ficha", "opcion": "vale"})


def bandejas(salida):
    return [(m["proyecto"], [i["que"] for i in m["items"]]) for m in salida if m["tipo"] == "aprobaciones"]


def test_al_aprobar_la_ficha_salen_sus_permisos_una_sola_vez(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    salida = encargo(jarvis, conexion, "Web", "Publicar", "Comprar dominio")
    assert bandejas(salida) == [("Web", ["Publicar", "Comprar dominio"])]
    items = salida[-1]["items"]
    assert len({i["id"] for i in items}) == 2 and all(i["coste"] is None for i in items)
    assert bandejas(jarvis.atender({"tipo": "respuesta", "a": "ficha", "opcion": "vale"})) == []  # doble clic


def test_la_ficha_sin_permisos_no_abre_la_bandeja(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    assert bandejas(encargo(jarvis, conexion, "Web")) == []
    assert not (tmp_path / "bandeja.json").exists()


def test_permisos_raros_de_la_ia_se_descartan(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    conexion.texto = ficha_de(proyecto=7, permisos=["x", {"que": 3}, {"por_que": "y"}, {"que": "Borrar"}])
    escena = jarvis.atender({"tipo": "mensaje", "texto": "haz algo"})[1]
    assert set(escena["datos"]) == {"entendido", "coste"}  # ni proyecto ni permisos van en la ficha
    salida = jarvis.atender({"tipo": "respuesta", "a": "ficha", "opcion": "vale"})
    assert bandejas(salida) == [("Ordenar tus fotos", ["Borrar"])]


def test_decidir_guarda_y_pasa_al_siguiente_proyecto(tmp_path):
    jarvis, conexion, historial = montar(tmp_path)
    uno, dos = [i["id"] for i in encargo(jarvis, conexion, "Web", "Publicar", "Comprar")[-1]["items"]]
    assert bandejas(encargo(jarvis, conexion, "Fotos", "Borrar")) == [("Web", ["Publicar", "Comprar"])]  # el más antiguo
    assert bandejas(jarvis.atender({"tipo": "aprobar", "id": uno, "si": True})) == []
    assert jarvis.atender({"tipo": "aprobar", "id": uno, "si": False}) == []  # ya decidido
    assert jarvis.atender({"tipo": "aprobar", "id": "no-existe", "si": True}) == []
    salida = jarvis.atender({"tipo": "aprobar", "id": dos, "si": False})
    assert bandejas(salida) == [("Fotos", ["Borrar"])] and salida[0]["tipo"] == "registro"
    guardado = json.loads((tmp_path / "bandeja.json").read_text(encoding="utf-8"))
    assert [i["si"] for p in guardado for i in p["items"]] == [True, False, None]
    assert historial.ultimos(1)[0]["texto"] == "Rechazado: Comprar"


def test_un_si_que_no_es_booleano_no_aprueba(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    uno = encargo(jarvis, conexion, "Web", "Publicar")[-1]["items"][0]["id"]
    [aviso] = jarvis.atender({"tipo": "aprobar", "id": uno, "si": "no"})
    assert aviso["tipo"] == "aviso"
    assert jarvis.aprobaciones()["items"][0]["id"] == uno


def test_lo_pendiente_vuelve_al_abrir(tmp_path, monkeypatch):
    conexion = montar(tmp_path)[1]
    conexion.texto = ficha_de(proyecto="Web", permisos=permisos("Publicar"))
    monkeypatch.setattr(claude, "Suscripcion", lambda: conexion)
    api, _ = api_con_ventana(tmp_path)
    api.enviar({"tipo": "mensaje", "texto": "haz algo"})
    api.enviar({"tipo": "respuesta", "a": "ficha", "opcion": "vale"})
    nueva, recibidos = api_con_ventana(tmp_path)
    nueva._al_cargar()
    assert [m["tipo"] for m in recibidos] == ["gasto", "aprobaciones"] and bandejas(recibidos) == [("Web", ["Publicar"])]


def test_la_ficha_sin_aprobar_vuelve_al_abrir(tmp_path, monkeypatch):
    conexion = montar(tmp_path)[1]
    conexion.texto = ficha_de(proyecto="Web", permisos=permisos("Publicar"))
    monkeypatch.setattr(claude, "Suscripcion", lambda: conexion)
    api, recibidos = api_con_ventana(tmp_path)
    api.enviar({"tipo": "mensaje", "texto": "haz algo"})
    ficha = next(m for m in recibidos if m["tipo"] == "escena")

    nueva, recibidos = api_con_ventana(tmp_path)
    nueva._al_cargar()
    assert recibidos[1:] == [ficha]
    nueva.enviar({"tipo": "respuesta", "a": "ficha", "opcion": "vale"})
    assert bandejas(recibidos) == [("Web", ["Publicar"])]

    otra, recibidos = api_con_ventana(tmp_path)
    otra._al_cargar()
    assert [m["tipo"] for m in recibidos] == ["gasto", "aprobaciones"]  # aprobada: la ficha ya no vuelve


def test_una_ficha_nueva_sustituye_a_la_guardada(tmp_path):
    jarvis, conexion, _ = montar(tmp_path)
    for entendido in ("una", "otra"):
        conexion.texto = ficha_de(entendido=entendido)
        jarvis.atender({"tipo": "mensaje", "texto": "haz algo"})
    conexion.texto = "charla"
    jarvis.atender({"tipo": "mensaje", "texto": "qué tal"})
    assert jarvis.ficha()["datos"]["entendido"] == "otra"


def test_ninguna_clave_llega_a_la_bandeja(tmp_path):
    jarvis, conexion, historial = montar(tmp_path)
    conexion.texto = ficha_de(supuesto=FALSA, proyecto=f"Web {FALSA}", permisos=permisos(f"Publicar con {FALSA}"))
    salida = jarvis.atender({"tipo": "mensaje", "texto": "haz algo"})
    assert FALSA not in (tmp_path / "ficha.json").read_text(encoding="utf-8")
    salida += jarvis.atender({"tipo": "respuesta", "a": "ficha", "opcion": "vale"})
    salida += jarvis.atender({"tipo": "aprobar", "id": salida[-1]["items"][0]["id"], "si": True})
    assert FALSA not in json.dumps(salida)
    for archivo in (tmp_path / "bandeja.json", historial.ruta):
        assert FALSA not in archivo.read_text(encoding="utf-8")
