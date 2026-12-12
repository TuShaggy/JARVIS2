"""Coste estimado y real de un encargo si fuera por API, a partir de precios.json. Lo calcula el código: la IA solo elige el tamaño."""
import json
from pathlib import Path

PRECIOS = Path(__file__).parent / "precios.json"
TAMANOS = ("pequeno", "medio", "grande")


def estimar(tamano, ruta=PRECIOS):
    """{'eur', 'tokens', 'partes': [{'modelo', 'para', 'eur'}]}. Tamaño desconocido: ValueError."""
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    if not isinstance(tamano, str) or tamano not in datos["tamanos"]:
        raise ValueError(f"Tamaño desconocido: {tamano!r}")
    partes, tokens = [], 0
    for modelo, uso in datos["tamanos"][tamano].items():
        precio = datos["usd_por_millon_de_tokens"][modelo]
        usd = sum(uso[c] * precio[c] for c in ("entrada", "salida")) / 1_000_000
        partes.append({"modelo": modelo, "para": datos["para"].get(modelo, ""), "eur": round(usd * datos["eur_por_usd"], 2)})
        tokens += uso["entrada"] + uso["salida"]
    return {"eur": round(sum(p["eur"] for p in partes), 2), "tokens": tokens, "partes": partes}


def real(gastos, ruta=PRECIOS):
    """{'eur', 'tokens'} de [(modelo, usage)]. La caché leída vale 0,1× la entrada y la escrita 1,25× (aproximado)."""
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    usd, tokens = 0, 0
    for modelo, uso in gastos:
        precio = datos["usd_por_millon_de_tokens"][modelo]
        usd += (uso.get("input_tokens", 0) + 0.1 * uso.get("cache_read_input_tokens", 0)
                + 1.25 * uso.get("cache_creation_input_tokens", 0)) * precio["entrada"]
        usd += uso.get("output_tokens", 0) * precio["salida"]
        tokens += sum(uso.values())
    return {"eur": round(usd / 1_000_000 * datos["eur_por_usd"], 2), "tokens": tokens}
