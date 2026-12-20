# Agent Notes — `coral_tank`

Hardcore pixel-art reef & coral tank simulator asset and simulation repository.

## Repository Layout

```text
assets/
  ASSET_SPEC.md          # Project-wide pixel-art, scale, UV, mount-surface & versioning contract
  CATALOG.md             # Human/agent-readable index of all committed assets
  catalog.json           # Machine-readable asset registry (schema v1.1, latest_version pointers)
  <category>/<asset_id>/
    README.md            # Integration guide, version history, latest preview, anchor notes
    <asset_id>.json      # Asset manifest (latest_version, latest_metadata, versions list)
    versions/
      r1/                # Archived immutable revision (sprites, emission, mount_mask, metadata, preview)
      r2/                # Latest revision (sprites, emission, mount_mask, metadata, preview)
gallery/
  index.html             # Self-contained offline browser Asset Showcase Library (auto-built)
tools/
  assets/
    build_<asset_id>.py  # Deterministic Pillow generator scripts
    build_gallery.py     # Builds gallery/index.html (and optional artifact injection)
    validate_assets.py   # Automated validator enforcing latest_version tests & archive integrity
```

## Asset Commit Policy

Small, deterministic pixel-art sprite PNGs, UV emission masks, mount masks, preview sheets, JSON metadata, Markdown docs, and the self-contained `gallery/index.html` showcase live directly in this repository and **are committed**. Large raw working files (`.psd`, `.psb`, `.aseprite-bak`, `.mp4`), runtime state, caches, and secrets are ignored via `.gitignore`.

## Non-Negotiable Asset Invariants

1. **Physical Scale**: `8 px/cm` (`1 px = 1.25 mm`).
2. **2.5D Perspective**: Front-elevated aquarium projection (`top_ellipse_aspect = 0.45`, camera elevation `~26.74°`, vertical wall foreshortening `cos(26.74°) ≈ 0.893`, key light from upper-left). Individually tilted world-space assets are projected using this same `26.74°` tank camera.
3. **Pixel Purity**:
   - Always render with **nearest-neighbor** scaling (no smoothing/antialiasing).
   - Albedo and mount-mask PNGs use **strict binary alpha** (`0` or `255`).
   - Every opaque albedo pixel belongs strictly to the asset's declared `palette`.
   - **No baked floor cast shadows** inside sprite PNGs; the engine casts context-aware shadows onto sand, rock, or egg-crate frag racks.
4. **Dual-Layer UV Biofluorescence**: Every variant ships both `<variant>.png` (albedo) and `<variant>_emission.png` (same canvas dimensions). Non-fluorescent assets ship an all-transparent emission mask (`has_emission: false`) so shaders bind both textures uniformly without branching.
5. **Pivot Semantics**:
   - `base_center_px`: bottom-plane center used for 2.5D rack/grid snapping and depth (Y) sorting.
   - `bottom_edge_px`: lowest visible rim center used for flat shelf/sand visual contact alignment.
6. **External Mountable Surface Control**: Assets supporting attached corals do **not** lock a single hardcoded planting anchor. They expose `mountable_surface` with `"anchor_control": "external"`, unified 2D affine `top_face_projection_px` (`center_px`, `u_axis_px`, `v_axis_px`), and per-variant chipped-aware `mount_mask` PNGs so fragging, placement, and encrustation systems decide exact attachment points dynamically.
7. **Asset Versioning & Latest-Version Testing Rule（所有测试均使用最新版本进行）**:
   - Revisions use `r1`, `r2`, `r3`, ... under `assets/<category>/<asset_id>/versions/r<N>/` (never colliding with wear/pose variants `v01`, `v02`, `v03`).
   - New iterations **MUST** be committed as a new revision directory rather than overwriting archived revisions unless the user explicitly asks to replace an existing revision.
   - **MANDATORY — 所有测试均使用最新版本进行**: ALL automated asset validation tests, simulation tests, shader/UV tests, visual checks, and default engine loaders **MUST** resolve assets dynamically through `assets/catalog.json` → `latest_version` / `latest_metadata`. Never hardcode an archived revision (like `r1`) in tests or default loaders. Archived revisions receive non-destructive integrity checks only.

## Read First

- [assets/ASSET_SPEC.md](assets/ASSET_SPEC.md) — full technical specification, versioning contract & shader formula.
- [assets/CATALOG.md](assets/CATALOG.md) — master index of all available assets & revisions.
- [assets/catalog.json](assets/catalog.json) — machine-readable registry for loaders, gallery, and validators.
- [gallery/index.html](gallery/index.html) — offline interactive browser Asset Showcase Library.

## Verification & Gallery Rebuild

Run after adding or modifying any asset revision:

```bash
python3 tools/assets/build_gallery.py
python3 tools/assets/validate_assets.py --check-determinism
```
