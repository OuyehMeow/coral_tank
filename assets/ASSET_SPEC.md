# `coral_tank` Asset Specification (`v1.1`)

This document defines the canonical technical, artistic, and versioning contract for all pixel-art assets in `OuyehMeow/coral_tank`. Every asset generator, engine loader, shader, browser gallery, and reviewing agent must follow these rules so substrates, corals, rockwork, equipment, and critters align seamlessly in physical scale, perspective, lighting, UV biofluorescence, and revision lifecycle.

---

## 1. Physical Scale & Canvas Grid

| Parameter | Value | Notes |
| --- | --- | --- |
| `pixels_per_cm` | `8` | `1 px = 1.25 mm` world precision |
| Canvas multiples | `8 px` preferred | Clean tile packing & integer zoom previews |
| Resampling | Nearest-neighbor | Never apply bilinear/bicubic scaling or sub-pixel blur |

World dimensions are authored in centimeters (`diameter_cm`, `width_cm`, `depth_cm`, `height_cm`) and converted to pixels using `px = cm * 8`.

---

## 2. 2.5D Aquarium Projection & Lighting

- **Camera view**: Front-elevated aquarium perspective (`camera_elevation_deg = 26.74°`, `top_ellipse_aspect = 0.45`, vertical wall foreshortening `cos(26.74°) ≈ 0.893`).
- **World-space tilted assets**: Objects pitched/rolled in world space (e.g., a frag disc tilted `15°` left and `30°` forward on reef rock) are ray-cast or projected through this **same `26.74°` tank camera** so perspective stays physically consistent across the entire reef.
- **Key light direction**: Upper-left (`≈ 10:30` clock direction), front-biased in camera space.
  - Upper-left rims and top-left faces receive the warmest/brightest light ramp values.
  - Front bevel lips catch a crisp `1–2 px` edge highlight.
  - Right and lower surfaces shift smoothly toward cooler, darker shadows.
- **No baked floor cast shadows**: Sprites must have clean transparent backgrounds with zero cast drop shadow so the same sprite can rest on aragonite sand, live rock, bare glass, or perforated egg-crate frag racks.

---

## 3. Pixel-Art Craft Rules

1. **Strict Binary Alpha**: Every pixel in albedo and `mount_mask` PNGs must have `alpha === 0` or `alpha === 255`. No semi-transparent anti-aliasing halos.
2. **Restrained, Hue-Shifted Palettes**:
   - Every non-transparent albedo pixel must exist verbatim in the asset's metadata `palette` dictionary.
   - Highlights shift slightly warmer; shadows shift slightly cooler.
3. **Selective Colored Outlines (`sel-out`)**:
   - Use continuous `1 px` silhouettes colored from mid-dark palette ramps (`top-left` softer, `bottom-right` darkest). Avoid flat `#000000` outlines.
4. **Deliberate Pixel Clusters**:
   - Favor sculpted bevels, cohesive scuffs/wear patches, paired pore+catchlight pixels, and crisp fracture steps over raw random salt-and-pepper noise or uniform pillow shading.
5. **Deterministic Generation**:
   - Procedural/hybrid generator scripts in `tools/assets/` must be seeded and deterministic (identical SHA-256 outputs on repeated runs).

---

## 4. Dual-Layer UV Biofluorescence Pipeline

Every asset variant ships **two RGBA PNGs of identical dimensions**:

| Layer | Filename | Purpose |
| --- | --- | --- |
| Daylight Albedo | `<asset_id>_vXX.png` | Standard diffuse pixel color under white reef lighting |
| UV Emission Mask | `<asset_id>_vXX_emission.png` | Fluorescence emission color & alpha mask under actinic/UV light (`420 nm`) |

Non-fluorescent assets (e.g., bare aragonite/ceramic frag discs) still ship an all-transparent `<asset_id>_vXX_emission.png` with `"has_emission": false` in metadata so rendering pipelines bind `(albedo, emission)` uniformly with zero branching.

### Recommended Compositing Formula

```text
final_rgb = albedo_rgb * mix(daylight_tint, actinic_tint * actinic_reflectance, uv_factor)
          + emission_rgb * emission_alpha * uv_factor * emission_intensity
```

Typical defaults:
- `daylight_tint`: `(1.00, 1.00, 1.00)`
- `actinic_tint`: `(0.22, 0.42, 0.92)` (deep 420 nm blue-violet reef wash)
- `actinic_reflectance`: per-asset scalar in metadata (`uv_fluorescence.actinic_albedo_reflectance`, e.g., `0.55` for matte chalky aragonite)
- `uv_factor`: `0.0` (noon daylight) to `1.0` (full actinic/night UV mode)
- `emission_intensity`: global/light-driven multiplier (e.g., `1.0`–`1.6`)

### 4.2 Optional View-Space Normal Map Layer (`<asset_id>_vXX_normal.png`)

Assets that support **front-view rotation** (`rotatable_front_view: true`, such as reef rocks) ship an RGBA view-space normal map with the exact same `canvas_px` and strict binary alpha mask (`0 | 255`) as albedo:

- **Coordinate convention**: `+X` right, `+Y` up, `+Z` toward viewer.
- **RGB encoding**: `R = round((nx * 0.5 + 0.5) * 255)`, `G = round((ny * 0.5 + 0.5) * 255)`, `B = round((nz * 0.5 + 0.5) * 255)`.
- **Front-view rotation (`θ` clockwise in screen space, with optional horizontal flip `flip_x`)**:
  1. If `flip_x`: `nx = -nx`.
  2. Rotate in view plane:
     - `nx' =  nx * cos(θ) + ny * sin(θ)`
     - `ny' = -nx * sin(θ) + ny * cos(θ)`
     - `nz' =  nz`
  3. Relight against fixed upper-left tank LED direction `L = normalize(-0.42, 0.50, 0.76)`:
     - `delta = clamp(dot(N_rot, L), 0.08, 1.0) - clamp(dot(N_orig, L), 0.08, 1.0)`
     - `relight = clamp(1.0 + 0.62 * delta, 0.55, 1.38)`
     - Multiply diffuse `albedo_rgb` by `relight` (at `θ = 0°, flip_x = false`, `relight === 1.0` exactly).

---

## 5. Pivots, Placement Lifecycle & Sorting Conventions

Metadata declares placement pivots in sprite-local pixel coordinates (origin `(0, 0)` at top-left):

- **`base_center_px`**: Center of the object's bottom contact ellipse (`[x, y]`). Use for **2.5D rack/grid snapping**, physical collision centering, and **Y-depth sorting** against other objects and corals.
- **`top_center_px`** *(optional, recommended on tilted 3D assets)*: Center of the object's top mountable plane (`[x, y]`).
- **`bottom_edge_px`**: Center of the lowest visible foreground rim (`[x, y]`). Use only when aligning against a flat front shelf line or ruler baseline.
- **`rotation_pivot_px`** *(optional, required on front-rotatable rocks)*: Silhouette center of mass (`[x, y]`) used as the pivot for front-view rotation and scaling during aquascape setup.
- **`z_axis_screen_dir`** *(optional, tilted assets)*: Unit 2D screen vector of the object's local `+Z` axis for visual debug overlays and upward coral growth biasing.

### 5.1 Static Hardscape `placement_rules` Schema

Assets placed once during tank setup (such as reef rocks) declare `placement_rules`:

```json
"placement_rules": {
  "placement_phase": "aquascape_setup",
  "immovable_after_commit": true,
  "reset_only_rearrange": true,
  "scalable": true,
  "scale_range": [0.6, 1.6],
  "rotatable_front_view": true,
  "rotation_axis": "camera_view_z_roll",
  "rotation_range_deg": [-180.0, 180.0],
  "rotation_pivot": "rotation_pivot_px",
  "allow_flip_x": true,
  "dynamic_relight_with_normal_map": true
}
```

Once the player commits the aquascape and starts cycling the tank, rocks with `immovable_after_commit: true` **cannot** be moved, rescaled, or rotated except by resetting the tank (`reset_only_rearrange: true`).

---

## 6. External Mountable Surface Protocol

Substrates and rocks that host corals do **not** force a single fixed planting coordinate. Metadata declares `mountable_surface` with `"anchor_control": "external"`:

- **Planar substrates** (e.g., `frag_disc_5cm`) expose a unified 2D affine projection (`top_face_projection_px`) handling both upright and 3D-tilted discs identically:

```json
"mountable_surface": {
  "anchor_control": "external",
  "surface_plane": "top_ellipse",
  "normal_world": [-0.22414, 0.5, 0.83652],
  "top_face_projection_px": {
    "center_px": [22.15, 19.32],
    "u_axis_px": [18.84, -5.05],
    "v_axis_px": [2.52, -13.18],
    "radius_px": 19.5,
    "safe_radius_px": 15.5,
    "safe_scale": 0.7949,
    "formula_px": "x = cx + u * u_axis_px[0] + v * v_axis_px[0]; y = cy + u * u_axis_px[1] + v * v_axis_px[1]"
  },
  "suggested_default_px": [22.15, 19.32],
  "mask_convention": "RGBA #FFFFFF (alpha=255) marks intact bevel-inset mountable pixels; alpha=0 marks excluded bevel, rim chip, hairline crack, side wall, or empty space."
}
```

- **Organic hardscape** (e.g., `assets/rocks/`) declares `"surface_plane": "organic_top_ledges"` and `"rotation_aware_normal_recompute": true`. Because rocks may be front-rotated before tank lock, runtime coral placement validates candidate spots by combining `mount_mask` (or opaque non-edge rock pixels) with the **rotated** normal map (`ny_rot > 0.12` and `nz_rot > 0.25`) so corals mount only on upward-facing ledges in the committed pose.

Each variant provides `<asset_id>_vXX_mount_mask.png` matching its exact silhouette and unrotated default surface geometry.

---

## 7. Asset Versioning & Latest-Version Testing Rule（所有测试均使用最新版本进行）

Asset **revisions** use sequential identifiers (`r1`, `r2`, `r3`, ...) cleanly separated from intra-revision **variants** (`v01`, `v02`, `v03`).

```text
assets/
  ASSET_SPEC.md
  CATALOG.md
  catalog.json
  <category>/<asset_id>/
    README.md
    <asset_id>.json                  # Manifest pointing to latest_version & all versions
    versions/
      r1/                            # Archived immutable revision
        <asset_id>.json
        <asset_id>_v01.png
        <asset_id>_v01_emission.png
        <asset_id>_v01_mount_mask.png
        preview_sheet.png
      r2/                            # Latest revision (status: "latest")
        ...
```

### Mandatory Rules

1. **Preserve history**: Adding an angle tweak, material polish, or structural upgrade creates a new `versions/r<N>/` directory rather than overwriting prior revisions unless explicitly requested.
2. **所有测试均使用最新版本进行（All tests MUST use `latest_version`）**:
   - Every automated asset check, simulation test, shader/UV test, visual verification, and default runtime loader **MUST** resolve assets via `assets/catalog.json` → `latest_version` / `latest_metadata`.
   - Never hardcode an archived revision path (e.g., `versions/r1/...`) in tests or default loaders.
   - Archived revisions only undergo non-destructive integrity checks (files exist, valid JSON, valid dimensions/alpha/palette) and are **never** re-targeted by determinism regeneration.
3. **Manifest consistency**: For every asset, `catalog.json.assets[].latest_version`, the asset manifest's `latest_version`, and the active revision JSON's `version` + `status == "latest"` must all match.

---

## 8. Browser Asset Showcase (`gallery/index.html`)

The repository ships a self-contained, zero-CDN offline interactive browser showcase at `gallery/index.html` generated deterministically from `assets/catalog.json`:

```bash
python3 tools/assets/build_gallery.py
```

Capabilities:
- Category filtering, search, and `LATEST` revision badges.
- Crisp nearest-neighbor canvas inspection (`1×`–`8×`), variant selector (`v01`/`v02`/`v03`/`All 3`), and **revision comparison mode** (`r1` vs `r2`).
- Live Daylight ↔ Actinic/UV `420 nm` shader slider implementing Section 4's exact compositing formula.
- Backdrop switching (dark reef water, actinic night, aragonite sand, alpha checkerboard) and `mount_mask` / pivot / Z-axis / pixel-grid overlays.
- Interactive external coral mount-anchor tester inverting `top_face_projection_px` to display `(u, v)`, `(dx_cm, dy_cm)`, and real-time `mount_mask` validity.

---

## 9. Validation

Run after creating or updating any asset revision or regenerating the gallery:

```bash
python3 tools/assets/build_gallery.py
python3 tools/assets/validate_assets.py --check-determinism
```

Checks enforced:
- Catalog v1.1 schema, manifest consistency, and `latest_version` alignment across all metadata files.
- Full strict validation (`canvas_px`, binary alpha, palette purity, UV emission compliance, affine `top_face_projection_px` mount-mask containment, visible bbox, and SHA-256 determinism) strictly targeting **`latest_version`**.
- Non-destructive integrity checks on archived revisions.
- Gallery sync verification confirming `gallery/index.html` embeds every asset's `latest_version`.
