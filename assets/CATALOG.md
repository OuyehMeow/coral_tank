# `coral_tank` Asset Catalog

Master index of all committed pixel-art assets in `OuyehMeow/coral_tank` (`13` total assets).

> **Mandatory Testing Rule（所有测试均使用最新版本进行）**: All automated asset checks, simulation tests, shader/UV tests, visual verifications, and default loaders **MUST** resolve assets dynamically through `catalog.json` → `latest_version` / `latest_metadata`. Never hardcode archived revisions (`r1`, etc.).

- Spec: [ASSET_SPEC.md](ASSET_SPEC.md) (`v1.1`, `8 px/cm`, 2.5D `26.74°` tank camera, dual-layer UV, view-space normal maps, `placement_rules`, external mount surface, versioning)
- Registry: [catalog.json](catalog.json)
- Interactive Showcase: [`gallery/index.html`](../gallery/index.html) (rebuild via `python3 tools/assets/build_gallery.py`)

## Substrates (`assets/substrates/`)

| Asset ID | Name | Version | Physical Size | Canvas (Latest) | Variants | UV Dual-Layer | Mountable Surface | Links |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `frag_disc_5cm` | 幼年珊瑚培育圆饼基质（5cm 磨损灰白） | **`r2` (latest)** / `r1` | `5.0 cm Ø × 2.0 cm H` | `48 × 48` | `3` (`v01`–`v03`) | Yes (`has_emission: false`) | External (affine `top_face_projection_px` + `mount_mask`) | [README](substrates/frag_disc_5cm/README.md) · [Manifest](substrates/frag_disc_5cm/frag_disc_5cm.json) · [Latest JSON](substrates/frag_disc_5cm/versions/r2/frag_disc_5cm.json) · [Preview (r2)](substrates/frag_disc_5cm/versions/r2/preview_sheet.png) |

## Reef Rocks (`assets/rocks/`) — Reusable Kit (`immovable_after_commit: true`)

Pack guide: [assets/rocks/README.md](rocks/README.md) · Master overview: [PREVIEW_ALL_ROCKS.png](rocks/PREVIEW_ALL_ROCKS.png)

| Asset ID | Name | Role | Version | Physical Size | Canvas (px) | Hole | UV / Normal | Scale Range | Links |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `rock_boulder_01` | 多孔块状主基石 | `foundation` | **`r1` (latest)** | `14.0 × 9.5 cm` | `120 × 88` | — | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_boulder_01/README.md) · [JSON](rocks/rock_boulder_01/versions/r1/rock_boulder_01.json) |
| `rock_boulder_02` | 阶梯岩块活石 | `foundation` | **`r1` (latest)** | `12.5 × 9.0 cm` | `112 × 80` | — | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_boulder_02/README.md) · [JSON](rocks/rock_boulder_02/versions/r1/rock_boulder_02.json) |
| `rock_boulder_03` | 圆丘多孔礁石 | `foundation` | **`r1` (latest)** | `10.5 × 8.5 cm` | `96 × 80` | — | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_boulder_03/README.md) · [JSON](rocks/rock_boulder_03/versions/r1/rock_boulder_03.json) |
| `rock_shelf_01` | 宽幅平板造景石 | `shelf` | **`r1` (latest)** | `17.0 × 6.5 cm` | `144 × 64` | — | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_shelf_01/README.md) · [JSON](rocks/rock_shelf_01/versions/r1/rock_shelf_01.json) |
| `rock_shelf_02` | 悬挑层架礁石 | `shelf` | **`r1` (latest)** | `14.5 × 7.5 cm` | `128 × 72` | — | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_shelf_02/README.md) · [JSON](rocks/rock_shelf_02/versions/r1/rock_shelf_02.json) |
| `rock_shelf_03` | 双层阶梯平板石 | `shelf` | **`r1` (latest)** | `13.5 × 8.0 cm` | `120 × 72` | — | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_shelf_03/README.md) · [JSON](rocks/rock_shelf_03/versions/r1/rock_shelf_03.json) |
| `rock_arch_01` | 海蚀拱门礁石 | `arch` | **`r1` (latest)** | `18.0 × 11.5 cm` | `152 × 104` | **Yes** | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_arch_01/README.md) · [JSON](rocks/rock_arch_01/versions/r1/rock_arch_01.json) |
| `rock_arch_02` | 斜跨洞穴桥石 | `arch` | **`r1` (latest)** | `15.5 × 9.5 cm` | `136 × 88` | **Yes** | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_arch_02/README.md) · [JSON](rocks/rock_arch_02/versions/r1/rock_arch_02.json) |
| `rock_spire_01` | 尖峰塔状礁石 | `accent` | **`r1` (latest)** | `8.5 × 14.5 cm` | `80 × 128` | — | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_spire_01/README.md) · [JSON](rocks/rock_spire_01/versions/r1/rock_spire_01.json) |
| `rock_branch_01` | 汤加鹿角枝状活石 | `accent` | **`r1` (latest)** | `14.0 × 10.5 cm` | `120 × 96` | — | CCA UV + Normal | `0.6–1.6×` | [README](rocks/rock_branch_01/README.md) · [JSON](rocks/rock_branch_01/versions/r1/rock_branch_01.json) |
| `rock_rubble_01` | 多孔碎活石（扁块） | `accent` | **`r1` (latest)** | `7.5 × 5.0 cm` | `72 × 48` | — | CCA UV + Normal | `0.6–1.8×` | [README](rocks/rock_rubble_01/README.md) · [JSON](rocks/rock_rubble_01/versions/r1/rock_rubble_01.json) |
| `rock_rubble_02` | 角状碎活石（棱块） | `accent` | **`r1` (latest)** | `6.5 × 6.0 cm` | `64 × 64` | — | CCA UV + Normal | `0.6–1.8×` | [README](rocks/rock_rubble_02/README.md) · [JSON](rocks/rock_rubble_02/versions/r1/rock_rubble_02.json) |

## Rebuild & Validate

```bash
python3 tools/assets/build_gallery.py
python3 tools/assets/validate_assets.py --check-determinism
```
