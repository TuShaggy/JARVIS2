"""Pruebas de claves. Solo con claves falsas, creadas aquí en el momento, y en carpetas temporales."""
import ctypes
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import uuid

import pytest

import main
from cerebro import claves, tapar

REPO = Path(__file__).resolve().parent.parent
vaciar_de_verdad = claves.vaciar_portapapeles


@pytest.fixture(autouse=True)
def vaciados(monkeypatch):
    """Las pruebas no tocan el portapapeles del usuario: solo se apunta que se pidió vaciarlo."""
    llamadas = []
    monkeypatch.setattr(claves, "vaciar_portapapeles", lambda: llamadas.append(1) or True)
    return llamadas


def clave_falsa(inicio="sk-ant-"):
    return inicio + uuid.uuid4().hex


@pytest.fixture
def almacen(tmp_path):
    return claves.Almacen(tmp_path / "claves.json")


@pytest.fixture
def log(tmp_path):
    manejador = main.preparar_registro(tmp_path)
    yield tmp_path / "jarvis.log"
    logging.getLogger().removeHandler(manejador)
    manejador.close()


def test_se_guarda_cifrada_y_se_borra(almacen):
    clave = clave_falsa()
    almacen.guardar("anthropic", f"  {clave}\n")
    assert almacen.leer("anthropic") == clave
    assert clave.encode() not in almacen.ruta.read_bytes()
    almacen.guardar("anthropic", "")
    assert not almacen.hay("anthropic")
    assert almacen.leer("anthropic") == ""


def test_cada_clave_se_guarda_y_se_borra_por_separado(almacen, log):
    api = main.Api(almacen)
    uno, dos = clave_falsa(), f"con espacios \\ ñ y 'comillas\" {uuid.uuid4().hex}"
    assert api.guardar_clave("anthropic", uno) == "guardada"
    assert api.guardar_clave("proton", dos) == "guardada"
    assert dos.encode() not in almacen.ruta.read_bytes()
    assert almacen.leer("anthropic") == uno and almacen.leer("proton") == dos
    logging.getLogger("jarvis").error("%s %r %s", dos, dos, [dos])
    assert uuid_de(dos) not in log.read_text(encoding="utf-8")
    for forma in (dos, repr(dos), repr(f'"{dos}"'), repr(dos.encode()), json.dumps(dos)):
        assert uuid_de(dos) in forma and "comillas" not in tapar.tapar(forma)[0], forma
    assert api.guardar_clave("anthropic", "") == "falta"
    assert [(c["nombre"], c["estado"]) for c in api.lista_claves()] == [("anthropic", "falta"), ("proton", "guardada")]
    assert uuid_de(dos) not in str(api.lista_claves())


@pytest.mark.parametrize("primera, segunda", [("anthropic", "proton"), ("proton", "anthropic")])
def test_dos_claves_se_guardan_se_tapan_y_se_borran_por_separado(almacen, log, primera, segunda):
    # sin forma de clave: solo se tapan si se recuerda su valor exacto
    valores = {primera: clave_falsa("sinforma"), segunda: clave_falsa("sinforma")}
    registro = logging.getLogger("jarvis")

    def apuntar(nombre):
        registro.error("%s=<%s>", nombre, valores[nombre])
        return log.read_text(encoding="utf-8").splitlines()[-1]

    almacen.guardar(primera, valores[primera])
    assert not almacen.hay(segunda)
    assert apuntar(primera).endswith(f"{primera}=<{tapar.OCULTO}>")
    assert valores[segunda] in apuntar(segunda)  # aún sin guardar: guardar una no tapa la otra
    almacen.guardar(segunda, valores[segunda])
    assert apuntar(segunda).endswith(f"{segunda}=<{tapar.OCULTO}>")

    almacen.guardar(primera, "")
    assert not almacen.hay(primera)
    assert almacen.leer(segunda) == valores[segunda]
    for nombre in valores:  # borrada o no, sigue tapada hasta cerrar JARVIS
        assert apuntar(nombre).endswith(f"{nombre}=<{tapar.OCULTO}>")
    almacen.guardar(segunda, "")
    assert not almacen.hay(segunda)


def uuid_de(clave):
    return clave.split()[-1]


def test_el_archivo_real_esta_fuera_del_repositorio():
    assert not claves.Almacen().ruta.resolve().is_relative_to(REPO)


def test_rechaza_lo_que_no_es_una_clave_y_no_pisa_un_archivo_roto(almacen):
    for proveedor, texto in (("anthropic", "corta"), ("anthropic", "dos lineas\nde texto"), ("otro", clave_falsa())):
        with pytest.raises(ValueError):
            almacen.guardar(proveedor, texto)
    almacen.ruta.write_text("{roto", encoding="utf-8")
    with pytest.raises(ValueError):
        almacen.guardar("anthropic", clave_falsa())
    assert almacen.ruta.read_text(encoding="utf-8") == "{roto"


@pytest.mark.parametrize("inicio", ["sk-ant-", "sinforma"])
def test_ninguna_clave_guardada_aparece_en_el_registro(almacen, log, inicio):
    clave = clave_falsa(inicio)
    almacen.guardar("anthropic", clave)
    registro = logging.getLogger("pywebview")
    registro.error("la clave es %s", clave)
    try:
        raise RuntimeError(f"fallo con {clave}")
    except RuntimeError:
        registro.exception("traza")
    texto = log.read_text(encoding="utf-8")
    assert clave not in texto
    assert tapar.OCULTO in texto and "RuntimeError" in texto


def test_el_hud_nunca_recibe_la_clave(almacen, log):
    api = main.Api(almacen)
    # pywebview expone al HUD todo lo que no empiece por «_»
    assert {n for n in dir(api) if not n.startswith("_")} == {"lista_claves", "guardar_clave", "conexion", "elegir_proveedor", "enviar",
                                                              "comprobar_conexion", "minimizar", "alternar_maximizar", "cerrar",
                                                              "restaurar_bajo_raton", "mover"}
    clave = clave_falsa()
    assert api.guardar_clave("anthropic", clave) == "guardada"
    assert clave not in str(api.lista_claves())
    assert api.guardar_clave("otro", clave) == "error"
    assert clave not in log.read_text(encoding="utf-8")


def test_al_guardar_se_pide_vaciar_el_portapapeles(almacen, vaciados):
    api = main.Api(almacen)
    api.guardar_clave("anthropic", clave_falsa())
    api.guardar_clave("anthropic", "")  # borrar no lo toca
    assert len(vaciados) == 1


@pytest.mark.skipif(not os.environ.get("PROBAR_PORTAPAPELES"), reason="borra lo que tengas copiado")
def test_el_portapapeles_se_vacia_de_verdad():
    user32 = ctypes.windll.user32
    subprocess.run("clip", input="texto de prueba", text=True, check=True)
    assert user32.CountClipboardFormats() > 0
    assert vaciar_de_verdad()
    assert user32.CountClipboardFormats() == 0


def test_el_hud_pide_la_clave_oculta():
    assert '<input type="password" autocomplete="off"' in main.HUD.read_text(encoding="utf-8")


LIB = REPO / "hud" / "lib"


def hashes_de_lib():
    """SHA-256 apuntados en hud/lib/LEEME.md. Límite: quien cambie LEEME.md puede eximir un archivo de hud/lib,
    así que ese archivo se revisa siempre en el diff."""
    filas = re.findall(r"^\| `([^`]+)` \|[^|\n]*\| `([0-9a-f]{64})` \|$",
                       (LIB / "LEEME.md").read_text(encoding="utf-8"), re.MULTILINE)
    return {LIB / nombre: sha for nombre, sha in filas}


def intacta(ruta, hashes):
    """Solo una librería copiada tal cual (mismo SHA-256 que el apuntado) se salta el escáner de claves."""
    return ruta in hashes and hashlib.sha256(ruta.read_bytes()).hexdigest() == hashes[ruta]


def test_hud_lib_es_la_copia_oficial_sin_tocar(tmp_path):
    hashes = hashes_de_lib()
    archivos = {ruta for ruta in LIB.iterdir() if ruta.name != "LEEME.md"}
    assert archivos == set(hashes)  # nada sin apuntar en hud/lib
    assert all(intacta(ruta, hashes) for ruta in archivos)
    tocada = tmp_path / "three.min.js"
    tocada.write_bytes((LIB / "three.min.js").read_bytes() + b"\n")
    assert not intacta(tocada, {tocada: hashes[LIB / "three.min.js"]})  # un byte de más y se vuelve a revisar


def test_ningun_archivo_del_repositorio_tiene_pinta_de_clave():
    lista = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                           cwd=REPO, capture_output=True, check=True).stdout.decode("utf-8")
    hashes = hashes_de_lib()
    culpables = []
    for nombre in filter(None, lista.split("\0")):
        ruta = REPO / nombre
        if intacta(ruta, hashes):
            continue  # librería oficial sin tocar: su línea minificada da falsos positivos
        try:
            texto = ruta.read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue  # fuentes y otros binarios, o archivos borrados sin confirmar
        for numero, linea in enumerate(texto.splitlines(), 1):
            if tapar.tapar(linea)[1]:
                culpables.append(f"{nombre}:{numero}")  # nunca la línea: podría ser la clave
    assert not culpables
