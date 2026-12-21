"""Modelos de datos de ParkSmart Málaga."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Category(str, Enum):
    """Tipos de zona que distingue la aplicación (cada uno con su color en el mapa)."""

    FREE = "gratuito"            # aparcamiento libre en la calle
    PAID_STREET = "pago_calle"   # zona azul / SARE
    GARAGE = "parking"           # parking público o privado de pago
    NO_PARKING = "prohibido"     # vados, garajes, carga y descarga, líneas amarillas
    TIME_RESTRICTED = "horario"  # restricción horaria (p. ej. carga y descarga de 8 a 14)
    UNVERIFIED = "sin_verificar" # no hay datos suficientes para afirmarlo
    PMR = "pmr"                  # plaza reservada a personas con movilidad reducida

    @property
    def label(self) -> str:
        return {
            Category.FREE: "Aparcamiento gratuito",
            Category.PAID_STREET: "Zona azul / SARE",
            Category.GARAGE: "Parking de pago",
            Category.NO_PARKING: "Prohibido aparcar",
            Category.TIME_RESTRICTED: "Restricción horaria",
            Category.UNVERIFIED: "Zona sin verificar",
            Category.PMR: "Plaza movilidad reducida",
        }[self]

    @property
    def can_park(self) -> bool:
        return self in (Category.FREE, Category.PAID_STREET, Category.GARAGE)


@dataclass
class Feature:
    """Un elemento del mapa: un tramo de calle, un parking o un acceso."""

    id: str
    category: Category
    coords: list[tuple[float, float]]  # [(lat, lon), ...]; un solo punto = elemento puntual
    name: str = ""
    capacity: int | None = None
    free_spaces: int | None = None
    price_eur_h: float | None = None
    reason: str = ""          # por qué se ha clasificado así (vado, carga y descarga...)
    source: str = "osm"
    tags: dict = field(default_factory=dict)

    @property
    def center(self) -> tuple[float, float]:
        lats = [c[0] for c in self.coords]
        lons = [c[1] for c in self.coords]
        return sum(lats) / len(lats), sum(lons) / len(lons)

    @property
    def is_point(self) -> bool:
        return len(self.coords) == 1

    @property
    def occupancy(self) -> float | None:
        """Ocupación de 0 a 1 si se conocen plazas totales y libres."""
        if self.capacity and self.free_spaces is not None:
            return max(0.0, min(1.0, 1 - self.free_spaces / self.capacity))
        return None
