"""Arranque de JARVIS 2: abre la ventana de escritorio con el HUD."""
from pathlib import Path

import webview

HUD = Path(__file__).parent / "hud" / "index.html"


def main():
    webview.create_window(
        "J.A.R.V.I.S.", HUD.as_uri(),
        width=1280, height=800, min_size=(900, 600),
        background_color="#04070D",  # evita el destello blanco al abrir
    )
    webview.start()


if __name__ == "__main__":
    main()
