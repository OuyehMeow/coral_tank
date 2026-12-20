# `frag_disc_5cm` — 幼年珊瑚培育圆饼基质（5 cm × 2 cm 磨损灰白）

> **Testing Rule（所有测试均使用最新版本进行）**: All tests, shader checks, and default engine loaders **MUST** target `latest_version` (`r2`, resolved via [`frag_disc_5cm.json`](frag_disc_5cm.json) or [`assets/catalog.json`](../../catalog.json)). Revision `r1` is preserved strictly for archival/comparison.

![frag_disc_5cm r2 preview sheet](versions/r2/preview_sheet.png)

## 1. Version History

| Revision | Status | Orientation (World Z) | Camera Projection | Canvas / BBox | `mount_mask` (`v01 / v02 / v03`) | Folder |
| --- | --- | --- | --- | --- | --- | --- |
| **`r2`** | **`latest`** | `15° left`, `30° forward` (Option B) | `26.74°` tank cam → `55.38°` fwd, `23.23°` screen left, aspect `0.823` | `48×48` / `42×42 px` | `617 / 579 / 618 px` | [`versions/r2/`](versions/r2/) |
| `r1` | `archived` | `0° left`, `0° forward` (upright) | `26.74°` tank cam → `26.74°` fwd, `0.0°` screen left, aspect `0.450` | `48×40` / `40×33 px` | `313 / 277 / 320 px` | [`versions/r1/`](versions/r1/) |

---

## 2. Latest Revision Overview (`r2`)

| Field | Value |
| --- | --- |
| Asset ID | `frag_disc_5cm` |
| Manifest | [`frag_disc_5cm.json`](frag_disc_5cm.json) → `latest_version: "r2"` |
| Canonical Metadata | [`versions/r2/frag_disc_5cm.json`](versions/r2/frag_disc_5cm.json) |
| Material / Condition | Porous aragonite / ceramic, weathered worn grayish-white |
| Physical Size | `5.0 cm` diameter × `2.0 cm` thickness (`8 px/cm`, `1 px = 1.25 mm`) |
| Alpha / Scaling | Strict binary alpha (`0 \| 255`), nearest-neighbor only, zero baked floor shadow |
| UV Biofluorescence | Dual-layer compliant (`has_emission: false`, blank `*_emission.png`, `actinic_albedo_reflectance: 0.55`) |
| Mountable Surface | External control (`anchor_control: "external"`), unified affine `top_face_projection_px` + chipped-aware `mount_mask` |

See [../../ASSET_SPEC.md](../../ASSET_SPEC.md) (`v1.1`) for full project-wide rules and [../../../gallery/index.html](../../../gallery/index.html) for the interactive browser showcase.

---

## 3. Pivots & Sorting (`r2`)

- **`base_center_px`**: bottom-plane center (`[25.29, 27.68]` approx. — read exact value from metadata JSON). Use for 2.5D rack/rock snapping and Y-depth sorting.
- **`top_center_px`**: top mountable-plane center. Use as origin for external `(u, v)` coral placement.
- **`bottom_edge_px`**: lowest visible pixel center for flat-baseline checks.
- **`z_axis_screen_dir`**: unit 2D screen direction of local `+Z` normal for growth biasing and debug arrows.

---

## 4. Unified External Planting Anchor Control (Works for `r1` and `r2`)

Both `r1` (upright) and `r2` (world-tilted Option B) expose `mountable_surface.top_face_projection_px`:

```ts
interface TopFaceProjection {
  center_px: [number, number];
  u_axis_px: [number, number];
  v_axis_px: [number, number];
  radius_px: number;
  safe_radius_px: number;
  safe_scale: number;
}

/**
 * Forward map normalized disc-local (u, v) where u^2 + v^2 <= safe_scale^2
 * into sprite-local pixels and check against the active revision's mount_mask.
 */
function resolveFragMountPx(
  proj: TopFaceProjection,
  maskAlphaAt: (x: number, y: number) => number,
  u: number,
  v: number
): { x: number; y: number; valid: boolean } {
  const x = proj.center_px[0] + u * proj.u_axis_px[0] + v * proj.v_axis_px[0];
  const y = proj.center_px[1] + u * proj.u_axis_px[1] + v * proj.v_axis_px[1];
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  return { x: ix, y: iy, valid: maskAlphaAt(ix, iy) === 255 };
}

/**
 * Inverse map a sprite-local click (x, y) back to disc-local (u, v) and cm offsets.
 */
function pixelToMountUV(proj: TopFaceProjection, x: number, y: number) {
  const [cx, cy] = proj.center_px;
  const [ux, uy] = proj.u_axis_px;
  const [vx, vy] = proj.v_axis_px;
  const dx = x - cx;
  const dy = y - cy;
  const det = ux * vy - vx * uy;
  const u = (dx * vy - vx * dy) / det;
  const v = (ux * dy - dx * uy) / det;
  return { u, v, dxCm: u * 2.5, dyCm: v * 2.5, insideSafe: u * u + v * v <= proj.safe_scale ** 2 };
}
```

If `valid === false` (e.g., landing on `v02`'s curved hairline crack or a rim chip), clamp or nearest-search inside `mount_mask` pixels with `alpha === 255`.

---

## 5. Variants (`v01`–`v03`) & Rebuild

- `v01` (`standard_weathered`, weight `0.50`): front-right rim chip, diagonal top scuff, 5 micro-pits.
- `v02` (`chipped_cracked`, weight `0.30`): front-left rim chip, bottom-right base notch, curved hairline fracture (excluded from `mount_mask`), horizontal side wear band.
- `v03` (`heavily_eroded`, weight `0.20`): softened bevel, concave center-left wear hollow, 9 top pores, meandering side erosion channels, richer skirt patina.

Regenerate `r2`, rebuild the browser showcase, and verify strictly against `latest_version`:

```bash
python3 tools/assets/build_frag_disc_5cm.py
python3 tools/assets/build_gallery.py
python3 tools/assets/validate_assets.py --check-determinism
```
