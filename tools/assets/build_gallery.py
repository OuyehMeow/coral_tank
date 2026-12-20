#!/usr/bin/env python3
"""Build the self-contained browser Asset Showcase Library for OuyehMeow/coral_tank.

Embeds all assets from assets/catalog.json including albedo, UV emission, mount_mask,
and optional view-space normal maps (*_normal.png). Supports interactive:
  - Nearest-neighbor zoom (1x-8x), backdrop switching, revision compare
  - Real-time Actinic/UV 420nm shader slider
  - Scale (0.5x-2.0x), Front-View Rotation (-180..+180 deg), Flip X & Dynamic Normal Relight
  - Placement Lifecycle badges (LOCKED AFTER COMMIT / Reset-only)
  - Rotation/scale-aware external coral mount-anchor tester

Usage:
  python3 tools/assets/build_gallery.py
  python3 tools/assets/build_gallery.py --inject-artifact /path/to/coral_tank_asset_gallery.html
"""
from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = REPO_ROOT / "assets" / "catalog.json"
OUT_HTML = REPO_ROOT / "gallery" / "index.html"

SENTINEL_START = "/*__GALLERY_DATA_START__*/"
SENTINEL_END = "/*__GALLERY_DATA_END__*/"


def b64_png(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def collect_gallery_data() -> Dict:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    assets_out: List[Dict] = []

    for entry in catalog.get("assets", []):
        manifest_path = REPO_ROOT / entry["manifest"]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        latest_ver = manifest["latest_version"]

        revisions: Dict[str, Dict] = {}
        rev_order: List[str] = []
        for vrec in manifest.get("versions", []):
            ver_id = vrec["version"]
            rev_order.append(ver_id)
            rev_meta_path = manifest_path.parent / vrec["metadata"]
            rev_meta = json.loads(rev_meta_path.read_text(encoding="utf-8"))
            rev_dir = rev_meta_path.parent

            variants_out = []
            for var in rev_meta.get("variants", []):
                alb_p = rev_dir / var["albedo"]
                emi_p = rev_dir / var["emission"]
                nrm_rel = var.get("normal")
                nrm_p = (rev_dir / nrm_rel) if nrm_rel else None
                mnt_rel = var.get("mount_mask")
                mnt_p = (rev_dir / mnt_rel) if mnt_rel else None
                variants_out.append({
                    **var,
                    "albedo_data": b64_png(alb_p),
                    "emission_data": b64_png(emi_p),
                    "normal_data": b64_png(nrm_p) if (nrm_p and nrm_p.is_file()) else None,
                    "mount_mask_data": b64_png(mnt_p) if (mnt_p and mnt_p.is_file()) else None,
                })

            revisions[ver_id] = {
                "meta": rev_meta,
                "label": vrec.get("label", ver_id),
                "metadata_path": str(rev_meta_path.relative_to(REPO_ROOT)),
                "preview_sheet_path": str((manifest_path.parent / vrec["preview_sheet"]).relative_to(REPO_ROOT))
                if vrec.get("preview_sheet") else None,
                "variants": variants_out,
            }

        assets_out.append({
            "asset_id": entry["asset_id"],
            "category": entry["category"],
            "rock_role": entry.get("rock_role"),
            "display_name": entry["display_name"],
            "display_name_zh": entry.get("display_name_zh", entry["display_name"]),
            "latest_version": latest_ver,
            "versions": rev_order,
            "manifest_path": entry["manifest"],
            "readme_path": entry["readme"],
            "manifest": manifest,
            "revisions": revisions,
        })

    return {
        "schema_version": catalog.get("schema_version", "1.1"),
        "project": catalog.get("project", "coral_tank"),
        "pixels_per_cm": catalog.get("pixels_per_cm", 8),
        "testing_policy": catalog.get("testing_policy", "所有测试均使用最新版本进行"),
        "projection": catalog.get("projection", {}),
        "assets": assets_out,
    }


OFFLINE_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>coral_tank — Asset Showcase Library</title>
<style>
  :root {
    --bg: #0c1218;
    --card: #121a23;
    --card-2: #17212c;
    --border: #253342;
    --text: #e6edf3;
    --muted: #93a6b8;
    --accent: #38bdf8;
    --accent-bg: rgba(56, 189, 248, 0.14);
    --ok: #34d399;
    --ok-bg: rgba(52, 211, 153, 0.14);
    --warn: #fbbf24;
    --warn-bg: rgba(251, 191, 36, 0.14);
    --err: #f87171;
    --err-bg: rgba(248, 113, 113, 0.14);
    --code-bg: #090e14;
  }
  body.light {
    --bg: #f4f6f8;
    --card: #ffffff;
    --card-2: #eef2f6;
    --border: #d0d8e2;
    --text: #16202a;
    --muted: #526375;
    --accent: #0284c7;
    --accent-bg: rgba(2, 132, 199, 0.10);
    --ok: #059669;
    --ok-bg: rgba(5, 150, 105, 0.10);
    --warn: #b45309;
    --warn-bg: rgba(180, 83, 9, 0.12);
    --err: #dc2626;
    --err-bg: rgba(220, 38, 38, 0.10);
    --code-bg: #eef2f6;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--bg); color: var(--text);
    font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: 13px; line-height: 1.45;
  }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }
  .wrap { max-width: 1400px; margin: 0 auto; padding: 16px; }
  .topbar {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; padding-bottom: 14px; border-bottom: 1px solid var(--border); margin-bottom: 16px;
  }
  .brand h1 { margin: 0; font-size: 19px; letter-spacing: -0.01em; }
  .brand p { margin: 3px 0 0; font-size: 12px; color: var(--muted); }
  .badges { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .pill {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600;
    border: 1px solid var(--border); background: var(--card); color: var(--muted);
  }
  .pill.rule { background: var(--ok-bg); border-color: var(--ok); color: var(--ok); }
  .pill.latest { background: var(--accent-bg); border-color: var(--accent); color: var(--accent); }
  .pill.arch { background: var(--warn-bg); border-color: var(--warn); color: var(--warn); }
  .pill.lock { background: var(--warn-bg); border-color: var(--warn); color: var(--warn); }
  .layout { display: grid; grid-template-columns: 280px minmax(0, 1fr); gap: 16px; align-items: start; }
  @media (max-width: 920px) { .layout { grid-template-columns: 1fr; } }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px; min-width: 0; }
  .search {
    width: 100%; padding: 7px 10px; border-radius: 7px; border: 1px solid var(--border);
    background: var(--card-2); color: var(--text); font-size: 12px; margin-bottom: 10px;
  }
  .cats { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  .asset-list { max-height: 600px; overflow-y: auto; padding-right: 2px; }
  .btn {
    cursor: pointer; border: 1px solid var(--border); background: var(--card-2); color: var(--text);
    padding: 4px 9px; border-radius: 7px; font-size: 12px; font-weight: 500;
  }
  .btn:hover { border-color: var(--accent); }
  .btn.active { background: var(--accent-bg); border-color: var(--accent); color: var(--accent); font-weight: 600; }
  .btn.ok-active { background: var(--ok-bg); border-color: var(--ok); color: var(--ok); font-weight: 600; }
  .asset-item {
    display: flex; gap: 10px; align-items: center; padding: 8px; border-radius: 8px;
    border: 1px solid var(--border); background: var(--card-2); cursor: pointer; margin-bottom: 8px;
  }
  .asset-item.selected { border-color: var(--accent); background: var(--accent-bg); }
  .asset-thumb {
    width: 52px; height: 52px; flex: 0 0 52px; border-radius: 6px; object-fit: contain;
    background: #0e1e2e; border: 1px solid var(--border); image-rendering: pixelated; padding: 2px;
  }
  .controls { display: flex; flex-direction: column; gap: 9px; margin-bottom: 12px; }
  .ctrl-row { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; }
  .ctrl-label { font-size: 12px; color: var(--muted); font-weight: 600; min-width: 72px; }
  .stage-grid { display: flex; flex-wrap: wrap; gap: 12px; justify-content: center; align-items: start; }
  .stage-box {
    border: 1px solid var(--border); border-radius: 8px; padding: 10px;
    background: var(--card-2); display: flex; flex-direction: column; align-items: center; gap: 6px;
    max-width: 100%; overflow-x: auto;
  }
  .stage-cap { font-size: 12px; color: var(--muted); font-weight: 600; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  canvas.pix { image-rendering: pixelated; border-radius: 6px; border: 1px solid var(--border); cursor: crosshair; display: block; }
  .readout {
    display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: center;
    padding: 9px 12px; border-radius: 8px; background: var(--card-2); border: 1px solid var(--border);
    font-size: 12px; margin-top: 12px;
  }
  .valid-badge { padding: 2px 8px; border-radius: 999px; font-weight: 700; font-size: 12px; }
  .valid-ok { background: var(--ok-bg); color: var(--ok); border: 1px solid var(--ok); }
  .valid-bad { background: var(--err-bg); color: var(--err); border: 1px solid var(--err); }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; border-bottom: 1px solid var(--border); padding-bottom: 10px; margin-bottom: 12px; }
  .spec-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
  .kv { padding: 8px 10px; border-radius: 7px; background: var(--card-2); border: 1px solid var(--border); }
  .kv .k { font-size: 12px; color: var(--muted); }
  .kv .v { font-size: 12px; font-weight: 600; margin-top: 2px; word-break: break-word; }
  .pal-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; }
  .swatch { border: 1px solid var(--border); border-radius: 8px; overflow: hidden; cursor: pointer; background: var(--card-2); }
  .swatch-color { height: 32px; display: flex; align-items: center; padding: 0 8px; font-weight: 700; font-size: 12px; }
  .swatch-meta { padding: 6px 8px; font-size: 12px; color: var(--muted); }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { text-align: left; padding: 8px; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); font-weight: 600; }
  pre { margin: 8px 0 0; padding: 12px; border-radius: 8px; background: var(--code-bg); border: 1px solid var(--border); overflow-x: auto; font-size: 12px; max-height: 360px; }
  .toast {
    position: fixed; bottom: 16px; right: 16px; padding: 8px 14px; border-radius: 8px;
    background: var(--ok-bg); border: 1px solid var(--ok); color: var(--ok);
    font-weight: 600; font-size: 12px; display: none;
  }
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <div class="brand">
      <h1>coral_tank — Asset Showcase Library</h1>
      <p>Self-contained offline inspector · 8 px/cm · 2.5D tank camera (26.74°) · UV, Normal-Map Relight, Scale &amp; Front Roll</p>
    </div>
    <div class="badges">
      <span class="pill rule">测试规则：所有测试均使用最新版本 (latest_version)</span>
      <span class="pill" id="statSummary">0 assets</span>
      <button class="btn" id="themeToggle" type="button">Light / Dark</button>
    </div>
  </div>

  <div class="layout">
    <aside class="card">
      <input class="search" id="searchInput" type="search" placeholder="Search asset id, role, or name…" />
      <div class="cats" id="catTabs"></div>
      <div id="assetList" class="asset-list"></div>
    </aside>

    <main style="display:flex;flex-direction:column;gap:14px;min-width:0;">
      <section class="card">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:start;gap:10px;margin-bottom:12px;">
          <div>
            <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;">
              <h2 id="assetTitle" style="margin:0;font-size:17px;"></h2>
              <span id="activeVerBadge" class="pill latest mono"></span>
            </div>
            <div id="assetSubtitle" style="font-size:12px;color:var(--muted);margin-top:2px;"></div>
            <div id="placementBadges" style="display:flex;flex-wrap:wrap;gap:6px;margin-top:6px;"></div>
          </div>
          <div class="ctrl-row" id="versionBtns"></div>
        </div>

        <div class="controls">
          <div class="ctrl-row">
            <span class="ctrl-label">Variant</span>
            <div id="variantBtns" class="ctrl-row"></div>
            <span class="ctrl-label" style="margin-left:8px;">Zoom</span>
            <div id="zoomBtns" class="ctrl-row"></div>
          </div>
          <div class="ctrl-row">
            <span class="ctrl-label">Backdrop</span>
            <div id="bgBtns" class="ctrl-row"></div>
            <span class="ctrl-label" style="margin-left:8px;">Overlays</span>
            <div id="overlayBtns" class="ctrl-row"></div>
          </div>
          <div class="ctrl-row">
            <span class="ctrl-label">Actinic UV</span>
            <input id="uvSlider" type="range" min="0" max="100" value="0" style="width:150px;accent-color:var(--accent);" />
            <span id="uvReadout" class="mono" style="min-width:38px;">0%</span>
            <button class="btn" type="button" data-uv="0">Day 0%</button>
            <button class="btn" type="button" data-uv="40">Mix 40%</button>
            <button class="btn" type="button" data-uv="100">UV 100%</button>
          </div>
          <div class="ctrl-row">
            <span class="ctrl-label">Transform</span>
            <span style="font-size:12px;color:var(--muted);">Scale</span>
            <input id="scaleSlider" type="range" min="50" max="200" step="5" value="100" style="width:110px;accent-color:var(--accent);" />
            <span id="scaleReadout" class="mono" style="min-width:42px;">1.00×</span>
            <span style="font-size:12px;color:var(--muted);margin-left:6px;">Roll</span>
            <input id="rotSlider" type="range" min="-180" max="180" step="5" value="0" style="width:130px;accent-color:var(--accent);" />
            <span id="rotReadout" class="mono" style="min-width:44px;">0°</span>
            <button class="btn" type="button" data-rot="-45">-45°</button>
            <button class="btn" type="button" data-rot="0">0°</button>
            <button class="btn" type="button" data-rot="45">+45°</button>
            <button class="btn" type="button" data-rot="90">+90°</button>
            <button class="btn" type="button" data-rot="180">180°</button>
            <button class="btn" id="flipXBtn" type="button">Flip X</button>
            <button class="btn ok-active" id="relightBtn" type="button">Dynamic Relight</button>
            <button class="btn" id="resetXformBtn" type="button">Reset</button>
          </div>
        </div>

        <div id="stageGrid" class="stage-grid"></div>
        <div id="mountReadout" class="readout mono">
          <span>Hover or click any sprite to test external coral mount anchor (rotation- &amp; scale-aware).</span>
        </div>
      </section>

      <section class="card">
        <div class="tabs" id="detailTabs"></div>
        <div id="detailPanel"></div>
      </section>
    </main>
  </div>
</div>
<div id="toast" class="toast"></div>

<script>
const GALLERY_DATA = /*__GALLERY_DATA_START__*/{}/*__GALLERY_DATA_END__*/;

const LIGHT_DIR = (() => {
  const m = Math.hypot(-0.42, 0.50, 0.76);
  return [-0.42 / m, 0.50 / m, 0.76 / m];
})();

const state = {
  cat: 'all',
  search: '',
  assetId: GALLERY_DATA.assets[0]?.asset_id || null,
  versionMode: null,
  variantMode: 'v01',
  zoom: 4,
  bg: 'water',
  uv: 0,
  scale: 1.0,
  rotDeg: 0,
  flipX: false,
  relight: true,
  overlays: { mount: false, pivots: true, grid: false, normal: false, inset1x: false },
  tab: 'specs',
  probe: null,
};

const imgCache = new Map();
const dataCache = new Map();

function smartZoom(meta) {
  const m = Math.max(meta.sprite.canvas_px[0], meta.sprite.canvas_px[1]);
  if (m <= 56) return 6;
  if (m <= 96) return 4;
  if (m <= 132) return 3;
  return 2;
}

function loadImg(src) {
  if (!src) return Promise.resolve(null);
  if (imgCache.has(src)) return imgCache.get(src);
  const p = new Promise((resolve) => {
    const im = new Image();
    im.onload = () => resolve(im);
    im.onerror = () => resolve(null);
    im.src = src;
  });
  imgCache.set(src, p);
  return p;
}

async function getPixels(src) {
  if (!src) return null;
  if (dataCache.has(src)) return dataCache.get(src);
  const im = await loadImg(src);
  if (!im) return null;
  const c = document.createElement('canvas');
  c.width = im.width; c.height = im.height;
  const ctx = c.getContext('2d');
  ctx.drawImage(im, 0, 0);
  const id = ctx.getImageData(0, 0, im.width, im.height);
  dataCache.set(src, id);
  return id;
}

function getAsset() {
  return GALLERY_DATA.assets.find((a) => a.asset_id === state.assetId) || GALLERY_DATA.assets[0];
}

function initSelection() {
  const a = getAsset();
  if (a && !state.versionMode) {
    state.versionMode = a.latest_version;
    state.zoom = smartZoom(a.revisions[a.latest_version].meta);
  }
}

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.style.display = 'block';
  clearTimeout(showToast._tm);
  showToast._tm = setTimeout(() => { t.style.display = 'none'; }, 1400);
}

function copyText(text, label) {
  navigator.clipboard?.writeText(text).then(() => showToast('Copied ' + label)).catch(() => showToast('Select text to copy'));
}

function drawBackdrop(ctx, w, h, zoom, mode) {
  if (mode === 'water') { ctx.fillStyle = '#0e1e2e'; ctx.fillRect(0, 0, w, h); }
  else if (mode === 'actinic') { ctx.fillStyle = '#070b1a'; ctx.fillRect(0, 0, w, h); }
  else if (mode === 'sand') { ctx.fillStyle = '#cbbfa0'; ctx.fillRect(0, 0, w, h); }
  else {
    const step = Math.max(8, zoom * 2);
    for (let y = 0; y < h; y += step) {
      for (let x = 0; x < w; x += step) {
        ctx.fillStyle = ((x / step + y / step) % 2 === 0) ? '#26323e' : '#1b242e';
        ctx.fillRect(x, y, step, step);
      }
    }
  }
}

function invertMountUV(proj, x, y) {
  const [cx, cy] = proj.center_px;
  const [ux, uy] = proj.u_axis_px;
  const [vx, vy] = proj.v_axis_px;
  const dx = x - cx, dy = y - cy;
  const det = ux * vy - vx * uy;
  if (Math.abs(det) < 1e-6) return null;
  const u = (dx * vy - vx * dy) / det;
  const v = (ux * dy - dx * uy) / det;
  return { u, v, dxCm: u * 2.5, dyCm: v * 2.5, safe: u * u + v * v <= proj.safe_scale * proj.safe_scale };
}

function computeTransformedBuffer(meta, albData, emiData, nrmData, mntData) {
  const [sw, sh] = meta.sprite.canvas_px;
  const pivot = meta.pivots.rotation_pivot_px || [(sw - 1) * 0.5, (sh - 1) * 0.5];
  const sc = state.scale;
  const rad = (state.rotDeg * Math.PI) / 180;
  const ca = Math.cos(rad), sa = Math.sin(rad);
  const needsXform = (sc !== 1.0 || state.rotDeg !== 0 || state.flipX);

  const dw = needsXform ? Math.ceil(Math.hypot(sw, sh) * sc) + 4 : sw;
  const dh = needsXform ? Math.ceil(Math.hypot(sw, sh) * sc) + 4 : sh;
  const dcx = needsXform ? (dw - 1) * 0.5 : pivot[0];
  const dcy = needsXform ? (dh - 1) * 0.5 : pivot[1];

  const out = new ImageData(dw, dh);
  const od = out.data;
  const uv = state.uv / 100;
  const refl = meta.uv_fluorescence?.actinic_albedo_reflectance ?? 0.55;
  const emiInt = meta.uv_fluorescence?.default_emission_intensity ?? 1.25;
  const tr = 1.0 + (0.22 * refl - 1.0) * uv;
  const tg = 1.0 + (0.42 * refl - 1.0) * uv;
  const tb = 1.0 + (0.92 * refl - 1.0) * uv;
  const ef = uv * emiInt;
  const useRelight = Boolean(state.relight && nrmData && (state.rotDeg !== 0 || state.flipX));
  const showNormal = Boolean(state.overlays.normal && nrmData);
  const showMount = Boolean(state.overlays.mount && mntData);

  for (let dy = 0; dy < dh; dy++) {
    for (let dx = 0; dx < dw; dx++) {
      let sx, sy;
      if (!needsXform) {
        sx = dx; sy = dy;
      } else {
        const ox = (dx - dcx) / sc;
        const oy = (dy - dcy) / sc;
        let rx = ox * ca + oy * sa;
        const ry = -ox * sa + oy * ca;
        if (state.flipX) rx = -rx;
        sx = Math.round(pivot[0] + rx);
        sy = Math.round(pivot[1] + ry);
      }
      if (sx < 0 || sy < 0 || sx >= sw || sy >= sh) continue;
      const si = (sy * sw + sx) * 4;
      if (albData.data[si + 3] === 0) continue;

      const di = (dy * dw + dx) * 4;
      if (showNormal) {
        let nx = (nrmData.data[si] / 255) * 2 - 1;
        const ny = (nrmData.data[si + 1] / 255) * 2 - 1;
        const nz = (nrmData.data[si + 2] / 255) * 2 - 1;
        if (state.flipX) nx = -nx;
        const rnx = nx * ca + ny * sa;
        const rny = -nx * sa + ny * ca;
        od[di] = Math.round((rnx * 0.5 + 0.5) * 255);
        od[di + 1] = Math.round((rny * 0.5 + 0.5) * 255);
        od[di + 2] = Math.round((nz * 0.5 + 0.5) * 255);
        od[di + 3] = 255;
        continue;
      }

      let r = albData.data[si], g = albData.data[si + 1], b = albData.data[si + 2];
      if (useRelight) {
        const nx0 = (nrmData.data[si] / 255) * 2 - 1;
        const ny0 = (nrmData.data[si + 1] / 255) * 2 - 1;
        const nz0 = (nrmData.data[si + 2] / 255) * 2 - 1;
        const origDot = Math.max(0.08, Math.min(1, nx0 * LIGHT_DIR[0] + ny0 * LIGHT_DIR[1] + nz0 * LIGHT_DIR[2]));
        const rnx0 = state.flipX ? -nx0 : nx0;
        const rotNx = rnx0 * ca + ny0 * sa;
        const rotNy = -rnx0 * sa + ny0 * ca;
        const rotDot = Math.max(0.08, Math.min(1, rotNx * LIGHT_DIR[0] + rotNy * LIGHT_DIR[1] + nz0 * LIGHT_DIR[2]));
        const mul = Math.max(0.55, Math.min(1.38, 1 + 0.62 * (rotDot - origDot)));
        r *= mul; g *= mul; b *= mul;
      }

      const ea = emiData ? (emiData.data[si + 3] / 255) * ef : 0;
      r = Math.min(255, Math.round(r * tr + (emiData ? emiData.data[si] * ea : 0)));
      g = Math.min(255, Math.round(g * tg + (emiData ? emiData.data[si + 1] * ea : 0)));
      b = Math.min(255, Math.round(b * tb + (emiData ? emiData.data[si + 2] * ea : 0)));

      if (showMount && mntData.data[si + 3] === 255) {
        let validMount = true;
        if (nrmData && (state.rotDeg !== 0 || state.flipX) && meta.mountable_surface?.rotation_aware_normal_recompute) {
          const nx0 = (nrmData.data[si] / 255) * 2 - 1;
          const ny0 = (nrmData.data[si + 1] / 255) * 2 - 1;
          const nz0 = (nrmData.data[si + 2] / 255) * 2 - 1;
          const rnx0 = state.flipX ? -nx0 : nx0;
          const rotNy = -rnx0 * sa + ny0 * ca;
          validMount = rotNy > (meta.mountable_surface.min_upward_ny_after_rotation ?? 0.12) && nz0 > 0.25;
        }
        if (validMount) {
          r = Math.round(r * 0.64 + 46 * 0.36);
          g = Math.round(g * 0.64 + 224 * 0.36);
          b = Math.round(b * 0.64 + 152 * 0.36);
        }
      }
      od[di] = r; od[di + 1] = g; od[di + 2] = b; od[di + 3] = 255;
    }
  }
  return { out, dw, dh, dcx, dcy, pivot, needsXform };
}

async function renderCanvasCell(canvas, revObj, varObj) {
  const meta = revObj.meta;
  const z = state.zoom;
  const [albData, emiData, nrmData, mntData] = await Promise.all([
    getPixels(varObj.albedo_data),
    getPixels(varObj.emission_data),
    getPixels(varObj.normal_data),
    getPixels(varObj.mount_mask_data),
  ]);
  const buf = computeTransformedBuffer(meta, albData, emiData, nrmData, mntData);
  const cw = buf.dw * z, ch = buf.dh * z;
  canvas.width = cw; canvas.height = ch;
  const ctx = canvas.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  drawBackdrop(ctx, cw, ch, z, state.bg);

  const off = document.createElement('canvas');
  off.width = buf.dw; off.height = buf.dh;
  off.getContext('2d').putImageData(buf.out, 0, 0);
  ctx.drawImage(off, 0, 0, cw, ch);

  if (state.overlays.grid && z >= 4) {
    ctx.strokeStyle = 'rgba(255,255,255,0.08)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = 0; x <= buf.dw; x++) { ctx.moveTo(x * z + 0.5, 0); ctx.lineTo(x * z + 0.5, ch); }
    for (let y = 0; y <= buf.dh; y++) { ctx.moveTo(0, y * z + 0.5); ctx.lineTo(cw, y * z + 0.5); }
    ctx.stroke();
  }

  if (state.overlays.pivots) {
    const px = (buf.dcx + 0.5) * z, py = (buf.dcy + 0.5) * z;
    ctx.strokeStyle = '#40d2ff'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(px - 8, py); ctx.lineTo(px + 8, py); ctx.moveTo(px, py - 8); ctx.lineTo(px, py + 8); ctx.stroke();
    ctx.beginPath(); ctx.arc(px, py, 3.5, 0, Math.PI * 2); ctx.stroke();
    if (!buf.needsXform && meta.pivots.top_center_px) {
      const tp = meta.pivots.top_center_px;
      const zd = meta.pivots.z_axis_screen_dir || [0, -1];
      const tx = (tp[0] + 0.5) * z, ty = (tp[1] + 0.5) * z;
      const zx = tx + zd[0] * z * 7, zy = ty + zd[1] * z * 7;
      ctx.strokeStyle = 'rgba(255,196,64,0.9)'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(tx, ty); ctx.lineTo(zx, zy); ctx.stroke();
    }
  }

  if (state.overlays.inset1x && z >= 3) {
    const pad = 6;
    ctx.fillStyle = 'rgba(0,0,0,0.45)';
    ctx.fillRect(pad - 2, ch - buf.dh - pad - 2, buf.dw + 4, buf.dh + 4);
    ctx.drawImage(off, pad, ch - buf.dh - pad);
  }

  if (state.probe && state.probe.version === meta.version && state.probe.variantId === varObj.id) {
    const px = (state.probe.dx + 0.5) * z, py = (state.probe.dy + 0.5) * z;
    ctx.strokeStyle = state.probe.valid ? '#34d399' : '#f87171';
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(px, py, Math.max(5, z * 0.8), 0, Math.PI * 2); ctx.stroke();
  }

  canvas._meta = { meta, varObj, nrmData, mntData, buf };
}

function probeAt(ctxMeta, dx, dy) {
  const { meta, varObj, nrmData, mntData, buf } = ctxMeta;
  const [sw, sh] = meta.sprite.canvas_px;
  const rad = (state.rotDeg * Math.PI) / 180;
  const ca = Math.cos(rad), sa = Math.sin(rad);
  let sx, sy;
  if (!buf.needsXform) { sx = dx; sy = dy; }
  else {
    const ox = (dx - buf.dcx) / state.scale;
    const oy = (dy - buf.dcy) / state.scale;
    let rx = ox * ca + oy * sa;
    const ry = -ox * sa + oy * ca;
    if (state.flipX) rx = -rx;
    sx = Math.round(buf.pivot[0] + rx);
    sy = Math.round(buf.pivot[1] + ry);
  }
  if (sx < 0 || sy < 0 || sx >= sw || sy >= sh) return { sx, sy, valid: false, reason: 'outside sprite' };
  const idx = (sy * sw + sx) * 4;
  const inMask = mntData ? mntData.data[idx + 3] === 255 : false;
  let valid = inMask;
  let extra = '';
  if (nrmData) {
    const nx0 = (nrmData.data[idx] / 255) * 2 - 1;
    const ny0 = (nrmData.data[idx + 1] / 255) * 2 - 1;
    const nz0 = (nrmData.data[idx + 2] / 255) * 2 - 1;
    const rnx = state.flipX ? -nx0 : nx0;
    const rotNy = -rnx * sa + ny0 * ca;
    extra = `ny_rot=${rotNy.toFixed(2)}`;
    if (meta.mountable_surface?.rotation_aware_normal_recompute) {
      valid = inMask && rotNy > (meta.mountable_surface.min_upward_ny_after_rotation ?? 0.12) && nz0 > 0.25;
    }
  }
  const proj = meta.mountable_surface?.top_face_projection_px;
  const uv = proj ? invertMountUV(proj, sx, sy) : null;
  return { sx, sy, valid, extra, uv };
}

function renderSidebar() {
  const cats = ['all', ...new Set(GALLERY_DATA.assets.map((a) => a.category))];
  const ct = document.getElementById('catTabs');
  ct.innerHTML = cats.map((c) => `<button class="btn ${state.cat === c ? 'active' : ''}" data-cat="${c}">${c}</button>`).join('');
  ct.querySelectorAll('button').forEach((b) => { b.onclick = () => { state.cat = b.dataset.cat; renderSidebar(); }; });

  const q = state.search.trim().toLowerCase();
  const filtered = GALLERY_DATA.assets.filter((a) => {
    if (state.cat !== 'all' && a.category !== state.cat) return false;
    if (!q) return true;
    return `${a.asset_id} ${a.display_name} ${a.display_name_zh} ${a.rock_role || ''}`.toLowerCase().includes(q);
  });

  const totalRevs = GALLERY_DATA.assets.reduce((acc, a) => acc + a.versions.length, 0);
  document.getElementById('statSummary').textContent = `${GALLERY_DATA.assets.length} asset(s) · ${totalRevs} rev`;

  const list = document.getElementById('assetList');
  list.innerHTML = filtered.map((a) => {
    const latest = a.revisions[a.latest_version];
    const thumb = latest.variants[0]?.albedo_data || '';
    const sel = a.asset_id === state.assetId ? 'selected' : '';
    return `<div class="asset-item ${sel}" data-aid="${a.asset_id}">
      <img class="asset-thumb" src="${thumb}" alt="${a.asset_id}" />
      <div style="min-width:0;">
        <div class="mono" style="font-weight:700;font-size:12px;">${a.asset_id}</div>
        <div style="font-size:12px;color:var(--muted);">${a.display_name_zh}</div>
        <div style="display:flex;gap:4px;margin-top:4px;flex-wrap:wrap;">
          <span class="pill latest mono" style="padding:1px 6px;">${a.latest_version}</span>
          ${a.rock_role ? `<span class="pill mono" style="padding:1px 6px;">${a.rock_role}</span>` : ''}
        </div>
      </div>
    </div>`;
  }).join('') || `<div style="color:var(--muted);font-size:12px;">No matching assets.</div>`;

  list.querySelectorAll('.asset-item').forEach((el) => {
    el.onclick = () => {
      state.assetId = el.dataset.aid;
      const a = getAsset();
      state.versionMode = a.latest_version;
      state.variantMode = a.revisions[a.latest_version].variants[0]?.id || 'v01';
      state.zoom = smartZoom(a.revisions[a.latest_version].meta);
      state.scale = 1.0; state.rotDeg = 0; state.flipX = false; state.probe = null;
      syncTransformUI();
      renderAll();
    };
  });
}

function syncTransformUI() {
  document.getElementById('scaleSlider').value = String(Math.round(state.scale * 100));
  document.getElementById('scaleReadout').textContent = `${state.scale.toFixed(2)}×`;
  document.getElementById('rotSlider').value = String(state.rotDeg);
  document.getElementById('rotReadout').textContent = `${state.rotDeg}°`;
  document.getElementById('flipXBtn').className = `btn ${state.flipX ? 'active' : ''}`;
  document.getElementById('relightBtn').className = `btn ${state.relight ? 'ok-active' : ''}`;
}

function renderStage() {
  const asset = getAsset();
  if (!asset) return;
  const activeVer = state.versionMode === 'compare' ? asset.latest_version : state.versionMode;
  const rev = asset.revisions[activeVer];
  const m = rev.meta;
  const isLatest = activeVer === asset.latest_version;

  document.getElementById('assetTitle').textContent = `${asset.asset_id} — ${asset.display_name_zh}`;
  const badge = document.getElementById('activeVerBadge');
  badge.className = `pill mono ${state.versionMode === 'compare' ? 'latest' : (isLatest ? 'latest' : 'arch')}`;
  badge.textContent = state.versionMode === 'compare'
    ? `COMPARE (${asset.versions.join(' vs ')})`
    : `${activeVer} · ${isLatest ? 'LATEST' : 'ARCHIVED'}`;

  const dimTxt = m.physical.width_cm
    ? `${m.physical.width_cm}×${m.physical.height_cm} cm`
    : `${m.physical.diameter_cm} cm Ø × ${m.physical.thickness_cm} cm H`;
  document.getElementById('assetSubtitle').textContent = `${dimTxt} · ${m.sprite.canvas_px[0]}×${m.sprite.canvas_px[1]} px @ ${m.physical.pixels_per_cm} px/cm · ${rev.label}`;

  const pb = document.getElementById('placementBadges');
  if (m.placement_rules?.immovable_after_commit) {
    const sr = m.placement_rules.scale_range || [0.6, 1.6];
    pb.innerHTML =
      `<span class="pill lock">LOCKED AFTER COMMIT (Reset-only)</span>` +
      `<span class="pill mono">Scale ${sr[0]}×–${sr[1]}×</span>` +
      `<span class="pill mono">Front Roll ±180°</span>` +
      (m.has_swim_through_hole ? `<span class="pill rule">Swim-Through Arch Hole</span>` : '');
  } else {
    pb.innerHTML = `<span class="pill mono">External Mountable Surface</span>`;
  }

  const vb = document.getElementById('versionBtns');
  vb.innerHTML = [...asset.versions].reverse().map((v) => {
    const label = v === asset.latest_version ? `${v} (LATEST)` : `${v} (archived)`;
    return `<button class="btn mono ${state.versionMode === v ? 'active' : ''}" data-ver="${v}">${label}</button>`;
  }).join('') + (asset.versions.length >= 2 ? `<button class="btn ${state.versionMode === 'compare' ? 'active' : ''}" data-ver="compare">Compare</button>` : '');
  vb.querySelectorAll('button').forEach((b) => { b.onclick = () => { state.versionMode = b.dataset.ver; state.probe = null; renderStage(); renderDetail(); }; });

  const vrb = document.getElementById('variantBtns');
  const vars = rev.variants.map((v) => v.id);
  vrb.innerHTML = vars.map((vid) => `<button class="btn mono ${state.variantMode === vid ? 'active' : ''}" data-var="${vid}">${vid}</button>`).join('') +
    (vars.length > 1 ? `<button class="btn ${state.variantMode === 'all' ? 'active' : ''}" data-var="all">All ${vars.length}</button>` : '');
  vrb.querySelectorAll('button').forEach((b) => { b.onclick = () => { state.variantMode = b.dataset.var; renderStage(); }; });

  const zb = document.getElementById('zoomBtns');
  zb.innerHTML = [1, 2, 3, 4, 6, 8].map((z) => `<button class="btn mono ${state.zoom === z ? 'active' : ''}" data-z="${z}">${z}×</button>`).join('');
  zb.querySelectorAll('button').forEach((b) => { b.onclick = () => { state.zoom = Number(b.dataset.z); renderStage(); }; });

  const bgDefs = [['water', 'Dark Water'], ['actinic', 'Actinic'], ['sand', 'Sand'], ['check', 'Alpha']];
  const bgb = document.getElementById('bgBtns');
  bgb.innerHTML = bgDefs.map(([k, l]) => `<button class="btn ${state.bg === k ? 'active' : ''}" data-bg="${k}">${l}</button>`).join('');
  bgb.querySelectorAll('button').forEach((b) => { b.onclick = () => { state.bg = b.dataset.bg; renderStage(); }; });

  const ovDefs = [['mount', 'Mount Mask'], ['pivots', 'Pivot'], ['grid', 'Grid'], ['normal', 'Normals'], ['inset1x', '1×']];
  const ovb = document.getElementById('overlayBtns');
  ovb.innerHTML = ovDefs.map(([k, l]) => `<button class="btn ${state.overlays[k] ? 'ok-active' : ''}" data-ov="${k}">${l}</button>`).join('');
  ovb.querySelectorAll('button').forEach((b) => { b.onclick = () => { state.overlays[b.dataset.ov] = !state.overlays[b.dataset.ov]; renderStage(); }; });

  const grid = document.getElementById('stageGrid');
  grid.innerHTML = '';
  const items = [];
  if (state.versionMode === 'compare') {
    for (const v of asset.versions) {
      const rObj = asset.revisions[v];
      const vList = state.variantMode === 'all' ? rObj.variants : rObj.variants.filter((x) => x.id === state.variantMode);
      for (const vo of vList) items.push({ rObj, vo });
    }
  } else {
    const vList = state.variantMode === 'all' ? rev.variants : rev.variants.filter((x) => x.id === state.variantMode);
    for (const vo of vList) items.push({ rObj: rev, vo });
  }

  for (const { rObj, vo } of items) {
    const box = document.createElement('div');
    box.className = 'stage-box';
    const isLat = rObj.meta.version === asset.latest_version;
    box.innerHTML = `<div class="stage-cap mono"><span>${rObj.meta.version} · ${vo.id}</span><span class="pill ${isLat ? 'latest' : 'arch'}" style="padding:1px 6px;">${isLat ? 'LATEST' : 'archived'}</span><span>${rObj.meta.sprite.canvas_px[0]}×${rObj.meta.sprite.canvas_px[1]}</span></div>`;
    const cv = document.createElement('canvas');
    cv.className = 'pix';
    box.appendChild(cv);
    grid.appendChild(box);
    renderCanvasCell(cv, rObj, vo);

    const handlePtr = (ev, lock) => {
      if (!cv._meta) return;
      const rect = cv.getBoundingClientRect();
      const dx = Math.floor((ev.clientX - rect.left) / state.zoom);
      const dy = Math.floor((ev.clientY - rect.top) / state.zoom);
      const res = probeAt(cv._meta, dx, dy);
      if (lock) {
        state.probe = { dx, dy, valid: res.valid, version: cv._meta.meta.version, variantId: cv._meta.varObj.id };
        renderCanvasCell(cv, rObj, vo);
      }
      document.getElementById('mountReadout').innerHTML =
        `<span><strong>${cv._meta.meta.version}·${vo.id}</strong></span>` +
        `<span>src_px=(${res.sx}, ${res.sy})</span>` +
        (res.uv ? `<span>u=${res.uv.u.toFixed(2)}, v=${res.uv.v.toFixed(2)} (${res.uv.dxCm.toFixed(2)}, ${res.uv.dyCm.toFixed(2)} cm)</span>` : '') +
        (res.extra ? `<span>${res.extra}</span>` : '') +
        `<span class="valid-badge ${res.valid ? 'valid-ok' : 'valid-bad'}">${res.valid ? 'MOUNT VALID ✓' : 'OVERHANG / EXCLUDED ✗'}</span>`;
    };
    cv.addEventListener('mousemove', (e) => handlePtr(e, false));
    cv.addEventListener('click', (e) => handlePtr(e, true));
  }
}

function renderDetail() {
  const asset = getAsset();
  if (!asset) return;
  const activeVer = state.versionMode === 'compare' ? asset.latest_version : state.versionMode;
  const rev = asset.revisions[activeVer];
  const m = rev.meta;
  const tabs = [['specs', 'Specs & Rules'], ['history', 'Versions'], ['palette', 'Palette'], ['json', 'Agent JSON']];
  const tb = document.getElementById('detailTabs');
  tb.innerHTML = tabs.map(([k, l]) => `<button class="btn ${state.tab === k ? 'active' : ''}" data-tab="${k}">${l}</button>`).join('');
  tb.querySelectorAll('button').forEach((b) => { b.onclick = () => { state.tab = b.dataset.tab; renderDetail(); }; });
  const panel = document.getElementById('detailPanel');

  if (state.tab === 'specs') {
    const kvs = [
      ['Revision / Status', `${m.version} (${m.status})`],
      ['Physical Size', m.physical.width_cm ? `${m.physical.width_cm}×${m.physical.height_cm} cm` : `${m.physical.diameter_cm} cm Ø × ${m.physical.thickness_cm} cm H`],
      ['Canvas / BBox', `${m.sprite.canvas_px[0]}×${m.sprite.canvas_px[1]} px / ${m.sprite.visible_bounds_px.w}×${m.sprite.visible_bounds_px.h} px`],
      ['UV Fluorescence', `has_emission=${m.uv_fluorescence.has_emission} · ref=${m.uv_fluorescence.actinic_albedo_reflectance}`],
      ['Mountable Surface', `${m.mountable_surface.surface_plane} · external (${rev.variants[0]?.mount_area_px ?? '-'} px)`],
      ['Pivots', `base=${JSON.stringify(m.pivots.base_center_px)}${m.pivots.rotation_pivot_px ? ' · rot=' + JSON.stringify(m.pivots.rotation_pivot_px) : ''}`],
    ];
    if (m.placement_rules) {
      kvs.push(['Placement Lock', `immovable_after_commit=${m.placement_rules.immovable_after_commit} · reset_only=${m.placement_rules.reset_only_rearrange}`]);
      kvs.push(['Setup Transform', `scale ${m.placement_rules.scale_range.join('–')}× · front roll ±180° · flip_x=${m.placement_rules.allow_flip_x}`]);
    }
    panel.innerHTML = `<div class="spec-grid">${kvs.map(([k, v]) => `<div class="kv"><div class="k">${k}</div><div class="v mono">${v}</div></div>`).join('')}</div>`;
  } else if (state.tab === 'history') {
    const rows = asset.versions.slice().reverse().map((v) => {
      const r = asset.revisions[v];
      const isLat = v === asset.latest_version;
      return `<tr><td class="mono"><strong>${v}</strong></td><td><span class="pill ${isLat ? 'latest' : 'arch'}" style="padding:1px 7px;">${isLat ? 'LATEST' : 'archived'}</span></td><td>${r.label}</td><td class="mono">${r.meta.sprite.canvas_px[0]}×${r.meta.sprite.canvas_px[1]}</td><td><button class="btn" data-jump="${v}">Inspect</button></td></tr>`;
    }).join('');
    panel.innerHTML = `<div style="overflow-x:auto;"><table><thead><tr><th>Revision</th><th>Status</th><th>Notes</th><th>Canvas</th><th>Action</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    panel.querySelectorAll('[data-jump]').forEach((b) => { b.onclick = () => { state.versionMode = b.dataset.jump; renderStage(); renderDetail(); }; });
  } else if (state.tab === 'palette') {
    panel.innerHTML = `<div class="pal-grid">${m.palette.map((p) => {
      const r = parseInt(p.hex.slice(1, 3), 16), g = parseInt(p.hex.slice(3, 5), 16), b = parseInt(p.hex.slice(5, 7), 16);
      const tc = (r + g + b) / 3 > 130 ? '#14181c' : '#f1f5f9';
      return `<div class="swatch" data-hex="${p.hex}"><div class="swatch-color mono" style="background:${p.hex};color:${tc};">${p.key} · ${p.hex}</div><div class="swatch-meta">${p.role}</div></div>`;
    }).join('')}</div>`;
    panel.querySelectorAll('.swatch').forEach((s) => { s.onclick = () => copyText(s.dataset.hex, s.dataset.hex); });
  } else {
    const loader = `// Resolve latest_version per rule: 所有测试均使用最新版本进行\nconst catalog = await (await fetch("assets/catalog.json")).json();\nconst entry = catalog.assets.find(a => a.asset_id === "${asset.asset_id}");\nconst meta = await (await fetch(entry.latest_metadata)).json(); // -> ${asset.latest_version}`;
    const raw = JSON.stringify(m, null, 2);
    panel.innerHTML = `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px;"><button class="btn" id="copyLoader">Copy Loader</button><button class="btn" id="copyJson">Copy JSON</button></div><pre class="mono">${loader.replace(/</g, '&lt;')}</pre><pre class="mono">${raw.replace(/</g, '&lt;')}</pre>`;
    document.getElementById('copyLoader').onclick = () => copyText(loader, 'loader');
    document.getElementById('copyJson').onclick = () => copyText(raw, 'JSON');
  }
}

function renderAll() { initSelection(); syncTransformUI(); renderSidebar(); renderStage(); renderDetail(); }

document.getElementById('searchInput').addEventListener('input', (e) => { state.search = e.target.value; renderSidebar(); });
document.getElementById('uvSlider').addEventListener('input', (e) => { state.uv = Number(e.target.value); document.getElementById('uvReadout').textContent = `${state.uv}%`; renderStage(); });
document.querySelectorAll('[data-uv]').forEach((b) => { b.onclick = () => { state.uv = Number(b.dataset.uv); document.getElementById('uvSlider').value = String(state.uv); document.getElementById('uvReadout').textContent = `${state.uv}%`; renderStage(); }; });
document.getElementById('scaleSlider').addEventListener('input', (e) => { state.scale = Number(e.target.value) / 100; syncTransformUI(); renderStage(); });
document.getElementById('rotSlider').addEventListener('input', (e) => { state.rotDeg = Number(e.target.value); syncTransformUI(); renderStage(); });
document.querySelectorAll('[data-rot]').forEach((b) => { b.onclick = () => { state.rotDeg = Number(b.dataset.rot); syncTransformUI(); renderStage(); }; });
document.getElementById('flipXBtn').onclick = () => { state.flipX = !state.flipX; syncTransformUI(); renderStage(); };
document.getElementById('relightBtn').onclick = () => { state.relight = !state.relight; syncTransformUI(); renderStage(); };
document.getElementById('resetXformBtn').onclick = () => { state.scale = 1.0; state.rotDeg = 0; state.flipX = false; state.probe = null; syncTransformUI(); renderStage(); };
document.getElementById('themeToggle').onclick = () => document.body.classList.toggle('light');

renderAll();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inject-artifact", type=Path, help="Inject lossless gallery JSON into an existing HTML artifact")
    args = parser.parse_args()

    data = collect_gallery_data()
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    rendered = OFFLINE_HTML_TEMPLATE.replace(f"{SENTINEL_START}{{}}{SENTINEL_END}", f"{SENTINEL_START}{payload}{SENTINEL_END}")
    OUT_HTML.write_text(rendered, encoding="utf-8")
    print(f"Wrote offline showcase ({len(rendered):,} bytes, {len(data['assets'])} asset(s)) -> {OUT_HTML}")

    if args.inject_artifact:
        art_path = args.inject_artifact.resolve()
        html = art_path.read_text(encoding="utf-8")
        pattern = re.escape(SENTINEL_START) + r".*?" + re.escape(SENTINEL_END)
        new_html, n = re.subn(pattern, lambda _m: f"{SENTINEL_START}{payload}{SENTINEL_END}", html, flags=re.DOTALL)
        if n != 1:
            raise RuntimeError(f"Expected 1 sentinel pair in {art_path}, found {n}")
        art_path.write_text(new_html, encoding="utf-8")
        print(f"Injected lossless gallery data ({len(payload):,} chars) -> {art_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
