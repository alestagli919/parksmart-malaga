"""Interfaz gráfica con Pygame.

Pantallas:

* **Inicio**: resumen en directo (plazas libres en Málaga) y menú principal.
* **Mapa**: buscador de calles, mapa coloreado, filtros de la leyenda y las
  mejores opciones para aparcar cerca del destino.
* **Parkings**: tabla de parkings municipales con plazas libres en directo,
  ordenable y filtrable.
* **Estadísticas**: indicadores calculados con NumPy y gráficos de ocupación.
"""
from __future__ import annotations

import math
import threading

import numpy as np
import pandas as pd
import pygame

from .. import config
from ..data_sources import Area, load_area
from ..geocode import geocode
from ..malaga_open_data import hourly_profile, load_history, occupancy_stats
from ..models import Category, Feature
from ..scoring import Recommendation, haversine_m, recommend

# ----------------------------------------------------------------------- estilo
W, H = 1180, 760
TOP = 64
PANEL_W = 340
MAP_RECT = pygame.Rect(0, TOP, W - PANEL_W, H - TOP)

BG = (16, 20, 28)
CARD = (30, 36, 48)
CARD_HI = (44, 54, 76)
MAP_BG = (26, 31, 42)
STREET = (56, 64, 80)
TEXT = (234, 238, 244)
MUTED = (148, 156, 170)
ACCENT = (64, 132, 255)

COLORS = {
    Category.FREE: (46, 204, 113),
    Category.PAID_STREET: (52, 152, 219),
    Category.GARAGE: (155, 89, 182),
    Category.NO_PARKING: (231, 76, 60),
    Category.TIME_RESTRICTED: (243, 156, 18),
    Category.UNVERIFIED: (149, 165, 166),
    Category.PMR: (0, 188, 212),
}


def occ_color(occ: float | None) -> tuple[int, int, int]:
    """Verde -> naranja -> rojo según la ocupación."""
    if occ is None or (isinstance(occ, float) and math.isnan(occ)):
        return MUTED
    if occ < 0.6:
        return (46, 204, 113)
    if occ < 0.9:
        return (243, 156, 18)
    return (231, 76, 60)


class Projection:
    """Proyección equirrectangular local: suficiente a escala de barrio."""

    def __init__(self, lat: float, lon: float, m_per_px: float = 1.2):
        self.lat, self.lon, self.mpp = lat, lon, m_per_px

    def to_screen(self, lat: float, lon: float) -> tuple[int, int]:
        dx = (lon - self.lon) * 111_320 * math.cos(math.radians(self.lat))
        dy = (lat - self.lat) * 110_540
        return (int(MAP_RECT.centerx + dx / self.mpp), int(MAP_RECT.centery - dy / self.mpp))

    def pan(self, dx_px: int, dy_px: int) -> None:
        self.lat += dy_px * self.mpp / 110_540
        self.lon -= dx_px * self.mpp / (111_320 * math.cos(math.radians(self.lat)))


class Button:
    def __init__(self, rect, label, action, primary=False):
        self.rect, self.label, self.action, self.primary = pygame.Rect(rect), label, action, primary


class App:
    SCREENS = ("inicio", "mapa", "parkings", "estadisticas")

    def __init__(self, offline: bool = False, start: str | None = None, screen: str = "inicio"):
        pygame.init()
        pygame.display.set_caption(config.APP_NAME)
        self.screen = pygame.display.set_mode((W, H))
        self.clock = pygame.time.Clock()
        f = "dejavusans,arial"
        self.font = pygame.font.SysFont(f, 15)
        self.small = pygame.font.SysFont(f, 13)
        self.big = pygame.font.SysFont(f, 20, bold=True)
        self.huge = pygame.font.SysFont(f, 44, bold=True)

        self.offline = offline
        self.current = screen
        self.proj = Projection(*config.MALAGA_CENTER)
        self.target = config.MALAGA_CENTER
        self.target_name = "Centro"
        self.area = Area([], [], pd.DataFrame(), "")
        self.recs: list[Recommendation] = []
        self.selected: Feature | None = None
        self.hidden: set[Category] = set()
        self.query = start or ""
        self.status = "Cargando datos..."
        self.loading = False
        self.dragging = False
        self.sort_by = "libres"
        self.only_pmr = False
        self.only_free_spaces = False
        self.table_scroll = 0
        self.click_targets: list[tuple[pygame.Rect, callable]] = []

        self.search(self.query or "centro", blocking=True)

    # ------------------------------------------------------------------ datos
    def search(self, text: str, blocking: bool = False) -> None:
        if self.loading:
            return
        self.loading = True
        self.status = f"Buscando «{text}»..."
        if blocking:
            self._search_worker(text)
        else:
            threading.Thread(target=self._search_worker, args=(text,), daemon=True).start()

    def _search_worker(self, text: str) -> None:
        found = geocode(text, offline=self.offline)
        if not found:
            self.status, self.loading = f"No encuentro «{text}» en Málaga", False
            return
        lat, lon, name = found
        self.area = load_area(lat, lon, offline=self.offline)
        self.target, self.target_name = (lat, lon), name
        self.proj = Projection(lat, lon, self.proj.mpp)
        self.recs = recommend(self.area.features, lat, lon)
        self.selected = None
        ok = sum(f.category.can_park for f in self.area.features)
        self.status = f"{name}: {ok} sitios donde aparcar · {self.area.origin}"
        self.loading = False

    # ---------------------------------------------------------------- helpers
    def text(self, s, pos, font=None, color=TEXT, center=False):
        surf = (font or self.font).render(str(s), True, color)
        rect = surf.get_rect(center=pos) if center else surf.get_rect(topleft=pos)
        self.screen.blit(surf, rect)
        return rect

    def card(self, rect, color=CARD, radius=10):
        pygame.draw.rect(self.screen, color, rect, border_radius=radius)

    def button(self, rect, label, action, primary=False, active=False):
        rect = pygame.Rect(rect)
        hover = rect.collidepoint(pygame.mouse.get_pos())
        color = ACCENT if primary or active else (CARD_HI if hover else CARD)
        self.card(rect, color, 8)
        self.text(label, rect.center, self.font, TEXT, center=True)
        self.click_targets.append((rect, action))

    def go(self, screen):
        return lambda: setattr(self, "current", screen)

    # ----------------------------------------------------------------- eventos
    def handle(self, ev: pygame.event.Event) -> bool:
        if ev.type == pygame.QUIT:
            return False
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                if self.current == "inicio":
                    return False
                self.current = "inicio"
            elif self.current == "mapa":
                if ev.key == pygame.K_RETURN and self.query.strip():
                    self.search(self.query.strip())
                elif ev.key == pygame.K_BACKSPACE:
                    self.query = self.query[:-1]
                elif ev.unicode and ev.unicode.isprintable() and len(self.query) < 40:
                    self.query += ev.unicode
        elif ev.type == pygame.MOUSEWHEEL:
            if self.current == "mapa":
                self.proj.mpp = max(0.3, min(12.0, self.proj.mpp * (0.85 if ev.y > 0 else 1.18)))
            elif self.current == "parkings":
                self.table_scroll = max(0, self.table_scroll - ev.y)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for rect, action in reversed(self.click_targets):
                if rect.collidepoint(ev.pos):
                    action()
                    return True
            if self.current == "mapa" and MAP_RECT.collidepoint(ev.pos):
                self.dragging, self.drag_from, self.drag_moved = True, ev.pos, False
        elif ev.type == pygame.MOUSEMOTION and self.dragging:
            dx, dy = ev.pos[0] - self.drag_from[0], ev.pos[1] - self.drag_from[1]
            if abs(dx) + abs(dy) > 2:
                self.proj.pan(dx, dy)
                self.drag_from, self.drag_moved = ev.pos, True
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and self.dragging:
            self.dragging = False
            if not self.drag_moved:
                self.selected = self._feature_at(ev.pos)
        return True

    def _feature_at(self, pos) -> Feature | None:
        best, best_d = None, 14.0
        for f in self.area.features:
            if f.category in self.hidden:
                continue
            for lat, lon in f.coords:
                x, y = self.proj.to_screen(lat, lon)
                d = math.hypot(x - pos[0], y - pos[1])
                if d < best_d:
                    best, best_d = f, d
        return best

    def select_parking(self, row) -> None:
        self.current = "mapa"
        self.proj.lat, self.proj.lon = row["lat"], row["lon"]
        self.selected = next((f for f in self.area.features
                              if f.category == Category.GARAGE and f.name == row["nombre"]), None)

    # ------------------------------------------------------------- barra común
    def draw_topbar(self) -> None:
        pygame.draw.rect(self.screen, BG, (0, 0, W, TOP))
        r = self.text("ParkSmart", (18, 18), self.big, ACCENT)
        self.text("Málaga", (r.right + 8, 18), self.big)
        tabs = [("Inicio", "inicio"), ("Mapa", "mapa"), ("Parkings", "parkings"),
                ("Estadísticas", "estadisticas")]
        x = W - 4 * 128 - 14
        for label, key in tabs:
            self.button((x, 14, 120, 36), label, self.go(key), active=self.current == key)
            x += 128
        pygame.draw.line(self.screen, CARD, (0, TOP - 1), (W, TOP - 1))

    # ----------------------------------------------------------------- inicio
    def draw_inicio(self) -> None:
        st = occupancy_stats(self.area.parkings) if not self.area.parkings.empty else {}
        self.text("¿Dónde aparco en Málaga?", (60, 110), self.huge)
        self.text("Parkings municipales en directo, zonas de aparcamiento y restricciones de la calle,",
                  (62, 172), self.font, MUTED)
        self.text("con datos abiertos del Ayuntamiento de Málaga y OpenStreetMap.", (62, 194), self.font, MUTED)

        kpis = [
            ("Plazas libres ahora", f"{st.get('libres_totales', '—')}", ACCENT),
            ("Ocupación media", f"{st['ocupacion_media']:.0%}" if "ocupacion_media" in st else "—",
             occ_color(st.get("ocupacion_media"))),
            ("Parkings casi llenos", f"{st.get('casi_llenos', '—')}", (231, 76, 60)),
            ("Parkings con datos", f"{st.get('con_datos', 0)} / {st.get('parkings', 0)}", MUTED),
        ]
        for i, (label, value, color) in enumerate(kpis):
            r = pygame.Rect(60 + i * 272, 250, 252, 120)
            self.card(r)
            pygame.draw.rect(self.screen, color, (r.x, r.y, 6, r.h), border_top_left_radius=10,
                             border_bottom_left_radius=10)
            self.text(value, (r.x + 24, r.y + 22), self.huge)
            self.text(label, (r.x + 26, r.y + 84), self.font, MUTED)

        menu = [
            ("Buscar aparcamiento", "Escribe tu destino y te digo dónde dejar el coche", "mapa"),
            ("Parkings en directo", "Plazas libres, precios y horarios de cada parking", "parkings"),
            ("Estadísticas", "Ocupación por parking y por hora del día", "estadisticas"),
        ]
        for i, (title, desc, key) in enumerate(menu):
            r = pygame.Rect(60 + i * 362, 410, 342, 150)
            hover = r.collidepoint(pygame.mouse.get_pos())
            self.card(r, CARD_HI if hover else CARD)
            self.text(title, (r.x + 24, r.y + 28), self.big, ACCENT if i == 0 else TEXT)
            self.text(desc, (r.x + 24, r.y + 66), self.small, MUTED)
            self.text("Abrir  →", (r.x + 24, r.y + 108), self.font)
            self.click_targets.append((r, self.go(key)))

        self.text(f"Fuente de datos: {self.area.origin or '—'}", (60, 620), self.small, MUTED)
        self.text("La app orienta: respeta siempre la señalización real de la calle.",
                  (60, 642), self.small, MUTED)

    # ------------------------------------------------------------------- mapa
    def draw_mapa(self) -> None:
        self.screen.set_clip(MAP_RECT)
        self.screen.fill(MAP_BG, MAP_RECT)
        width = max(2, int(8 / self.proj.mpp))
        for street in self.area.streets:
            pts = [self.proj.to_screen(*c) for c in street]
            if len(pts) > 1:
                pygame.draw.lines(self.screen, STREET, False, pts, width)

        order = [Category.UNVERIFIED, Category.FREE, Category.PAID_STREET, Category.TIME_RESTRICTED,
                 Category.NO_PARKING, Category.PMR, Category.GARAGE]
        for cat in order:
            if cat in self.hidden:
                continue
            for f in (f for f in self.area.features if f.category == cat):
                color = COLORS[cat]
                pts = [self.proj.to_screen(*c) for c in f.coords]
                if f.is_point:
                    if not MAP_RECT.collidepoint(pts[0]):
                        continue
                    if cat == Category.GARAGE:
                        pygame.draw.circle(self.screen, color, pts[0], 11)
                        pygame.draw.circle(self.screen, occ_color(f.occupancy), pts[0], 11, 3)
                        self.text("P", pts[0], self.small, TEXT, center=True)
                    else:
                        pygame.draw.circle(self.screen, color, pts[0], 5)
                else:
                    pygame.draw.lines(self.screen, color, False, pts, width + 2)
                if f is self.selected:
                    pygame.draw.circle(self.screen, TEXT, self.proj.to_screen(*f.center), 16, 2)

        tx, ty = self.proj.to_screen(*self.target)
        pygame.draw.circle(self.screen, TEXT, (tx, ty), 9)
        pygame.draw.circle(self.screen, ACCENT, (tx, ty), 6)

        # buscador flotante
        box = pygame.Rect(16, TOP + 14, 420, 38)
        self.card(box, (40, 46, 60), 8)
        cursor = "|" if pygame.time.get_ticks() // 500 % 2 else ""
        self.text((self.query + cursor) if self.query else "Busca una calle o barrio y pulsa Enter...",
                  (box.x + 14, box.y + 10), color=TEXT if self.query else MUTED)
        self.button((box.right + 8, box.y, 90, 38), "Buscar",
                    lambda: self.query.strip() and self.search(self.query.strip()), primary=True)
        status = self.small.render(self.status[:90] + (" ..." if self.loading else ""), True, MUTED)
        self.card(pygame.Rect(16, TOP + 58, status.get_width() + 16, 22), (22, 26, 36), 6)
        self.screen.blit(status, (24, TOP + 61))

        meters = 100 if self.proj.mpp < 2 else 500
        px = int(meters / self.proj.mpp)
        x0, y0 = MAP_RECT.left + 18, MAP_RECT.bottom - 22
        pygame.draw.line(self.screen, TEXT, (x0, y0), (x0 + px, y0), 2)
        self.text(f"{meters} m", (x0, y0 - 18), self.small, MUTED)
        self.text("Arrastra para moverte · rueda para zoom · clic para ver detalles",
                  (x0 + px + 20, y0 - 8), self.small, MUTED)
        self.screen.set_clip(None)
        self.draw_side_panel()

    def draw_side_panel(self) -> None:
        x = W - PANEL_W
        pygame.draw.rect(self.screen, BG, (x, TOP, PANEL_W, H - TOP))
        self.text("Leyenda · clic para filtrar", (x + 16, TOP + 12), self.big)
        for i, cat in enumerate(Category):
            y = TOP + 44 + i * 25
            rect = pygame.Rect(x + 14, y, PANEL_W - 28, 23)
            off = cat in self.hidden
            pygame.draw.rect(self.screen, (70, 70, 70) if off else COLORS[cat], (x + 18, y + 6, 26, 11),
                             border_radius=4)
            n = sum(f.category == cat for f in self.area.features)
            self.text(f"{cat.label} ({n})", (x + 54, y + 3), self.font, MUTED if off else TEXT)
            self.click_targets.append((rect, lambda c=cat: self.hidden.symmetric_difference_update({c})))

        y0 = TOP + 44 + len(Category) * 25 + 14
        self.text("Mejores opciones", (x + 16, y0), self.big)
        if not self.recs:
            self.text("Sin opciones cerca", (x + 16, y0 + 34), color=MUTED)
        for i, rec in enumerate(self.recs[:5]):
            r = pygame.Rect(x + 14, y0 + 32 + i * 58, PANEL_W - 28, 52)
            sel = rec.feature is self.selected
            self.card(r, CARD_HI if sel else CARD, 8)
            pygame.draw.rect(self.screen, COLORS[rec.feature.category], (r.x, r.y, 5, r.h),
                             border_top_left_radius=8, border_bottom_left_radius=8)
            name = rec.feature.name or rec.feature.category.label
            self.text(f"{i + 1}. {name[:32]}", (r.x + 14, r.y + 6))
            price = "gratis" if rec.price_eur_h == 0 else f"~{rec.price_eur_h:.2f} €/h"
            extra = f" · {rec.feature.free_spaces} libres" if rec.feature.free_spaces is not None else ""
            self.text(f"{rec.distance_m:.0f} m · {rec.walk_min:.0f} min · {price}{extra}",
                      (r.x + 14, r.y + 29), self.small, MUTED)

            def pick(f=rec.feature):
                self.selected = f
                self.proj.lat, self.proj.lon = f.center
            self.click_targets.append((r, pick))

        if self.selected:
            f = self.selected
            y = H - 96
            pygame.draw.line(self.screen, CARD, (x + 16, y - 8), (W - 16, y - 8))
            self.text((f.name or f.category.label)[:30], (x + 16, y), self.big, COLORS[f.category])
            self.text((f.reason or "")[:42], (x + 16, y + 28))
            info = f"Fuente: {f.source}"
            if f.capacity:
                info += f" · {f.free_spaces if f.free_spaces is not None else '?'} / {f.capacity} libres"
            self.text(info, (x + 16, y + 50), self.small, MUTED)

    # --------------------------------------------------------------- parkings
    def draw_parkings(self) -> None:
        df = self.area.parkings.copy()
        self.text("Parkings municipales en directo", (40, TOP + 22), self.big)
        self.text("Datos: Ayuntamiento de Málaga (ocupación + ubicación). Clic en una fila para verlo en el mapa.",
                  (40, TOP + 52), self.small, MUTED)

        # filtros y orden
        bx = 40
        for label, key in [("Más libres", "libres"), ("Más cerca", "distancia"),
                           ("Más barato", "precio_eur_h"), ("Menos ocupado", "ocupacion")]:
            self.button((bx, TOP + 80, 132, 34), label, lambda k=key: setattr(self, "sort_by", k),
                        active=self.sort_by == key)
            bx += 140
        self.button((bx + 20, TOP + 80, 150, 34), "Con plazas libres",
                    lambda: setattr(self, "only_free_spaces", not self.only_free_spaces),
                    active=self.only_free_spaces)
        self.button((bx + 178, TOP + 80, 120, 34), "Acceso PMR",
                    lambda: setattr(self, "only_pmr", not self.only_pmr), active=self.only_pmr)

        if df.empty:
            self.text("No hay datos de parkings disponibles ahora mismo.", (40, TOP + 150), color=MUTED)
            return
        df["distancia"] = haversine_m(*self.target, df["lat"].to_numpy(float), df["lon"].to_numpy(float))
        if self.only_free_spaces:
            df = df[df["libres"] > 0]
        if self.only_pmr:
            df = df[df["pmr"]]
        df = df.sort_values(self.sort_by, ascending=self.sort_by != "libres", na_position="last")

        cols = [("Parking", 40), ("Libres", 420), ("Ocupación", 520), ("Distancia", 760),
                ("Precio", 880), ("Horario", 990)]
        y = TOP + 136
        for name, cx in cols:
            self.text(name, (cx, y), self.small, MUTED)
        rows = df.iloc[self.table_scroll:self.table_scroll + 11]
        for i, (_, row) in enumerate(rows.iterrows()):
            ry = y + 24 + i * 46
            r = pygame.Rect(30, ry, W - 60, 40)
            hover = r.collidepoint(pygame.mouse.get_pos())
            self.card(r, CARD_HI if hover else CARD, 8)
            self.text(str(row["nombre"])[:40], (40, ry + 11))
            libres = "—" if pd.isna(row["libres"]) else int(row["libres"])
            self.text(libres, (420, ry + 11), self.big if libres != "—" else self.font)
            occ = row["ocupacion"]
            bar = pygame.Rect(520, ry + 14, 200, 12)
            pygame.draw.rect(self.screen, BG, bar, border_radius=6)
            if not pd.isna(occ):
                pygame.draw.rect(self.screen, occ_color(occ), (bar.x, bar.y, int(bar.w * occ), bar.h),
                                 border_radius=6)
                self.text(f"{occ:.0%}", (bar.right + 8, ry + 11), self.small, MUTED)
            self.text(f"{row['distancia'] / 1000:.1f} km", (760, ry + 11), self.font, MUTED)
            price = "—" if pd.isna(row["precio_eur_h"]) else f"{row['precio_eur_h']:.2f} €/h"
            self.text(price, (880, ry + 11), self.font, MUTED)
            self.text(str(row["horario"] or "—")[:18], (990, ry + 11), self.small, MUTED)
            self.click_targets.append((r, lambda rw=row: self.select_parking(rw)))
        self.text(f"{len(df)} parkings · rueda del ratón para desplazarte", (40, H - 28), self.small, MUTED)

    # ----------------------------------------------------------- estadísticas
    def draw_estadisticas(self) -> None:
        df = self.area.parkings
        st = occupancy_stats(df) if not df.empty else {}
        self.text("Estadísticas de ocupación", (40, TOP + 22), self.big)
        self.text("Calculadas con NumPy sobre los datos en directo y el histórico que la app va guardando.",
                  (40, TOP + 52), self.small, MUTED)

        kpis = [("Media", st.get("ocupacion_media")), ("Mediana", st.get("ocupacion_mediana")),
                ("Percentil 90", st.get("ocupacion_p90")), ("Desviación", st.get("desviacion"))]
        for i, (label, v) in enumerate(kpis):
            r = pygame.Rect(40 + i * 180, TOP + 84, 168, 84)
            self.card(r)
            self.text("—" if v is None else f"{v:.0%}", (r.x + 18, r.y + 12), self.huge,
                      occ_color(v) if label != "Desviación" else TEXT)
            self.text(label, (r.x + 20, r.y + 60), self.small, MUTED)

        # gráfico de barras: ocupación por parking
        chart = pygame.Rect(40, TOP + 196, 700, 440)
        self.card(chart)
        self.text("Ocupación por parking", (chart.x + 18, chart.y + 14), self.font)
        data = df.dropna(subset=["ocupacion"]).sort_values("ocupacion", ascending=False).head(12)
        if data.empty:
            self.text("Sin datos de ocupación", (chart.x + 18, chart.y + 60), color=MUTED)
        for i, (_, row) in enumerate(data.iterrows()):
            y = chart.y + 50 + i * 31
            self.text(str(row["nombre"])[:26], (chart.x + 18, y + 2), self.small, MUTED)
            bw = int(380 * row["ocupacion"])
            pygame.draw.rect(self.screen, BG, (chart.x + 240, y, 380, 18), border_radius=5)
            pygame.draw.rect(self.screen, occ_color(row["ocupacion"]), (chart.x + 240, y, bw, 18), border_radius=5)
            self.text(f"{row['ocupacion']:.0%}", (chart.x + 630, y + 1), self.small)

        # perfil horario a partir del histórico
        prof_rect = pygame.Rect(760, TOP + 84, W - 800, 552)
        self.card(prof_rect)
        self.text("Ocupación media por hora", (prof_rect.x + 18, prof_rect.y + 14), self.font)
        prof = hourly_profile(load_history()) if not self.offline else self._demo_profile()
        base = prof_rect.bottom - 60
        bw = (prof_rect.w - 40) / 24
        for h, v in enumerate(prof):
            x = prof_rect.x + 20 + h * bw
            if not np.isnan(v):
                bh = int(380 * v)
                pygame.draw.rect(self.screen, occ_color(v), (x, base - bh, bw - 3, bh), border_radius=3)
            if h % 3 == 0:
                self.text(f"{h}h", (x, base + 8), self.small, MUTED)
        if np.all(np.isnan(prof)):
            self.text("Aún no hay histórico: se va creando", (prof_rect.x + 18, prof_rect.y + 60), self.small, MUTED)
            self.text("cada vez que abres la app con conexión.", (prof_rect.x + 18, prof_rect.y + 80), self.small, MUTED)
        else:
            peak = int(np.nanargmax(prof))
            calm = int(np.nanargmin(prof))
            self.text(f"Hora punta: {peak}:00 · Mejor hora: {calm}:00",
                      (prof_rect.x + 18, prof_rect.bottom - 30), self.small)

    @staticmethod
    def _demo_profile() -> np.ndarray:
        """Perfil inventado para el modo sin conexión (dos picos: mañana y tarde)."""
        h = np.arange(24)
        return np.clip(0.25 + 0.45 * np.exp(-((h - 12) ** 2) / 10) + 0.3 * np.exp(-((h - 19) ** 2) / 6), 0, 1)

    # ---------------------------------------------------------------- bucle
    def draw(self) -> None:
        self.click_targets = []
        self.screen.fill(BG)
        getattr(self, f"draw_{self.current}")()
        self.draw_topbar()
        pygame.display.flip()

    def run(self) -> None:
        running = True
        while running:
            self.draw()
            for ev in pygame.event.get():
                running = self.handle(ev)
                if not running:
                    break
            self.clock.tick(60)
        pygame.quit()
