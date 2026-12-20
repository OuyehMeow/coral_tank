#!/usr/bin/env python3
"""Automated asset & spec validator for OuyehMeow/coral_tank (schema v1.1).

Enforces the mandatory project rule:
  所有测试均使用最新版本进行 (All tests MUST run against latest_version).

Checks:
  1. catalog.json (v1.1), asset manifests, and latest_version consistency across
     catalog.json, <asset_id>.json manifest, and versions/<latest>/<asset_id>.json.
  2. Strict validation & optional --check-determinism SHA-256 strictly against
     `latest_version` (canvas_px, binary alpha, palette purity, UV emission mask
     for both has_emission=false and has_emission=true, view-space normal maps,
     mount_mask containment, visible bbox, rock placement_rules & arch tunnel holes).
  3. Non-destructive integrity checks on archived revisions (never regenerated).
  4. Gallery sync check confirming gallery/index.html embeds every asset's latest_version.

Usage:
  python3 tools/assets/validate_assets.py
  python3 tools/assets/validate_assets.py --check-determinism
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Set, Tuple

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = REPO_ROOT / "assets" / "catalog.json"
GALLERY_PATH = REPO_ROOT / "gallery" / "index.html"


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


def has_enclosed_hole(opaque_set: Set[Tuple[int, int]], w: int, h: int, min_px: int = 25) -> bool:
    seen: Set[Tuple[int, int]] = set()
    q: deque[Tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if (x, y) not in opaque_set and (x, y) not in seen:
                seen.add((x, y))
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if (x, y) not in opaque_set and (x, y) not in seen:
                seen.add((x, y))
                q.append((x, y))
    while q:
        cx, cy = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            pt = (cx + dx, cy + dy)
            if 0 <= pt[0] < w and 0 <= pt[1] < h and pt not in opaque_set and pt not in seen:
                seen.add(pt)
                q.append(pt)
    hole_px = w * h - len(opaque_set) - len(seen)
    return hole_px >= min_px


def check_point_in_mount_plane(mount_cfg: Dict, x: int, y: int) -> bool:
    """Validate planar substrates via affine projection; organic rocks skip ellipse gate."""
    proj = mount_cfg.get("top_face_projection_px")
    if proj is not None:
        cx, cy = proj["center_px"]
        ux, uy = proj["u_axis_px"]
        vx, vy = proj["v_axis_px"]
        det = ux * vy - vx * uy
        if abs(det) < 1e-6:
            return False
        dx, dy = x - cx, y - cy
        u = (dx * vy - vx * dy) / det
        v = (ux * dy - dx * uy) / det
        return (u * u + v * v) <= 1.08
    ell = mount_cfg.get("top_face_ellipse_px")
    if ell is not None:
        d = ((x - ell["cx"]) / ell["rx"]) ** 2 + ((y - ell["cy"]) / ell["ry"]) ** 2
        return d <= 1.08
    return True


def validate_revision(
    aid: str,
    ver_id: str,
    meta_path: Path,
    strict_latest: bool,
    errors: List[str],
) -> Tuple[Dict[str, str], str]:
    hashes: Dict[str, str] = {}
    tag = f"{aid}@{ver_id}"
    if not meta_path.is_file():
        fail(errors, f"[{tag}] missing metadata JSON: {meta_path}")
        return hashes, ""

    rev_dir = meta_path.parent
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(errors, f"[{tag}] invalid JSON: {exc}")
        return hashes, ""

    if meta.get("version") != ver_id:
        fail(errors, f"[{tag}] metadata.version='{meta.get('version')}' != '{ver_id}'")
    expected_status = "latest" if strict_latest else "archived"
    if meta.get("status") != expected_status:
        fail(errors, f"[{tag}] metadata.status='{meta.get('status')}' != '{expected_status}'")

    preview_name = meta.get("preview_sheet")
    if preview_name and not (rev_dir / preview_name).is_file():
        fail(errors, f"[{tag}] missing preview_sheet: {rev_dir / preview_name}")

    if strict_latest:
        hashes[str(meta_path.relative_to(REPO_ROOT))] = sha256_file(meta_path)

    cw, ch = meta["sprite"]["canvas_px"]
    declared_bounds = meta["sprite"]["visible_bounds_px"]
    allowed_rgb: Set[Tuple[int, int, int]] = {hex_to_rgb(p["hex"]) for p in meta.get("palette", [])}
    if not allowed_rgb:
        fail(errors, f"[{tag}] palette is empty")

    uv_cfg = meta.get("uv_fluorescence", {})
    has_emission = bool(uv_cfg.get("has_emission", False))
    mount_cfg = meta.get("mountable_surface")
    if mount_cfg is not None and mount_cfg.get("anchor_control") != "external":
        fail(errors, f"[{tag}] mountable_surface.anchor_control must be 'external'")

    # Enforce rock placement_rules invariants on latest revision
    if strict_latest and meta.get("category") == "rocks":
        pr = meta.get("placement_rules", {})
        for req_key in ("immovable_after_commit", "reset_only_rearrange", "scalable", "rotatable_front_view"):
            if pr.get(req_key) is not True:
                fail(errors, f"[{tag}] placement_rules.{req_key} must be true for rocks")

    variants = meta.get("variants", [])
    if not variants:
        fail(errors, f"[{tag}] no variants declared")

    for var in variants:
        vid = var["id"]
        alb_path = rev_dir / var["albedo"]
        emi_path = rev_dir / var["emission"]

        for label, path in (("albedo", alb_path), ("emission", emi_path)):
            if not path.is_file():
                fail(errors, f"[{tag}:{vid}] missing {label} PNG: {path}")
                continue
            if strict_latest:
                hashes[str(path.relative_to(REPO_ROOT))] = sha256_file(path)

        if not alb_path.is_file() or not emi_path.is_file():
            continue

        alb = Image.open(alb_path).convert("RGBA")
        emi = Image.open(emi_path).convert("RGBA")
        if alb.size != (cw, ch):
            fail(errors, f"[{tag}:{vid}] albedo size {alb.size} != canvas_px {(cw, ch)}")
            continue
        if emi.size != (cw, ch):
            fail(errors, f"[{tag}:{vid}] emission size {emi.size} != canvas_px {(cw, ch)}")
            continue

        pa, pe = alb.load(), emi.load()
        non_binary_alpha = 0
        undeclared_colors: Set[Tuple[int, int, int]] = set()
        emi_active_px = 0
        emi_outside_alb = 0
        opaque_coords: List[Tuple[int, int]] = []
        opaque_set: Set[Tuple[int, int]] = set()

        for y in range(ch):
            for x in range(cw):
                r, g, b, a = pa[x, y]
                ea = pe[x, y][3]
                if a not in (0, 255):
                    non_binary_alpha += 1
                if a == 255:
                    opaque_coords.append((x, y))
                    opaque_set.add((x, y))
                    if (r, g, b) not in allowed_rgb:
                        undeclared_colors.add((r, g, b))
                if ea != 0:
                    emi_active_px += 1
                    if a == 0:
                        emi_outside_alb += 1

        if non_binary_alpha:
            fail(errors, f"[{tag}:{vid}] albedo has {non_binary_alpha} non-binary alpha pixels")
        if undeclared_colors:
            fail(errors, f"[{tag}:{vid}] undeclared RGB colors: {sorted(undeclared_colors)[:5]}")
        if not has_emission and emi_active_px:
            fail(errors, f"[{tag}:{vid}] emission mask not blank while has_emission=false ({emi_active_px} px)")
        if has_emission and emi_active_px == 0:
            fail(errors, f"[{tag}:{vid}] emission mask is empty while has_emission=true")
        if emi_outside_alb:
            fail(errors, f"[{tag}:{vid}] emission mask has {emi_outside_alb} px outside opaque albedo")

        if not opaque_coords:
            fail(errors, f"[{tag}:{vid}] albedo is empty")
            continue

        min_x = min(x for x, _ in opaque_coords)
        max_x = max(x for x, _ in opaque_coords)
        min_y = min(y for _, y in opaque_coords)
        max_y = max(y for _, y in opaque_coords)
        bw, bh = max_x - min_x + 1, max_y - min_y + 1
        if strict_latest:
            if (
                abs(min_x - declared_bounds["x"]) > 1
                or abs(min_y - declared_bounds["y"]) > 1
                or abs(bw - declared_bounds["w"]) > 1
                or abs(bh - declared_bounds["h"]) > 1
            ):
                fail(errors, f"[{tag}:{vid}] bbox ({min_x},{min_y},{bw}x{bh}) != declared {declared_bounds}")

            if meta.get("has_swim_through_hole") is True:
                if not has_enclosed_hole(opaque_set, cw, ch, min_px=25):
                    fail(errors, f"[{tag}:{vid}] declared has_swim_through_hole=true but no enclosed transparent tunnel found")

        # Optional normal map check
        nrm_name = var.get("normal")
        nrm_ok = "-"
        if nrm_name:
            nrm_path = rev_dir / nrm_name
            if not nrm_path.is_file():
                fail(errors, f"[{tag}:{vid}] missing normal PNG: {nrm_path}")
            else:
                if strict_latest:
                    hashes[str(nrm_path.relative_to(REPO_ROOT))] = sha256_file(nrm_path)
                nrm = Image.open(nrm_path).convert("RGBA")
                if nrm.size != (cw, ch):
                    fail(errors, f"[{tag}:{vid}] normal size {nrm.size} != canvas_px {(cw, ch)}")
                else:
                    pn = nrm.load()
                    nrm_non_bin = 0
                    nrm_mismatch = 0
                    for y in range(ch):
                        for x in range(cw):
                            na = pn[x, y][3]
                            if na not in (0, 255):
                                nrm_non_bin += 1
                            if (na == 255) != ((x, y) in opaque_set):
                                nrm_mismatch += 1
                    if nrm_non_bin:
                        fail(errors, f"[{tag}:{vid}] normal has {nrm_non_bin} non-binary alpha pixels")
                    if nrm_mismatch:
                        fail(errors, f"[{tag}:{vid}] normal alpha differs from albedo at {nrm_mismatch} px")
                    nrm_ok = "ok"

        # Optional mount mask check
        mnt_name = var.get("mount_mask")
        mnt_area = None
        if mnt_name:
            mnt_path = rev_dir / mnt_name
            if not mnt_path.is_file():
                fail(errors, f"[{tag}:{vid}] missing mount_mask PNG: {mnt_path}")
                continue
            if strict_latest:
                hashes[str(mnt_path.relative_to(REPO_ROOT))] = sha256_file(mnt_path)
            mnt = Image.open(mnt_path).convert("RGBA")
            if mnt.size != (cw, ch):
                fail(errors, f"[{tag}:{vid}] mount_mask size {mnt.size} != canvas_px {(cw, ch)}")
                continue
            pm = mnt.load()
            mnt_non_bin = 0
            mnt_outside_alb = 0
            mnt_outside_plane = 0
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
                        if strict_latest and mount_cfg is not None and not check_point_in_mount_plane(mount_cfg, x, y):
                            mnt_outside_plane += 1
            if mnt_non_bin:
                fail(errors, f"[{tag}:{vid}] mount_mask has {mnt_non_bin} non-binary alpha pixels")
            if mnt_outside_alb:
                fail(errors, f"[{tag}:{vid}] mount_mask has {mnt_outside_alb} px outside opaque albedo")
            if strict_latest and mnt_outside_plane:
                fail(errors, f"[{tag}:{vid}] mount_mask has {mnt_outside_plane} px outside mount plane")
            min_mount = 150 if (mount_cfg and mount_cfg.get("surface_plane") != "organic_top_ledges") else 40
            if strict_latest and mnt_area < min_mount:
                fail(errors, f"[{tag}:{vid}] mount_mask area too small: {mnt_area} px (expected >= {min_mount})")

        if strict_latest:
            print(
                f"  OK  [LATEST {ver_id}] {aid}:{vid}  bbox={bw}x{bh}  opaque={len(opaque_coords)}px  "
                f"pal={len({pa[x,y][:3] for x,y in opaque_coords})}/{len(allowed_rgb)}  "
                f"emi={emi_active_px}px  nrm={nrm_ok}  mount={mnt_area}px"
            )
        else:
            print(f"  OK  [ARCHIVE {ver_id}] {aid}:{vid}  canvas={cw}x{ch}  opaque={len(opaque_coords)}px  mount={mnt_area}px")

    return hashes, meta.get("generator", "")


def check_gallery_sync(catalog: Dict, errors: List[str]) -> None:
    if not GALLERY_PATH.is_file():
        fail(errors, f"missing gallery showcase: {GALLERY_PATH}")
        return
    txt = GALLERY_PATH.read_text(encoding="utf-8")
    m = re.search(r"/\*__GALLERY_DATA_START__\*/(.*?)/\*__GALLERY_DATA_END__\*/", txt, flags=re.S)
    if not m:
        fail(errors, "gallery/index.html missing embedded GALLERY_DATA sentinel markers")
        return
    try:
        gdata = json.loads(m.group(1))
    except Exception as exc:
        fail(errors, f"gallery/index.html contains invalid embedded JSON: {exc}")
        return

    gmap = {a["asset_id"]: a for a in gdata.get("assets", [])}
    for entry in catalog.get("assets", []):
        aid = entry["asset_id"]
        if aid not in gmap:
            fail(errors, f"gallery/index.html missing asset '{aid}'")
            continue
        if gmap[aid].get("latest_version") != entry["latest_version"]:
            fail(errors, f"gallery/index.html out of sync for '{aid}': {gmap[aid].get('latest_version')} != {entry['latest_version']}")
        if entry["latest_version"] not in gmap[aid].get("revisions", {}):
            fail(errors, f"gallery/index.html missing revision '{entry['latest_version']}' for '{aid}'")
    print(f"  OK  [GALLERY SYNC] gallery/index.html matches latest_version for {len(catalog.get('assets', []))} asset(s).")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-determinism", action="store_true", help="Re-run latest_version generators and compare SHA-256")
    args = parser.parse_args()

    errors: List[str] = []
    if not CATALOG_PATH.is_file():
        print(f"FAIL: missing {CATALOG_PATH}", file=sys.stderr)
        return 1

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    if catalog.get("schema_version") != "1.1":
        fail(errors, f"catalog.json schema_version '{catalog.get('schema_version')}' != '1.1'")

    assets = catalog.get("assets", [])
    if not assets:
        fail(errors, "catalog.json contains zero assets")

    print(f"Validating {len(assets)} asset(s) from assets/catalog.json (Policy: 所有测试均使用最新版本进行) ...")
    latest_hashes: Dict[str, str] = {}
    generators: List[str] = []

    for entry in assets:
        aid = entry["asset_id"]
        cat_latest = entry.get("latest_version")
        for key in ("manifest", "latest_metadata", "readme", "preview_sheet"):
            rel = entry.get(key)
            if not rel or not (REPO_ROOT / rel).is_file():
                fail(errors, f"[{aid}] missing catalog '{key}' file: {rel}")

        manifest_path = REPO_ROOT / entry["manifest"]
        if not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        man_latest = manifest.get("latest_version")
        if man_latest != cat_latest:
            fail(errors, f"[{aid}] catalog latest_version '{cat_latest}' != manifest '{man_latest}'")

        expected_latest_meta = str((manifest_path.parent / manifest["latest_metadata"]).relative_to(REPO_ROOT))
        if expected_latest_meta != entry.get("latest_metadata"):
            fail(errors, f"[{aid}] catalog latest_metadata '{entry.get('latest_metadata')}' != manifest '{expected_latest_meta}'")

        for vrec in manifest.get("versions", []):
            vid = vrec["version"]
            vmeta_path = manifest_path.parent / vrec["metadata"]
            is_latest = vid == man_latest
            vh, gen = validate_revision(aid, vid, vmeta_path, strict_latest=is_latest, errors=errors)
            if is_latest:
                latest_hashes.update(vh)
                if gen and gen not in generators:
                    generators.append(gen)

    check_gallery_sync(catalog, errors)

    if errors:
        print(f"\nFAIL ({len(errors)} error(s)):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    if args.check_determinism:
        print(f"\nChecking latest_version generator determinism (SHA-256) for {len(generators)} generator(s) ...")
        for gen in generators:
            subprocess.run([sys.executable, str(REPO_ROOT / gen)], check=True, cwd=REPO_ROOT)
        after_hashes = {rel: sha256_file(REPO_ROOT / rel) for rel in latest_hashes}
        diffs = [rel for rel in latest_hashes if latest_hashes[rel] != after_hashes[rel]]
        if diffs:
            print(f"FAIL: non-deterministic latest_version outputs: {diffs}", file=sys.stderr)
            return 1
        print(f"  OK  All {len(latest_hashes)} latest_version PNG/JSON files matched SHA-256 identically.")

    print(f"\nPASS: All latest_version tests, archive integrity checks, and gallery sync checks passed ({len(latest_hashes)} latest files verified).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
