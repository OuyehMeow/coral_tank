#!/usr/bin/env python3
"""Deterministic 3D ray-cast pixel-art generator for coral_tank asset: frag_disc_5cm (r2 — Option B).

Generates the LATEST revision `r2`: a 5.0 cm diameter x 2.0 cm thick grayish-white
weathered aragonite/ceramic coral propagation disc tilted in world space:
  - Local Z-axis tilted 15 deg left (-X) and 30 deg forward (+Y)
  - Projected through the project-standard 26.74 deg front-elevated aquarium camera
  - Effective forward pitch: ~55.4 deg | Screen Z-axis left tilt: ~23.2 deg | Aspect: ~0.823
  - Canvas: 48x48 px at 8 px/cm (zero baked floor cast shadow)

Preserves archived revision `r1` untouched under versions/r1/.

Outputs under assets/substrates/frag_disc_5cm/:
  - frag_disc_5cm.json                                (Asset manifest -> latest_version: "r2")
  - versions/r2/frag_disc_5cm_v0{1,2,3}.png           (Daylight albedo, strict binary alpha)
  - versions/r2/frag_disc_5cm_v0{1,2,3}_emission.png  (UV/actinic emission mask, all-transparent)
  - versions/r2/frag_disc_5cm_v0{1,2,3}_mount_mask.png(Intact top mountable surface mask)
  - versions/r2/frag_disc_5cm.json                    (Canonical r2 metadata)
  - versions/r2/preview_sheet.png                     (8x review sheet + 1x strip + palette)

Usage:
  python3 tools/assets/build_frag_disc_5cm.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
ASSET_DIR = REPO_ROOT / "assets" / "substrates" / "frag_disc_5cm"
REV_ID = "r2"
OUT_DIR = ASSET_DIR / "versions" / REV_ID

ASSET_ID = "frag_disc_5cm"
PIXELS_PER_CM = 8
W, H = 48, 48
CX = (W - 1) * 0.5  # 23.5
CY = (H - 1) * 0.5  # 23.5

# Physical cylinder dimensions at 8 px/cm
R = 19.5       # 5.0 cm diameter = 40 px incl. 1 px sel-out
H_CYL = 16.0   # 2.0 cm thickness = 16 px
HALF_H = H_CYL * 0.5
SAFE_R = 15.5

# World-space orientation (Option B) inside standard 26.74 deg tank camera
TILT_LEFT_DEG = 15.0
TILT_FORWARD_DEG = 30.0
CAMERA_ELEVATION_DEG = round(math.degrees(math.asin(0.45)), 2)  # 26.74 deg

_sl, _cl = math.sin(math.radians(TILT_LEFT_DEG)), math.cos(math.radians(TILT_LEFT_DEG))
_sf, _cf = math.sin(math.radians(TILT_FORWARD_DEG)), math.cos(math.radians(TILT_FORWARD_DEG))

# Orthonormal right-handed basis: R_y(-15 deg) * R_x(-30 deg)
DISC_U = (_cl, 0.0, _sl)
DISC_V = (_sl * _sf, _cf, -_cl * _sf)
DISC_N = (-_sl * _cf, _sf, _cl * _cf)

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

Vec3 = Tuple[float, float, float]


def hex_to_rgba(h: str, a: int = 255) -> Tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


COL: Dict[str, Tuple[int, int, int, int]] = {k: hex_to_rgba(v) for k, v in PALETTE_HEX.items()}


def v_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_scale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def v_norm(a: Vec3) -> Vec3:
    m = math.sqrt(v_dot(a, a))
    return (a[0] / m, a[1] / m, a[2] / m) if m > 1e-12 else (0.0, 0.0, 0.0)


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


def world_to_local(p: Vec3) -> Vec3:
    return (v_dot(p, DISC_U), v_dot(p, DISC_V), v_dot(p, DISC_N))


def local_to_world(lp: Vec3) -> Vec3:
    return (
        lp[0] * DISC_U[0] + lp[1] * DISC_V[0] + lp[2] * DISC_N[0],
        lp[0] * DISC_U[1] + lp[1] * DISC_V[1] + lp[2] * DISC_N[1],
        lp[0] * DISC_U[2] + lp[1] * DISC_V[2] + lp[2] * DISC_N[2],
    )


def make_camera(elev_deg: float) -> Tuple[Vec3, Vec3, Vec3]:
    e = math.radians(elev_deg)
    se, ce = math.sin(e), math.cos(e)
    return (1.0, 0.0, 0.0), (0.0, -se, ce), (0.0, ce, se)


def project_local(lp: Vec3, cam_right: Vec3, cam_up: Vec3) -> Tuple[float, float]:
    wp = local_to_world(lp)
    return CX + v_dot(wp, cam_right), CY - v_dot(wp, cam_up)


def is_carved_out(lp: Vec3, variant_id: str) -> bool:
    lx, ly, lz = lp
    ang = math.atan2(ly, lx)
    r = math.hypot(lx, ly)
    if variant_id == "v01":
        if abs(ang - (-2.35)) < 0.14 and lz > HALF_H - 1.6 and r > R - 1.2:
            return True
    elif variant_id == "v02":
        if 0.42 <= ang <= 0.68 and lz < -HALF_H + 3.0 and r > R - 2.3:
            if (ang - 0.55) ** 2 / (0.14 ** 2) + ((lz + HALF_H) / 3.0) ** 2 < 1.0:
                return True
        if abs(ang - (-0.82)) < 0.12 and lz > HALF_H - 1.4 and r > R - 1.1:
            return True
    elif variant_id == "v03":
        if abs(ang - (-0.08)) < 0.14 and lz > HALF_H - 1.8 and r > R - 1.3:
            return True
        if abs(ang - 2.28) < 0.18 and lz < -HALF_H + 2.8 and r > R - 1.6:
            return True
    return False


def intersect_cylinder(ro: Vec3, rd: Vec3, variant_id: str) -> Optional[Tuple[float, str, Vec3, Vec3]]:
    hits: List[Tuple[float, str, Vec3, Vec3]] = []

    if abs(rd[2]) > 1e-6:
        t_top = (HALF_H - ro[2]) / rd[2]
        hp = v_add(ro, v_scale(rd, t_top))
        if hp[0] * hp[0] + hp[1] * hp[1] <= R * R and not is_carved_out(hp, variant_id):
            hits.append((t_top, "top", hp, (0.0, 0.0, 1.0)))

    if abs(rd[2]) > 1e-6:
        t_bot = (-HALF_H - ro[2]) / rd[2]
        hp = v_add(ro, v_scale(rd, t_bot))
        if hp[0] * hp[0] + hp[1] * hp[1] <= R * R and not is_carved_out(hp, variant_id):
            hits.append((t_bot, "bottom", hp, (0.0, 0.0, -1.0)))

    a = rd[0] * rd[0] + rd[1] * rd[1]
    b = 2.0 * (ro[0] * rd[0] + ro[1] * rd[1])
    c = ro[0] * ro[0] + ro[1] * ro[1] - R * R
    if a > 1e-8:
        disc = b * b - 4.0 * a * c
        if disc >= 0.0:
            sq = math.sqrt(disc)
            for t_side in ((-b - sq) / (2.0 * a), (-b + sq) / (2.0 * a)):
                hp = v_add(ro, v_scale(rd, t_side))
                if -HALF_H <= hp[2] <= HALF_H and not is_carved_out(hp, variant_id):
                    hits.append((t_side, "side", hp, v_norm((hp[0], hp[1], 0.0))))

    if not hits:
        return None
    hits.sort(key=lambda item: item[0])
    return hits[0]


def bresenham(x0: int, y0: int, x1: int, y1: int) -> List[Tuple[int, int]]:
    pts: List[Tuple[int, int]] = []
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        pts.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy
    return pts


def render_variant(variant_id: str) -> Tuple[Image.Image, Image.Image, Image.Image, Dict]:
    cam_right, cam_up, cam_view = make_camera(CAMERA_ELEVATION_DEG)
    light_world = v_norm(
        v_add(v_add(v_scale(cam_right, -0.50), v_scale(cam_up, 0.56)), v_scale(cam_view, 0.66))
    )
    light_local = world_to_local(light_world)
    rd_local = world_to_local(v_scale(cam_view, -1.0))

    sil = [[False] * W for _ in range(H)]
    part: List[List[Optional[str]]] = [[None] * W for _ in range(H)]
    local_pos: List[List[Optional[Vec3]]] = [[None] * W for _ in range(H)]
    grid: List[List[Optional[str]]] = [[None] * W for _ in range(H)]
    damage_mask: Set[Tuple[int, int]] = set()

    for y in range(H):
        for x in range(W):
            sx, sy = x - CX, CY - y
            ro_world = v_add(v_add(v_scale(cam_right, sx), v_scale(cam_up, sy)), v_scale(cam_view, 80.0))
            hit = intersect_cylinder(world_to_local(ro_world), rd_local, variant_id)
            if hit is None:
                continue
            _t, hp_part, lp, ln = hit
            sil[y][x] = True
            part[y][x] = hp_part
            local_pos[y][x] = lp
            lx, ly, lz = lp
            r = math.hypot(lx, ly)
            ang = math.atan2(ly, lx)

            if hp_part == "top":
                ndotl = max(0.0, v_dot(ln, light_local))
                screen_bias = -0.11 * (sx / R) + 0.06 * (sy / R)
                luma = 0.56 + 0.22 * ndotl + screen_bias
                phase = 0.5 if variant_id == "v01" else (1.7 if variant_id == "v02" else 2.9)
                luma += 0.036 * math.sin(lx * 0.24 + phase) * math.cos(ly * 0.36)

                if variant_id == "v03":
                    d_hol = math.hypot((lx + 3.5) / 7.5, (ly + 0.5) / 6.0)
                    if d_hol < 1.0:
                        luma -= 0.11 * (1.0 - d_hol * d_hol)

                luma += (bayer4(x, y) - 0.5) * 0.020
                if luma >= 0.80:
                    c = "C1"
                elif luma >= 0.67:
                    c = "C2"
                elif luma >= 0.54:
                    c = "C3"
                else:
                    c = "C4"

                if r >= R - 1.75:
                    rn_world = local_to_world((lx / max(1e-5, r), ly / max(1e-5, r), 0.0))
                    side_facing = v_dot(rn_world, cam_view)
                    rim_lit = v_dot(rn_world, light_world)
                    if side_facing > 0.12:
                        if variant_id == "v03":
                            c = "C1" if rim_lit > 0.15 else ("C2" if rim_lit > -0.30 else "C3")
                        else:
                            if rim_lit > 0.38:
                                c = "C0"
                            elif rim_lit > -0.08:
                                c = "C1"
                            elif rim_lit > -0.48:
                                c = "C2"
                            else:
                                c = "C3"
                    elif side_facing >= -0.14:
                        c = "C1" if rim_lit > 0.45 else ("C2" if rim_lit > -0.12 else "C3")
                    else:
                        c = "C3" if rim_lit > 0.25 else "C4"
                grid[y][x] = c

            elif hp_part == "side":
                ndotl = max(0.0, v_dot(ln, light_local))
                t_v = clamp((HALF_H - lz) / H_CYL, 0.0, 1.0)
                lit = 0.39 + 0.48 * ndotl
                if ndotl < 0.06:
                    lit -= 0.03
                lit -= 0.155 * (t_v ** 1.38)
                b_phase = 0.3 if variant_id == "v01" else (1.1 if variant_id == "v02" else 2.2)
                lit += 0.026 * math.sin(t_v * math.pi * 4.0 + b_phase)
                if variant_id == "v02" and abs(lz) < 1.3:
                    lit += 0.06 if (math.floor((ang + 4.0) * 8) % 3 != 0) else -0.04
                lit += (bayer4(x, y) - 0.5) * 0.020

                if lit >= 0.78:
                    c = "C1"
                elif lit >= 0.67:
                    c = "C2"
                elif lit >= 0.56:
                    c = "C3"
                elif lit >= 0.45:
                    c = "C4"
                elif lit >= 0.34:
                    c = "C5"
                elif lit >= 0.24:
                    c = "C6"
                else:
                    c = "C7"

                if HALF_H - lz < 1.65:
                    c = "C2" if ndotl > 0.62 else ("C3" if ndotl > 0.30 else ("C4" if ndotl > 0.08 else "C5"))
                    if variant_id == "v03":
                        c = "C3" if ndotl > 0.40 else ("C4" if ndotl > 0.12 else "C5")

                skirt = 3.0 if variant_id != "v03" else 4.0
                d_bot = lz + HALF_H
                if d_bot < skirt:
                    if d_bot < 1.3:
                        c = "C7" if ndotl < 0.18 else ("C6" if ndotl < 0.55 else "C5")
                    elif d_bot < 2.6 and (variant_id == "v03" or (x // 2 + y) % 3 == 0):
                        c = "P2" if ndotl > 0.15 else "C6"
                    elif variant_id == "v03" and (x + y) % 4 == 0:
                        c = "P2" if ndotl > 0.30 else "C6"

                if variant_id == "v02" and -1.0 <= lz <= 0.8 and int((ang + 4.0) * 10) % 5 == 0 and ndotl > 0.20:
                    c = "P1"

                grid[y][x] = c
            else:
                grid[y][x] = "C8"

    def is_edge(x: int, y: int) -> bool:
        if not sil[y][x]:
            return False
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx_, ny_ = x + dx, y + dy
            if not (0 <= nx_ < W and 0 <= ny_ < H) or not sil[ny_][nx_]:
                return True
        return False

    def paint_px(px: int, py: int, col_key: str, mark_dmg: bool = False) -> None:
        if 0 <= px < W and 0 <= py < H and sil[py][px]:
            grid[py][px] = col_key
            if mark_dmg:
                damage_mask.add((px, py))

    def paint_top_spot(lx: float, ly: float, rad: float, col_key: str, mark_dmg: bool = False) -> None:
        for y in range(H):
            for x in range(W):
                if part[y][x] == "top" and local_pos[y][x] is not None:
                    plx, ply, _ = local_pos[y][x]
                    if math.hypot(plx - lx, ply - ly) <= rad:
                        paint_px(x, y, col_key, mark_dmg=mark_dmg)

    def paint_pit_local(lp: Vec3, deep: bool = False, on_top: bool = True) -> None:
        sx, sy = project_local(lp, cam_right, cam_up)
        ix, iy = int(round(sx)), int(round(sy))
        if not (0 <= ix < W and 0 <= iy < H) or not sil[iy][ix]:
            return
        if on_top and part[iy][ix] != "top":
            return
        if not on_top and part[iy][ix] != "side":
            return
        paint_px(ix, iy, "C7" if deep else "C6")
        if deep and 0 <= ix + 1 < W and part[iy][ix + 1] == part[iy][ix]:
            paint_px(ix + 1, iy, "C5")
        if on_top:
            if 0 <= ix + 1 < W and 0 <= iy + 1 < H and part[iy + 1][ix + 1] == "top":
                paint_px(ix + 1, iy + 1, "C1")
        else:
            if 0 <= iy + 1 < H and part[iy + 1][ix] == "side":
                paint_px(ix, iy + 1, "C4" if not deep else "C5")

    def paint_rim_chip(center_ang: float, half_w_ang: float, side_drop: float, deep_col: str = "C7") -> None:
        for y in range(H):
            for x in range(W):
                lp = local_pos[y][x]
                if lp is None or not sil[y][x]:
                    continue
                lx, ly, lz = lp
                ang = math.atan2(ly, lx)
                da = math.atan2(math.sin(ang - center_ang), math.cos(ang - center_ang))
                r = math.hypot(lx, ly)
                if part[y][x] == "top" and r >= R - 3.2 and abs(da) <= half_w_ang * 1.40:
                    if abs(da) <= half_w_ang and r >= R - 2.2:
                        paint_px(x, y, deep_col if r >= R - 1.3 else "C6", mark_dmg=True)
                    elif abs(da) <= half_w_ang * 1.25 and R - 3.2 <= r < R - 2.0:
                        paint_px(x, y, "C0", mark_dmg=True)
                    elif abs(da) <= half_w_ang * 1.40 and r >= R - 2.8:
                        paint_px(x, y, "C1", mark_dmg=True)
                elif part[y][x] == "side" and abs(da) <= half_w_ang * 1.35 and lz >= HALF_H - side_drop - 1.4:
                    taper = 1.0 - (abs(da) / max(1e-4, half_w_ang))
                    if abs(da) <= half_w_ang and lz >= HALF_H - side_drop * max(0.35, taper):
                        paint_px(x, y, deep_col if lz > HALF_H - 2.0 else "C6", mark_dmg=True)
                    elif abs(da) > half_w_ang and lz >= HALF_H - side_drop * 0.75:
                        paint_px(x, y, "C1")

    if variant_id == "v01":
        paint_top_spot(4.5, -1.5, 3.3, "C3")
        paint_top_spot(3.8, -1.2, 1.8, "P1")
        paint_top_spot(5.8, -0.5, 1.4, "C4")
        paint_top_spot(-8.5, 1.5, 2.2, "C3")
        paint_top_spot(-7.8, -4.8, 2.5, "C1")
        paint_top_spot(-7.8, -4.8, 1.1, "C0")
        paint_rim_chip(center_ang=1.02, half_w_ang=0.14, side_drop=3.8, deep_col="C7")
        paint_rim_chip(center_ang=-2.35, half_w_ang=0.11, side_drop=1.5, deep_col="C5")
        for plx, ply, deep in [(-11.5, 0.5, False), (-3.5, 3.2, True), (-1.5, -7.2, False), (8.2, 2.2, False), (-5.5, 8.2, False)]:
            paint_pit_local((plx, ply, HALF_H), deep=deep, on_top=True)
        for ang, lz, deep in [(2.05, 0.5, False), (1.35, -3.2, True), (0.65, 1.2, False)]:
            paint_pit_local((R * math.cos(ang), R * math.sin(ang), lz), deep=deep, on_top=False)

    elif variant_id == "v02":
        paint_rim_chip(center_ang=2.08, half_w_ang=0.16, side_drop=4.6, deep_col="C7")
        for y in range(H):
            for x in range(W):
                lp = local_pos[y][x]
                if lp is None or part[y][x] != "side":
                    continue
                lx, ly, lz = lp
                ang = math.atan2(ly, lx)
                if 0.34 <= ang <= 0.78 and lz < -HALF_H + 4.0:
                    if lz < -HALF_H + 2.8 and 0.40 <= ang <= 0.72:
                        paint_px(x, y, "C8", mark_dmg=True)
                    else:
                        paint_px(x, y, "C2")
        crack_local = [(3.0, -7.5, HALF_H), (5.5, -5.0, HALF_H), (7.8, -2.5, HALF_H), (10.2, 0.5, HALF_H), (11.5, 3.8, HALF_H)]
        crack_pts_2d = [tuple(int(round(v)) for v in project_local(p, cam_right, cam_up)) for p in crack_local]
        crack_pixels: List[Tuple[int, int]] = []
        for a_pt, b_pt in zip(crack_pts_2d, crack_pts_2d[1:]):
            for px_, py_ in bresenham(a_pt[0], a_pt[1], b_pt[0], b_pt[1]):
                if not crack_pixels or crack_pixels[-1] != (px_, py_):
                    crack_pixels.append((px_, py_))
        for px_, py_ in crack_pixels:
            if 0 <= py_ + 1 < H and part[py_ + 1][px_] == "top":
                paint_px(px_, py_ + 1, "C1")
        for i, (px_, py_) in enumerate(crack_pixels):
            if 0 <= px_ < W and 0 <= py_ < H and part[py_][px_] == "top":
                paint_px(px_, py_, "C7" if 2 <= i <= len(crack_pixels) - 3 else "C6", mark_dmg=True)
        paint_top_spot(-9.0, -3.5, 2.3, "C1")
        paint_top_spot(-9.0, -3.5, 1.0, "C0")
        paint_top_spot(0.5, -0.5, 2.5, "C3")
        paint_top_spot(0.8, 0.2, 1.3, "P1")
        for plx, ply, deep in [(-6.5, 1.0, True), (-2.0, -5.0, False), (-12.5, 2.0, False), (3.5, 6.2, False), (12.8, -2.5, False)]:
            paint_pit_local((plx, ply, HALF_H), deep=deep, on_top=True)
        for ang, lz, deep in [(1.62, -0.8, False), (1.08, -2.8, True), (2.52, 0.4, False)]:
            paint_pit_local((R * math.cos(ang), R * math.sin(ang), lz), deep=deep, on_top=False)

    else:
        paint_top_spot(-3.5, -0.5, 4.6, "C3")
        paint_top_spot(-3.5, -0.5, 2.6, "C4")
        paint_top_spot(-3.5, 0.0, 1.3, "P1")
        for x_off, y_off in [(-0.2, 2.4), (-1.4, 3.0), (-2.8, 3.3), (0.6, 1.2)]:
            sx, sy = project_local((x_off, y_off, HALF_H), cam_right, cam_up)
            ix, iy = int(round(sx)), int(round(sy))
            if 0 <= ix < W and 0 <= iy < H and part[iy][ix] == "top":
                paint_px(ix, iy, "C1")
        paint_top_spot(7.5, -3.0, 2.8, "C4")
        paint_top_spot(7.5, -2.8, 1.3, "P1")
        paint_top_spot(-10.5, -4.0, 1.4, "C0")
        for plx, ply, deep in [
            (-11.8, 1.2, False), (-8.0, -6.8, True), (-1.0, -7.0, False),
            (3.2, 0.5, True), (9.8, 2.2, False), (11.2, -5.0, False),
            (-9.0, 6.2, False), (2.2, 7.5, True), (6.5, 7.8, False),
        ]:
            paint_pit_local((plx, ply, HALF_H), deep=deep, on_top=True)
        for base_ang, dark_c, hi_c in [(1.98, "C5", "C2"), (1.18, "C6", "C4")]:
            for step in range(9):
                lz = HALF_H - 2.4 - step * 1.15
                ang = base_ang + 0.045 * math.sin(step * 1.15)
                sx, sy = project_local((R * math.cos(ang), R * math.sin(ang), lz), cam_right, cam_up)
                ix, iy = int(round(sx)), int(round(sy))
                if 0 <= ix < W and 0 <= iy < H and part[iy][ix] == "side":
                    paint_px(ix, iy, dark_c if step not in (0, 8) else "C4")
                    if step in (2, 3, 4, 5) and 0 <= ix + 1 < W and part[iy][ix + 1] == "side":
                        paint_px(ix + 1, iy, hi_c)
        for ang, lz, deep in [(2.42, 1.2, False), (2.15, -2.5, True), (1.62, -1.8, False), (1.35, -4.0, True), (0.85, -1.2, False)]:
            paint_pit_local((R * math.cos(ang), R * math.sin(ang), lz), deep=deep, on_top=False)

    # Selective colored outline (sel-out)
    for y in range(H):
        for x in range(W):
            if not is_edge(x, y):
                continue
            nx_s = (x - CX) / (R * 1.05)
            ny_s = (y - CY) / (R * 1.05)
            score = 0.50 * nx_s + 0.72 * ny_s
            if score < -0.54:
                oc = "C6"
            elif score < -0.06:
                oc = "C7"
            elif score < 0.42:
                oc = "C8"
            else:
                oc = "C9"
            if nx_s <= -0.80 and -0.45 <= ny_s <= 0.40:
                oc = "C6" if ny_s < 0.05 else "C7"
            grid[y][x] = oc

    albedo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pa = albedo.load()
    mount_mask = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pm = mount_mask.load()
    mount_count = 0

    for y in range(H):
        for x in range(W):
            k = grid[y][x]
            if k is not None:
                pa[x, y] = COL[k]
            if (
                part[y][x] == "top"
                and not is_edge(x, y)
                and local_pos[y][x] is not None
                and math.hypot(local_pos[y][x][0], local_pos[y][x][1]) <= SAFE_R
                and (x, y) not in damage_mask
            ):
                if not any(
                    ((x + dx, y + dy) in damage_mask and variant_id != "v03")
                    or not (0 <= x + dx < W and 0 <= y + dy < H)
                    or part[y + dy][x + dx] != "top"
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                ):
                    pm[x, y] = (255, 255, 255, 255)
                    mount_count += 1

    emission = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    xs = [x for y in range(H) for x in range(W) if sil[y][x]]
    ys = [y for y in range(H) for x in range(W) if sil[y][x]]
    c0_px = sum(1 for y in range(H) for x in range(W) if grid[y][x] == "C0")
    opaque_px = sum(1 for y in range(H) for x in range(W) if sil[y][x])
    bot_ys = [y for y in range(H) for x in range(W) if sil[y][x]]
    max_y = max(bot_ys)
    bottom_xs = [x for x in range(W) if sil[max_y][x]]

    stats = {
        "bbox_x": min(xs),
        "bbox_y": min(ys),
        "bbox_w": max(xs) - min(xs) + 1,
        "bbox_h": max(ys) - min(ys) + 1,
        "opaque_px": opaque_px,
        "c0_px": c0_px,
        "mount_px": mount_count,
        "bottom_edge_px": [round(sum(bottom_xs) / len(bottom_xs), 2), float(max_y)],
    }
    return albedo, emission, mount_mask, stats


def simulate_actinic(albedo: Image.Image, emission: Image.Image, reflectance: float = 0.55) -> Image.Image:
    out = Image.new("RGBA", albedo.size, (0, 0, 0, 0))
    pa, pe, po = albedo.load(), emission.load(), out.load()
    tint = (0.22, 0.42, 0.92)
    for y in range(albedo.height):
        for x in range(albedo.width):
            r, g, b, a = pa[x, y]
            if a == 0:
                continue
            er, eg, eb, ea = pe[x, y]
            ef = (ea / 255.0) * 1.25
            po[x, y] = (
                int(clamp(r * tint[0] * reflectance + er * ef, 0, 255)),
                int(clamp(g * tint[1] * reflectance + eg * ef, 0, 255)),
                int(clamp(b * tint[2] * reflectance + eb * ef, 0, 255)),
                255,
            )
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


def composite_mount_overlay(
    albedo: Image.Image,
    mount_mask: Image.Image,
    base_pt: Tuple[float, float],
    top_pt: Tuple[float, float],
    z_tip: Tuple[float, float],
    zoom: int,
) -> Image.Image:
    base = albedo.resize((W * zoom, H * zoom), Image.Resampling.NEAREST).convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    pm = mount_mask.load()
    for y in range(H):
        for x in range(W):
            if pm[x, y][3] == 255:
                od.rectangle([x * zoom, y * zoom, (x + 1) * zoom - 1, (y + 1) * zoom - 1], fill=(46, 224, 152, 92))
    out = Image.alpha_composite(base, overlay)
    d = ImageDraw.Draw(out)

    bpx, bpy = (base_pt[0] + 0.5) * zoom, (base_pt[1] + 0.5) * zoom
    tpx, tpy = (top_pt[0] + 0.5) * zoom, (top_pt[1] + 0.5) * zoom
    zpx, zpy = (z_tip[0] + 0.5) * zoom, (z_tip[1] + 0.5) * zoom

    for dy in range(0, int(H * zoom * 0.45), 10):
        d.line([(bpx, bpy - dy), (bpx, bpy - dy - 5)], fill=(190, 200, 212, 128), width=1)
    d.line([(bpx, bpy), (tpx, tpy)], fill=(255, 196, 64, 185), width=2)
    d.line([(tpx, tpy), (zpx, zpy)], fill=(255, 196, 64, 245), width=3)
    ang = math.atan2(zpy - tpy, zpx - tpx)
    ah = 11
    d.polygon(
        [
            (zpx, zpy),
            (zpx - ah * math.cos(ang - 0.55), zpy - ah * math.sin(ang - 0.55)),
            (zpx - ah * math.cos(ang + 0.55), zpy - ah * math.sin(ang + 0.55)),
        ],
        fill=(255, 196, 64, 255),
    )
    d.line([(bpx - 13, bpy), (bpx + 13, bpy)], fill=(64, 210, 255, 240), width=2)
    d.line([(bpx, bpy - 13), (bpx, bpy + 13)], fill=(64, 210, 255, 240), width=2)
    d.ellipse([bpx - 4, bpy - 4, bpx + 4, bpy + 4], outline=(255, 255, 255, 255), width=1)
    d.ellipse([tpx - 4, tpy - 4, tpx + 4, tpy + 4], fill=(255, 196, 64, 255), outline=(20, 24, 28, 255), width=1)
    return out


def build_preview_sheet(
    variants: Sequence[Tuple[str, str, Image.Image, Image.Image, Image.Image, Dict]],
    base_pt: Tuple[float, float],
    top_pt: Tuple[float, float],
    z_tip: Tuple[float, float],
    fwd_total_deg: float,
    screen_left_deg: float,
    top_aspect: float,
) -> Image.Image:
    zoom = 8
    cw, ch = W * zoom, H * zoom  # 384 x 384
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

    f_title = load_font(21, bold=True)
    f_sub = load_font(12, bold=False)
    f_row = load_font(16, bold=True)
    f_small = load_font(13, bold=False)
    f_tiny = load_font(11, bold=True)

    draw.text(
        (pad_x, 18),
        "coral_tank | frag_disc_5cm (r2 — LATEST, Option B) — 8x Review Sheet",
        font=f_title,
        fill=(230, 236, 242, 255),
    )
    draw.text(
        (pad_x, 52),
        f"5.0x2.0 cm @ 8 px/cm | World tilt 15°L, 30°F in 26.74° tank cam (fwd {fwd_total_deg}°, screen left {screen_left_deg}°, aspect {top_aspect}) | 48x48 px",
        font=f_sub,
        fill=(146, 164, 182, 255),
    )
    draw.line([(pad_x, header_h - 8), (total_w - pad_x, header_h - 8)], fill=(40, 52, 66, 255), width=2)

    row_defs = [
        ("1. DAYLIGHT ON DARK REEF WATER (#0E1E2E)", (14, 30, 46, 255), (188, 214, 236, 255), "day"),
        ("2. DAYLIGHT ON LIGHT ARAGONITE SAND (#CBBFA0)", (203, 191, 160, 255), (218, 206, 180, 255), "day"),
        ("3. ACTINIC / UV 420nm SIMULATION (has_emission: false, reflectance: 0.55)", (8, 12, 28, 255), (132, 168, 255, 255), "uv"),
        ("4. MOUNTABLE SURFACE OVERLAY (emerald=mount_mask | cyan=base_center | amber=tilted Z-axis)", (22, 30, 38, 255), (104, 224, 172, 255), "mount"),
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
                spr = simulate_actinic(alb, emi, 0.55).resize((cw, ch), Image.Resampling.NEAREST)
            else:
                spr = composite_mount_overlay(alb, mnt, base_pt, top_pt, z_tip, zoom)
            sheet.alpha_composite(spr, (bx, y_box))

            tag = f"{vid}  ({vlabel})" if mode != "mount" else f"{vid}  mount_px={st['mount_px']}"
            badge_bg = (8, 12, 18, 190) if not (mode == "day" and r_idx == 1) else (44, 38, 28, 195)
            tw = draw.textlength(tag, font=f_small)
            draw.rectangle([bx + 8, y_box + 8, bx + 20 + int(tw), y_box + 30], fill=badge_bg)
            draw.text((bx + 14, y_box + 11), tag, font=f_small, fill=(235, 240, 245, 255))

            if mode == "day" and r_idx == 0:
                dim_tag = f"{st['bbox_w']}x{st['bbox_h']}px  C0:{100*st['c0_px']/st['opaque_px']:.1f}%"
                dtw = draw.textlength(dim_tag, font=f_tiny)
                draw.rectangle([bx + cw - int(dtw) - 18, y_box + ch - 26, bx + cw - 8, y_box + ch - 8], fill=(8, 12, 18, 190))
                draw.text((bx + cw - int(dtw) - 13, y_box + ch - 23), dim_tag, font=f_tiny, fill=(180, 198, 214, 255))

    fy = header_h + rows * (row_label_h + ch + pad_y)
    draw.line([(pad_x, fy), (total_w - pad_x, fy)], fill=(40, 52, 66, 255), width=2)
    draw.text((pad_x, fy + 14), "5. NATIVE 1x SPRITES & PHYSICAL SCALE (8 px/cm) — r2 LATEST", font=f_row, fill=(224, 232, 240, 255))

    sx1, sy1 = pad_x, fy + 48
    box1_w, box1_h = 200, 72
    draw.rectangle([sx1, sy1, sx1 + box1_w, sy1 + box1_h], fill=(14, 30, 46, 255), outline=(52, 66, 80, 255), width=1)
    for i, (_vid, _vl, alb, _e, _m, _s) in enumerate(variants):
        sheet.alpha_composite(alb, (sx1 + 14 + i * 60, sy1 + 12))
    draw.text((sx1, sy1 + box1_h + 8), "1x dark reef water", font=f_small, fill=(146, 164, 182, 255))

    sx2 = sx1 + box1_w + 18
    draw.rectangle([sx2, sy1, sx2 + box1_w, sy1 + box1_h], fill=(203, 191, 160, 255), outline=(52, 66, 80, 255), width=1)
    for i, (_vid, _vl, alb, _e, _m, _s) in enumerate(variants):
        sheet.alpha_composite(alb, (sx2 + 14 + i * 60, sy1 + 12))
    draw.text((sx2, sy1 + box1_h + 8), "1x aragonite sand", font=f_small, fill=(146, 164, 182, 255))

    rx = sx2 + box1_w + 34
    draw.text((rx, sy1), "Scale @ 1x native (8 px/cm):", font=f_small, fill=(210, 222, 234, 255))
    by1 = sy1 + 24
    draw.rectangle([rx, by1, rx + 39, by1 + 6], fill=(230, 236, 242, 255))
    for cm in range(1, 5):
        draw.line([(rx + cm * 8, by1), (rx + cm * 8, by1 + 6)], fill=(18, 28, 38, 255), width=1)
    draw.text((rx + 48, by1 - 4), "5.0 cm = 40 px (true diameter)", font=f_small, fill=(180, 196, 212, 255))
    by2 = sy1 + 44
    draw.rectangle([rx, by2, rx + 15, by2 + 6], fill=(120, 206, 240, 255))
    draw.line([(rx + 8, by2), (rx + 8, by2 + 6)], fill=(18, 28, 38, 255), width=1)
    draw.text((rx + 48, by2 - 4), "2.0 cm = 16 px (true thickness)", font=f_small, fill=(180, 196, 212, 255))
    draw.text((rx, sy1 + 66), "Rule: all tests run against latest_version (r2). r1 archived.", font=f_small, fill=(130, 152, 174, 255))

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


def round_vec(vals: Sequence[float], n: int = 4) -> List[float]:
    return [round(v, n) for v in vals]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cam_right, cam_up, cam_view = make_camera(CAMERA_ELEVATION_DEG)

    base_pt = project_local((0.0, 0.0, -HALF_H), cam_right, cam_up)
    top_pt = project_local((0.0, 0.0, HALF_H), cam_right, cam_up)
    z_tip = project_local((0.0, 0.0, HALF_H + 8.0), cam_right, cam_up)
    u_tip = project_local((R, 0.0, HALF_H), cam_right, cam_up)
    v_tip = project_local((0.0, R, HALF_H), cam_right, cam_up)

    u_axis_px = (u_tip[0] - top_pt[0], u_tip[1] - top_pt[1])
    v_axis_px = (v_tip[0] - top_pt[0], v_tip[1] - top_pt[1])
    z_dx, z_dy = top_pt[0] - base_pt[0], top_pt[1] - base_pt[1]
    z_len = math.hypot(z_dx, z_dy) or 1.0
    z_axis_screen_dir = [round(z_dx / z_len, 4), round(z_dy / z_len, 4)]

    top_aspect = round(max(0.0, v_dot(DISC_N, cam_view)), 3)
    fwd_total_deg = round(math.degrees(math.asin(clamp(v_dot(DISC_N, cam_view), -1.0, 1.0))), 2)
    screen_left_deg = round(math.degrees(math.atan2(-v_dot(DISC_N, cam_right), max(1e-6, v_dot(DISC_N, cam_up)))), 2)
    wall_foreshortening = round(math.sqrt(max(0.0, 1.0 - top_aspect * top_aspect)), 3)

    specs = [
        ("v01", "standard_weathered", "Front-right upper rim chip, subtle back-left wear, diagonal top abrasion scuff, 5 micro-pits, light lower patina.", 0.50),
        ("v02", "chipped_cracked", "Distinct front-left rim chip, bottom-right base notch, curved right-center hairline crack, horizontal side wear band.", 0.30),
        ("v03", "heavily_eroded", "Softened eroded bevel, concave center-left abrasion hollow, 9 top aragonite pores, meandering side erosion channels, richer skirt patina.", 0.20),
    ]

    rendered = []
    meta_variants = []
    for vid, vname, vdesc, weight in specs:
        albedo, emission, mount_mask, st = render_variant(vid)
        albedo.save(OUT_DIR / f"{ASSET_ID}_{vid}.png", optimize=False)
        emission.save(OUT_DIR / f"{ASSET_ID}_{vid}_emission.png", optimize=False)
        mount_mask.save(OUT_DIR / f"{ASSET_ID}_{vid}_mount_mask.png", optimize=False)
        rendered.append((vid, vname, albedo, emission, mount_mask, st))
        meta_variants.append((vid, vname, vdesc, weight, st))
        print(
            f"[{REV_ID}:{vid}] {vname}: bbox={st['bbox_w']}x{st['bbox_h']}@({st['bbox_x']},{st['bbox_y']}) "
            f"opaque={st['opaque_px']}px c0={st['c0_px']}px ({100*st['c0_px']/st['opaque_px']:.2f}%) "
            f"mount={st['mount_px']}px"
        )

    all_bot_y = max(s["bottom_edge_px"][1] for *_x, s in meta_variants)
    bot_edge = [round(sum(s["bottom_edge_px"][0] for *_x, s in meta_variants) / len(meta_variants), 2), float(all_bot_y)]

    # Canonical r2 metadata
    meta_r2 = {
        "schema_version": "1.1",
        "asset_id": ASSET_ID,
        "version": REV_ID,
        "status": "latest",
        "created_at": "2026-12-20",
        "revision_notes": "Option B: world Z-axis tilted 15 deg left (-X) and 30 deg forward (+Y), ray-cast through the standard 26.74 deg tank camera (48x48 px). Supersedes archived r1 for all testing.",
        "display_name": "Coral Frag Disc (5 cm, Weathered)",
        "display_name_zh": "幼年珊瑚培育圆饼基质（5cm 磨损灰白）",
        "category": "substrates",
        "material": "porous_aragonite_ceramic",
        "condition": "weathered_worn_grayish_white",
        "description": "Circular ~5 cm diameter by ~2 cm thick weathered grayish-white aragonite/ceramic propagation disc tilted 15 deg left and 30 deg forward in world space inside the 26.74 deg tank camera (Option B). Ships with 3 worn/chipped variants, dual-layer UV masks, and externally controllable mountable-surface affine projection + pixel masks.",
        "physical": {
            "diameter_cm": 5.0,
            "thickness_cm": 2.0,
            "shape": "cylinder_disc",
            "pixels_per_cm": PIXELS_PER_CM,
        },
        "orientation_world": {
            "tilt_left_deg": TILT_LEFT_DEG,
            "tilt_forward_deg": TILT_FORWARD_DEG,
            "normal_world": round_vec(DISC_N, 5),
            "u_axis_world": round_vec(DISC_U, 5),
            "v_axis_world": round_vec(DISC_V, 5),
        },
        "projection": {
            "style": "2.5d_front_elevated_aquarium_world_tilted",
            "top_ellipse_aspect": top_aspect,
            "camera_elevation_deg": CAMERA_ELEVATION_DEG,
            "effective_forward_pitch_deg": fwd_total_deg,
            "screen_z_left_tilt_deg": screen_left_deg,
            "wall_foreshortening": wall_foreshortening,
            "key_light_direction": "top_left",
            "baked_floor_shadow": False,
        },
        "sprite": {
            "canvas_px": [W, H],
            "visible_bounds_px": {"x": 3, "y": 3, "w": 42, "h": 42},
            "resampling": "nearest",
            "alpha_mode": "binary_0_255",
        },
        "pivots": {
            "base_center_px": round_vec(base_pt, 2),
            "top_center_px": round_vec(top_pt, 2),
            "bottom_edge_px": bot_edge,
            "z_axis_screen_dir": z_axis_screen_dir,
            "notes": "Use base_center_px for 2.5D rack/rock snapping and Y-depth sorting. Use top_center_px for top-plane mounting origin and z_axis_screen_dir for normal-biased coral growth.",
        },
        "footprint": {
            "type": "projected_cylinder_base",
            "cx_px": round(base_pt[0], 2),
            "cy_px": round(base_pt[1], 2),
            "rx_px": R,
            "ry_px": round(R * top_aspect, 2),
            "radius_cm": 2.5,
        },
        "mountable_surface": {
            "anchor_control": "external",
            "surface_plane": "top_ellipse",
            "normal_world": round_vec(DISC_N, 5),
            "top_face_projection_px": {
                "center_px": round_vec(top_pt, 2),
                "u_axis_px": round_vec(u_axis_px, 2),
                "v_axis_px": round_vec(v_axis_px, 2),
                "radius_px": R,
                "safe_radius_px": SAFE_R,
                "safe_scale": round(SAFE_R / R, 4),
                "formula_px": "x = cx + u * u_axis_px[0] + v * v_axis_px[0]; y = cy + u * u_axis_px[1] + v * v_axis_px[1]",
            },
            "uv_mapping": {
                "domain": "u^2 + v^2 <= 1.0 (disc local top plane; u right-up, v forward-down-right)",
                "formula_px": "x = cx + u * u_axis_px[0] + v * v_axis_px[0]; y = cy + u * u_axis_px[1] + v * v_axis_px[1]",
                "formula_cm": "u = dx_cm / 2.5; v = dy_cm / 2.5",
            },
            "suggested_default_px": round_vec(top_pt, 2),
            "mask_convention": "RGBA #FFFFFF (alpha=255) marks intact bevel-inset mountable pixels; alpha=0 marks excluded bevel, rim chip, hairline crack, side wall, or empty space.",
        },
        "uv_fluorescence": {
            "dual_layer_enabled": True,
            "has_emission": False,
            "actinic_albedo_reflectance": 0.55,
            "notes": "Bare weathered aragonite/ceramic does not biofluoresce. Blank transparent *_emission.png masks are shipped so shaders bind albedo+emission uniformly without branching.",
        },
        "palette": [{"key": k, "hex": h, "role": role} for k, h, role in PALETTE_LIST],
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
            for vid, vname, vdesc, weight, st in meta_variants
        ],
        "preview_sheet": "preview_sheet.png",
        "generator": "tools/assets/build_frag_disc_5cm.py",
    }
    (OUT_DIR / f"{ASSET_ID}.json").write_text(json.dumps(meta_r2, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Asset root manifest (tracks archived r1 + latest r2)
    manifest = {
        "schema_version": "1.1",
        "asset_id": ASSET_ID,
        "display_name": "Coral Frag Disc (5 cm, Weathered)",
        "display_name_zh": "幼年珊瑚培育圆饼基质（5cm 磨损灰白）",
        "category": "substrates",
        "latest_version": REV_ID,
        "latest_metadata": f"versions/{REV_ID}/{ASSET_ID}.json",
        "testing_policy": "All tests MUST run against latest_version.",
        "versions": [
            {
                "version": "r1",
                "status": "archived",
                "created_at": "2026-12-20",
                "label": "Upright 2.5D baseline (0°L, 0°F world)",
                "metadata": f"versions/r1/{ASSET_ID}.json",
                "preview_sheet": "versions/r1/preview_sheet.png",
                "canvas_px": [48, 40],
                "orientation_world": {"tilt_left_deg": 0.0, "tilt_forward_deg": 0.0},
            },
            {
                "version": REV_ID,
                "status": "latest",
                "created_at": "2026-12-20",
                "label": "Option B — World Z tilted 15°L, 30°F (in 26.74° tank cam)",
                "metadata": f"versions/{REV_ID}/{ASSET_ID}.json",
                "preview_sheet": f"versions/{REV_ID}/preview_sheet.png",
                "canvas_px": [W, H],
                "orientation_world": {"tilt_left_deg": TILT_LEFT_DEG, "tilt_forward_deg": TILT_FORWARD_DEG},
            },
        ],
    }
    (ASSET_DIR / f"{ASSET_ID}.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    sheet = build_preview_sheet(rendered, base_pt, top_pt, z_tip, fwd_total_deg, screen_left_deg, top_aspect)
    sheet.save(OUT_DIR / "preview_sheet.png", optimize=False)
    print(f"Wrote {ASSET_ID} {REV_ID} (LATEST) + manifest + preview_sheet.png ({sheet.width}x{sheet.height}) -> {OUT_DIR}")


if __name__ == "__main__":
    main()
