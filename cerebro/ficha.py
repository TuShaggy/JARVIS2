"""Lee el bloque <ficha> de la respuesta de Claude: los datos de la ficha, los permisos y los agentes propuestos."""
import json
import re

from . import fabrica, precios, tapar

TOPE_AGENTES = 5
FICHA = re.compile(r"<ficha>(.*?)</ficha>", re.S)
CAMPOS_FICHA = ("entendido", "supuesto", "ideas", "no_hare")


def leer(texto):
    """Si la respuesta trae un bloque <ficha>{json}</ficha> válido, (`datos` de la escena ficha, {proyecto, permisos, agentes});
    si no, (None, None): es charla.
    Los textos van tal cual: el HUD los pinta con textContent. El coste lo calcula precios.py, no la IA."""
    encontrada = FICHA.search(texto)
    try:
        crudo = json.loads(encontrada.group(1)) if encontrada else None
    except ValueError:
        return None, None
    if not isinstance(crudo, dict):
        return None, None
    datos = {c: _texto(crudo.get(c)) for c in CAMPOS_FICHA if _texto(crudo.get(c))}
    if not datos:
        return None, None
    try:
        datos["coste"] = precios.estimar(crudo.get("tamano"))
    except ValueError:
        pass  # sin tamaño válido el HUD no pinta el bloque de coste
    lista = crudo.get("permisos") if isinstance(crudo.get("permisos"), list) else []
    permisos = [(_texto(p.get("que")), _texto(p.get("por_que"))) for p in lista if isinstance(p, dict)]
    proyecto = _texto(crudo.get("proyecto")) or datos.get("entendido", "Encargo")
    agentes = _agentes(crudo.get("agentes"))
    if agentes:  # el sí del equipo ya es el permiso para crearlos: no se pide también en la bandeja
        permisos = [p for p in permisos if not re.match(r"crear (\w+ )?agentes?\b", p[0], re.I)]
    return datos, {"proyecto": proyecto[:60], "permisos": [p for p in permisos if p[0]], "agentes": agentes}


def _agentes(lista):
    """Los agentes propuestos, con el nombre ya limpio: lo que se enseña es lo que se crea."""
    agentes = []
    for crudo in lista if isinstance(lista, list) else []:
        nombre = fabrica.limpiar(crudo.get("nombre")) if isinstance(crudo, dict) else ""
        if nombre:
            agentes.append({"nombre": nombre, **{c: _texto(crudo.get(c)) for c in ("para", "modelo", "instrucciones")}})
    return agentes[:TOPE_AGENTES]


def _texto(valor):
    return tapar.tapar(valor.strip())[0] if isinstance(valor, str) else ""
