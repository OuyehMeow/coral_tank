# `coral_tank` Asset Catalog

Master index of all committed pixel-art assets in `OuyehMeow/coral_tank`.
See [ASSET_SPEC.md](ASSET_SPEC.md) for scale (`8 px/cm`), 2.5D projection, UV biofluorescence, and external mount-surface rules, and [catalog.json](catalog.json) for the machine-readable registry.

## Substrates (`assets/substrates/`)

| Asset ID | Name | Physical Size | Canvas (px) | Variants | UV Dual-Layer | Mountable Surface | Links |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `frag_disc_5cm` | 幼年珊瑚培育圆饼基质（5cm 磨损灰白） | `5.0 cm Ø × 2.0 cm H` | `48 × 40` | `3` (`v01`–`v03`) | Yes (`has_emission: false`) | External (`mount_mask` per variant) | [README](substrates/frag_disc_5cm/README.md) · [JSON](substrates/frag_disc_5cm/frag_disc_5cm.json) · [Preview](substrates/frag_disc_5cm/preview_sheet.png) |

## Validation

```bash
python3 tools/assets/validate_assets.py
```
