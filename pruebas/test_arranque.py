import re

import main


def test_main_encuentra_el_hud():
    assert main.HUD.is_file()
    assert "J.A.R.V.I.S." in main.HUD.read_text(encoding="utf-8")


def test_hud_sin_internet_y_con_sus_fuentes():
    hud = main.HUD.parent
    for archivo in hud.rglob("*"):
        if archivo.suffix in {".html", ".css", ".js"}:
            texto = archivo.read_text(encoding="utf-8")
            assert not re.search(r"""(https?:|wss?:|["'(]\s*)//""", texto), archivo
    fuentes = re.findall(r'url\("(fuentes/[^"]+)"\)', main.HUD.read_text(encoding="utf-8"))
    assert fuentes
    for ruta in fuentes:
        assert (hud / ruta).is_file(), ruta


def test_cerebro_se_importa():
    import cerebro  # noqa: F401
