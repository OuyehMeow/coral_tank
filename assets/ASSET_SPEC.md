# `coral_tank` Asset Specification (`v1.0`)

This document defines the canonical technical and artistic contract for all pixel-art assets in `OuyehMeow/coral_tank`. Every asset generator, engine loader, shader, and reviewing agent must follow these rules so substrates, corals, rockwork, equipment, and critters align seamlessly in physical scale, perspective, lighting, and UV biofluorescence.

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

- **View**: Front-elevated aquarium perspective looking slightly downward so both top surfaces (where corals mount and encrust) and front vertical thickness remain readable.
- **Top ellipse aspect ratio** (`top_ellipse_aspect`): `0.45` (`ry / rx = 0.45`).
- **Derived camera elevation**: `asin(0.45) ≈ 26.74°`.
- **Vertical wall foreshortening**: `cos(26.74°) ≈ 0.893` (e.g., a `2.0 cm` thick object renders `2.0 × 8 × 0.893 ≈ 14.3 px`, rounded to `14 px` vertical cylinder wall).
- **Key light direction**: Upper-left (`≈ 10:30` clock direction), front-biased.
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

---

## 5. Pivots & Sorting Conventions

Metadata declares two distinct placement pivots in sprite-local pixel coordinates (origin `(0, 0)` at top-left, pixel centers at `(i + 0.5, j + 0.5)` or half-integer centers for even dimensions):

- **`base_center_px`**: Center of the object's bottom contact ellipse (`[x, y]`). Use for **2.5D rack/grid snapping**, physical collision centering, and **Y-depth sorting** against other objects and corals.
- **`bottom_edge_px`**: Center of the lowest visible foreground rim (`[x, y]`). Use only when aligning against a flat front shelf line or ruler baseline.

---

## 6. External Mountable Surface Protocol

Substrates and rocks that host corals do **not** force a single fixed planting coordinate. Instead, metadata declares a `mountable_surface` object with `"anchor_control": "external"`:

```json
"mountable_surface": {
  "anchor_control": "external",
  "surface_plane": "top_ellipse",
  "normal_world": [0.0, 0.0, 1.0],
  "top_face_ellipse_px": { "cx": 23.5, "cy": 12.0, "rx": 19.5, "ry": 8.8 },
  "safe_mount_ellipse_px": { "cx": 23.5, "cy": 12.0, "rx": 15.5, "ry": 6.6 },
  "uv_mapping": {
    "domain": "u^2 + v^2 <= 1.0 (normalized inside safe_mount_ellipse_px; u right, v down)",
    "formula_px": "x = cx + u * rx; y = cy + v * ry",
    "formula_cm": "x = cx + dx_cm * pixels_per_cm; y = cy + dy_cm * pixels_per_cm * top_ellipse_aspect"
  },
  "suggested_default_px": [23.5, 12.0],
  "mask_convention": "RGBA #FFFFFF (alpha=255) marks intact mountable pixels; alpha=0 marks excluded bevel, rim chip, side wall, or empty space."
}
```

Each variant provides `<asset_id>_vXX_mount_mask.png` matching its exact silhouette and damage (chips, notches, cracks), allowing fragging, placement, colony growth, and encrustation systems to:
1. Choose single or multi-frag positions externally via `(u, v)` or `(dx_cm, dy_cm)`.
2. Check whether target pixel `(floor(x), floor(y))` has `mount_mask.alpha == 255`.
3. Clamp or nearest-search inside `mount_mask` if a requested coordinate falls on a chipped edge.

---

## 7. Standard Asset Directory & Registry Schema

```text
assets/
  ASSET_SPEC.md
  CATALOG.md
  catalog.json
  <category>/<asset_id>/
    README.md
    <asset_id>.json
    <asset_id>_v01.png
    <asset_id>_v01_emission.png
    <asset_id>_v01_mount_mask.png    # optional, required when mountable_surface is declared
    preview_sheet.png
```

### `assets/catalog.json`

Top-level registry tracking `schema_version`, `pixels_per_cm`, `projection`, and an `assets` array where each entry links to its metadata JSON, README, and preview sheet.

### Validation

Run the automated suite after creating or updating any asset:

```bash
python3 tools/assets/validate_assets.py
```

Checks enforced:
- Valid JSON schemas & required files present.
- Image dimensions match declared `sprite.canvas_px`.
- Strict binary alpha (`0` or `255`) on albedo and mount masks.
- Strict palette purity (zero undeclared RGB values in opaque albedo pixels).
- Empty emission mask compliance when `has_emission == false`.
- Mount mask containment (every mount pixel is opaque in albedo and inside `top_face_ellipse_px`, with non-trivial area).
- Opaque bounding boxes align with declared `visible_bounds_px`.
