"""Punto de entrada: ``python -m parksmart``.

Ejemplos::

    python -m parksmart                       # abre la app (datos reales si hay Internet)
    python -m parksmart --offline             # abre la app con los datos de ejemplo
    python -m parksmart --buscar "calle Larios" --sin-ventana
    python -m parksmart --foto calle.jpg      # analiza una foto con OpenCV
"""
from __future__ import annotations

import argparse
import logging
import sys

from . import __version__


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="parksmart", description="Asistente de aparcamiento para Málaga")
    p.add_argument("--offline", action="store_true", help="usar solo los datos de ejemplo")
    p.add_argument("--buscar", metavar="LUGAR", help="calle o barrio de destino")
    p.add_argument("--sin-ventana", action="store_true", help="mostrar resultados en la terminal")
    p.add_argument("--foto", metavar="IMAGEN", help="analizar una foto de la calle (experimental)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")

    if args.foto:
        from .vision import analyze_file
        result = analyze_file(args.foto)
        print(result.summary())
        for d in result.detections:
            print(f"  - {d.kind}: {d.confidence:.0%} en {d.box}")
        return 0

    if args.sin_ventana:
        from .data_sources import load_area
        from .geocode import geocode
        from .scoring import recommend

        found = geocode(args.buscar or "centro", offline=args.offline)
        if not found:
            print(f"No encuentro «{args.buscar}» en Málaga", file=sys.stderr)
            return 1
        lat, lon, name = found
        area = load_area(lat, lon, offline=args.offline)
        print(f"Destino: {name} ({lat:.5f}, {lon:.5f}) · datos: {area.origin}\n")
        for i, r in enumerate(recommend(area.features, lat, lon), 1):
            price = "gratis" if r.price_eur_h == 0 else f"~{r.price_eur_h:.2f} €/h"
            label = r.feature.name or r.feature.category.label
            print(f"{i}. {label:<34} {r.distance_m:>5.0f} m  {r.walk_min:>3.0f} min  {price}")
        return 0

    from .ui.app import App
    App(offline=args.offline, start=args.buscar).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
