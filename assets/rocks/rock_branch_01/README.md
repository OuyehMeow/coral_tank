# `rock_branch_01` — 汤加鹿角枝状活石（Tonga Branch Reef Cluster）

> **Testing Rule（所有测试均使用最新版本进行）**: Always resolve this asset through [`rock_branch_01.json`](rock_branch_01.json) or [`assets/catalog.json`](../../catalog.json) → `latest_version` (`r1`).

![rock_branch_01 r1 preview](versions/r1/preview_sheet.png)

## 1. Specs

| Field | Value |
| --- | --- |
| Asset ID | `rock_branch_01` |
| Role | `accent` |
| Physical Size | `14.0 cm × 10.5 cm` (`8 px/cm`) |
| Canvas / Visible BBox | `120 × 96 px` / `91 × 70 px` |
| Swim-through Hole | `False` (detected enclosed hole: `False`) |
| UV Fluorescence | `has_emission: true` (subtle coralline algae glow, `307 px`) |
| Mount Mask (`v01`) | `1102 px` (unrotated upward ledges) |
| Normal Map | `rock_branch_01_v01_normal.png` (view-space RGB for dynamic front-rotation relighting) |

## 2. Aquascape Placement Rules（入缸锁定规则）

- **Setup phase only**: scale `0.6×–1.6×`, rotate front-view `[-180°, +180°]` around `rotation_pivot_px` (`[58.13, 53.5]`), optional `flip_x: true`.
- **Immutable after commit**: `immovable_after_commit: true`, `reset_only_rearrange: true` (once placed and tank started, only tank reset allows rearranging).
- **Dynamic relighting**: rotate `*_normal.png` view-space normals by the committed angle so upper-left tank LED lighting stays fixed to the ceiling.

See [../README.md](../README.md) for the full 12-rock pack guide and rotation/mount integration snippets.
