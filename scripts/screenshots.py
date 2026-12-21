"""Genera las capturas de docs/img/ con los datos de ejemplo (sin ventana).

    python scripts/screenshots.py
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from parksmart.models import Category  # noqa: E402
from parksmart.ui.app import App  # noqa: E402

app = App(offline=True)
out = ROOT / "docs" / "img"
out.mkdir(parents=True, exist_ok=True)

for screen in App.SCREENS:
    app.current = screen
    if screen == "mapa":
        app.query = "calle Larios"
        app.search("calle Larios", blocking=True)
        app.selected = app.recs[0].feature if app.recs else None
    app.draw()
    pygame.image.save(app.screen, str(out / f"{screen}.png"))
    print("ok", screen)

app.current = "mapa"
app.hidden = {c for c in Category if not c.can_park}
app.draw()
pygame.image.save(app.screen, str(out / "mapa_filtrado.png"))
pygame.quit()
