#!/usr/bin/env python3
"""Deterministic 3D-relief pixel-art generator for the 12-piece Reef Rock Kit.

Generates 12 independently versioned reusable live rocks under assets/rocks/<rock_id>/versions/r1/
at 8 px/cm (1 px = 1.25 mm), plus per-rock manifests, READMEs, preview sheets, and a master
overview sheet assets/rocks/PREVIEW_ALL_ROCKS.png (with frag_disc_5cm r2 scale reference,
420 nm UV simulation, rotation/scale + dynamic normal-relight demo, and sample aquascape).

Every rock supports aquascape-setup scaling (0.6x-1.6x) and front-view rotation (-180..+180 deg)
with view-space normal maps (*_normal.png) for dynamic upper-left relighting, and locks permanently
after tank commit (immovable_after_commit: true, reset_only_rearrange: true).

Usage:
  python3 tools/assets/build_reef_rocks.py
"""
from __future__ import annotations

import json
import math
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
ROCKS_ROOT = REPO_ROOT / "assets" / "rocks"
FRAG_DISC_R2_PATH = (
    REPO_ROOT / "assets" / "substrates" / "frag_disc_5cm" / "versions" / "r2" / "frag_disc_5cm_v01.png"
)

PIXELS_PER_CM = 8
REV_ID = "r1"

# Curated 16-color hue-shifted weathered reef live-rock palette
PALETTE_LIST: List[Tuple[str, str, str]] = [
    ("R0", "#DCD7C9", "Peak sunlit limestone ridge & pore-lip catchlight"),
    ("R1", "#C9C3B4", "Sunlit chalky limestone crest"),
    ("R2", "#B5B0A1", "Warm pale reef limestone mid-light"),
    ("R3", "#9F9C8E", "Primary weathered marine limestone midtone"),
    ("R4", "#89887D", "Seasoned rock mid-shadow"),
    ("R5", "#73756E", "Shaded limestone slope"),
    ("R6", "#5D615E", "Deep rock shadow, pore bowls & upper-left sel-out"),
    ("R7", "#484E4E", "Karst cavities, underside folds & mid sel-out"),
    ("R8", "#353C40", "Deep cave crevices, fissures & lower sel-out"),
    ("R9", "#242B31", "Deepest occluded pits & bottom-right outline"),
    ("M1", "#8D8873", "Warm calcareous ledge mineral tint"),
    ("M2", "#6B7364", "Seasoned marine olive-slate crevice patina"),
    ("M3", "#525B54", "Deep damp crevice biofilm tone"),
    ("A1", "#9C788B", "Sunlit dusty mauve-pink coralline algae (CCA) highlight"),
    ("A2", "#7E5D71", "Weathered purple-plum coralline algae (CCA) midtone"),
    ("A3", "#5E475B", "Shaded coralline algae (CCA) ridge"),
]
PALETTE_HEX = {k: h for k, h, _ in PALETTE_LIST}


def hex_to_rgba(h: str, a: int = 255) -> Tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


COL = {k: hex_to_rgba(h) for k, h in PALETTE_HEX.items()}
LIMESTONE_RAMP = ["R9", "R8", "R7", "R6", "R5", "R4", "R3", "R2", "R1", "R0"]

# Fixed tank LED light direction in view space (+X right, +Y up, +Z toward viewer)
def _norm3(x: float, y: float, z: float) -> Tuple[float, float, float]:
    m = math.sqrt(x * x + y * y + z * z) or 1.0
    return (x / m, y / m, z / m)


LIGHT_DIR = _norm3(-0.42, 0.50, 0.76)


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def bayer4(x: int, y: int) -> float:
    m = (
        (0, 8, 2, 10),
        (12, 4, 14, 6),
        (3, 11, 1, 9),
        (15, 7, 13, 5),
    )
    return (m[y & 3][x & 3] + 0.5) / 16.0


def _hash2(ix: int, iy: int, seed: int) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n & 0xFFFFFF) / float(0xFFFFFF)


def vnoise(x: float, y: float, seed: int) -> float:
    ix = math.floor(x)
    iy = math.floor(y)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    a = _hash2(ix, iy, seed)
    b = _hash2(ix + 1, iy, seed)
    c = _hash2(ix, iy + 1, seed)
    d = _hash2(ix + 1, iy + 1, seed)
    return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy


def fbm(x: float, y: float, seed: int, octaves: int = 4) -> float:
    amp = 0.5
    freq = 1.0
    total = 0.0
    norm = 0.0
    for i in range(octaves):
        total += amp * vnoise(x * freq, y * freq, seed + i * 31)
        norm += amp
        amp *= 0.5
        freq *= 2.03
    return total / (norm or 1.0)


def ridged(x: float, y: float, seed: int, octaves: int = 3) -> float:
    amp = 0.55
    freq = 1.0
    total = 0.0
    norm = 0.0
    for i in range(octaves):
        n = vnoise(x * freq, y * freq, seed + i * 57)
        r = 1.0 - abs(2.0 * n - 1.0)
        total += amp * (r * r)
        norm += amp
        amp *= 0.5
        freq *= 2.07
    return total / (norm or 1.0)


def smin(a: float, b: float, k: float) -> float:
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def smax(a: float, b: float, k: float) -> float:
    return -smin(-a, -b, k)


def sd_ellipse(x: float, y: float, cx: float, cy: float, rx: float, ry: float, ang_deg: float = 0.0) -> float:
    """Normalized-ish signed distance in pixels (negative inside)."""
    dx, dy = x - cx, y - cy
    if abs(ang_deg) > 1e-4:
        a = math.radians(ang_deg)
        ca, sa = math.cos(a), math.sin(a)
        dx, dy = dx * ca + dy * sa, -dx * sa + dy * ca
    nx, ny = dx / rx, dy / ry
    k = math.hypot(nx, ny)
    return (k - 1.0) * min(rx, ry)


def sd_capsule(x: float, y: float, x0: float, y0: float, x1: float, y1: float, r0: float, r1: float) -> float:
    px, py = x - x0, y - y0
    bx, by = x1 - x0, y1 - y0
    l2 = bx * bx + by * by
    t = clamp((px * bx + py * by) / l2, 0.0, 1.0) if l2 > 1e-6 else 0.0
    r = r0 + (r1 - r0) * t
    return math.hypot(px - bx * t, py - by * t) - r


@dataclass
class RockSpec:
    asset_id: str
    name_en: str
    name_zh: str
    role: str
    physical_w_cm: float
    physical_h_cm: float
    canvas_w: int
    canvas_h: int
    seed: int
    description: str
    scale_range: Tuple[float, float] = (0.6, 1.6)
    has_swim_through_hole: bool = False
    strata_angle_deg: float = 4.0
    strata_freq: float = 0.16
    strata_weight: float = 0.55
    cca_threshold: float = 0.62
    pit_count: int = 12
    relief_scale: float = 1.0
    shape_fn: Optional[Callable[[float, float], Tuple[float, float]]] = None


def _make_rock_specs() -> List[RockSpec]:
    specs: List[RockSpec] = []

    # 1. rock_boulder_01 (120x88, ~14.0x9.5 cm)
    def s_boulder_01(x: float, y: float) -> Tuple[float, float]:
        d = sd_ellipse(x, y, 58, 49, 44, 27, -6)
        d = smin(d, sd_ellipse(x, y, 39, 34, 28, 18, -14), 8.0)  # upper-left terrace
        d = smin(d, sd_ellipse(x, y, 81, 47, 25, 22, 16), 9.0)   # right shoulder
        d = smin(d, sd_ellipse(x, y, 64, 62, 34, 15, 3), 8.0)    # organic rounded underside
        d = smax(d, -sd_ellipse(x, y, 83, 62, 12, 9, -20), 4.5)  # subtle karst pocket
        # Depth bias: slightly proud upper-left terrace
        bump = 4.0 * math.exp(-((x - 39) ** 2 / 700 + (y - 34) ** 2 / 260))
        bump -= 3.2 * math.exp(-((x - 80) ** 2 / 220 + (y - 59) ** 2 / 140))
        return d, bump

    specs.append(RockSpec(
        "rock_boulder_01", "Porous Karst Base Boulder", "多孔块状主基石", "foundation",
        14.0, 9.5, 120, 88, 101,
        "Asymmetric foundation live-rock boulder with an upper-left coral terrace and natural front-right karst pocket.",
        strata_angle_deg=-5.0, pit_count=16, relief_scale=1.12, shape_fn=s_boulder_01,
    ))

    # 2. rock_boulder_02 (112x80, ~12.5x9.0 cm)
    def s_boulder_02(x: float, y: float) -> Tuple[float, float]:
        d = sd_ellipse(x, y, 47, 50, 36, 19, -8)
        d = smin(d, sd_ellipse(x, y, 67, 32, 30, 17, 6), 8.5)
        d = smin(d, sd_ellipse(x, y, 78, 50, 22, 18, -12), 7.5)
        d = smin(d, sd_ellipse(x, y, 36, 37, 20, 14, -18), 7.0)
        d = smax(d, -sd_ellipse(x, y, 22, 60, 13, 8, 18), 4.0)
        bump = 3.6 * math.exp(-((x - 67) ** 2 / 550 + (y - 32) ** 2 / 200))
        return d, bump

    specs.append(RockSpec(
        "rock_boulder_02", "Stepped Terrace Live Rock", "阶梯岩块活石", "foundation",
        12.5, 9.0, 112, 80, 203,
        "Two-tier diagonal stepped boulder offering staggered coral placement shelves and shaded undercuts.",
        strata_angle_deg=9.0, pit_count=14, relief_scale=1.08, shape_fn=s_boulder_02,
    ))

    # 3. rock_boulder_03 (96x80, ~10.5x8.5 cm)
    def s_boulder_03(x: float, y: float) -> Tuple[float, float]:
        d = sd_ellipse(x, y, 48, 43, 35, 26, 4)
        d = smin(d, sd_ellipse(x, y, 35, 36, 20, 18, -15), 8.0)
        d = smin(d, sd_ellipse(x, y, 63, 46, 21, 18, 22), 8.0)
        d = smin(d, sd_ellipse(x, y, 49, 55, 26, 14, -3), 8.0)
        bump = 2.8 * math.exp(-((x - 43) ** 2 / 420 + (y - 34) ** 2 / 280))
        return d, bump

    specs.append(RockSpec(
        "rock_boulder_03", "Domed Porous Bommie Rock", "圆丘多孔礁石", "foundation",
        10.5, 8.5, 96, 80, 307,
        "Compact rounded coral-skeleton bommie stone sculpted organically on all sides for seamless 360-degree rotation.",
        strata_angle_deg=-3.0, pit_count=14, relief_scale=1.05, cca_threshold=0.59, shape_fn=s_boulder_03,
    ))

    # 4. rock_shelf_01 (144x64, ~17.0x6.5 cm)
    def s_shelf_01(x: float, y: float) -> Tuple[float, float]:
        d = sd_capsule(x, y, 22, 33, 121, 29, 15.0, 13.0)
        d = smin(d, sd_ellipse(x, y, 48, 30, 34, 15, -4), 9.0)
        d = smin(d, sd_ellipse(x, y, 96, 33, 30, 14, 5), 9.0)
        d = smin(d, sd_ellipse(x, y, 71, 41, 36, 12, 0), 8.0)
        d = smax(d, -sd_ellipse(x, y, 36, 49, 18, 7, 4), 4.0)
        d = smax(d, -sd_ellipse(x, y, 108, 49, 16, 7, -5), 4.0)
        bump = 3.2 * math.exp(-((y - 25) ** 2 / 80))
        return d, bump

    specs.append(RockSpec(
        "rock_shelf_01", "Wide Reef Shelf Plate", "宽幅平板造景石", "shelf",
        17.0, 6.5, 144, 64, 409,
        "Long undulating plating limestone slab; works as a horizontal coral table or rotated 90 degrees into a vertical reef wall.",
        strata_angle_deg=-2.0, strata_freq=0.22, pit_count=15, relief_scale=0.95, cca_threshold=0.60, shape_fn=s_shelf_01,
    ))

    # 5. rock_shelf_02 (128x72, ~14.5x7.5 cm)
    def s_shelf_02(x: float, y: float) -> Tuple[float, float]:
        d = sd_ellipse(x, y, 38, 41, 25, 21, -8)  # thick root left
        d = smin(d, sd_capsule(x, y, 46, 30, 108, 26, 15.0, 10.5), 9.0)  # cantilevered overhang
        d = smin(d, sd_ellipse(x, y, 92, 30, 22, 11, -6), 7.5)
        d = smax(d, -sd_ellipse(x, y, 86, 52, 26, 12, 4), 4.5)  # clean deep overhang undercut
        bump = 2.8 * math.exp(-((x - 76) ** 2 / 1100 + (y - 24) ** 2 / 90))
        return d, bump

    specs.append(RockSpec(
        "rock_shelf_02", "Cantilevered Overhang Shelf", "悬挑层架礁石", "shelf",
        14.5, 7.5, 128, 72, 503,
        "Thick left anchor mass tapering into a sweeping cantilevered right ledge ideal for shaded caves and high-PAR plating corals.",
        strata_angle_deg=-4.0, strata_freq=0.20, pit_count=13, relief_scale=1.0, shape_fn=s_shelf_02,
    ))

    # 6. rock_shelf_03 (120x72, ~13.5x8.0 cm)
    def s_shelf_03(x: float, y: float) -> Tuple[float, float]:
        d = sd_capsule(x, y, 22, 47, 88, 49, 12.5, 11.0)
        d = smin(d, sd_capsule(x, y, 39, 27, 101, 25, 12.0, 10.5), 6.0)
        d = smin(d, sd_ellipse(x, y, 60, 38, 24, 14, -4), 7.5)
        d = smax(d, -sd_ellipse(x, y, 24, 34, 10, 6, 8), 3.0)
        d = smax(d, -sd_ellipse(x, y, 98, 40, 13, 6, -5), 3.0)
        bump = 3.5 * math.exp(-((y - 23) ** 2 / 60)) - 2.6 * math.exp(-((y - 38) ** 2 / 35))
        return d, bump

    specs.append(RockSpec(
        "rock_shelf_03", "Double-Tier Reef Ledge", "双层阶梯平板石", "shelf",
        13.5, 8.0, 120, 72, 607,
        "Two fused offset plating limestone ledges with distinct bedding fissures for tiered coral placement.",
        strata_angle_deg=2.0, strata_freq=0.24, pit_count=14, relief_scale=1.05, shape_fn=s_shelf_03,
    ))

    # 7. rock_arch_01 (152x104, ~18.0x11.5 cm) — TRUE enclosed transparent cave tunnel hole!
    def s_arch_01(x: float, y: float) -> Tuple[float, float]:
        # Outer full ring/arch enclosing a clean open swim-through cave
        d = sd_capsule(x, y, 28, 72, 44, 30, 17.0, 15.0)               # left pillar
        d = smin(d, sd_capsule(x, y, 44, 30, 108, 28, 15.5, 15.0), 10.0)  # top bridge
        d = smin(d, sd_capsule(x, y, 108, 28, 124, 71, 15.0, 17.0), 10.0) # right pillar
        d = smin(d, sd_capsule(x, y, 28, 72, 124, 74, 15.5, 15.5), 11.0)  # lower rock sill (completes true hole!)
        d = smin(d, sd_ellipse(x, y, 74, 24, 26, 13, -3), 8.0)         # crest ridge
        # Carve wide clean swim-through tunnel opening (true alpha=0 hole)
        hole = sd_ellipse(x, y, 76, 54, 28, 17, -2)
        hole = smin(hole, sd_ellipse(x, y, 66, 58, 15, 12, 8), 5.0)
        hole = smin(hole, sd_ellipse(x, y, 86, 57, 15, 12, -8), 5.0)
        d = max(d, -hole)
        bump = 2.6 * math.exp(-((y - 26) ** 2 / 90))
        return d, bump

    specs.append(RockSpec(
        "rock_arch_01", "Natural Reef Arch", "海蚀拱门礁石", "arch",
        18.0, 11.5, 152, 104, 709,
        "Hero reef arch with an enclosed transparent swim-through cave opening for fish shelter and multi-elevation coral mounting.",
        has_swim_through_hole=True, strata_angle_deg=-3.0, pit_count=20, relief_scale=1.10, cca_threshold=0.59, shape_fn=s_arch_01,
    ))

    # 8. rock_arch_02 (136x88, ~15.5x9.5 cm) — Sleeker slanted cave bridge with off-center hole!
    def s_arch_02(x: float, y: float) -> Tuple[float, float]:
        d = sd_capsule(x, y, 28, 60, 48, 26, 14.5, 13.0)
        d = smin(d, sd_capsule(x, y, 48, 26, 98, 32, 13.0, 12.5), 9.0)
        d = smin(d, sd_capsule(x, y, 98, 32, 112, 62, 12.5, 14.0), 8.5)
        d = smin(d, sd_capsule(x, y, 28, 60, 112, 62, 12.0, 12.5), 9.0)
        d = smin(d, sd_ellipse(x, y, 44, 24, 18, 12, -14), 6.0)
        hole = sd_ellipse(x, y, 71, 48, 22, 13, 8)
        hole = smin(hole, sd_ellipse(x, y, 82, 50, 11, 9, -10), 4.0)
        d = max(d, -hole)
        bump = 2.5 * math.exp(-((x - 54) ** 2 / 480 + (y - 25) ** 2 / 80))
        return d, bump

    specs.append(RockSpec(
        "rock_arch_02", "Slanted Cave Bridge Rock", "斜跨洞穴桥石", "arch",
        15.5, 9.5, 136, 88, 811,
        "Asymmetric curved cave bridge with an off-center enclosed swim-through tunnel opening and smooth organic flanks.",
        has_swim_through_hole=True, strata_angle_deg=7.0, pit_count=17, relief_scale=1.06, shape_fn=s_arch_02,
    ))

    # 9. rock_spire_01 (80x128, ~8.5x14.5 cm)
    def s_spire_01(x: float, y: float) -> Tuple[float, float]:
        d = sd_capsule(x, y, 41, 104, 38, 22, 23.0, 9.5)
        d = smin(d, sd_ellipse(x, y, 29, 69, 17, 13, -15), 7.5)
        d = smin(d, sd_ellipse(x, y, 52, 54, 16, 12, 12), 7.0)
        d = smin(d, sd_ellipse(x, y, 42, 92, 25, 18, 4), 8.0)
        d = smax(d, -sd_ellipse(x, y, 60, 81, 11, 9, 10), 4.0)
        bump = 2.5 * math.exp(-((x - 36) ** 2 / 140 + (y - 36) ** 2 / 350))
        return d, bump

    specs.append(RockSpec(
        "rock_spire_01", "Vertical Karst Spire", "尖峰塔状礁石", "accent",
        8.5, 14.5, 80, 128, 919,
        "Tall vertical karst pinnacle with stepped side outcrops for high-PAR branching corals and dramatic vertical depth.",
        strata_angle_deg=-10.0, pit_count=14, relief_scale=1.15, cca_threshold=0.58, shape_fn=s_spire_01,
    ))

    # 10. rock_branch_01 (120x96, ~14.0x10.5 cm)
    def s_branch_01(x: float, y: float) -> Tuple[float, float]:
        # Root cluster + 3 distinctly forked fossilized Tonga limbs with crisp open air gaps
        d = sd_ellipse(x, y, 58, 72, 22, 13, -4)
        d = smin(d, sd_capsule(x, y, 56, 68, 22, 34, 10.5, 7.0), 6.0)   # left sweeping arm
        d = smin(d, sd_capsule(x, y, 36, 51, 28, 20, 6.0, 4.8), 4.5)    # upper-left sub-fork
        d = smin(d, sd_capsule(x, y, 58, 66, 60, 22, 11.0, 6.8), 6.0)   # central tall horn
        d = smin(d, sd_capsule(x, y, 64, 68, 98, 40, 10.0, 6.8), 6.0)   # right arm
        d = smin(d, sd_capsule(x, y, 81, 53, 89, 25, 5.8, 4.5), 4.5)    # upper-right sub-fork
        d = smin(d, sd_ellipse(x, y, 44, 74, 13, 9, 12), 5.5)
        d = smin(d, sd_ellipse(x, y, 75, 74, 13, 9, -12), 5.5)
        bump = 2.0 * math.exp(-((y - 28) ** 2 / 300))
        return d, bump

    specs.append(RockSpec(
        "rock_branch_01", "Tonga Branch Reef Cluster", "汤加鹿角枝状活石", "accent",
        14.0, 10.5, 120, 96, 1031,
        "Forked fossilized Tonga branch cluster with crisp negative space between limbs for open aquascape silhouettes.",
        strata_angle_deg=0.0, strata_freq=0.14, strata_weight=0.0, pit_count=12, relief_scale=1.12, cca_threshold=0.59, shape_fn=s_branch_01,
    ))

    # 11. rock_rubble_01 (72x48, ~7.5x5.0 cm)
    def s_rubble_01(x: float, y: float) -> Tuple[float, float]:
        d = sd_ellipse(x, y, 36, 25, 25, 14, -7)
        d = smin(d, sd_ellipse(x, y, 24, 23, 13, 10, -18), 6.0)
        d = smin(d, sd_ellipse(x, y, 48, 27, 13, 10, 16), 6.0)
        bump = 2.0 * math.exp(-((x - 31) ** 2 / 180 + (y - 19) ** 2 / 60))
        return d, bump

    specs.append(RockSpec(
        "rock_rubble_01", "Porous Reef Rubble (Flat)", "多孔碎活石（扁块）", "accent",
        7.5, 5.0, 72, 48, 1151,
        "Compact flat porous rubble stone for foreground scattering, base seam blending, and single-frag perches.",
        scale_range=(0.6, 1.8), strata_angle_deg=-6.0, strata_weight=0.35, pit_count=7, relief_scale=0.95, shape_fn=s_rubble_01,
    ))

    # 12. rock_rubble_02 (64x64, ~6.5x6.0 cm)
    def s_rubble_02(x: float, y: float) -> Tuple[float, float]:
        d = sd_ellipse(x, y, 32, 32, 20, 18, 14)
        d = smin(d, sd_ellipse(x, y, 24, 25, 12, 11, -24), 5.5)
        d = smin(d, sd_ellipse(x, y, 41, 37, 12, 11, 28), 5.5)
        d = smax(d, -sd_ellipse(x, y, 45, 21, 9, 8, -10), 3.5)
        bump = 2.4 * math.exp(-((x - 27) ** 2 / 120 + (y - 26) ** 2 / 110))
        return d, bump

    specs.append(RockSpec(
        "rock_rubble_02", "Angular Reef Rubble (Craggy)", "角状碎活石（棱块）", "accent",
        6.5, 6.0, 64, 64, 1277,
        "Angular craggy filler rubble stone shaped organically all around to scatter cleanly at any 360-degree roll.",
        scale_range=(0.6, 1.8), strata_angle_deg=18.0, strata_weight=0.15, pit_count=8, relief_scale=1.12, cca_threshold=0.54, shape_fn=s_rubble_02,
    ))

    return specs


def cleanup_silhouette(sil: List[List[bool]], w: int, h: int, keep_holes: bool) -> List[List[bool]]:
    """Remove stray 1-px orphan spurs; fill tiny 1-px pinholes unless intentional tunnel."""
    out = [row[:] for row in sil]
    for _ in range(2):
        nxt = [row[:] for row in out]
        for y in range(h):
            for x in range(w):
                nbrs = 0
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and out[ny][nx]:
                        nbrs += 1
                if out[y][x] and nbrs <= 1:
                    nxt[y][x] = False
                elif (not out[y][x]) and nbrs == 4:
                    nxt[y][x] = True
        out = nxt
    if not keep_holes:
        # Fill any accidental enclosed pocket on non-arch rocks
        seen = [[False] * w for _ in range(h)]
        q: deque[Tuple[int, int]] = deque()
        for x in range(w):
            for y in (0, h - 1):
                if not out[y][x] and not seen[y][x]:
                    seen[y][x] = True
                    q.append((x, y))
        for y in range(h):
            for x in (0, w - 1):
                if not out[y][x] and not seen[y][x]:
                    seen[y][x] = True
                    q.append((x, y))
        while q:
            cx, cy = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < w and 0 <= ny < h and not out[ny][nx] and not seen[ny][nx]:
                    seen[ny][nx] = True
                    q.append((nx, ny))
        for y in range(h):
            for x in range(w):
                if not out[y][x] and not seen[y][x]:
                    out[y][x] = True
    return out


def build_rock_images(spec: RockSpec) -> Tuple[Image.Image, Image.Image, Image.Image, Image.Image, Dict]:
    w, h = spec.canvas_w, spec.canvas_h
    seed = spec.seed
    assert spec.shape_fn is not None

    sd_field = [[99.0] * w for _ in range(h)]
    bump_field = [[0.0] * w for _ in range(h)]
    sil = [[False] * w for _ in range(h)]

    # Pass 1: organic signed distance field with craggy karst edge displacement
    for y in range(h):
        for x in range(w):
            base_d, bump = spec.shape_fn(float(x), float(y))
            warp_x = (fbm(x * 0.055, y * 0.055, seed + 11, 3) - 0.5) * 6.5
            warp_y = (fbm(x * 0.055, y * 0.055, seed + 73, 3) - 0.5) * 6.5
            crag = (ridged((x + warp_x) * 0.085, (y + warp_y) * 0.085, seed + 137, 3) - 0.48) * 5.8
            chip = (fbm(x * 0.16, y * 0.16, seed + 211, 2) - 0.5) * 2.4
            d = base_d - crag - chip
            sd_field[y][x] = d
            bump_field[y][x] = bump
            if 1 <= x <= w - 2 and 1 <= y <= h - 2 and d <= 0.0:
                sil[y][x] = True

    sil = cleanup_silhouette(sil, w, h, keep_holes=spec.has_swim_through_hole)

    # Pass 2: sculpted 3D relief height z(x, y)
    z_map = [[0.0] * w for _ in range(h)]
    ang_s = math.radians(spec.strata_angle_deg)
    ca_s, sa_s = math.cos(ang_s), math.sin(ang_s)
    fissure_map = [[False] * w for _ in range(h)]

    for y in range(h):
        for x in range(w):
            if not sil[y][x]:
                continue
            d_in = max(0.0, -sd_field[y][x])
            # Smooth rock dome profile tapering nicely near silhouette edges
            dome = math.sqrt(min(d_in, 16.0) / 16.0) * 11.0 + min(d_in, 24.0) * 0.22
            # Domain-warped karst facets & ridges
            wx = x + (fbm(x * 0.06, y * 0.06, seed + 301, 2) - 0.5) * 8.0
            wy = y + (fbm(x * 0.06, y * 0.06, seed + 347, 2) - 0.5) * 8.0
            ridge_h = (ridged(wx * 0.095, wy * 0.095, seed + 409, 3) - 0.35) * 6.5 * spec.relief_scale
            detail_h = (fbm(x * 0.17, y * 0.17, seed + 503, 2) - 0.5) * 2.2

            # Organic domain-warped limestone bedding fissures (broken up into natural pockets)
            strata_h = 0.0
            if spec.strata_weight > 0.0:
                sy_warp = (fbm(x * 0.045, y * 0.045, seed + 613, 3) - 0.5) * 14.0
                sy_rot = -x * sa_s + y * ca_s + sy_warp
                pocket_gate = fbm(x * 0.052, y * 0.052, seed + 677, 2)
                strata_wave = math.sin(sy_rot * spec.strata_freq * math.pi)
                if pocket_gate > 0.44:
                    if strata_wave < -0.80:
                        strata_h = -1.45 * spec.strata_weight
                        if strata_wave < -0.91 and d_in > 3.0 and pocket_gate > 0.54 and spec.strata_weight >= 0.35:
                            fissure_map[y][x] = True
                    elif strata_wave > 0.72:
                        strata_h = 0.65 * spec.strata_weight

            z_map[y][x] = dome + ridge_h + detail_h + strata_h + bump_field[y][x]

    # Pass 3: view-space unit normals & local concavity AO
    normals: List[List[Tuple[float, float, float]]] = [[(0.0, 0.0, 1.0)] * w for _ in range(h)]
    ao_map = [[0.0] * w for _ in range(h)]

    def sample_z(px: int, py: int) -> float:
        if 0 <= px < w and 0 <= py < h and sil[py][px]:
            return z_map[py][px]
        return 0.0

    for y in range(h):
        for x in range(w):
            if not sil[y][x]:
                continue
            gx = (sample_z(x + 1, y) - sample_z(x - 1, y)) * 0.5
            gy = (sample_z(x, y + 1) - sample_z(x, y - 1)) * 0.5
            # Screen +y is down -> view +Y is up (-gy)
            nx, ny, nz = _norm3(-gx * 0.85, gy * 0.85, 1.35)
            normals[y][x] = (nx, ny, nz)

            # Multi-radius concavity ambient occlusion
            s_acc = 0.0
            cnt = 0
            zc = z_map[y][x]
            for rad in (2, 4):
                for dx, dy in ((rad, 0), (-rad, 0), (0, rad), (0, -rad), (rad, rad), (-rad, -rad)):
                    nx_, ny_ = x + dx, y + dy
                    if 0 <= nx_ < w and 0 <= ny_ < h and sil[ny_][nx_]:
                        s_acc += z_map[ny_][nx_] - zc
                        cnt += 1
            ao_map[y][x] = clamp((s_acc / max(1, cnt)) * 0.095, -0.22, 0.36)

    def is_edge(x: int, y: int) -> bool:
        if not sil[y][x]:
            return False
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx_, ny_ = x + dx, y + dy
            if not (0 <= nx_ < w and 0 <= ny_ < h) or not sil[ny_][nx_]:
                return True
        return False

    # Pass 4: shade albedo with cohesive limestone ramp, biofilm accents & CCA clusters
    grid: List[List[Optional[str]]] = [[None] * w for _ in range(h)]
    pit_pixels: Set[Tuple[int, int]] = set()
    cca_pixels: Set[Tuple[int, int]] = set()

    for y in range(h):
        for x in range(w):
            if not sil[y][x]:
                continue
            nx, ny, nz = normals[y][x]
            ndotl = max(0.0, nx * LIGHT_DIR[0] + ny * LIGHT_DIR[1] + nz * LIGHT_DIR[2])
            # Slightly deeper ambient-rich limestone so pale frag discs & neon corals pop on top
            lit = 0.20 + 0.62 * ndotl - ao_map[y][x] * 1.15
            if fissure_map[y][x]:
                lit -= 0.19
            elif y + 1 < h and fissure_map[y + 1][x]:
                lit += 0.12

            # Restrained ordered dither at band edges only
            lit_d = lit + (bayer4(x, y) - 0.5) * 0.038
            idx = int(clamp(round(lit_d * 9.0), 0, 9))
            # Keep peak R0 crisp & rare (<3%)
            if idx == 9 and lit < 0.91:
                idx = 8
            c = LIMESTONE_RAMP[idx]

            # Subtle cohesive marine biofilm / warm mineral variation
            bio = fbm(x * 0.11, y * 0.11, seed + 709, 3)
            if ao_map[y][x] > 0.10 and idx in (3, 4) and bio > 0.50:
                c = "M2" if idx == 4 else "M3"
            elif ny > 0.18 and idx in (5, 6) and fbm(x * 0.09, y * 0.09, seed + 733, 2) > 0.62:
                c = "M1"

            # Cohesive Crustose Coralline Algae (CCA) blobs on sunlit upper ridges (~6-11%)
            wx = x + (fbm(x * 0.07, y * 0.07, seed + 809, 2) - 0.5) * 6.0
            wy = y + (fbm(x * 0.07, y * 0.07, seed + 827, 2) - 0.5) * 6.0
            cca_n = fbm(wx * 0.095, wy * 0.095, seed + 881, 3)
            if cca_n > spec.cca_threshold and ny > -0.18 and ao_map[y][x] < 0.09 and not fissure_map[y][x] and not is_edge(x, y):
                if idx >= 7:
                    c = "A1"
                elif idx >= 5:
                    c = "A2"
                else:
                    c = "A3"
                cca_pixels.add((x, y))

            grid[y][x] = c

    # Pass 5: deliberate karst micro-pits (1-2 px dark bowl + 1 px lower-right catchlight)
    candidates: List[Tuple[int, int]] = []
    for y in range(2, h - 2):
        for x in range(2, w - 2):
            if sil[y][x] and not is_edge(x, y) and sd_field[y][x] < -3.0:
                score = _hash2(x, y, seed + 991)
                if score > 0.90:
                    candidates.append((x, y))
    candidates.sort(key=lambda pt: _hash2(pt[0], pt[1], seed + 997), reverse=True)
    placed_pits: List[Tuple[int, int]] = []
    for px, py in candidates:
        if len(placed_pits) >= spec.pit_count:
            break
        if any(math.hypot(px - qx, py - qy) < 7.5 for qx, qy in placed_pits):
            continue
        placed_pits.append((px, py))
        deep = _hash2(px, py, seed + 1013) > 0.45
        grid[py][px] = "R9" if deep else "R8"
        pit_pixels.add((px, py))
        if deep and sil[py][px + 1] and not is_edge(px + 1, py):
            grid[py][px + 1] = "R7"
            pit_pixels.add((px + 1, py))
        if sil[py + 1][px + 1] and not is_edge(px + 1, py + 1):
            grid[py + 1][px + 1] = "R1" if deep else "R2"

    # Pass 6: clean 1 px selective colored outline around outer silhouette AND inner arch holes
    xs_all = [x for y in range(h) for x in range(w) if sil[y][x]]
    ys_all = [y for y in range(h) for x in range(w) if sil[y][x]]
    cx_m = sum(xs_all) / len(xs_all)
    cy_m = sum(ys_all) / len(ys_all)
    span_x = max(1.0, (max(xs_all) - min(xs_all)) * 0.5)
    span_y = max(1.0, (max(ys_all) - min(ys_all)) * 0.5)

    for y in range(h):
        for x in range(w):
            if not is_edge(x, y):
                continue
            nx_s = (x - cx_m) / span_x
            ny_s = (y - cy_m) / span_y
            # Inner cave roofs & lower undersides get darker crisp contrast
            score = 0.45 * nx_s + 0.72 * ny_s
            if score < -0.45:
                grid[y][x] = "R6"
            elif score < 0.05:
                grid[y][x] = "R7"
            elif score < 0.48:
                grid[y][x] = "R8"
            else:
                grid[y][x] = "R9"
            # Remove CCA flag on edge pixels
            cca_pixels.discard((x, y))

    # Build final RGBA images
    albedo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    emission = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    normal_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    mount_mask = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    pa, pe, pn, pm = albedo.load(), emission.load(), normal_img.load(), mount_mask.load()
    mount_count = 0
    emi_count = 0
    r0_count = 0

    for y in range(h):
        for x in range(w):
            k = grid[y][x]
            if k is None:
                continue
            pa[x, y] = COL[k]
            if k == "R0":
                r0_count += 1

            nx, ny, nz = normals[y][x]
            pn[x, y] = (
                int(clamp(round((nx * 0.5 + 0.5) * 255.0), 0, 255)),
                int(clamp(round((ny * 0.5 + 0.5) * 255.0), 0, 255)),
                int(clamp(round((nz * 0.5 + 0.5) * 255.0), 0, 255)),
                255,
            )

            # Subtle 420nm actinic coralline fluorescence strictly on A1/A2 pixels
            if (x, y) in cca_pixels:
                if k == "A1":
                    pe[x, y] = (200, 75, 120, 215)
                    emi_count += 1
                elif k == "A2":
                    pe[x, y] = (168, 59, 100, 170)
                    emi_count += 1

            # Organic upward/front-facing mounting ledges (excludes edges, pits & overhangs)
            if (
                not is_edge(x, y)
                and (x, y) not in pit_pixels
                and not fissure_map[y][x]
                and ny > 0.08
                and nz > 0.30
                and ao_map[y][x] < 0.14
            ):
                pm[x, y] = (255, 255, 255, 255)
                mount_count += 1

    # Fallback guarantee: if a narrow vertical spire has very steep sides, loosen ny slightly
    if mount_count < 60:
        for y in range(h):
            for x in range(w):
                if sil[y][x] and not is_edge(x, y) and (x, y) not in pit_pixels:
                    nx, ny, nz = normals[y][x]
                    if ny > -0.02 and nz > 0.35 and pm[x, y][3] == 0:
                        pm[x, y] = (255, 255, 255, 255)
                        mount_count += 1

    # Bounding box & pivots
    min_x, max_x = min(xs_all), max(xs_all)
    min_y, max_y = min(ys_all), max(ys_all)
    bot_xs = [x for x in range(w) if sil[max_y][x]]
    base_y = max_y - 3.0

    # Check if arch rock truly has an enclosed interior transparent hole
    has_hole = _detect_enclosed_hole(sil, w, h)
    stats = {
        "bbox_x": min_x,
        "bbox_y": min_y,
        "bbox_w": max_x - min_x + 1,
        "bbox_h": max_y - min_y + 1,
        "opaque_px": len(xs_all),
        "r0_px": r0_count,
        "cca_px": len(cca_pixels),
        "emi_px": emi_count,
        "mount_px": mount_count,
        "rotation_pivot_px": [round(cx_m, 2), round(cy_m, 2)],
        "base_center_px": [round(cx_m, 2), round(base_y, 2)],
        "bottom_edge_px": [round(sum(bot_xs) / len(bot_xs), 2), float(max_y)],
        "has_enclosed_hole": has_hole,
    }
    return albedo, emission, normal_img, mount_mask, stats


def _detect_enclosed_hole(sil: List[List[bool]], w: int, h: int) -> bool:
    seen = [[False] * w for _ in range(h)]
    q: deque[Tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if not sil[y][x] and not seen[y][x]:
                seen[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not sil[y][x] and not seen[y][x]:
                seen[y][x] = True
                q.append((x, y))
    while q:
        cx, cy = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and not sil[ny][nx] and not seen[ny][nx]:
                seen[ny][nx] = True
                q.append((nx, ny))
    hole_px = sum(1 for y in range(h) for x in range(w) if not sil[y][x] and not seen[y][x])
    return hole_px >= 25


def simulate_actinic(
    albedo: Image.Image, emission: Image.Image, reflectance: float = 0.48, emi_intensity: float = 0.45
) -> Image.Image:
    out = Image.new("RGBA", albedo.size, (0, 0, 0, 0))
    pa, pe, po = albedo.load(), emission.load(), out.load()
    tint = (0.22, 0.42, 0.92)
    for y in range(albedo.height):
        for x in range(albedo.width):
            r, g, b, a = pa[x, y]
            if a == 0:
                continue
            er, eg, eb, ea = pe[x, y]
            ef = (ea / 255.0) * emi_intensity
            po[x, y] = (
                int(clamp(r * tint[0] * reflectance + er * ef, 0, 255)),
                int(clamp(g * tint[1] * reflectance + eg * ef, 0, 255)),
                int(clamp(b * tint[2] * reflectance + eb * ef, 0, 255)),
                255,
            )
    return out


def transform_and_relight(
    albedo: Image.Image,
    normal_img: Image.Image,
    rot_cw_deg: float,
    scale: float = 1.0,
    flip_x: bool = False,
) -> Image.Image:
    """Nearest-neighbor scale + CW front-view rotation with view-space normal relighting."""
    sw, sh = albedo.size
    pa, pn = albedo.load(), normal_img.load()

    # Exact integer-friendly bounding box for rotated scaled sprite
    rad = math.radians(rot_cw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    diag = math.ceil(math.hypot(sw, sh) * scale) + 4
    out = Image.new("RGBA", (diag, diag), (0, 0, 0, 0))
    po = out.load()
    scx, scy = (sw - 1) * 0.5, (sh - 1) * 0.5
    dcx, dcy = (diag - 1) * 0.5, (diag - 1) * 0.5

    for dy in range(diag):
        for dx in range(diag):
            # Inverse CW screen rotation (dx, dy) -> source offset (rx, ry)
            ox = (dx - dcx) / scale
            oy = (dy - dcy) / scale
            rx = ox * ca + oy * sa
            ry = -ox * sa + oy * ca
            if flip_x:
                rx = -rx
            sx = int(round(scx + rx))
            sy = int(round(scy + ry))
            if not (0 <= sx < sw and 0 <= sy < sh):
                continue
            r, g, b, a = pa[sx, sy]
            if a == 0:
                continue
            nr, ng, nb, _na = pn[sx, sy]
            nx = (nr / 255.0) * 2.0 - 1.0
            ny = (ng / 255.0) * 2.0 - 1.0
            nz = (nb / 255.0) * 2.0 - 1.0
            orig_ndotl = clamp(nx * LIGHT_DIR[0] + ny * LIGHT_DIR[1] + nz * LIGHT_DIR[2], 0.08, 1.0)
            # Apply flip_x then CW rotation in view space (+Y up)
            rnx = -nx if flip_x else nx
            rot_nx = rnx * ca + ny * sa
            rot_ny = -rnx * sa + ny * ca
            rot_ndotl = clamp(rot_nx * LIGHT_DIR[0] + rot_ny * LIGHT_DIR[1] + nz * LIGHT_DIR[2], 0.08, 1.0)
            mul = clamp(1.0 + 0.62 * (rot_ndotl - orig_ndotl), 0.55, 1.38)
            po[dx, dy] = (
                int(clamp(round(r * mul), 0, 255)),
                int(clamp(round(g * mul), 0, 255)),
                int(clamp(round(b * mul), 0, 255)),
                255,
            )
    # Trim excess transparent border cleanly
    bbox = out.getbbox()
    return out.crop(bbox) if bbox else out


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/freefont/FreeMonoBold.ttf" if bold else "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()  # type: ignore[return-value]


def build_rock_preview(
    spec: RockSpec,
    albedo: Image.Image,
    emission: Image.Image,
    normal_img: Image.Image,
    mount_mask: Image.Image,
    stats: Dict,
) -> Image.Image:
    w, h = spec.canvas_w, spec.canvas_h
    zoom = 3 if max(w, h) >= 120 else 4
    cw, ch = w * zoom, h * zoom
    pad = 20
    gap = 16
    row_lbl = 22
    header_h = 74
    total_w = pad * 2 + cw * 3 + gap * 2
    total_h = header_h + 2 * (row_lbl + ch + 16) + 96

    sheet = Image.new("RGBA", (total_w, total_h), (11, 16, 22, 255))
    d = ImageDraw.Draw(sheet)
    f_title = load_font(19, bold=True)
    f_sub = load_font(12, bold=False)
    f_lbl = load_font(12, bold=True)

    d.text((pad, 16), f"coral_tank | {spec.asset_id} (r1 LATEST) — {zoom}x Review Sheet", font=f_title, fill=(232, 238, 244, 255))
    d.text(
        (pad, 44),
        f"{spec.physical_w_cm}x{spec.physical_h_cm} cm | {w}x{h} px @ 8 px/cm | role: {spec.role} | hole: {stats['has_enclosed_hole']} | LOCKED after commit",
        font=f_sub,
        fill=(148, 166, 184, 255),
    )
    d.line([(pad, header_h - 8), (total_w - pad, header_h - 8)], fill=(40, 52, 66, 255), width=2)

    uv_img = simulate_actinic(albedo, emission, 0.48, 0.45)

    # Mount mask + rotation pivot overlay
    mnt_base = albedo.resize((cw, ch), Image.Resampling.NEAREST)
    ov = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    pm = mount_mask.load()
    for y in range(h):
        for x in range(w):
            if pm[x, y][3] == 255:
                od.rectangle([x * zoom, y * zoom, (x + 1) * zoom - 1, (y + 1) * zoom - 1], fill=(46, 224, 152, 92))
    mnt_img = Image.alpha_composite(mnt_base, ov)
    md = ImageDraw.Draw(mnt_img)
    rpx = (stats["rotation_pivot_px"][0] + 0.5) * zoom
    rpy = (stats["rotation_pivot_px"][1] + 0.5) * zoom
    md.line([(rpx - 12, rpy), (rpx + 12, rpy)], fill=(64, 210, 255, 240), width=2)
    md.line([(rpx, rpy - 12), (rpx, rpy + 12)], fill=(64, 210, 255, 240), width=2)
    md.ellipse([rpx - 5, rpy - 5, rpx + 5, rpy + 5], outline=(255, 255, 255, 255), width=1)

    rot_img = transform_and_relight(albedo, normal_img, rot_cw_deg=45.0, scale=0.85, flip_x=False)
    rot_z = rot_img.resize((min(cw - 8, rot_img.width * zoom), min(ch - 8, rot_img.height * zoom)), Image.Resampling.NEAREST)

    panels = [
        ("1. Daylight — Dark Reef Water", (14, 30, 46, 255), albedo.resize((cw, ch), Image.Resampling.NEAREST)),
        ("2. Daylight — Aragonite Sand", (203, 191, 160, 255), albedo.resize((cw, ch), Image.Resampling.NEAREST)),
        ("3. Actinic UV 420nm (Coralline)", (8, 12, 28, 255), uv_img.resize((cw, ch), Image.Resampling.NEAREST)),
        ("4. View-Space Normal Map", (20, 24, 32, 255), normal_img.resize((cw, ch), Image.Resampling.NEAREST)),
        (f"5. mount_mask ({stats['mount_px']} px) + pivot", (22, 30, 38, 255), mnt_img),
        ("6. Rot +45° / 0.85x + Relight", (14, 30, 46, 255), rot_z),
    ]

    for i, (lbl, bg, img) in enumerate(panels):
        col_i = i % 3
        row_i = i // 3
        bx = pad + col_i * (cw + gap)
        by = header_h + row_i * (row_lbl + ch + 16)
        d.text((bx, by + 2), lbl, font=f_lbl, fill=(192, 212, 232, 255))
        y_box = by + row_lbl
        d.rectangle([bx, y_box, bx + cw - 1, y_box + ch - 1], fill=bg, outline=(52, 66, 80, 255), width=2)
        sheet.alpha_composite(img, (bx + (cw - img.width) // 2, y_box + (ch - img.height) // 2))

    # Footer 1x strip
    fy = header_h + 2 * (row_lbl + ch + 16)
    d.text((pad, fy + 2), f"1x Native Strip (opaque={stats['opaque_px']} px, CCA={stats['cca_px']} px, R0={stats['r0_px']} px)", font=f_lbl, fill=(214, 224, 236, 255))
    sx = pad
    for bg in ((14, 30, 46, 255), (203, 191, 160, 255)):
        bx_w = max(w + 24, 96)
        bx_h = max(h + 12, 60)
        if bx_h > 64:
            # Fit cleanly within footer strip
            sc = 60 / h
            im1 = albedo.resize((max(1, int(w * sc)), 60), Image.Resampling.NEAREST)
            bx_h = 66
        else:
            im1 = albedo
        d.rectangle([sx, fy + 22, sx + bx_w, fy + 22 + bx_h], fill=bg, outline=(52, 66, 80, 255), width=1)
        sheet.alpha_composite(im1, (sx + (bx_w - im1.width) // 2, fy + 22 + (bx_h - im1.height) // 2))
        sx += bx_w + 14

    return sheet


def build_master_overview(
    items: Sequence[Tuple[RockSpec, Image.Image, Image.Image, Image.Image, Image.Image, Dict]]
) -> Image.Image:
    disc = Image.open(FRAG_DISC_R2_PATH).convert("RGBA") if FRAG_DISC_R2_PATH.is_file() else None
    z = 2  # Uniform 2x nearest-neighbor scale across all 12 rocks + 5cm frag disc!
    total_w = 1360
    pad = 24

    # Compute clean canvas height
    header_h = 92
    grid_h = 3 * 250 + 28  # 3 rows x 4 rocks @ 2x scale
    uv_row_h = 200
    demo_row_h = 270
    scape_h = 330
    pal_h = 84
    total_h = header_h + grid_h + uv_row_h + demo_row_h + scape_h + pal_h

    sheet = Image.new("RGBA", (total_w, total_h), (10, 15, 22, 255))
    d = ImageDraw.Draw(sheet)

    f_title = load_font(24, bold=True)
    f_sub = load_font(13, bold=False)
    f_sec = load_font(16, bold=True)
    f_lbl = load_font(12, bold=True)
    f_tiny = load_font(11, bold=False)

    d.text((pad, 18), "coral_tank | Reusable Reef Rock Kit (12 Rocks, r1 LATEST)", font=f_title, fill=(232, 238, 244, 255))
    d.text(
        (pad, 52),
        "8 px/cm | Uniform 2x preview vs frag_disc_5cm (r2, 5 cm) | Scale 0.6x–1.6x, Front Roll ±180°, Dynamic Normal Relight | LOCKED after commit",
        font=f_sub,
        fill=(148, 166, 184, 255),
    )
    d.line([(pad, header_h - 10), (total_w - pad, header_h - 10)], fill=(40, 52, 66, 255), width=2)

    # Section 1: All 12 rocks at uniform 2x scale (3x4 grid)
    by = header_h + 6
    d.text((pad, by), "1. ALL 12 REEF ROCK ARCHETYPES — Uniform 2x Scale (with 5 cm frag_disc_5cm r2 reference in corner)", font=f_sec, fill=(120, 204, 255, 255))
    by += 28
    cw, ch, gap = 316, 224, 16
    for i, (spec, alb, _emi, _nrm, _mnt, st) in enumerate(items):
        col_i = i % 4
        row_i = i // 4
        x0 = pad + col_i * (cw + gap)
        y0 = by + row_i * (ch + 16)
        d.rectangle([x0, y0, x0 + cw - 1, y0 + ch - 1], fill=(14, 30, 46, 255), outline=(48, 62, 78, 255), width=2)
        spr = alb.resize((spec.canvas_w * z, spec.canvas_h * z), Image.Resampling.NEAREST)
        if spr.width > cw - 16 or spr.height > ch - 46:
            sc = min((cw - 16) / spr.width, (ch - 46) / spr.height)
            spr = alb.resize((int(spec.canvas_w * z * sc), int(spec.canvas_h * z * sc)), Image.Resampling.NEAREST)
        off_x = (cw - spr.width) // 2 - (28 if i == 0 and disc is not None else 0)
        sheet.alpha_composite(spr, (x0 + off_x, y0 + 24 + (ch - 48 - spr.height) // 2))
        if i == 0 and disc is not None:
            d_big = disc.resize((int(disc.width * 1.45), int(disc.height * 1.45)), Image.Resampling.NEAREST)
            # Show true 2x scale disc in clean lower-right margin (no overlap with boulder pocket)
            d_true = disc.resize((disc.width * z, disc.height * z), Image.Resampling.NEAREST)
            d_ref = d_true if spr.width + d_true.width < cw - 10 else d_big
            sheet.alpha_composite(d_ref, (x0 + cw - d_ref.width - 4, y0 + ch - d_ref.height - 22))
            d.text((x0 + cw - 78, y0 + ch - 18), "5cm (r2)", font=f_tiny, fill=(224, 214, 188, 255))
        d.text((x0 + 8, y0 + 5), f"{spec.asset_id}  [{spec.role}]", font=f_lbl, fill=(235, 240, 245, 255))
        d.text((x0 + 8, y0 + ch - 18), f"{spec.physical_w_cm}x{spec.physical_h_cm}cm | {spec.canvas_w}x{spec.canvas_h}px | hole:{'Y' if st['has_enclosed_hole'] else 'N'}", font=f_tiny, fill=(154, 174, 194, 255))

    # Section 2: Actinic UV 420nm strip (6 featured rocks across roles)
    y_uv = by + 3 * (ch + 16) + 12
    d.line([(pad, y_uv - 8), (total_w - pad, y_uv - 8)], fill=(40, 52, 66, 255), width=2)
    d.text((pad, y_uv), "2. ACTINIC UV 420nm STRIP (Subtle Coralline Algae Biofluorescence, has_emission: true)", font=f_sec, fill=(168, 132, 255, 255))
    y_uv += 28
    featured_idx = [0, 3, 6, 8, 9, 10]
    ub_w = (total_w - pad * 2 - 5 * 14) // 6
    ub_h = 148
    for j, fi in enumerate(featured_idx):
        spec, alb, emi, _nrm, _mnt, _st = items[fi]
        x0 = pad + j * (ub_w + 14)
        d.rectangle([x0, y_uv, x0 + ub_w - 1, y_uv + ub_h - 1], fill=(7, 11, 26, 255), outline=(66, 82, 112, 255), width=2)
        uv_spr = simulate_actinic(alb, emi, 0.48, 0.45)
        sc = min((ub_w - 18) / spec.canvas_w, (ub_h - 32) / spec.canvas_h, 2.0)
        sz = uv_spr.resize((max(1, int(spec.canvas_w * sc)), max(1, int(spec.canvas_h * sc))), Image.Resampling.NEAREST)
        sheet.alpha_composite(sz, (x0 + (ub_w - sz.width) // 2, y_uv + 8 + (ub_h - 28 - sz.height) // 2))
        d.text((x0 + 8, y_uv + ub_h - 18), spec.asset_id, font=f_tiny, fill=(164, 184, 224, 255))

    # Section 3: Front-View Rotation + Scale + Dynamic Normal-Map Relighting Demo
    y_dm = y_uv + ub_h + 22
    d.line([(pad, y_dm - 8), (total_w - pad, y_dm - 8)], fill=(40, 52, 66, 255), width=2)
    d.text((pad, y_dm), "3. FRONT-VIEW ROTATION, SCALE & DYNAMIC NORMAL-MAP RELIGHTING (LED light stays fixed top-left)", font=f_sec, fill=(104, 224, 172, 255))
    y_dm += 28
    demos = [
        (3, 0.0, 0.85, "shelf_01  0° / 0.85x"),
        (3, 35.0, 0.85, "shelf_01 +35° / 0.85x"),
        (3, 90.0, 0.80, "shelf_01 +90° cliff"),
        (6, 0.0, 0.78, "arch_01   0° / 0.78x"),
        (6, 180.0, 0.78, "arch_01 180° flipped"),
        (9, -45.0, 0.90, "branch_01 -45° / 0.9x"),
        (9, 60.0, 0.95, "branch_01 +60° / 0.95x"),
    ]
    dm_w = (total_w - pad * 2 - (len(demos) - 1) * 12) // len(demos)
    dm_h = 210
    for j, (fi, deg, scl, label) in enumerate(demos):
        spec, alb, _emi, nrm, _mnt, _st = items[fi]
        x0 = pad + j * (dm_w + 12)
        d.rectangle([x0, y_dm, x0 + dm_w - 1, y_dm + dm_h - 1], fill=(14, 30, 46, 255), outline=(52, 66, 80, 255), width=2)
        tr = transform_and_relight(alb, nrm, rot_cw_deg=deg, scale=scl, flip_x=False)
        fit = min((dm_w - 14) / tr.width, (dm_h - 32) / tr.height, 2.0)
        sz = tr.resize((max(1, int(tr.width * fit)), max(1, int(tr.height * fit))), Image.Resampling.NEAREST)
        sheet.alpha_composite(sz, (x0 + (dm_w - sz.width) // 2, y_dm + 8 + (dm_h - 30 - sz.height) // 2))
        d.text((x0 + 6, y_dm + dm_h - 18), label, font=f_tiny, fill=(198, 224, 214, 255))

    # Section 4: Grounded Sample Reef Aquascape Composition (layered rocks + 3 frag_disc_5cm r2)
    y_sc = y_dm + dm_h + 22
    d.line([(pad, y_sc - 8), (total_w - pad, y_sc - 8)], fill=(40, 52, 66, 255), width=2)
    d.text((pad, y_sc), "4. SAMPLE AQUASCAPE COMPOSITION (Scale + Front Rotation + 3× frag_disc_5cm r2 perched on ledges)", font=f_sec, fill=(255, 200, 96, 255))
    y_sc += 28
    sc_w, sc_h = total_w - pad * 2, 276
    scape = Image.new("RGBA", (sc_w, sc_h), (11, 24, 40, 255))
    sd = ImageDraw.Draw(scape)
    for band_y in range(0, sc_h - 46, 12):
        t = band_y / float(sc_h - 46)
        r = int(20 - 10 * t)
        g = int(52 - 28 * t)
        b = int(84 - 44 * t)
        sd.rectangle([0, band_y, sc_w, band_y + 12], fill=(r, g, b, 255))
    sd.rectangle([0, sc_h - 46, sc_w, sc_h], fill=(192, 178, 146, 255))
    sd.rectangle([0, sc_h - 46, sc_w, sc_h - 40], fill=(166, 152, 122, 255))
    sd.rectangle([0, sc_h - 20, sc_w, sc_h], fill=(176, 162, 132, 255))

    by_map = {s.asset_id: (a, n) for s, a, _e, n, _m, _st in items}
    layers = [
        ("rock_spire_01", 1075, 236, -6.0, 1.38, False),
        ("rock_branch_01", 150, 234, -12.0, 1.35, False),
        ("rock_boulder_01", 275, 242, 4.0, 1.50, False),
        ("rock_shelf_01", 335, 178, -6.0, 1.18, False),
        ("rock_arch_01", 615, 244, 0.0, 1.65, False),
        ("rock_boulder_02", 855, 244, -6.0, 1.30, True),
        ("rock_shelf_02", 905, 198, -4.0, 1.35, False),
        ("rock_rubble_01", 465, 246, 6.0, 1.25, False),
        ("rock_rubble_02", 765, 248, 22.0, 1.15, False),
        ("rock_rubble_01", 1155, 250, -10.0, 1.10, True),
    ]
    for rid, px, bot_y, deg, scl, flp in layers:
        ra, rn = by_map[rid]
        tr = transform_and_relight(ra, rn, rot_cw_deg=deg, scale=scl, flip_x=flp)
        scape.alpha_composite(tr, (int(px - tr.width // 2), int(bot_y - tr.height)))
    if disc is not None:
        # Perched cleanly on flat upper sunlit ledges of shelf_01, arch_01, and shelf_02
        d1 = disc.resize((int(disc.width * 1.05), int(disc.height * 1.05)), Image.Resampling.NEAREST)
        scape.alpha_composite(d1, (312, 99))
        scape.alpha_composite(d1, (592, 66))
        scape.alpha_composite(d1, (892, 102))

    sheet.alpha_composite(scape, (pad, y_sc))
    d.rectangle([pad, y_sc, pad + sc_w - 1, y_sc + sc_h - 1], outline=(56, 74, 92, 255), width=2)

    # Palette swatches row
    y_pal = y_sc + sc_h + 18
    d.text((pad, y_pal), "16-COLOR WEATH. REEF LIVE-ROCK + CORALLINE ALGAE PALETTE:", font=f_tiny, fill=(166, 184, 202, 255))
    sw_w = (total_w - pad * 2 - 15 * 5) // 16
    for i, (pk, ph, _desc) in enumerate(PALETTE_LIST):
        px0 = pad + i * (sw_w + 5)
        d.rectangle([px0, y_pal + 16, px0 + sw_w, y_pal + 38], fill=hex_to_rgba(ph), outline=(72, 86, 100, 255), width=1)
        lum = sum(hex_to_rgba(ph)[:3]) / 3.0
        tc = (18, 22, 26, 255) if lum > 130 else (238, 242, 246, 255)
        d.text((px0 + 4, y_pal + 20), pk, font=f_tiny, fill=tc)
        d.text((px0 + 2, y_pal + 41), ph, font=f_tiny, fill=(160, 176, 192, 255))

    return sheet


def write_rock_docs_and_meta(
    spec: RockSpec, stats: Dict, asset_dir: Path, rev_dir: Path
) -> Dict:
    aid = spec.asset_id
    meta = {
        "schema_version": "1.1",
        "asset_id": aid,
        "version": REV_ID,
        "status": "latest",
        "created_at": "2026-12-20",
        "revision_notes": f"Initial reusable reef rock archetype ({spec.role}). Scalable, front-view rotatable with dynamic normal-map relighting, permanently locked after tank commit.",
        "display_name": spec.name_en,
        "display_name_zh": spec.name_zh,
        "category": "rocks",
        "rock_role": spec.role,
        "material": "porous_aragonite_reef_limestone",
        "condition": "seasoned_with_coralline_algae",
        "description": spec.description,
        "has_swim_through_hole": spec.has_swim_through_hole,
        "physical": {
            "width_cm": spec.physical_w_cm,
            "height_cm": spec.physical_h_cm,
            "diameter_cm": spec.physical_w_cm,
            "thickness_cm": spec.physical_h_cm,
            "shape": f"reef_rock_{spec.role}",
            "pixels_per_cm": PIXELS_PER_CM,
        },
        "placement_rules": {
            "placement_phase": "aquascape_setup",
            "immovable_after_commit": True,
            "reset_only_rearrange": True,
            "scalable": True,
            "scale_range": list(spec.scale_range),
            "rotatable_front_view": True,
            "rotation_axis": "camera_view_z_roll",
            "rotation_range_deg": [-180.0, 180.0],
            "rotation_pivot": "rotation_pivot_px",
            "allow_flip_x": True,
            "dynamic_relight_with_normal_map": True,
        },
        "projection": {
            "style": "2.5d_front_elevated_aquarium",
            "top_ellipse_aspect": 0.45,
            "camera_elevation_deg": 26.74,
            "key_light_direction": "top_left",
            "baked_floor_shadow": False,
        },
        "sprite": {
            "canvas_px": [spec.canvas_w, spec.canvas_h],
            "visible_bounds_px": {
                "x": stats["bbox_x"],
                "y": stats["bbox_y"],
                "w": stats["bbox_w"],
                "h": stats["bbox_h"],
            },
            "resampling": "nearest",
            "alpha_mode": "binary_0_255",
        },
        "pivots": {
            "rotation_pivot_px": stats["rotation_pivot_px"],
            "base_center_px": stats["base_center_px"],
            "bottom_edge_px": stats["bottom_edge_px"],
            "notes": "Rotate and scale around rotation_pivot_px during aquascape setup. Use base_center_px for Y-depth sorting and lock permanently after tank commit.",
        },
        "mountable_surface": {
            "anchor_control": "external",
            "surface_plane": "organic_top_ledges",
            "rotation_aware_normal_recompute": True,
            "min_upward_ny_after_rotation": 0.12,
            "mask_convention": "RGBA #FFFFFF (alpha=255) marks intact upward/front-facing mounting ledges in the unrotated pose. Combine with rotated *_normal.png after front-view rotation.",
        },
        "uv_fluorescence": {
            "dual_layer_enabled": True,
            "has_emission": True,
            "actinic_albedo_reflectance": 0.48,
            "default_emission_intensity": 0.45,
            "notes": "Subtle magenta/plum fluorescence strictly on crustose coralline algae (A1/A2) patches under 420 nm actinic light.",
        },
        "palette": [{"key": k, "hex": h, "role": role} for k, h, role in PALETTE_LIST],
        "variants": [
            {
                "id": "v01",
                "name": "default_weathered",
                "description": spec.description,
                "weight": 1.0,
                "albedo": f"{aid}_v01.png",
                "emission": f"{aid}_v01_emission.png",
                "normal": f"{aid}_v01_normal.png",
                "mount_mask": f"{aid}_v01_mount_mask.png",
                "mount_area_px": stats["mount_px"],
                "opaque_area_px": stats["opaque_px"],
                "visible_bounds_px": {
                    "x": stats["bbox_x"],
                    "y": stats["bbox_y"],
                    "w": stats["bbox_w"],
                    "h": stats["bbox_h"],
                },
            }
        ],
        "preview_sheet": "preview_sheet.png",
        "generator": "tools/assets/build_reef_rocks.py",
    }
    (rev_dir / f"{aid}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    manifest = {
        "schema_version": "1.1",
        "asset_id": aid,
        "display_name": spec.name_en,
        "display_name_zh": spec.name_zh,
        "category": "rocks",
        "rock_role": spec.role,
        "latest_version": REV_ID,
        "latest_metadata": f"versions/{REV_ID}/{aid}.json",
        "testing_policy": "All tests MUST run against latest_version.",
        "versions": [
            {
                "version": REV_ID,
                "status": "latest",
                "created_at": "2026-12-20",
                "label": f"{spec.name_zh} ({spec.physical_w_cm}×{spec.physical_h_cm} cm, rotatable + scalable, locked after commit)",
                "metadata": f"versions/{REV_ID}/{aid}.json",
                "preview_sheet": f"versions/{REV_ID}/preview_sheet.png",
                "canvas_px": [spec.canvas_w, spec.canvas_h],
            }
        ],
    }
    (asset_dir / f"{aid}.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    readme = f"""# `{aid}` — {spec.name_zh}（{spec.name_en}）

> **Testing Rule（所有测试均使用最新版本进行）**: Always resolve this asset through [`{aid}.json`]({aid}.json) or [`assets/catalog.json`](../../catalog.json) → `latest_version` (`{REV_ID}`).

![{aid} {REV_ID} preview](versions/{REV_ID}/preview_sheet.png)

## 1. Specs

| Field | Value |
| --- | --- |
| Asset ID | `{aid}` |
| Role | `{spec.role}` |
| Physical Size | `{spec.physical_w_cm} cm × {spec.physical_h_cm} cm` (`8 px/cm`) |
| Canvas / Visible BBox | `{spec.canvas_w} × {spec.canvas_h} px` / `{stats['bbox_w']} × {stats['bbox_h']} px` |
| Swim-through Hole | `{spec.has_swim_through_hole}` (detected enclosed hole: `{stats['has_enclosed_hole']}`) |
| UV Fluorescence | `has_emission: true` (subtle coralline algae glow, `{stats['emi_px']} px`) |
| Mount Mask (`v01`) | `{stats['mount_px']} px` (unrotated upward ledges) |
| Normal Map | `{aid}_v01_normal.png` (view-space RGB for dynamic front-rotation relighting) |

## 2. Aquascape Placement Rules（入缸锁定规则）

- **Setup phase only**: scale `{spec.scale_range[0]}×–{spec.scale_range[1]}×`, rotate front-view `[-180°, +180°]` around `rotation_pivot_px` (`{stats['rotation_pivot_px']}`), optional `flip_x: true`.
- **Immutable after commit**: `immovable_after_commit: true`, `reset_only_rearrange: true` (once placed and tank started, only tank reset allows rearranging).
- **Dynamic relighting**: rotate `*_normal.png` view-space normals by the committed angle so upper-left tank LED lighting stays fixed to the ceiling.

See [../README.md](../README.md) for the full 12-rock pack guide and rotation/mount integration snippets.
"""
    (asset_dir / "README.md").write_text(readme, encoding="utf-8")
    return meta


def main() -> None:
    ROCKS_ROOT.mkdir(parents=True, exist_ok=True)
    specs = _make_rock_specs()
    built = []
    for spec in specs:
        asset_dir = ROCKS_ROOT / spec.asset_id
        rev_dir = asset_dir / "versions" / REV_ID
        rev_dir.mkdir(parents=True, exist_ok=True)

        albedo, emission, normal_img, mount_mask, stats = build_rock_images(spec)
        albedo.save(rev_dir / f"{spec.asset_id}_v01.png", optimize=False)
        emission.save(rev_dir / f"{spec.asset_id}_v01_emission.png", optimize=False)
        normal_img.save(rev_dir / f"{spec.asset_id}_v01_normal.png", optimize=False)
        mount_mask.save(rev_dir / f"{spec.asset_id}_v01_mount_mask.png", optimize=False)

        preview = build_rock_preview(spec, albedo, emission, normal_img, mount_mask, stats)
        preview.save(rev_dir / "preview_sheet.png", optimize=False)

        write_rock_docs_and_meta(spec, stats, asset_dir, rev_dir)
        built.append((spec, albedo, emission, normal_img, mount_mask, stats))
        print(
            f"[{spec.asset_id}] {spec.role:10s} {spec.canvas_w:3d}x{spec.canvas_h:3d} "
            f"bbox={stats['bbox_w']}x{stats['bbox_h']} opaque={stats['opaque_px']:4d} "
            f"R0={100*stats['r0_px']/max(1,stats['opaque_px']):4.1f}% CCA={100*stats['cca_px']/max(1,stats['opaque_px']):4.1f}% "
            f"mount={stats['mount_px']:4d} hole={stats['has_enclosed_hole']}"
        )

    overview = build_master_overview(built)
    overview_path = ROCKS_ROOT / "PREVIEW_ALL_ROCKS.png"
    overview.save(overview_path, optimize=False)
    print(f"Wrote 12 reef rocks + master overview ({overview.width}x{overview.height}) -> {overview_path}")


if __name__ == "__main__":
    main()
