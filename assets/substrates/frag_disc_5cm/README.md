# `frag_disc_5cm` — 幼年珊瑚培育圆饼基质（5 cm × 2 cm 磨损灰白）

![frag_disc_5cm preview sheet](preview_sheet.png)

## 1. Asset Overview

| Field | Value |
| --- | --- |
| Asset ID | `frag_disc_5cm` |
| Category | `substrates` |
| Material | Porous aragonite / ceramic (`porous_aragonite_ceramic`) |
| Condition | Weathered, worn grayish-white (`weathered_worn_grayish_white`) |
| Physical Size | `5.0 cm` diameter × `2.0 cm` thickness |
| Scale | `8 px/cm` (`1 px = 1.25 mm`) |
| Projection | 2.5D front-elevated aquarium (`top_ellipse_aspect = 0.45`, elevation `26.74°`, wall foreshortening `0.893`, top-left key light) |
| Canvas Size | `48 × 40 px` (no baked floor cast shadow) |
| Visible Bounds | `x: 4, y: 3, w: 40, h: 33 px` |
| Alpha / Scaling | Strict binary alpha (`0 | 255`), nearest-neighbor only |
| UV Biofluorescence | Dual-layer compliant (`has_emission: false`, blank transparent emission masks, `actinic_albedo_reflectance: 0.55`) |
| Planting Anchor Control | **External** (`anchor_control: "external"` — controlled by caller systems via `mountable_surface` & `mount_mask`) |

See [../../ASSET_SPEC.md](../../ASSET_SPEC.md) for the repository-wide rendering and shader contract.

---

## 2. File Manifest

| File | Description |
| --- | --- |
| `frag_disc_5cm.json` | Canonical machine-readable metadata (dimensions, pivots, palette, UV config, `mountable_surface`, variant weights) |
| `frag_disc_5cm_v01.png` | `standard_weathered` daylight albedo (`48×40`, weight `0.50`) — front-right rim chip, back-left nibble, soft diagonal wear, 5 micro-pits |
| `frag_disc_5cm_v01_emission.png` | `v01` UV emission mask (`48×40`, all-transparent) |
| `frag_disc_5cm_v01_mount_mask.png` | `v01` intact top mountable mask (`48×40`, `#FFFFFF` binary alpha, `313 px`) |
| `frag_disc_5cm_v02.png` | `chipped_cracked` daylight albedo (`48×40`, weight `0.30`) — front-left rim chip, bottom-right notch, curved right-center hairline crack, mid-side wear band |
| `frag_disc_5cm_v02_emission.png` | `v02` UV emission mask (`48×40`, all-transparent) |
| `frag_disc_5cm_v02_mount_mask.png` | `v02` intact top mountable mask (`48×40`, `#FFFFFF` binary alpha, `277 px`; automatically excludes hairline crack & rim chips) |
| `frag_disc_5cm_v03.png` | `heavily_eroded` daylight albedo (`48×40`, weight `0.20`) — softened bevel, concave center-left wear patch, denser aragonite pitting, richer lower patina |
| `frag_disc_5cm_v03_emission.png` | `v03` UV emission mask (`48×40`, all-transparent) |
| `frag_disc_5cm_v03_mount_mask.png` | `v03` intact top mountable mask (`48×40`, `#FFFFFF` binary alpha, `320 px`) |
| `preview_sheet.png` | 8× nearest-neighbor review sheet (dark reef water, aragonite sand, 420 nm actinic simulation, `mount_mask` & pivots overlay, 1× native strip, scale bar, 12-color palette) |

---

## 3. Placement Pivots & Sorting

Sprite-local coordinates use `(0, 0)` at the top-left corner:

- **`base_center_px`: `[23.5, 26.0]`** — center of the bottom contact ellipse. Use this pivot to snap the disc onto frag racks / sand grids and to compute **2.5D Y-depth sorting**.
- **`bottom_edge_px`: `[23.5, 35.0]`** — lowest visible front rim pixel center. Use this only when aligning flush to a front shelf line or ruler baseline.
- **Shadowing**: No drop shadow is baked into the PNGs so the same sprite works on sand, live rock, bare glass, or perforated egg-crate frag racks. Render a separate soft/dithered elliptical shadow beneath `base_center_px` when grounded.

---

## 4. External Planting Anchor Control (`mountable_surface`)

By design, **`frag_disc_5cm` does NOT lock a single hardcoded coral planting anchor**. Fragging, placement, colony growth, and encrustation systems retain full external control (`anchor_control: "external"`).

- **Full top ellipse**: `cx = 23.5, cy = 12.0, rx = 19.5, ry = 9.0`
- **Safe mount ellipse**: `cx = 23.5, cy = 12.0, rx = 15.5, ry = 6.6` (bevel-inset so small frags do not overhang the edge)
- **Fallback default**: `suggested_default_px = [23.5, 12.0]` (use only when a caller does not specify coordinates)
- **Variant masks**: `frag_disc_5cm_v0X_mount_mask.png` encodes exact intact pixels (`RGBA #FFFFFF`, `α = 255`), automatically excluding rim chips, bevels, and `v02`'s hairline crack.

### Example Integration (JavaScript / TypeScript)

```ts
interface MountSurface {
  safe_mount_ellipse_px: { cx: number; cy: number; rx: number; ry: number };
}

/**
 * Resolve an externally supplied normalized offset (u, v) where u^2 + v^2 <= 1
 * into sprite-local pixels and validate against the variant's mount_mask alpha.
 */
function resolveFragMountPx(
  meta: { physical: { pixels_per_cm: number }; projection: { top_ellipse_aspect: number }; mountable_surface: MountSurface },
  maskAlphaAt: (x: number, y: number) => number,
  opts: { u?: number; v?: number; dxCm?: number; dyCm?: number }
): { x: number; y: number; valid: boolean } {
  const { cx, cy, rx, ry } = meta.mountable_surface.safe_mount_ellipse_px;
  const x = opts.dxCm !== undefined
    ? cx + opts.dxCm * meta.physical.pixels_per_cm
    : cx + (opts.u ?? 0) * rx;
  const y = opts.dyCm !== undefined
    ? cy + opts.dyCm * meta.physical.pixels_per_cm * meta.projection.top_ellipse_aspect
    : cy + (opts.v ?? 0) * ry;

  const ix = Math.floor(x);
  const iy = Math.floor(y);
  return { x: ix, y: iy, valid: maskAlphaAt(ix, iy) === 255 };
}
```

If `valid === false` (e.g., an external placement hits `v02`'s hairline crack), nudge or nearest-search inside `mount_mask` pixels with `alpha === 255`.

---

## 5. UV Biofluorescence Shader Notes

Bare weathered aragonite/ceramic does not biofluoresce under 420 nm actinic light. Every variant ships an all-transparent `*_emission.png` mask so renderers always bind both textures uniformly:

```text
final_rgb = albedo_rgb * mix(daylight_tint, actinic_tint * 0.55, uv_factor)
          + emission_rgb * emission_alpha * uv_factor * emission_intensity
```

Because `emission_alpha == 0` everywhere on bare discs, juvenile corals mounted on top with active emission masks stand out vividly against the cool slate-blue matte base.

---

## 6. Variant Selection & Regeneration

Recommended spawn weights (weighted random or seeded per frag):
- `v01` (`standard_weathered`): `50%`
- `v02` (`chipped_cracked`): `30%`
- `v03` (`heavily_eroded`): `20%`

Regenerate deterministically and verify against the project spec:

```bash
python3 tools/assets/build_frag_disc_5cm.py
python3 tools/assets/validate_assets.py
```
