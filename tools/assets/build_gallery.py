#!/usr/bin/env python3
"""Build the self-contained browser Asset Showcase Library for OuyehMeow/coral_tank.

Reads assets/catalog.json, every asset manifest, every revision's metadata JSON,
and base64-encodes every variant's albedo, emission, and mount_mask PNGs losslessly.

Outputs:
  - gallery/index.html  (100% offline, zero external CDN dependencies)
  - Optional: --inject-artifact <path> injects the exact JSON payload between
    /*__GALLERY_DATA_START__*/.../*__GALLERY_DATA_END__*/ inside an existing
    Antigravity HTML artifact created with ArtifactMetadata.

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
    raw = path.read_bytes()
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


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
                mnt_rel = var.get("mount_mask")
                mnt_p = (rev_dir / mnt_rel) if mnt_rel else None
                variants_out.append({
                    **var,
                    "albedo_data": b64_png(alb_p),
                    "emission_data": b64_png(emi_p),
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
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: 13px;
    line-height: 1.45;
  }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }
  .wrap { max-width: 1360px; margin: 0 auto; padding: 16px; }
  .topbar {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; padding-bottom: 14px; border-bottom: 1px solid var(--border); margin-bottom: 16px;
  }
  .brand h1 { margin: 0; font-size: 19px; letter-spacing: -0.01em; }
  .brand p { margin: 3px 0 0; font-size: 12px; color: var(--muted); }
  .badges { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .pill {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 4px 9px; border-radius: 999px; font-size: 12px; font-weight: 600;
    border: 1px solid var(--border); background: var(--card); color: var(--muted);
  }
  .pill.rule { background: var(--ok-bg); border-color: var(--ok); color: var(--ok); }
  .pill.latest { background: var(--accent-bg); border-color: var(--accent); color: var(--accent); }
  .pill.arch { background: var(--warn-bg); border-color: var(--warn); color: var(--warn); }
  .layout { display: grid; grid-template-columns: 270px minmax(0, 1fr); gap: 16px; align-items: start; }
  @media (max-width: 900px) { .layout { grid-template-columns: 1fr; } }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 14px; min-width: 0;
  }
  .search {
    width: 100%; padding: 7px 10px; border-radius: 7px; border: 1px solid var(--border);
    background: var(--card-2); color: var(--text); font-size: 12px; margin-bottom: 10px;
  }
  .cats { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  .btn {
    cursor: pointer; border: 1px solid var(--border); background: var(--card-2); color: var(--text);
    padding: 5px 10px; border-radius: 7px; font-size: 12px; font-weight: 500;
    transition: background .12s, border-color .12s;
  }
  .btn:hover { border-color: var(--accent); }
  .btn.active { background: var(--accent-bg); border-color: var(--accent); color: var(--accent); font-weight: 600; }
  .btn.ok-active { background: var(--ok-bg); border-color: var(--ok); color: var(--ok); font-weight: 600; }
  .asset-item {
    display: flex; gap: 10px; align-items: center; padding: 9px; border-radius: 8px;
    border: 1px solid var(--border); background: var(--card-2); cursor: pointer; margin-bottom: 8px;
  }
  .asset-item.selected { border-color: var(--accent); background: var(--accent-bg); }
  .asset-thumb {
    width: 56px; height: 56px; flex: 0 0 56px; border-radius: 6px;
    background: #0e1e2e; border: 1px solid var(--border); image-rendering: pixelated;
  }
  .controls { display: flex; flex-direction: column; gap: 10px; margin-bottom: 14px; }
  .ctrl-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .ctrl-label { font-size: 12px; color: var(--muted); font-weight: 600; min-width: 72px; }
  .stage-grid { display: flex; flex-wrap: wrap; gap: 14px; justify-content: center; align-items: start; }
  .stage-box {
    border: 1px solid var(--border); border-radius: 8px; padding: 10px;
    background: var(--card-2); display: flex; flex-direction: column; align-items: center; gap: 6px;
    max-width: 100%; overflow-x: auto;
  }
  .stage-cap { font-size: 12px; color: var(--muted); font-weight: 600; display: flex; gap: 8px; align-items: center; }
  canvas.pix { image-rendering: pixelated; border-radius: 6px; border: 1px solid var(--border); cursor: crosshair; display: block; }
  .readout {
    display: flex; flex-wrap: wrap; gap: 10px 18px; align-items: center;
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
  .swatch {
    border: 1px solid var(--border); border-radius: 8px; overflow: hidden; cursor: pointer;
    background: var(--card-2);
  }
  .swatch-color { height: 34px; display: flex; align-items: center; padding: 0 8px; font-weight: 700; font-size: 12px; }
  .swatch-meta { padding: 6px 8px; font-size: 12px; color: var(--muted); }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { text-align: left; padding: 8px; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); font-weight: 600; }
  pre {
    margin: 8px 0 0; padding: 12px; border-radius: 8px; background: var(--code-bg);
    border: 1px solid var(--border); overflow-x: auto; font-size: 12px; max-height: 360px;
  }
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
      <p>Self-contained offline pixel-art inspector · 8 px/cm · 2.5D tank camera (26.74°) · Dual-layer UV &amp; External Mount Surface</p>
    </div>
    <div class="badges">
      <span class="pill rule">测试规则：所有测试均使用最新版本 (latest_version)</span>
      <span class="pill" id="statSummary">0 assets</span>
      <button class="btn" id="themeToggle" type="button">Light / Dark</button>
    </div>
  </div>

  <div class="layout">
    <aside class="card">
      <input class="search" id="searchInput" type="search" placeholder="Search asset id or name…" />
      <div class="cats" id="catTabs"></div>
      <div id="assetList"></div>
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
          </div>
          <div class="ctrl-row" id="versionBtns"></div>
        </div>

        <div class="controls">
          <div class="ctrl-row">
            <span class="ctrl-label">Variant</span>
            <div id="variantBtns" class="ctrl-row"></div>
            <span class="ctrl-label" style="margin-left:10px;">Zoom</span>
            <div id="zoomBtns" class="ctrl-row"></div>
          </div>
          <div class="ctrl-row">
            <span class="ctrl-label">Backdrop</span>
            <div id="bgBtns" class="ctrl-row"></div>
            <span class="ctrl-label" style="margin-left:10px;">Overlays</span>
            <div id="overlayBtns" class="ctrl-row"></div>
          </div>
          <div class="ctrl-row">
            <span class="ctrl-label">Actinic UV</span>
            <input id="uvSlider" type="range" min="0" max="100" value="0" style="width:180px;accent-color:var(--accent);" />
            <span id="uvReadout" class="mono" style="min-width:44px;">0%</span>
            <button class="btn" type="button" data-uv="0">Daylight 0%</button>
            <button class="btn" type="button" data-uv="40">Reef Mix 40%</button>
            <button class="btn" type="button" data-uv="100">Actinic UV 100%</button>
          </div>
        </div>

        <div id="stageGrid" class="stage-grid"></div>

        <div id="mountReadout" class="readout mono">
          <span>Click or hover any sprite to test external coral mount anchor against <strong id="rdMaskName">mount_mask</strong>.</span>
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

const state = {
  cat: 'all',
  search: '',
  assetId: GALLERY_DATA.assets[0]?.asset_id || null,
  versionMode: null, // revision string or 'compare'
  variantMode: 'v01', // variant id or 'all'
  zoom: 6,
  bg: 'water',
  uv: 0,
  overlays: { mount: false, pivots: true, grid: false, inset1x: true },
  tab: 'specs',
  probe: null, // {x, y, version, variantId}
};

const imgCache = new Map();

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

const dataCache = new Map();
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
  if (a && !state.versionMode) state.versionMode = a.latest_version;
}

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.display = 'block';
  clearTimeout(showToast._tm);
  showToast._tm = setTimeout(() => { t.style.display = 'none'; }, 1400);
}

function copyText(text, label) {
  navigator.clipboard?.writeText(text).then(() => showToast('Copied ' + label)).catch(() => showToast('Select text to copy'));
}

function drawBackdrop(ctx, w, h, zoom, mode) {
  if (mode === 'water') {
    ctx.fillStyle = '#0e1e2e'; ctx.fillRect(0, 0, w, h);
  } else if (mode === 'actinic') {
    ctx.fillStyle = '#070b1a'; ctx.fillRect(0, 0, w, h);
  } else if (mode === 'sand') {
    ctx.fillStyle = '#cbbfa0'; ctx.fillRect(0, 0, w, h);
  } else {
    const step = Math.max(8, zoom * 2);
    for (let y = 0; y < h; y += step) {
      for (let x = 0; x < w; x += step) {
        ctx.fillStyle = ((x / step + y / step) % 2 === 0) ? '#26323e' : '#1b242e';
        ctx.fillRect(x, y, step, step);
      }
    }
  }
}

function compositeUV(albData, emiData, reflectance, uvFactor) {
  const w = albData.width, h = albData.height;
  const out = new ImageData(w, h);
  const a = albData.data, e = emiData ? emiData.data : null, o = out.data;
  const tr = 1.0 + (0.22 * reflectance - 1.0) * uvFactor;
  const tg = 1.0 + (0.42 * reflectance - 1.0) * uvFactor;
  const tb = 1.0 + (0.92 * reflectance - 1.0) * uvFactor;
  const ef = uvFactor * 1.25;
  for (let i = 0; i < a.length; i += 4) {
    if (a[i + 3] === 0) continue;
    const ea = e ? (e[i + 3] / 255) * ef : 0;
    o[i] = Math.min(255, Math.round(a[i] * tr + (e ? e[i] * ea : 0)));
    o[i + 1] = Math.min(255, Math.round(a[i + 1] * tg + (e ? e[i + 1] * ea : 0)));
    o[i + 2] = Math.min(255, Math.round(a[i + 2] * tb + (e ? e[i + 2] * ea : 0)));
    o[i + 3] = 255;
  }
  return out;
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
  return { u, v, dxCm: u * 2.5, dyCm: v * 2.5, r: Math.hypot(u, v), safe: u * u + v * v <= proj.safe_scale * proj.safe_scale };
}

async function renderCanvasCell(canvas, revObj, varObj) {
  const meta = revObj.meta;
  const [sw, sh] = meta.sprite.canvas_px;
  const z = state.zoom;
  const cw = sw * z, ch = sh * z;
  canvas.width = cw; canvas.height = ch;
  const ctx = canvas.getContext('2d');
  ctx.imageSmoothingEnabled = false;

  drawBackdrop(ctx, cw, ch, z, state.bg);

  const [albData, emiData, mntData] = await Promise.all([
    getPixels(varObj.albedo_data),
    getPixels(varObj.emission_data),
    getPixels(varObj.mount_mask_data),
  ]);
  const comp = compositeUV(albData, emiData, meta.uv_fluorescence?.actinic_albedo_reflectance ?? 0.55, state.uv / 100);
  const off = document.createElement('canvas');
  off.width = sw; off.height = sh;
  off.getContext('2d').putImageData(comp, 0, 0);
  ctx.drawImage(off, 0, 0, cw, ch);

  if (state.overlays.mount && mntData) {
    ctx.fillStyle = 'rgba(46, 224, 152, 0.36)';
    for (let y = 0; y < sh; y++) {
      for (let x = 0; x < sw; x++) {
        if (mntData.data[(y * sw + x) * 4 + 3] === 255) {
          ctx.fillRect(x * z, y * z, z, z);
        }
      }
    }
  }

  if (state.overlays.grid && z >= 4) {
    ctx.strokeStyle = 'rgba(255,255,255,0.09)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = 0; x <= sw; x++) { ctx.moveTo(x * z + 0.5, 0); ctx.lineTo(x * z + 0.5, ch); }
    for (let y = 0; y <= sh; y++) { ctx.moveTo(0, y * z + 0.5); ctx.lineTo(cw, y * z + 0.5); }
    ctx.stroke();
  }

  if (state.overlays.pivots) {
    const bp = meta.pivots.base_center_px;
    const tp = meta.pivots.top_center_px;
    const be = meta.pivots.bottom_edge_px;
    const bx = (bp[0] + 0.5) * z, by = (bp[1] + 0.5) * z;
    if (tp) {
      const tx = (tp[0] + 0.5) * z, ty = (tp[1] + 0.5) * z;
      const zd = meta.pivots.z_axis_screen_dir || [0, -1];
      const zx = tx + zd[0] * z * 7, zy = ty + zd[1] * z * 7;
      ctx.strokeStyle = 'rgba(255,196,64,0.88)';
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(bx, by); ctx.lineTo(zx, zy); ctx.stroke();
      const ang = Math.atan2(zy - ty, zx - tx), ah = Math.max(6, z * 1.1);
      ctx.fillStyle = '#ffc440';
      ctx.beginPath();
      ctx.moveTo(zx, zy);
      ctx.lineTo(zx - ah * Math.cos(ang - 0.55), zy - ah * Math.sin(ang - 0.55));
      ctx.lineTo(zx - ah * Math.cos(ang + 0.55), zy - ah * Math.sin(ang + 0.55));
      ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#ffc440';
      ctx.beginPath(); ctx.arc(tx, ty, Math.max(2.5, z * 0.45), 0, Math.PI * 2); ctx.fill();
    }
    ctx.strokeStyle = '#40d2ff'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(bx - 8, by); ctx.lineTo(bx + 8, by); ctx.moveTo(bx, by - 8); ctx.lineTo(bx, by + 8); ctx.stroke();
    if (be) {
      const ex = (be[0] + 0.5) * z, ey = (be[1] + 0.5) * z;
      ctx.fillStyle = '#ffc440';
      ctx.fillRect(ex - 6, ey - 1, 12, 2);
    }
  }

  if (state.overlays.inset1x && z >= 4) {
    const pad = 6;
    ctx.fillStyle = 'rgba(0,0,0,0.45)';
    ctx.fillRect(pad - 2, ch - sh - pad - 2, sw + 4, sh + 4);
    ctx.drawImage(off, pad, ch - sh - pad);
  }

  if (state.probe && state.probe.version === meta.version && state.probe.variantId === varObj.id) {
    const px = (state.probe.x + 0.5) * z, py = (state.probe.y + 0.5) * z;
    const valid = mntData ? mntData.data[(state.probe.y * sw + state.probe.x) * 4 + 3] === 255 : false;
    ctx.strokeStyle = valid ? '#34d399' : '#f87171';
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(px, py, Math.max(5, z * 0.8), 0, Math.PI * 2); ctx.stroke();
    ctx.fillStyle = valid ? '#34d399' : '#f87171';
    ctx.beginPath(); ctx.arc(px, py, 2.5, 0, Math.PI * 2); ctx.fill();
  }

  canvas._meta = { meta, varObj, mntData };
}

function updateProbeReadout(meta, varObj, mntData, x, y) {
  const [sw, sh] = meta.sprite.canvas_px;
  if (x < 0 || y < 0 || x >= sw || y >= sh) return;
  const valid = mntData ? mntData.data[(y * sw + x) * 4 + 3] === 255 : false;
  const proj = meta.mountable_surface?.top_face_projection_px;
  const uv = proj ? invertMountUV(proj, x, y) : null;
  const el = document.getElementById('mountReadout');
  el.innerHTML =
    `<span><strong>${meta.version} · ${varObj.id}</strong></span>` +
    `<span>px=(${x}, ${y})</span>` +
    (uv ? `<span>u=${uv.u.toFixed(2)}, v=${uv.v.toFixed(2)}</span><span>offset=(${uv.dxCm.toFixed(2)}, ${uv.dyCm.toFixed(2)}) cm</span>` : '') +
    `<span class="valid-badge ${valid ? 'valid-ok' : 'valid-bad'}">${valid ? 'MOUNT VALID ✓' : 'EXCLUDED / DAMAGED ✗'}</span>`;
}

function renderSidebar() {
  const cats = ['all', ...new Set(GALLERY_DATA.assets.map((a) => a.category))];
  const ct = document.getElementById('catTabs');
  ct.innerHTML = cats.map((c) => `<button class="btn ${state.cat === c ? 'active' : ''}" data-cat="${c}">${c}</button>`).join('');
  ct.querySelectorAll('button').forEach((b) => {
    b.onclick = () => { state.cat = b.dataset.cat; renderSidebar(); };
  });

  const q = state.search.trim().toLowerCase();
  const filtered = GALLERY_DATA.assets.filter((a) => {
    if (state.cat !== 'all' && a.category !== state.cat) return false;
    if (!q) return true;
    return `${a.asset_id} ${a.display_name} ${a.display_name_zh}`.toLowerCase().includes(q);
  });

  const totalRevs = GALLERY_DATA.assets.reduce((acc, a) => acc + a.versions.length, 0);
  document.getElementById('statSummary').textContent = `${GALLERY_DATA.assets.length} asset(s) · ${totalRevs} revision(s)`;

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
        <div style="display:flex;gap:5px;margin-top:4px;flex-wrap:wrap;">
          <span class="pill latest mono" style="padding:1px 6px;">LATEST ${a.latest_version}</span>
          <span class="pill mono" style="padding:1px 6px;">${a.versions.length} rev</span>
        </div>
      </div>
    </div>`;
  }).join('') || `<div style="color:var(--muted);font-size:12px;">No matching assets.</div>`;

  list.querySelectorAll('.asset-item').forEach((el) => {
    el.onclick = () => {
      state.assetId = el.dataset.aid;
      state.versionMode = getAsset().latest_version;
      state.probe = null;
      renderAll();
    };
  });
}

function renderStage() {
  const asset = getAsset();
  if (!asset) return;
  const activeVer = state.versionMode === 'compare' ? asset.latest_version : state.versionMode;
  const rev = asset.revisions[activeVer];

  document.getElementById('assetTitle').textContent = `${asset.asset_id} — ${asset.display_name_zh}`;
  const isLatest = activeVer === asset.latest_version;
  const badge = document.getElementById('activeVerBadge');
  badge.className = `pill mono ${state.versionMode === 'compare' ? 'latest' : (isLatest ? 'latest' : 'arch')}`;
  badge.textContent = state.versionMode === 'compare'
    ? `COMPARE (${asset.versions.join(' vs ')})`
    : `${activeVer} · ${isLatest ? 'LATEST (TEST TARGET)' : 'ARCHIVED'}`;
  document.getElementById('assetSubtitle').textContent =
    `${rev.meta.physical.diameter_cm} cm Ø × ${rev.meta.physical.thickness_cm} cm H · ${rev.meta.sprite.canvas_px[0]}×${rev.meta.sprite.canvas_px[1]} px @ ${rev.meta.physical.pixels_per_cm} px/cm · ${rev.label}`;

  // Version buttons
  const vb = document.getElementById('versionBtns');
  vb.innerHTML =
    [...asset.versions].reverse().map((v) => {
      const label = v === asset.latest_version ? `${v} (LATEST)` : `${v} (archived)`;
      return `<button class="btn mono ${state.versionMode === v ? 'active' : ''}" data-ver="${v}">${label}</button>`;
    }).join('') +
    (asset.versions.length >= 2
      ? `<button class="btn ${state.versionMode === 'compare' ? 'active' : ''}" data-ver="compare">Compare</button>`
      : '');
  vb.querySelectorAll('button').forEach((b) => {
    b.onclick = () => { state.versionMode = b.dataset.ver; state.probe = null; renderStage(); renderDetail(); };
  });

  // Variants
  const vrb = document.getElementById('variantBtns');
  const vars = rev.variants.map((v) => v.id);
  vrb.innerHTML = vars.map((vid) => `<button class="btn mono ${state.variantMode === vid ? 'active' : ''}" data-var="${vid}">${vid}</button>`).join('') +
    `<button class="btn ${state.variantMode === 'all' ? 'active' : ''}" data-var="all">All ${vars.length}</button>`;
  vrb.querySelectorAll('button').forEach((b) => {
    b.onclick = () => { state.variantMode = b.dataset.var; renderStage(); };
  });

  // Zoom
  const zb = document.getElementById('zoomBtns');
  zb.innerHTML = [1, 2, 4, 6, 8].map((z) => `<button class="btn mono ${state.zoom === z ? 'active' : ''}" data-z="${z}">${z}×</button>`).join('');
  zb.querySelectorAll('button').forEach((b) => {
    b.onclick = () => { state.zoom = Number(b.dataset.z); renderStage(); };
  });

  // Backdrops
  const bgDefs = [['water', 'Dark Water'], ['actinic', 'Actinic'], ['sand', 'Sand'], ['check', 'Alpha']];
  const bgb = document.getElementById('bgBtns');
  bgb.innerHTML = bgDefs.map(([k, l]) => `<button class="btn ${state.bg === k ? 'active' : ''}" data-bg="${k}">${l}</button>`).join('');
  bgb.querySelectorAll('button').forEach((b) => {
    b.onclick = () => { state.bg = b.dataset.bg; renderStage(); };
  });

  // Overlays
  const ovDefs = [['mount', 'Mount Mask'], ['pivots', 'Pivots & Z'], ['grid', 'Pixel Grid'], ['inset1x', '1× Inset']];
  const ovb = document.getElementById('overlayBtns');
  ovb.innerHTML = ovDefs.map(([k, l]) => `<button class="btn ${state.overlays[k] ? 'ok-active' : ''}" data-ov="${k}">${l}</button>`).join('');
  ovb.querySelectorAll('button').forEach((b) => {
    b.onclick = () => { state.overlays[b.dataset.ov] = !state.overlays[b.dataset.ov]; renderStage(); };
  });

  // Stage canvases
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

    const handlePointer = (ev, lockProbe) => {
      if (!cv._meta) return;
      const rect = cv.getBoundingClientRect();
      const x = Math.floor((ev.clientX - rect.left) / state.zoom);
      const y = Math.floor((ev.clientY - rect.top) / state.zoom);
      if (lockProbe) {
        state.probe = { x, y, version: cv._meta.meta.version, variantId: cv._meta.varObj.id };
        renderCanvasCell(cv, rObj, vo);
      }
      updateProbeReadout(cv._meta.meta, cv._meta.varObj, cv._meta.mntData, x, y);
    };
    cv.addEventListener('mousemove', (e) => handlePointer(e, false));
    cv.addEventListener('click', (e) => handlePointer(e, true));
  }
}

function renderDetail() {
  const asset = getAsset();
  if (!asset) return;
  const activeVer = state.versionMode === 'compare' ? asset.latest_version : state.versionMode;
  const rev = asset.revisions[activeVer];
  const m = rev.meta;

  const tabs = [['specs', 'Specs & Geometry'], ['history', 'Version History'], ['palette', 'Palette'], ['json', 'Agent JSON & Loader']];
  const tb = document.getElementById('detailTabs');
  tb.innerHTML = tabs.map(([k, l]) => `<button class="btn ${state.tab === k ? 'active' : ''}" data-tab="${k}">${l}</button>`).join('');
  tb.querySelectorAll('button').forEach((b) => {
    b.onclick = () => { state.tab = b.dataset.tab; renderDetail(); };
  });

  const panel = document.getElementById('detailPanel');
  if (state.tab === 'specs') {
    const ori = m.orientation_world || {};
    const proj = m.projection || {};
    const kvs = [
      ['Revision / Status', `${m.version} (${m.status})`],
      ['Physical Size', `${m.physical.diameter_cm} cm Ø × ${m.physical.thickness_cm} cm H (${m.physical.pixels_per_cm} px/cm)`],
      ['World Orientation', `Left ${ori.tilt_left_deg ?? 0}° · Forward ${ori.tilt_forward_deg ?? 0}°`],
      ['Camera Projection', `elev ${proj.camera_elevation_deg}° → eff fwd ${proj.effective_forward_pitch_deg ?? proj.camera_elevation_deg}°, screen left ${proj.screen_z_left_tilt_deg ?? 0}°, aspect ${proj.top_ellipse_aspect}`],
      ['Canvas / Visible BBox', `${m.sprite.canvas_px[0]}×${m.sprite.canvas_px[1]} px / ${m.sprite.visible_bounds_px.w}×${m.sprite.visible_bounds_px.h} px @ (${m.sprite.visible_bounds_px.x},${m.sprite.visible_bounds_px.y})`],
      ['base_center_px', JSON.stringify(m.pivots.base_center_px)],
      ['top_center_px', JSON.stringify(m.pivots.top_center_px || m.mountable_surface?.suggested_default_px)],
      ['bottom_edge_px', JSON.stringify(m.pivots.bottom_edge_px)],
      ['UV Fluorescence', `dual-layer · has_emission=${m.uv_fluorescence.has_emission} · actinic_reflectance=${m.uv_fluorescence.actinic_albedo_reflectance}`],
      ['Mountable Surface', `anchor_control="${m.mountable_surface.anchor_control}" · safe_scale=${m.mountable_surface.top_face_projection_px?.safe_scale ?? '-'}`],
    ];
    panel.innerHTML = `<div class="spec-grid">${kvs.map(([k, v]) => `<div class="kv"><div class="k">${k}</div><div class="v mono">${v}</div></div>`).join('')}</div>`;
  } else if (state.tab === 'history') {
    const rows = asset.versions.slice().reverse().map((v) => {
      const r = asset.revisions[v];
      const rm = r.meta;
      const isLat = v === asset.latest_version;
      const areas = r.variants.map((x) => `${x.id}:${x.mount_area_px ?? '-'}`).join(' / ');
      return `<tr>
        <td class="mono"><strong>${v}</strong></td>
        <td><span class="pill ${isLat ? 'latest' : 'arch'}" style="padding:1px 7px;">${isLat ? 'LATEST' : 'archived'}</span></td>
        <td>${r.label}</td>
        <td class="mono">${rm.sprite.canvas_px[0]}×${rm.sprite.canvas_px[1]}</td>
        <td class="mono">${areas}</td>
        <td><button class="btn" data-jump="${v}">Inspect</button></td>
      </tr>`;
    }).join('');
    panel.innerHTML = `<div style="overflow-x:auto;"><table><thead><tr><th>Revision</th><th>Status</th><th>Notes</th><th>Canvas</th><th>mount_mask px</th><th>Action</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    panel.querySelectorAll('[data-jump]').forEach((b) => {
      b.onclick = () => { state.versionMode = b.dataset.jump; renderStage(); renderDetail(); };
    });
  } else if (state.tab === 'palette') {
    panel.innerHTML = `<div class="pal-grid">${m.palette.map((p) => {
      const r = parseInt(p.hex.slice(1, 3), 16), g = parseInt(p.hex.slice(3, 5), 16), b = parseInt(p.hex.slice(5, 7), 16);
      const tc = (r + g + b) / 3 > 130 ? '#14181c' : '#f1f5f9';
      return `<div class="swatch" data-hex="${p.hex}">
        <div class="swatch-color mono" style="background:${p.hex};color:${tc};">${p.key} · ${p.hex}</div>
        <div class="swatch-meta">${p.role}</div>
      </div>`;
    }).join('')}</div>`;
    panel.querySelectorAll('.swatch').forEach((s) => {
      s.onclick = () => copyText(s.dataset.hex, s.dataset.hex);
    });
  } else {
    const loader = `// Resolve latest_version per rule: 所有测试均使用最新版本进行
const catalog = await (await fetch("assets/catalog.json")).json();
const entry = catalog.assets.find(a => a.asset_id === "${asset.asset_id}");
const meta = await (await fetch(entry.latest_metadata)).json(); // -> ${asset.latest_version}`;
    const raw = JSON.stringify(m, null, 2);
    panel.innerHTML =
      `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
        <button class="btn" id="copyLoader" type="button">Copy Loader Snippet</button>
        <button class="btn" id="copyJson" type="button">Copy ${m.version} JSON</button>
      </div>` +
      `<pre class="mono">${loader.replace(/</g, '&lt;')}</pre>` +
      `<pre class="mono">${raw.replace(/</g, '&lt;')}</pre>`;
    document.getElementById('copyLoader').onclick = () => copyText(loader, 'loader snippet');
    document.getElementById('copyJson').onclick = () => copyText(raw, `${m.version} JSON`);
  }
}

function renderAll() {
  initSelection();
  renderSidebar();
  renderStage();
  renderDetail();
}

document.getElementById('searchInput').addEventListener('input', (e) => {
  state.search = e.target.value;
  renderSidebar();
});
document.getElementById('uvSlider').addEventListener('input', (e) => {
  state.uv = Number(e.target.value);
  document.getElementById('uvReadout').textContent = `${state.uv}%`;
  renderStage();
});
document.querySelectorAll('[data-uv]').forEach((b) => {
  b.onclick = () => {
    state.uv = Number(b.dataset.uv);
    document.getElementById('uvSlider').value = String(state.uv);
    document.getElementById('uvReadout').textContent = `${state.uv}%`;
    renderStage();
  };
});
document.getElementById('themeToggle').onclick = () => {
  document.body.classList.toggle('light');
};

renderAll();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inject-artifact", type=Path, help="Inject lossless gallery JSON into an existing HTML artifact containing sentinel markers")
    args = parser.parse_args()

    data = collect_gallery_data()
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False)

    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    rendered = OFFLINE_HTML_TEMPLATE.replace(
        f"{SENTINEL_START}{{}}{SENTINEL_END}",
        f"{SENTINEL_START}{payload}{SENTINEL_END}",
    )
    OUT_HTML.write_text(rendered, encoding="utf-8")
    print(f"Wrote offline showcase ({len(rendered):,} bytes, {len(data['assets'])} asset(s)) -> {OUT_HTML}")

    if args.inject_artifact:
        art_path = args.inject_artifact.resolve()
        html = art_path.read_text(encoding="utf-8")
        pattern = re.escape(SENTINEL_START) + r".*?" + re.escape(SENTINEL_END)
        new_html, n = re.subn(pattern, lambda _m: f"{SENTINEL_START}{payload}{SENTINEL_END}", html, flags=re.DOTALL)
        if n != 1:
            raise RuntimeError(f"Expected exactly 1 sentinel pair in {art_path}, found {n}")
        art_path.write_text(new_html, encoding="utf-8")
        print(f"Injected lossless gallery data ({len(payload):,} chars) -> {art_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
