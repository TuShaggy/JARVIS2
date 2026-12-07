import main


def test_main_encuentra_el_hud():
    assert main.HUD.is_file()
    assert "J.A.R.V.I.S." in main.HUD.read_text(encoding="utf-8")


def test_cerebro_se_importa():
    import cerebro  # noqa: F401
