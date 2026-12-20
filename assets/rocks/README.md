# `assets/rocks/` — Reusable Reef Rock Kit（12 件可复用礁石造景套装）

![Reusable Reef Rock Kit overview](PREVIEW_ALL_ROCKS.png)

> **Testing Rule（所有测试均使用最新版本进行）**: Always resolve rocks dynamically through [`assets/catalog.json`](../catalog.json) → `latest_version` / `latest_metadata`. Each rock is independently versioned under `assets/rocks/<rock_id>/versions/r<N>/`.

## 1. Aquascape Placement Lock Rule（入缸锁定与造景自由度）

During **tank setup (`placement_phase: "aquascape_setup"`)**, players may freely reuse these 12 rock archetypes with:

- **Nearest-neighbor scaling**: `0.6× – 1.6×` (`0.6× – 1.8×` on rubble stones).
- **Front-view rotation**: `-180°` to `+180°` (`rotation_axis: "camera_view_z_roll"`) around `pivots.rotation_pivot_px`, plus optional horizontal mirror (`allow_flip_x: true`).
- **Dynamic ceiling-locked relighting**: every rock ships a view-space `*_normal.png` so rotating a shelf `90°` into a cliff or flipping an arch `180°` keeps illumination firmly anchored to the tank's upper-left LED bar!
- **Permanent lock after commit**: `immovable_after_commit: true`, `reset_only_rearrange: true`. Once the player commits the aquascape and begins cycling the tank, rocks **cannot** be moved, rescaled, or rotated unless the tank is reset.

## 2. Included Archetypes (`r1` latest)

| Asset ID | Name | Role | Physical Size | Canvas (px) | Hole | `mount_mask` (px) | Scale Range |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [`rock_boulder_01`](rock_boulder_01/README.md) | 多孔块状主基石 | `foundation` | `14.0 × 9.5 cm` | `120 × 88` | No | `1430` | `0.6–1.6×` |
| [`rock_boulder_02`](rock_boulder_02/README.md) | 阶梯岩块活石 | `foundation` | `12.5 × 9.0 cm` | `112 × 80` | No | `1228` | `0.6–1.6×` |
| [`rock_boulder_03`](rock_boulder_03/README.md) | 圆丘多孔礁石 | `foundation` | `10.5 × 8.5 cm` | `96 × 80` | No | `1113` | `0.6–1.6×` |
| [`rock_shelf_01`](rock_shelf_01/README.md) | 宽幅平板造景石 | `shelf` | `17.0 × 6.5 cm` | `144 × 64` | No | `1213` | `0.6–1.6×` |
| [`rock_shelf_02`](rock_shelf_02/README.md) | 悬挑层架礁石 | `shelf` | `14.5 × 7.5 cm` | `128 × 72` | No | `1047` | `0.6–1.6×` |
| [`rock_shelf_03`](rock_shelf_03/README.md) | 双层阶梯平板石 | `shelf` | `13.5 × 8.0 cm` | `120 × 72` | No | `1132` | `0.6–1.6×` |
| [`rock_arch_01`](rock_arch_01/README.md) | 海蚀拱门礁石 | `arch` | `18.0 × 11.5 cm` | `152 × 104` | **Yes** | `2678` | `0.6–1.6×` |
| [`rock_arch_02`](rock_arch_02/README.md) | 斜跨洞穴桥石 | `arch` | `15.5 × 9.5 cm` | `136 × 88` | **Yes** | `1669` | `0.6–1.6×` |
| [`rock_spire_01`](rock_spire_01/README.md) | 尖峰塔状礁石 | `accent` | `8.5 × 14.5 cm` | `80 × 128` | No | `1359` | `0.6–1.6×` |
| [`rock_branch_01`](rock_branch_01/README.md) | 汤加鹿角枝状活石 | `accent` | `14.0 × 10.5 cm` | `120 × 96` | No | `1102` | `0.6–1.6×` |
| [`rock_rubble_01`](rock_rubble_01/README.md) | 多孔碎活石（扁块） | `accent` | `7.5 × 5.0 cm` | `72 × 48` | No | `287` | `0.6–1.8×` |
| [`rock_rubble_02`](rock_rubble_02/README.md) | 角状碎活石（棱块） | `accent` | `6.5 × 6.0 cm` | `64 × 64` | No | `387` | `0.6–1.8×` |

## 3. Normal-Map Relighting & Coral Mounting After Rotation

Per [../ASSET_SPEC.md](../ASSET_SPEC.md) Section 4.2 & 6:

```ts
// Light fixed to aquarium upper-left LED bar in view space (+X right, +Y up, +Z toward viewer)
const L = [-0.42, 0.50, 0.76]; // unit-normalized (~0.999)
const rad = (rotCwDeg * Math.PI) / 180;
const ca = Math.cos(rad), sa = Math.sin(rad);

function relightRockPixel(rgb: [number, number, number], nRgb: [number, number, number], flipX: boolean) {
  let nx = (nRgb[0] / 255) * 2 - 1;
  const ny = (nRgb[1] / 255) * 2 - 1;
  const nz = (nRgb[2] / 255) * 2 - 1;
  const origDot = Math.max(0.08, Math.min(1, nx * L[0] + ny * L[1] + nz * L[2]));
  if (flipX) nx = -nx;
  const rnx = nx * ca + ny * sa;
  const rny = -nx * sa + ny * ca;
  const rotDot = Math.max(0.08, Math.min(1, rnx * L[0] + rny * L[1] + nz * L[2]));
  const mul = Math.max(0.55, Math.min(1.38, 1 + 0.62 * (rotDot - origDot)));
  return {
    rgb: rgb.map((c) => Math.min(255, Math.round(c * mul))),
    canMountCoral: rny > 0.12 && nz > 0.25,
  };
}
```

## 4. Rebuild & Validate

```bash
python3 tools/assets/build_reef_rocks.py
python3 tools/assets/build_gallery.py
python3 tools/assets/validate_assets.py --check-determinism
```
