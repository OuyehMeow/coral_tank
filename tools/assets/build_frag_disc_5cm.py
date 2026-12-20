#!/usr/bin/env python3
"""Deterministic pixel-art generator for coral_tank asset: frag_disc_5cm.

Generates a 5.0 cm diameter x 2.0 cm thick grayish-white weathered circular
aragonite/ceramic coral propagation disc in 2.5D front-elevated aquarium
perspective at 8 px/cm (canvas 48x40 px).

Outputs under assets/substrates/frag_disc_5cm/:
  - frag_disc_5cm_v0{1,2,3}.png            (Daylight albedo, strict binary alpha)
  - frag_disc_5cm_v0{1,2,3}_emission.png   (UV/actinic emission mask, all-transparent)
  - frag_disc_5cm_v0{1,2,3}_mount_mask.png (Intact top mountable surface mask)
  - frag_disc_5cm.json                     (Canonical asset metadata)
  - preview_sheet.png                      (8x review sheet + 1x strip + palette)

Usage:
  python3 tools/assets/build_frag_disc_5cm.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "assets" / "substrates" / "frag_disc_5cm"

ASSET_ID = "frag_disc_5cm"
PIXELS_PER_CM = 8
W, H = 48, 40

# 2.5D projection geometry
TOP_ELLIPSE_ASPECT = 0.45
CAMERA_ELEVATION_DEG = round(math.degrees(math.asin(TOP_ELLIPSE_ASPECT)), 2)
WALL_FORESHORTENING = round(math.cos(math.asin(TOP_ELLIPSE_ASPECT)), 3)

# Disc geometry in pixel indices (x in [4..43] -> 40 px wide; y in [3..35] -> 33 px tall)
CX = 23.5
CY_TOP = 12.0
CY_BOT = 26.0
RX = 19.5
RY = 9.0

# Safe mount ellipse inset ~4 px inside top face for coral placement/encrustation
SAFE_RX = 15.5
SAFE_RY = 6.6

BASE_CENTER_PX = [CX, CY_BOT]
BOTTOM_EDGE_PX = [CX, CY_BOT + RY]

# 12-color hue-shifted weathered aragonite / ceramic palette
PALETTE_LIST: List[Tuple[str, str, str]] = [
    ("C0", "#DFDDD4", "Peak highlight / fresh chip edge catchlight"),
    ("C1", "#CECCC2", "Sunlit top-left surface & bright front-bevel ridge"),
    ("C2", "#BDBCB2", "Primary top face chalky grayish-white light midtone"),
    ("C3", "#AAA99F", "Primary top face midtone & sunlit cylinder side"),
    ("C4", "#96968D", "Worn top scuffs & cylinder mid-left"),
    ("C5", "#82847D", "Cylinder mid-right & shallow abrasion troughs"),
    ("C6", "#6E726D", "Cylinder shadow right, pore interiors, upper-left soft outline"),
    ("C7", "#595E5C", "Deep cylinder shadow, deeper pits, upper-right/left outline"),
    ("C8", "#444A4B", "Deep underside crevice shadow & mid outline"),
    ("C9", "#31373A", "Darkest bottom/bottom-right selective outline & deep notch"),
    ("P1", "#9C9A8B", "Faint warm calcified mineral stain in worn dips"),
    ("P2", "#777B72", "Faint cool saltwater patina near bottom skirt"),
]

PALETTE_HEX: Dict[str, str] = {k: h for k, h, _ in PALETTE_LIST}


def hex_to_rgba(h: str, a: int = 255) -> Tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


COL: Dict[str, Tuple[int, int, int, int]] = {k: hex_to_rgba(h) for k, h in PALETTE_HEX.items()}


def top_dist(x: float, y: float, cx: float = CX, cy: float = CY_TOP, rx: float = RX, ry: float = RY) -> float:
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2


def bot_dist(x: float, y: float, cx: float = CX, cy: float = CY_BOT, rx: float = RX, ry: float = RY) -> float:
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def in_bounds(x: int, y: int) -> bool:
    return 0 <= x < W and 0 <= y < H


def bayer4(x: int, y: int) -> float:
    m = (
        (0, 8, 2, 10),
        (12, 4, 14, 6),
        (3, 11, 1, 9),
        (15, 7, 13, 5),
    )
    return (m[y & 3][x & 3] + 0.5) / 16.0


def build_base_masks(variant_id: str) -> Tuple[List[List[bool]], List[List[bool]], Set[Tuple[int, int]]]:
    """Build smooth cylindrical 2.5D outer silhouette, top-face mask, and edge chips.

    Keeps side tangents clean and curved while introducing tiny intentional
    wear nibbles per variant so the discs read as reef-seasoned hand-cast stone.
    """
    sil = [[False] * W for _ in range(H)]
    top_zone = [[False] * W for _ in range(H)]

    # Very subtle horizontal eccentricity variation for organic hand-cast feel
    for y in range(H):
        for x in range(W):
            r_top = top_dist(x, y)
            r_bot = bot_dist(x, y)
            in_top = r_top <= 1.025 and 4 <= x <= 43
            in_bot = r_bot <= 1.025 and 4 <= x <= 43
            in_mid = 4 <= x <= 43 and CY_TOP <= y <= CY_BOT
            if in_top or in_bot or in_mid:
                sil[y][x] = True
                if in_top:
                    top_zone[y][x] = True

    removed: Set[Tuple[int, int]] = set()
    if variant_id == "v01":
        # Tiny back-left rim nibble (subtle edge wear)
        removed.update({(12, 4), (11, 5)})
        # Tiny bottom-left foot wear
        removed.update({(9, 31)})
    elif variant_id == "v02":
        # Small bottom-right edge notch breaking the base silhouette
        removed.update({(35, 32), (36, 31), (36, 32), (37, 30), (37, 31)})
        # Minor back-right rim wear
        removed.update({(34, 4), (35, 5)})
    elif variant_id == "v03":
        # Smooth organic eroded nibbles (avoiding awkward crown gap)
        removed.update({(15, 4), (14, 4)})
        removed.update({(43, 14), (43, 15), (42, 14)})
        removed.update({(8, 29), (8, 30), (9, 30), (9, 31)})
        removed.update({(31, 34), (32, 34)})

    for cx_, cy_ in removed:
        if in_bounds(cx_, cy_):
            sil[cy_][cx_] = False
            top_zone[cy_][cx_] = False

    return sil, top_zone, removed


def is_edge_pixel(mask: List[List[bool]], x: int, y: int) -> bool:
    if not mask[y][x]:
        return False
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + dx, y + dy
        if not in_bounds(nx, ny) or not mask[ny][nx]:
            return True
    return False


def top_front_y_by_col(top_zone: List[List[bool]]) -> Dict[int, int]:
    out: Dict[int, int] = {}
    for x in range(W):
        ys = [y for y in range(H) if top_zone[y][x]]
        if ys:
            out[x] = max(ys)
    return out


def top_back_y_by_col(top_zone: List[List[bool]]) -> Dict[int, int]:
    out: Dict[int, int] = {}
    for x in range(W):
        ys = [y for y in range(H) if top_zone[y][x]]
        if ys:
            out[x] = min(ys)
    return out


def bot_front_y_by_col(sil: List[List[bool]]) -> Dict[int, int]:
    out: Dict[int, int] = {}
    for x in range(W):
        ys = [y for y in range(H) if sil[y][x]]
        if ys:
            out[x] = max(ys)
    return out


def paint_disc(variant_id: str) -> Tuple[Image.Image, Image.Image, Image.Image, Dict[str, int]]:
    sil, top_zone, _removed = build_base_masks(variant_id)
    top_front = top_front_y_by_col(top_zone)
    top_back = top_back_y_by_col(top_zone)
    bot_front = bot_front_y_by_col(sil)

    grid: List[List[Optional[str]]] = [[None] * W for _ in range(H)]
    damage_mask: Set[Tuple[int, int]] = set()

    # ------------------------------------------------------------------
    # 1. Paint volumetric TOP FACE (upper-left key light, clean chalky clusters)
    # ------------------------------------------------------------------
    for y in range(H):
        for x in range(W):
            if not top_zone[y][x]:
                continue
            nx = (x - CX) / RX
            ny = (y - CY_TOP) / RY

            # Planar top-left key light; restrained low-frequency undulation
            luma = 0.725 - 0.165 * nx - 0.085 * ny
            phase = 0.5 if variant_id == "v01" else (1.7 if variant_id == "v02" else 2.8)
            undul = 0.040 * math.sin(x * 0.24 + phase) * math.cos(y * 0.36)
            if variant_id == "v03":
                # Gentle broad concave wear depression near center-left
                dist_c = math.hypot((x - 19.5) / 8.5, (y - 11.5) / 4.0)
                if dist_c < 1.0:
                    luma -= 0.085 * (1.0 - dist_c * dist_c)
            luma += undul

            # Subtle ordered dither only right along band edges (prevents checkerboard noise)
            d = (bayer4(x, y) - 0.5) * 0.032
            val = luma + d

            if val >= 0.80:
                c = "C1"
            elif val >= 0.68:
                c = "C2"
            elif val >= 0.56:
                c = "C3"
            else:
                c = "C4"

            # Subtly darker back lip so rear curve separates clearly from water & sand
            y_b = top_back.get(x, 0)
            if y == y_b + 1:
                if nx < -0.20:
                    c = "C2" if variant_id != "v03" else "C3"
                elif nx < 0.35:
                    c = "C3"
                else:
                    c = "C4"
            grid[y][x] = c

    # ------------------------------------------------------------------
    # 2. Paint volumetric CYLINDRICAL SIDE WALL (14 px vertical height)
    # ------------------------------------------------------------------
    for y in range(H):
        for x in range(W):
            if not sil[y][x] or top_zone[y][x]:
                continue
            yf = top_front.get(x, int(CY_TOP))
            yb = bot_front.get(x, int(CY_BOT + RY))
            wall_h = max(1, yb - yf)
            t_v = clamp((y - yf) / wall_h, 0.0, 1.0)

            # Cylindrical azimuth: -pi/2 far left .. 0 front .. +pi/2 far right
            nx = clamp((x - CX) / RX, -0.99, 0.99)
            theta = math.asin(nx)

            # Soft wrap-around lighting from front-left (~ -30 deg)
            # Avoids stark dark stripe on extreme left turning edge
            light_ang = -0.52
            ndotl = math.cos(theta - light_ang)
            lit = 0.39 + 0.50 * max(0.0, ndotl)
            if nx < -0.82:
                # Very gentle turning-edge falloff (keeps left edge reading as rounded cylinder)
                lit -= 0.085 * ((-0.82 - nx) / 0.18)

            # Gentle ambient occlusion toward lower skirt
            lit -= 0.165 * (t_v ** 1.4)

            # Restrained horizontal hand-cast mold banding
            b_phase = 0.3 if variant_id == "v01" else (1.1 if variant_id == "v02" else 2.2)
            band = 0.028 * math.sin(t_v * math.pi * 4.0 + b_phase)
            lit += band

            d = (bayer4(x, y) - 0.5) * 0.028
            v = lit + d

            if v >= 0.79:
                c = "C1"
            elif v >= 0.68:
                c = "C2"
            elif v >= 0.57:
                c = "C3"
            elif v >= 0.46:
                c = "C4"
            elif v >= 0.35:
                c = "C5"
            elif v >= 0.25:
                c = "C6"
            else:
                c = "C7"

            # Aged saltwater patina skirt near bottom 2–3 px above outline
            dist_from_bot = yb - y
            skirt_depth = 3.0 if variant_id != "v03" else 4.0
            if 1 <= dist_from_bot <= skirt_depth:
                if dist_from_bot == 1:
                    c = "C7" if nx > 0.25 else ("C6" if nx > -0.35 else "C5")
                elif dist_from_bot == 2 and (variant_id == "v03" or (x // 2 + y) % 3 == 0):
                    c = "P2" if nx < 0.20 else "C6"
                elif dist_from_bot == 3 and variant_id == "v03" and (x + y) % 4 == 0:
                    c = "P2" if nx < -0.05 else "C6"

            grid[y][x] = c

    # ------------------------------------------------------------------
    # 3. Sculpt smooth front beveled lip separating top face & side wall
    # ------------------------------------------------------------------
    for x in range(5, 43):
        yf = top_front.get(x)
        if yf is None or not sil[yf][x]:
            continue
        nx = (x - CX) / RX
        if variant_id == "v03":
            upper_c = "C1" if -0.58 <= nx <= 0.02 else ("C2" if -0.86 <= nx <= 0.44 else "C3")
            lower_c = "C3" if -0.52 <= nx <= 0.14 else ("C4" if nx < 0.58 else "C5")
        else:
            if -0.46 <= nx <= -0.06:
                upper_c = "C0"
            elif -0.80 <= nx <= 0.30:
                upper_c = "C1"
            elif nx <= 0.68:
                upper_c = "C2"
            else:
                upper_c = "C3"
            lower_c = "C2" if -0.60 <= nx <= 0.04 else ("C3" if nx < 0.44 else ("C4" if nx < 0.74 else "C5"))

        if sil[yf][x]:
            grid[yf][x] = upper_c
        # Smooth curved drop right beneath front lip
        if in_bounds(x, yf + 1) and sil[yf + 1][x]:
            grid[yf + 1][x] = lower_c
        # Gentle lip shadow underneath right-front curve
        if nx > 0.38 and in_bounds(x, yf + 2) and sil[yf + 2][x]:
            grid[yf + 2][x] = "C5" if nx < 0.70 else "C6"
        # Tiny corner tuck so bevel wraps seamlessly into side silhouette
        if x in (5, 6) and in_bounds(x, yf - 1) and sil[yf - 1][x]:
            grid[yf - 1][x] = "C2"
        if x in (41, 42) and in_bounds(x, yf - 1) and sil[yf - 1][x]:
            grid[yf - 1][x] = "C4"

    # Subtle curved top-left inner rim catchlight
    for x in range(6, 17):
        yb = top_back.get(x)
        if yb is not None and in_bounds(x, yb + 1) and sil[yb + 1][x]:
            grid[yb + 1][x] = "C1" if 8 <= x <= 14 else "C2"

    # ------------------------------------------------------------------
    # 4. Hand-crafted pixel-cluster weathering per variant
    # ------------------------------------------------------------------
    def paint_px(px: int, py: int, col_key: str, mark_damage: bool = False) -> None:
        if in_bounds(px, py) and sil[py][px]:
            grid[py][px] = col_key
            if mark_damage:
                damage_mask.add((px, py))

    def paint_cluster(coords: Iterable[Tuple[int, int]], col_key: str, mark_damage: bool = False) -> None:
        for px, py in coords:
            paint_px(px, py, col_key, mark_damage=mark_damage)

    def paint_pit(px: int, py: int, deep: bool = False, on_top: bool = True) -> None:
        """1-2 px recessed aragonite pore with 1 px lower-right catchlight."""
        paint_px(px, py, "C7" if deep else "C6", mark_damage=False)
        if deep:
            paint_px(px + 1, py, "C5", mark_damage=False)
        if on_top:
            paint_px(px + 1, py + 1, "C1", mark_damage=False)
        else:
            paint_px(px, py + 1, "C4" if not deep else "C5", mark_damage=False)

    if variant_id == "v01":
        # Cohesive diagonal top wear scuff cluster
        paint_cluster(
            [
                (26, 10), (27, 10), (28, 10),
                (25, 11), (26, 11), (27, 11), (28, 11), (29, 11),
                (26, 12), (27, 12), (28, 12),
            ],
            "C3",
        )
        paint_cluster([(26, 11), (27, 11), (27, 12)], "P1")
        paint_cluster([(28, 12), (29, 12)], "C4")

        # Gentle secondary front-left chalky scuff
        paint_cluster([(12, 13), (13, 13), (14, 13), (13, 14), (14, 14)], "C3")
        paint_px(13, 13, "C4")

        # Sunlit high spot on top-left
        paint_cluster([(15, 8), (16, 8), (14, 9), (15, 9), (16, 9), (17, 9), (15, 10)], "C1")
        paint_cluster([(15, 9), (16, 9)], "C0")

        # Back-left subtle nibble inner bevel
        paint_cluster([(11, 6), (12, 5), (13, 5)], "C5", mark_damage=True)
        paint_px(13, 6, "C1")

        # Sculpted angular front-right rim chip cutting naturally across the lip
        paint_cluster([(32, 18), (33, 18), (34, 18)], "C5", mark_damage=True)
        paint_cluster([(33, 18), (34, 19), (33, 19)], "C7", mark_damage=True)
        paint_cluster([(35, 18), (34, 19), (35, 19)], "C6", mark_damage=True)
        # Angled lower wall shadow trailing asymmetrically from the chipped corner
        paint_cluster([(33, 20), (34, 20)], "C5", mark_damage=True)
        paint_px(34, 21, "C6", mark_damage=True)
        # Crisp exposed white aragonite fracture bevel framing the upper/left break
        paint_cluster([(32, 17), (33, 17), (34, 17)], "C0", mark_damage=True)
        paint_cluster([(31, 18), (35, 17)], "C1", mark_damage=True)
        paint_px(32, 19, "C2")  # crisp lower-left lip step
        paint_px(35, 20, "C3")  # angled facet catching side bounce

        # 5 porous aragonite pits on top face
        paint_pit(10, 11, deep=False, on_top=True)
        paint_pit(19, 14, deep=True, on_top=True)
        paint_pit(22, 7, deep=False, on_top=True)
        paint_pit(31, 13, deep=False, on_top=True)
        paint_pit(17, 17, deep=False, on_top=True)

        # Subtle horizontal hand-cast mold striations & 3 wall pores
        paint_cluster([(12, 25), (13, 25), (14, 25)], "C2")
        paint_cluster([(21, 27), (22, 27), (23, 27), (24, 27)], "C4")
        paint_cluster([(29, 28), (30, 28), (31, 28)], "C6")
        paint_pit(15, 24, deep=False, on_top=False)
        paint_pit(26, 29, deep=True, on_top=False)
        paint_pit(37, 25, deep=False, on_top=False)

        # Faint mineral stain near lower front-center
        paint_cluster([(19, 31), (20, 31), (21, 31), (20, 32)], "P1")
        paint_cluster([(11, 29), (12, 30), (13, 30)], "P2")

    elif variant_id == "v02":
        # Sculpted angular front-left rim chip bitten cleanly across the beveled lip
        # Upper crescent bite into top face lip
        paint_cluster([(13, 18), (14, 18), (15, 18)], "C6", mark_damage=True)
        paint_cluster([(12, 18), (16, 18)], "C5", mark_damage=True)
        # Angled wedge cavity descending through front bevel into wall
        paint_cluster([(13, 19), (14, 19), (15, 19)], "C7", mark_damage=True)
        paint_cluster([(14, 20), (15, 20)], "C6", mark_damage=True)
        paint_px(14, 21, "C6", mark_damage=True)
        paint_px(13, 20, "C5", mark_damage=True)
        # Bright exposed fracture plane framing the chip asymmetrically
        paint_cluster([(13, 17), (14, 17), (15, 17)], "C0", mark_damage=True)
        paint_cluster([(12, 17), (16, 17), (16, 19)], "C1", mark_damage=True)
        paint_px(12, 19, "C2")
        paint_px(15, 21, "C2")  # clean exposed corner below chip

        # Bottom-right edge notch inner bevel and smooth step shadow
        paint_cluster([(34, 31), (35, 31), (35, 30), (36, 30)], "C8", mark_damage=True)
        paint_cluster([(33, 32), (34, 32)], "C7", mark_damage=True)
        paint_cluster([(33, 31), (34, 30), (37, 29)], "C2")
        paint_cluster([(34, 29), (35, 29)], "C6")
        paint_px(36, 29, "C5")

        # Curved hairline fracture across right-center top face
        crack = [
            (27, 7),
            (28, 8), (29, 8),
            (30, 9),
            (31, 10),
            (32, 11), (33, 11),
            (34, 12),
            (34, 13),
            (35, 14),
        ]
        for cx_, cy_ in crack:
            paint_px(cx_, cy_ + 1, "C1", mark_damage=False)
        for i, (cx_, cy_) in enumerate(crack):
            paint_px(cx_, cy_, "C7" if 2 <= i <= 7 else "C6", mark_damage=True)
        paint_px(30, 10, "C5", mark_damage=True)
        paint_px(29, 11, "C4", mark_damage=False)

        # Sunlit top-left shoulder highlight
        paint_cluster([(12, 9), (13, 9), (14, 9), (13, 10), (14, 10), (15, 10)], "C1")
        paint_cluster([(13, 9), (14, 9)], "C0")

        # Subtle worn calcified scuff near crack and chip
        paint_cluster([(22, 11), (23, 11), (24, 11), (23, 12), (24, 12), (25, 12)], "C3")
        paint_cluster([(23, 12), (24, 12)], "P1")
        paint_cluster([(19, 16), (20, 16), (21, 16), (20, 17)], "C3")

        # 5 aragonite pores
        paint_pit(16, 12, deep=True, on_top=True)
        paint_pit(21, 8, deep=False, on_top=True)
        paint_pit(9, 13, deep=False, on_top=True)
        paint_pit(27, 15, deep=False, on_top=True)
        paint_pit(37, 10, deep=False, on_top=True)

        # Noticeable worn horizontal side band mid-height
        for x in range(8, 39):
            yf = top_front.get(x)
            yb = bot_front.get(x)
            if yf is None or yb is None:
                continue
            by = yf + int(round((yb - yf) * 0.48))
            nx = (x - CX) / RX
            if nx < -0.15:
                band_c = "C3" if x % 3 != 0 else "C2"
            elif nx < 0.25:
                band_c = "C4" if x % 4 != 0 else "P1"
            elif nx < 0.62:
                band_c = "C5"
            else:
                band_c = "C6"
            paint_px(x, by, band_c)
            if (x // 3) % 2 == 0:
                paint_px(x, by + 1, "C4" if nx < 0.1 else ("C5" if nx < 0.55 else "C6"))

        # Side pores + lower patina around notch
        paint_pit(22, 26, deep=False, on_top=False)
        paint_pit(30, 27, deep=True, on_top=False)
        paint_pit(9, 25, deep=False, on_top=False)
        paint_cluster([(29, 31), (30, 31), (31, 31), (32, 30)], "P2")
        paint_cluster([(17, 30), (18, 31), (19, 31)], "P1")

    else:  # v03: heavily_eroded
        # Depressed center-left abrasion hollow (cohesive soft patch + warm calcified stain)
        hollow_outer = [
            (16, 10), (17, 10), (18, 10), (19, 10), (20, 10),
            (15, 11), (16, 11), (17, 11), (18, 11), (19, 11), (20, 11), (21, 11),
            (15, 12), (16, 12), (17, 12), (18, 12), (19, 12), (20, 12), (21, 12),
            (16, 13), (17, 13), (18, 13), (19, 13), (20, 13),
        ]
        paint_cluster(hollow_outer, "C3")
        hollow_mid = [
            (17, 11), (18, 11), (19, 11),
            (16, 12), (17, 12), (18, 12), (19, 12),
        ]
        paint_cluster(hollow_mid, "C4")
        paint_cluster([(17, 12), (18, 12)], "P1")
        paint_cluster([(21, 12), (21, 13), (20, 14), (19, 14), (18, 14)], "C1")

        # Secondary chalky worn scuff on right top face
        paint_cluster([(29, 9), (30, 9), (31, 9), (30, 10), (31, 10), (32, 10), (31, 11)], "C4")
        paint_cluster([(30, 10), (31, 10)], "P1")

        # Subtle bright peak ridges spared from erosion
        paint_cluster([(11, 9), (12, 9), (12, 10)], "C0")
        paint_cluster([(24, 18), (25, 18)], "C0")

        # Eroded front-center-left dip
        paint_cluster([(19, 19), (20, 19), (20, 20)], "C5", mark_damage=True)
        paint_cluster([(18, 19), (21, 19)], "C1")

        # Eroded right rim nibble bevel
        paint_cluster([(40, 14), (41, 14), (40, 15), (41, 15)], "C5", mark_damage=True)
        paint_cluster([(39, 14), (40, 13)], "C3")

        # Denser aragonite pitting (9 thoughtfully spaced pores)
        paint_pit(10, 12, deep=False, on_top=True)
        paint_pit(14, 7, deep=True, on_top=True)
        paint_pit(23, 8, deep=False, on_top=True)
        paint_pit(27, 12, deep=True, on_top=True)
        paint_pit(34, 13, deep=False, on_top=True)
        paint_pit(35, 9, deep=False, on_top=True)
        paint_pit(13, 16, deep=False, on_top=True)
        paint_pit(26, 16, deep=True, on_top=True)
        paint_pit(31, 16, deep=False, on_top=True)

        # Two organic weathered flow-erosion channels (meandering, soft contrast, tapered)
        groove_left = [(16, 23), (16, 24), (15, 25), (15, 26), (16, 27), (16, 28)]
        for i, (gx, gy) in enumerate(groove_left):
            paint_px(gx, gy, "C4" if i in (0, 5) else "C5")
            if i in (1, 2, 3):
                paint_px(gx + 1, gy, "C2")
        groove_right = [(29, 22), (29, 23), (30, 24), (30, 25), (29, 26), (29, 27)]
        for i, (gx, gy) in enumerate(groove_right):
            paint_px(gx, gy, "C5" if i in (0, 5) else "C6")
            if i in (1, 2, 3):
                paint_px(gx + 1, gy, "C4")

        # Richer aged saltwater patina rising gently on lower skirt (still clearly grayish-white)
        paint_cluster(
            [
                (11, 28), (12, 28), (13, 29), (14, 29), (15, 30),
                (18, 30), (19, 30), (20, 31), (21, 31), (22, 31),
                (24, 30), (25, 30), (26, 31), (27, 31),
                (31, 29), (32, 29), (33, 29), (34, 29),
            ],
            "P2",
        )
        paint_cluster([(12, 27), (13, 27), (22, 29), (23, 29), (24, 29)], "P1")

        # 6 side-wall pores / erosion pockets
        paint_pit(8, 22, deep=False, on_top=False)
        paint_pit(12, 25, deep=True, on_top=False)
        paint_pit(21, 25, deep=False, on_top=False)
        paint_pit(25, 28, deep=True, on_top=False)
        paint_pit(34, 25, deep=False, on_top=False)
        paint_pit(38, 23, deep=True, on_top=False)

    # ------------------------------------------------------------------
    # 5. Selective Colored Outline (sel-out): soft upper-left -> dark bottom-right
    # ------------------------------------------------------------------
    for y in range(H):
        for x in range(W):
            if not is_edge_pixel(sil, x, y):
                continue
            nx = (x - CX) / RX
            ny_all = (y - 19.0) / 16.0
            score = 0.50 * nx + 0.70 * ny_all
            if score < -0.56:
                oc = "C6"
            elif score < -0.08:
                oc = "C7"
            elif score < 0.42:
                oc = "C8"
            else:
                oc = "C9"
            if y >= bot_front.get(x, 0) and nx > -0.62:
                oc = "C9" if nx > -0.18 else "C8"
            if nx <= -0.82 and -0.45 <= ny_all <= 0.35:
                oc = "C6" if ny_all < 0.05 else "C7"
            grid[y][x] = oc

    albedo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px_a = albedo.load()
    for y in range(H):
        for x in range(W):
            k = grid[y][x]
            if k is not None:
                px_a[x, y] = COL[k]

    # Dual-layer UV emission mask (all-transparent for bare aragonite)
    emission = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # Per-variant mountable surface mask (intact bevel-inset top pixels)
    mount_mask = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px_m = mount_mask.load()
    mount_count = 0
    for y in range(H):
        for x in range(W):
            if not sil[y][x] or not top_zone[y][x]:
                continue
            if is_edge_pixel(sil, x, y):
                continue
            if top_dist(x, y, CX, CY_TOP, SAFE_RX, SAFE_RY) > 1.0:
                continue
            if (x, y) in damage_mask:
                continue
            if any(
                (not in_bounds(x + dx, y + dy))
                or (not sil[y + dy][x + dx])
                or (not top_zone[y + dy][x + dx])
                or ((x + dx, y + dy) in damage_mask and variant_id != "v03")
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
            ):
                continue
            px_m[x, y] = (255, 255, 255, 255)
            mount_count += 1

    c0_count = sum(1 for y in range(H) for x in range(W) if grid[y][x] == "C0")
    total_opaque = sum(1 for y in range(H) for x in range(W) if grid[y][x] is not None)
    xs = [x for y in range(H) for x in range(W) if grid[y][x] is not None]
    ys = [y for y in range(H) for x in range(W) if grid[y][x] is not None]
    stats = {
        "opaque_px": total_opaque,
        "c0_px": c0_count,
        "mount_px": mount_count,
        "bbox_x": min(xs),
        "bbox_y": min(ys),
        "bbox_w": max(xs) - min(xs) + 1,
        "bbox_h": max(ys) - min(ys) + 1,
    }
    return albedo, emission, mount_mask, stats


def simulate_actinic(albedo: Image.Image, emission: Image.Image, reflectance: float = 0.55) -> Image.Image:
    """Apply ASSET_SPEC.md Daylight->Actinic/UV 420nm compositing formula at uv_factor=1.0."""
    out = Image.new("RGBA", albedo.size, (0, 0, 0, 0))
    pa = albedo.load()
    pe = emission.load()
    po = out.load()
    tint = (0.22, 0.42, 0.92)
    for y in range(albedo.height):
        for x in range(albedo.width):
            r, g, b, a = pa[x, y]
            if a == 0:
                continue
            er, eg, eb, ea = pe[x, y]
            ef = (ea / 255.0) * 1.25
            nr = int(clamp(r * tint[0] * reflectance + er * ef, 0, 255))
            ng = int(clamp(g * tint[1] * reflectance + eg * ef, 0, 255))
            nb = int(clamp(b * tint[2] * reflectance + eb * ef, 0, 255))
            po[x, y] = (nr, ng, nb, 255)
    return out


def composite_mount_overlay(albedo: Image.Image, mount_mask: Image.Image, zoom: int) -> Image.Image:
    """Render zoomed sprite with emerald tint over mount_mask and pivot crosshairs."""
    base = albedo.resize((W * zoom, H * zoom), Image.Resampling.NEAREST).convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    pm = mount_mask.load()
    for y in range(H):
        for x in range(W):
            if pm[x, y][3] == 255:
                od.rectangle(
                    [x * zoom, y * zoom, (x + 1) * zoom - 1, (y + 1) * zoom - 1],
                    fill=(46, 224, 152, 92),
                )
    out = Image.alpha_composite(base, overlay)
    d = ImageDraw.Draw(out)

    # Cyan crosshair for base_center_px (2.5D snap / Y-sort pivot)
    bx, by = int(round((BASE_CENTER_PX[0] + 0.5) * zoom)), int(round((BASE_CENTER_PX[1] + 0.5) * zoom))
    d.line([(bx - 14, by), (bx + 14, by)], fill=(64, 210, 255, 235), width=2)
    d.line([(bx, by - 14), (bx, by + 14)], fill=(64, 210, 255, 235), width=2)
    d.ellipse([bx - 4, by - 4, bx + 4, by + 4], outline=(255, 255, 255, 255), width=1)

    # Amber diamond tick for bottom_edge_px (shelf contact line)
    ex, ey = int(round((BOTTOM_EDGE_PX[0] + 0.5) * zoom)), int(round((BOTTOM_EDGE_PX[1] + 0.5) * zoom))
    d.line([(ex - 16, ey), (ex + 16, ey)], fill=(255, 196, 64, 240), width=2)
    d.polygon([(ex, ey - 5), (ex + 5, ey), (ex, ey + 5), (ex - 5, ey)], fill=(255, 196, 64, 255))
    return out


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/freefont/FreeMonoBold.ttf" if bold else "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()  # type: ignore[return-value]


def build_preview_sheet(
    variants: Sequence[Tuple[str, str, Image.Image, Image.Image, Image.Image, Dict[str, int]]]
) -> Image.Image:
    zoom = 8  # Exact 8x nearest-neighbor magnification
    cw, ch = W * zoom, H * zoom  # 384 x 320
    pad_x = 24
    pad_y = 18
    row_label_h = 28
    header_h = 86
    footer_h = 236
    col_gap = 20

    total_w = pad_x * 2 + cw * 3 + col_gap * 2  # 1240
    rows = 4
    total_h = header_h + rows * (row_label_h + ch + pad_y) + footer_h

    sheet = Image.new("RGBA", (total_w, total_h), (11, 16, 22, 255))
    draw = ImageDraw.Draw(sheet)

    f_title = load_font(22, bold=True)
    f_sub = load_font(13, bold=False)
    f_row = load_font(16, bold=True)
    f_small = load_font(13, bold=False)
    f_tiny = load_font(11, bold=True)

    # Header (sized cleanly to fit within 1240 px width with generous margins)
    draw.text(
        (pad_x, 18),
        "coral_tank | frag_disc_5cm — Pixel-Art Review Sheet (8x Nearest-Neighbor)",
        font=f_title,
        fill=(230, 236, 242, 255),
    )
    draw.text(
        (pad_x, 52),
        "5.0 cm dia x 2.0 cm thick weathered aragonite/ceramic | 8 px/cm | 2.5D aspect 0.45 (~26.7 deg) | 48x40 px | External mount_mask",
        font=f_sub,
        fill=(146, 164, 182, 255),
    )
    draw.line([(pad_x, header_h - 8), (total_w - pad_x, header_h - 8)], fill=(40, 52, 66, 255), width=2)

    row_defs = [
        ("1. DAYLIGHT ON DARK REEF WATER (#0E1E2E)", (14, 30, 46, 255), (188, 214, 236, 255), "day"),
        ("2. DAYLIGHT ON LIGHT ARAGONITE SAND (#CBBFA0)", (203, 191, 160, 255), (218, 206, 180, 255), "day"),
        ("3. ACTINIC / UV 420nm SIMULATION (has_emission: false, reflectance: 0.55)", (8, 12, 28, 255), (132, 168, 255, 255), "uv"),
        ("4. MOUNTABLE SURFACE OVERLAY (emerald=mount_mask | cyan=base_center_px | amber=bottom_edge_px)", (22, 30, 38, 255), (104, 224, 172, 255), "mount"),
    ]

    for r_idx, (r_title, bg_rgba, title_col, mode) in enumerate(row_defs):
        ry = header_h + r_idx * (row_label_h + ch + pad_y)
        draw.text((pad_x, ry + 4), r_title, font=f_row, fill=title_col)
        y_box = ry + row_label_h

        for c_idx, (vid, vlabel, alb, emi, mnt, st) in enumerate(variants):
            bx = pad_x + c_idx * (cw + col_gap)
            border_c = (72, 92, 118, 255) if mode == "uv" else (52, 66, 80, 255)
            draw.rectangle([bx, y_box, bx + cw - 1, y_box + ch - 1], fill=bg_rgba, outline=border_c, width=2)

            if mode == "day":
                spr = alb.resize((cw, ch), Image.Resampling.NEAREST)
            elif mode == "uv":
                uv_img = simulate_actinic(alb, emi, reflectance=0.55)
                spr = uv_img.resize((cw, ch), Image.Resampling.NEAREST)
            else:
                spr = composite_mount_overlay(alb, mnt, zoom)

            sheet.alpha_composite(spr, (bx, y_box))

            tag = f"{vid}  ({vlabel})"
            if mode == "mount":
                tag = f"{vid}  mount_px={st['mount_px']}"
            badge_bg = (8, 12, 18, 190) if not (mode == "day" and r_idx == 1) else (44, 38, 28, 195)
            tw = draw.textlength(tag, font=f_small)
            draw.rectangle([bx + 8, y_box + 8, bx + 20 + int(tw), y_box + 30], fill=badge_bg)
            draw.text((bx + 14, y_box + 11), tag, font=f_small, fill=(235, 240, 245, 255))

            if mode == "day" and r_idx == 0:
                dim_tag = f"{st['bbox_w']}x{st['bbox_h']}px  C0:{100*st['c0_px']/st['opaque_px']:.1f}%"
                dtw = draw.textlength(dim_tag, font=f_tiny)
                draw.rectangle([bx + cw - int(dtw) - 18, y_box + ch - 26, bx + cw - 8, y_box + ch - 8], fill=(8, 12, 18, 190))
                draw.text((bx + cw - int(dtw) - 13, y_box + ch - 23), dim_tag, font=f_tiny, fill=(180, 198, 214, 255))

    # Footer: 1x native strip + physical scale bar + spacious 12-color palette swatches
    fy = header_h + rows * (row_label_h + ch + pad_y)
    draw.line([(pad_x, fy), (total_w - pad_x, fy)], fill=(40, 52, 66, 255), width=2)
    draw.text((pad_x, fy + 14), "5. NATIVE 1x SPRITES & PHYSICAL SCALE (8 px/cm)", font=f_row, fill=(224, 232, 240, 255))

    sx1, sy1 = pad_x, fy + 48
    box1_w, box1_h = 200, 68
    draw.rectangle([sx1, sy1, sx1 + box1_w, sy1 + box1_h], fill=(14, 30, 46, 255), outline=(52, 66, 80, 255), width=1)
    for i, (_vid, _vl, alb, _e, _m, _s) in enumerate(variants):
        sheet.alpha_composite(alb, (sx1 + 14 + i * 60, sy1 + 14))
    draw.text((sx1, sy1 + box1_h + 8), "1x dark reef water", font=f_small, fill=(146, 164, 182, 255))

    sx2 = sx1 + box1_w + 18
    draw.rectangle([sx2, sy1, sx2 + box1_w, sy1 + box1_h], fill=(203, 191, 160, 255), outline=(52, 66, 80, 255), width=1)
    for i, (_vid, _vl, alb, _e, _m, _s) in enumerate(variants):
        sheet.alpha_composite(alb, (sx2 + 14 + i * 60, sy1 + 14))
    draw.text((sx2, sy1 + box1_h + 8), "1x aragonite sand", font=f_small, fill=(146, 164, 182, 255))

    rx = sx2 + box1_w + 34
    draw.text((rx, sy1), "Scale @ 1x native (8 px/cm):", font=f_small, fill=(210, 222, 234, 255))
    by1 = sy1 + 24
    draw.rectangle([rx, by1, rx + 39, by1 + 6], fill=(230, 236, 242, 255))
    for cm in range(1, 5):
        draw.line([(rx + cm * 8, by1), (rx + cm * 8, by1 + 6)], fill=(18, 28, 38, 255), width=1)
    draw.text((rx + 48, by1 - 4), "5.0 cm = 40 px (diameter)", font=f_small, fill=(180, 196, 212, 255))
    by2 = sy1 + 44
    draw.rectangle([rx, by2, rx + 15, by2 + 6], fill=(120, 206, 240, 255))
    draw.line([(rx + 8, by2), (rx + 8, by2 + 6)], fill=(18, 28, 38, 255), width=1)
    draw.text((rx + 48, by2 - 4), "2.0 cm = 16 px (14 px foreshortened wall)", font=f_small, fill=(180, 196, 212, 255))
    draw.text((rx, sy1 + 66), "No baked floor cast shadow. Strict binary alpha (0 | 255).", font=f_small, fill=(130, 152, 174, 255))

    # Palette swatches row with clean vertical separation below 1x labels
    py_sw = fy + 174
    draw.text((pad_x, py_sw - 20), "12-COLOR WEATHERED ARAGONITE / CERAMIC PALETTE:", font=f_tiny, fill=(166, 184, 202, 255))
    sw_w = (total_w - pad_x * 2 - 11 * 6) // 12
    for idx, (pkey, phex, _desc) in enumerate(PALETTE_LIST):
        px0 = pad_x + idx * (sw_w + 6)
        draw.rectangle([px0, py_sw, px0 + sw_w, py_sw + 24], fill=hex_to_rgba(phex), outline=(72, 86, 100, 255), width=1)
        lum = sum(hex_to_rgba(phex)[:3]) / 3.0
        txt_c = (20, 24, 28, 255) if lum > 130 else (238, 242, 246, 255)
        draw.text((px0 + 6, py_sw + 6), pkey, font=f_tiny, fill=txt_c)
        draw.text((px0 + 4, py_sw + 28), phex, font=f_tiny, fill=(166, 180, 194, 255))

    return sheet


def build_metadata(
    variants: Sequence[Tuple[str, str, str, float, Dict[str, int]]]
) -> Dict:
    return {
        "schema_version": "1.0",
        "asset_id": ASSET_ID,
        "display_name": "Coral Frag Disc (5 cm, Weathered)",
        "display_name_zh": "幼年珊瑚培育圆饼基质（5cm 磨损灰白）",
        "category": "substrates",
        "material": "porous_aragonite_ceramic",
        "condition": "weathered_worn_grayish_white",
        "description": "Circular ~5 cm diameter by ~2 cm thick weathered grayish-white aragonite/ceramic propagation disc for mounting juvenile coral frags. Ships with 3 distinct worn/chipped variants, dual-layer UV emission masks, and externally controllable mountable-surface metadata and pixel masks.",
        "physical": {
            "diameter_cm": 5.0,
            "thickness_cm": 2.0,
            "shape": "cylinder_disc",
            "pixels_per_cm": PIXELS_PER_CM,
        },
        "projection": {
            "style": "2.5d_front_elevated_aquarium",
            "top_ellipse_aspect": TOP_ELLIPSE_ASPECT,
            "camera_elevation_deg": CAMERA_ELEVATION_DEG,
            "wall_foreshortening": WALL_FORESHORTENING,
            "key_light_direction": "top_left",
            "baked_floor_shadow": False,
        },
        "sprite": {
            "canvas_px": [W, H],
            "visible_bounds_px": {"x": 4, "y": 3, "w": 40, "h": 33},
            "resampling": "nearest",
            "alpha_mode": "binary_0_255",
        },
        "pivots": {
            "base_center_px": BASE_CENTER_PX,
            "bottom_edge_px": BOTTOM_EDGE_PX,
            "notes": "Use base_center_px for 2.5D rack/grid snapping and Y-depth sorting. Use bottom_edge_px for visual contact alignment on flat shelves.",
        },
        "footprint": {
            "type": "ellipse",
            "cx_px": CX,
            "cy_px": CY_BOT,
            "rx_px": RX,
            "ry_px": RY,
            "radius_cm": 2.5,
        },
        "mountable_surface": {
            "anchor_control": "external",
            "surface_plane": "top_ellipse",
            "normal_world": [0.0, 0.0, 1.0],
            "top_face_ellipse_px": {"cx": CX, "cy": CY_TOP, "rx": RX, "ry": RY},
            "safe_mount_ellipse_px": {"cx": CX, "cy": CY_TOP, "rx": SAFE_RX, "ry": SAFE_RY},
            "uv_mapping": {
                "domain": "u^2 + v^2 <= 1.0 (normalized inside safe_mount_ellipse_px; u right, v down)",
                "formula_px": "x = cx + u * rx; y = cy + v * ry",
                "formula_cm": "x = cx + dx_cm * pixels_per_cm; y = cy + dy_cm * pixels_per_cm * top_ellipse_aspect",
            },
            "suggested_default_px": [CX, CY_TOP],
            "mask_convention": "RGBA #FFFFFF (alpha=255) marks intact bevel-inset mountable pixels; alpha=0 marks excluded bevel, rim chip, hairline crack, side wall, or empty space.",
        },
        "uv_fluorescence": {
            "dual_layer_enabled": True,
            "has_emission": False,
            "actinic_albedo_reflectance": 0.55,
            "notes": "Bare weathered aragonite/ceramic does not biofluoresce. Blank transparent *_emission.png masks are shipped so shaders bind albedo+emission uniformly without branching.",
        },
        "palette": [
            {"key": k, "hex": h, "role": role} for k, h, role in PALETTE_LIST
        ],
        "variants": [
            {
                "id": vid,
                "name": vname,
                "description": vdesc,
                "weight": weight,
                "albedo": f"{ASSET_ID}_{vid}.png",
                "emission": f"{ASSET_ID}_{vid}_emission.png",
                "mount_mask": f"{ASSET_ID}_{vid}_mount_mask.png",
                "mount_area_px": st["mount_px"],
                "opaque_area_px": st["opaque_px"],
                "visible_bounds_px": {
                    "x": st["bbox_x"],
                    "y": st["bbox_y"],
                    "w": st["bbox_w"],
                    "h": st["bbox_h"],
                },
            }
            for vid, vname, vdesc, weight, st in variants
        ],
        "preview_sheet": "preview_sheet.png",
        "generator": "tools/assets/build_frag_disc_5cm.py",
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ("v01", "standard_weathered", "Front-right upper rim chip, small back-left nibble, soft diagonal top wear, 5 micro-pits, light lower patina.", 0.50),
        ("v02", "chipped_cracked", "Distinct front-left rim chip, bottom-right edge notch, curved right-center hairline crack, horizontal side wear band.", 0.30),
        ("v03", "heavily_eroded", "Softened eroded bevel, concave center-left abrasion patch, denser aragonite pitting, richer lower saltwater patina.", 0.20),
    ]

    rendered = []
    meta_variants = []
    for vid, vname, vdesc, weight in specs:
        albedo, emission, mount_mask, st = paint_disc(vid)
        albedo.save(OUT_DIR / f"{ASSET_ID}_{vid}.png", optimize=False)
        emission.save(OUT_DIR / f"{ASSET_ID}_{vid}_emission.png", optimize=False)
        mount_mask.save(OUT_DIR / f"{ASSET_ID}_{vid}_mount_mask.png", optimize=False)
        rendered.append((vid, vname, albedo, emission, mount_mask, st))
        meta_variants.append((vid, vname, vdesc, weight, st))
        print(
            f"[{vid}] {vname}: bbox={st['bbox_w']}x{st['bbox_h']}@({st['bbox_x']},{st['bbox_y']}) "
            f"opaque={st['opaque_px']}px c0={st['c0_px']}px ({100*st['c0_px']/st['opaque_px']:.2f}%) "
            f"mount={st['mount_px']}px"
        )

    meta = build_metadata(meta_variants)
    (OUT_DIR / f"{ASSET_ID}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    sheet = build_preview_sheet(rendered)
    sheet.save(OUT_DIR / "preview_sheet.png", optimize=False)
    print(f"Wrote {ASSET_ID} assets and preview_sheet.png ({sheet.width}x{sheet.height}) -> {OUT_DIR}")


if __name__ == "__main__":
    main()
