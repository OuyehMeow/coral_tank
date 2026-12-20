# `coral_tank` Asset Catalog

Master index of all committed pixel-art assets in `OuyehMeow/coral_tank`.

> **Mandatory Testing Rule（所有测试均使用最新版本进行）**: All automated asset checks, simulation tests, shader/UV tests, visual verifications, and default loaders **MUST** resolve assets dynamically through `catalog.json` → `latest_version` / `latest_metadata`. Never hardcode archived revisions (`r1`, etc.).

- Spec: [ASSET_SPEC.md](ASSET_SPEC.md) (`v1.1`, `8 px/cm`, 2.5D `26.74°` tank camera, dual-layer UV, external mount surface, versioning)
- Registry: [catalog.json](catalog.json)
- Interactive Showcase: [`gallery/index.html`](../gallery/index.html) (rebuild via `python3 tools/assets/build_gallery.py`)

## Substrates (`assets/substrates/`)

| Asset ID | Name | Version | Physical Size | Canvas (Latest) | Variants | UV Dual-Layer | Mountable Surface | Links |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `frag_disc_5cm` | 幼年珊瑚培育圆饼基质（5cm 磨损灰白） | **`r2` (latest)** / `r1` | `5.0 cm Ø × 2.0 cm H` | `48 × 48` | `3` (`v01`–`v03`) | Yes (`has_emission: false`) | External (affine `top_face_projection_px` + `mount_mask`) | [README](substrates/frag_disc_5cm/README.md) · [Manifest](substrates/frag_disc_5cm/frag_disc_5cm.json) · [Latest JSON](substrates/frag_disc_5cm/versions/r2/frag_disc_5cm.json) · [Preview (r2)](substrates/frag_disc_5cm/versions/r2/preview_sheet.png) |

## Rebuild & Validate

```bash
python3 tools/assets/build_gallery.py
python3 tools/assets/validate_assets.py --check-determinism
```
