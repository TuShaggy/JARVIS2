"""Pruebas de precios.json y del cálculo del coste estimado."""
import json

import pytest

from cerebro import precios


def test_el_archivo_es_valido_y_cada_tamano_tiene_precio():
    datos = json.loads(precios.PRECIOS.read_text(encoding="utf-8"))
    assert datos["fuente"].startswith("https://") and datos["eur_por_usd"] > 0
    assert set(datos["tamanos"]) == set(precios.TAMANOS)
    for tamano in precios.TAMANOS:
        assert precios.estimar(tamano)["eur"] > 0


def test_el_coste_sale_de_los_precios():
    # medio: Opus 15k/6k a 4/20 = 0,18 $ y Sonnet 150k/50k a 2/10 = 0,80 $, por 0,92
    coste = precios.estimar("medio")
    assert coste == {"eur": 0.91, "tokens": 221000, "partes": [
        {"modelo": "opus", "para": "planifica", "eur": 0.17}, {"modelo": "sonnet", "para": "construye", "eur": 0.74}]}


def test_mas_grande_cuesta_mas():
    assert precios.estimar("pequeno")["eur"] < precios.estimar("medio")["eur"] < precios.estimar("grande")["eur"]


@pytest.mark.parametrize("raro", ["enorme", "", None, 3])
def test_un_tamano_raro_no_se_inventa(raro):
    with pytest.raises(ValueError):
        precios.estimar(raro)
