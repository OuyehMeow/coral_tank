#!/usr/bin/env python3
"""Automated asset & spec validator for OuyehMeow/coral_tank.

Checks every asset listed in assets/catalog.json against assets/ASSET_SPEC.md:
  - Valid catalog and per-asset JSON files, plus README and preview_sheet exist.
  - Every variant albedo, emission, and optional mount_mask PNG exists and matches canvas_px.
  - Strict binary alpha (0 or 255) on all albedo and mount_mask PNGs.
  - Palette purity: every opaque albedo pixel belongs strictly to the asset's declared palette.
  - UV compliance: when uv_fluorescence.has_emission is false, all emission pixels have alpha == 0.
  - Mount mask geometry: every opaque mount_mask pixel is opaque in albedo, lies inside
    top_face_ellipse_px, and has non-empty area (> 150 px).
  - Visible bounding-box alignment with declared visible_bounds_px.
  - Optional --check-determinism flag re-runs generators and verifies identical SHA-256 hashes.

Usage:
  python3 tools/assets/validate_assets.py
  python3 tools/assets/validate_assets.py --check-determinism
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = REPO_ROOT / "assets" / "catalog.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def hex_to_rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def fail(errors: List[str], msg: str) -> None:
    errors.append(msg)


def validate_asset_entry(entry: Dict, errors: List[str]) -> Dict[str, str]:
    aid = entry.get("asset_id", "<unknown>")
    hashes: Dict[str, str] = {}

    for key in ("metadata", "readme", "preview_sheet"):
        rel = entry.get(key)
        if not rel:
            fail(errors, f"[{aid}] catalog entry missing '{key}'")
            continue
        p = REPO_ROOT / rel
        if not p.is_file():
            fail(errors, f"[{aid}] missing {key} file: {rel}")

    meta_rel = entry.get("metadata")
    if not meta_rel:
        return hashes
    meta_path = REPO_ROOT / meta_rel
    if not meta_path.is_file():
        return hashes

    asset_dir = meta_path.parent
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(errors, f"[{aid}] invalid JSON in {meta_rel}: {exc}")
        return hashes

    hashes[meta_rel] = sha256_file(meta_path)

    cw, ch = meta["sprite"]["canvas_px"]
    declared_bounds = meta["sprite"]["visible_bounds_px"]
    allowed_rgb: Set[Tuple[int, int, int]] = {hex_to_rgb(p["hex"]) for p in meta.get("palette", [])}
    if not allowed_rgb:
        fail(errors, f"[{aid}] palette is empty")

    uv_cfg = meta.get("uv_fluorescence", {})
    has_emission = bool(uv_cfg.get("has_emission", False))
    mount_cfg = meta.get("mountable_surface")
    if mount_cfg is not None:
        if mount_cfg.get("anchor_control") != "external":
            fail(errors, f"[{aid}] mountable_surface.anchor_control must be 'external'")
        top_ell = mount_cfg["top_face_ellipse_px"]
    else:
        top_ell = None

    variants = meta.get("variants", [])
    if not variants:
        fail(errors, f"[{aid}] no variants declared")

    for var in variants:
        vid = var["id"]
        alb_path = asset_dir / var["albedo"]
        emi_path = asset_dir / var["emission"]

        for label, path in (("albedo", alb_path), ("emission", emi_path)):
            if not path.is_file():
                fail(errors, f"[{aid}:{vid}] missing {label} PNG: {path}")
                continue
            hashes[str(path.relative_to(REPO_ROOT))] = sha256_file(path)

        if not alb_path.is_file() or not emi_path.is_file():
            continue

        alb = Image.open(alb_path).convert("RGBA")
        emi = Image.open(emi_path).convert("RGBA")
        if alb.size != (cw, ch):
            fail(errors, f"[{aid}:{vid}] albedo size {alb.size} != canvas_px {(cw, ch)}")
            continue
        if emi.size != (cw, ch):
            fail(errors, f"[{aid}:{vid}] emission size {emi.size} != canvas_px {(cw, ch)}")
            continue

        pa = alb.load()
        pe = emi.load()

        non_binary_alpha = 0
        undeclared_colors: Set[Tuple[int, int, int]] = set()
        non_empty_emission = 0
        opaque_coords: List[Tuple[int, int]] = []
        opaque_set: Set[Tuple[int, int]] = set()

        for y in range(ch):
            for x in range(cw):
                r, g, b, a = pa[x, y]
                if a not in (0, 255):
                    non_binary_alpha += 1
                if a == 255:
                    opaque_coords.append((x, y))
                    opaque_set.add((x, y))
                    if (r, g, b) not in allowed_rgb:
                        undeclared_colors.add((r, g, b))
                if not has_emission and pe[x, y][3] != 0:
                    non_empty_emission += 1

        if non_binary_alpha:
            fail(errors, f"[{aid}:{vid}] albedo has {non_binary_alpha} non-binary alpha pixels")
        if undeclared_colors:
            fail(errors, f"[{aid}:{vid}] albedo has undeclared RGB colors: {sorted(undeclared_colors)[:5]}")
        if not has_emission and non_empty_emission:
            fail(errors, f"[{aid}:{vid}] emission mask has {non_empty_emission} non-transparent pixels while has_emission=false")

        if not opaque_coords:
            fail(errors, f"[{aid}:{vid}] albedo is completely transparent")
            continue

        min_x = min(x for x, _ in opaque_coords)
        max_x = max(x for x, _ in opaque_coords)
        min_y = min(y for _, y in opaque_coords)
        max_y = max(y for _, y in opaque_coords)
        bw, bh = max_x - min_x + 1, max_y - min_y + 1
        if (
            abs(min_x - declared_bounds["x"]) > 1
            or abs(min_y - declared_bounds["y"]) > 1
            or abs(bw - declared_bounds["w"]) > 1
            or abs(bh - declared_bounds["h"]) > 1
        ):
            fail(
                errors,
                f"[{aid}:{vid}] bbox ({min_x},{min_y},{bw}x{bh}) deviates from declared visible_bounds_px {declared_bounds}",
            )

        if "mount_mask" in var and var["mount_mask"]:
            mnt_path = asset_dir / var["mount_mask"]
            if not mnt_path.is_file():
                fail(errors, f"[{aid}:{vid}] missing mount_mask PNG: {mnt_path}")
                continue
            hashes[str(mnt_path.relative_to(REPO_ROOT))] = sha256_file(mnt_path)
            mnt = Image.open(mnt_path).convert("RGBA")
            if mnt.size != (cw, ch):
                fail(errors, f"[{aid}:{vid}] mount_mask size {mnt.size} != canvas_px {(cw, ch)}")
                continue
            pm = mnt.load()
            mnt_non_bin = 0
            mnt_outside_alb = 0
            mnt_outside_ell = 0
            mnt_area = 0
            for y in range(ch):
                for x in range(cw):
                    _, _, _, ma = pm[x, y]
                    if ma not in (0, 255):
                        mnt_non_bin += 1
                    if ma == 255:
                        mnt_area += 1
                        if (x, y) not in opaque_set:
                            mnt_outside_alb += 1
                        if top_ell is not None:
                            d = ((x - top_ell["cx"]) / top_ell["rx"]) ** 2 + ((y - top_ell["cy"]) / top_ell["ry"]) ** 2
                            if d > 1.0:
                                mnt_outside_ell += 1
            if mnt_non_bin:
                fail(errors, f"[{aid}:{vid}] mount_mask has {mnt_non_bin} non-binary alpha pixels")
            if mnt_outside_alb:
                fail(errors, f"[{aid}:{vid}] mount_mask has {mnt_outside_alb} pixels outside opaque albedo")
            if mnt_outside_ell:
                fail(errors, f"[{aid}:{vid}] mount_mask has {mnt_outside_ell} pixels outside top_face_ellipse_px")
            if mnt_area <= 150:
                fail(errors, f"[{aid}:{vid}] mount_mask area too small: {mnt_area} px (expected > 150)")
            print(
                f"  OK  {aid}:{vid}  bbox={bw}x{bh}@({min_x},{min_y})  opaque={len(opaque_coords)}px  "
                f"palette={len({pa[x,y][:3] for x,y in opaque_coords})}/{len(allowed_rgb)}  mount={mnt_area}px  uv_blank={not has_emission}"
            )
        else:
            print(
                f"  OK  {aid}:{vid}  bbox={bw}x{bh}@({min_x},{min_y})  opaque={len(opaque_coords)}px  "
                f"palette={len({pa[x,y][:3] for x,y in opaque_coords})}/{len(allowed_rgb)}  uv_blank={not has_emission}"
            )

    return hashes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-determinism", action="store_true", help="Re-run declared generators and verify identical SHA-256 hashes")
    args = parser.parse_args()

    errors: List[str] = []
    if not CATALOG_PATH.is_file():
        print(f"FAIL: missing {CATALOG_PATH}", file=sys.stderr)
        return 1

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    assets = catalog.get("assets", [])
    if not assets:
        print("FAIL: catalog.json contains zero assets", file=sys.stderr)
        return 1

    print(f"Validating {len(assets)} asset(s) from assets/catalog.json ...")
    before_hashes: Dict[str, str] = {}
    generators: List[str] = []
    for entry in assets:
        before_hashes.update(validate_asset_entry(entry, errors))
        meta_path = REPO_ROOT / entry["metadata"]
        if meta_path.is_file():
            gen = json.loads(meta_path.read_text(encoding="utf-8")).get("generator")
            if gen and gen not in generators:
                generators.append(gen)

    if errors:
        print(f"\nFAIL ({len(errors)} error(s)):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    if args.check_determinism:
        print("\nChecking generator determinism (SHA-256) ...")
        for gen in generators:
            subprocess.run([sys.executable, str(REPO_ROOT / gen)], check=True, cwd=REPO_ROOT)
        after_hashes = {rel: sha256_file(REPO_ROOT / rel) for rel in before_hashes}
        diffs = [rel for rel in before_hashes if before_hashes[rel] != after_hashes[rel]]
        if diffs:
            print(f"FAIL: non-deterministic outputs: {diffs}", file=sys.stderr)
            return 1
        print(f"  OK  All {len(before_hashes)} generated PNG/JSON files matched SHA-256 identically.")

    print(f"\nPASS: All validation checks succeeded for {len(assets)} asset(s) ({len(before_hashes)} verified files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
