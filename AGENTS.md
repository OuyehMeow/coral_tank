# Agent Notes — `coral_tank`

Hardcore pixel-art reef & coral tank simulator asset and simulation repository.

## Repository Layout

```text
assets/
  ASSET_SPEC.md          # Project-wide pixel-art, scale, UV, and mount-surface contract
  CATALOG.md             # Human/agent-readable index of all committed assets
  catalog.json           # Machine-readable asset registry
  <category>/<asset_id>/
    README.md            # Integration guide, specs, variants, anchor notes
    <asset_id>.json      # Canonical metadata (dimensions, pivots, palette, UV, mount surface)
    <asset_id>_v01.png   # Daylight albedo sprite (RGBA, binary alpha)
    <asset_id>_v01_emission.png    # UV/actinic emission mask (RGBA, same canvas)
    <asset_id>_v01_mount_mask.png  # Optional pixel-accurate mountable surface mask (RGBA, binary alpha)
    preview_sheet.png    # Magnified visual review sheet (daylight/sand/UV/mask/1x/palette)
tools/
  assets/
    build_<asset_id>.py  # Deterministic Pillow generator scripts
    validate_assets.py   # Automated asset & spec validator
```

## Asset Commit Policy

Small, deterministic pixel-art sprite PNGs, UV emission masks, mount masks, preview sheets, JSON metadata, and Markdown docs live directly under `assets/` and **are committed to this repository**. Large raw working files (`.psd`, `.psb`, `.aseprite-bak`, `.mp4`), runtime state, caches, and secrets are ignored via `.gitignore`.

## Non-Negotiable Asset Invariants

1. **Physical Scale**: `8 px/cm` (`1 px = 1.25 mm`).
2. **2.5D Perspective**: Front-elevated aquarium projection (`top_ellipse_aspect = 0.45`, camera elevation `~26.74°`, vertical wall foreshortening `cos(26.74°) ≈ 0.893`, key light from upper-left).
3. **Pixel Purity**:
   - Always render with **nearest-neighbor** scaling (no smoothing/antialiasing).
   - Albedo and mount-mask PNGs use **strict binary alpha** (`0` or `255`).
   - Every opaque albedo pixel belongs strictly to the asset's declared `palette`.
   - **No baked floor cast shadows** inside sprite PNGs; the engine casts context-aware shadows onto sand, rock, or egg-crate frag racks.
4. **Dual-Layer UV Biofluorescence**: Every variant ships both `<variant>.png` (albedo) and `<variant>_emission.png` (same canvas dimensions). Non-fluorescent assets ship an all-transparent emission mask (`has_emission: false`) so shaders bind both textures uniformly without branching.
5. **Pivot Semantics**:
   - `base_center_px`: bottom-plane ellipse center used for 2.5D rack/grid snapping and depth (Y) sorting.
   - `bottom_edge_px`: lowest visible rim center used for flat shelf/sand visual contact alignment.
6. **External Mountable Surface Control**: Assets supporting attached corals do **not** lock a single hardcoded planting anchor. They expose `mountable_surface` with `"anchor_control": "external"`, ellipse bounds, normalized `(u, v)` coordinate mapping, and per-variant chipped-aware `mount_mask` PNGs so fragging, placement, and encrustation systems decide exact attachment points dynamically.

## Read First

- [assets/ASSET_SPEC.md](assets/ASSET_SPEC.md) — full technical specification & shader formula.
- [assets/CATALOG.md](assets/CATALOG.md) — master index of all available assets.
- [assets/catalog.json](assets/catalog.json) — machine-readable registry for loaders and validators.

## Verification

Run after adding or modifying any asset:

```bash
python3 tools/assets/validate_assets.py
```
