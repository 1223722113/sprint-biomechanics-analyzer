"""Runner motion tracking, NCC static-anchor camera stabilization, contact sheets, and 1:1 4K pixel grids."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int = 18) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def detect_active_window(
    frames_dir: str | Path,
    downsample: int = 8,
    diff_thresh: float = 22.0,
    min_pixels: int = 120,
    out_json: str | Path | None = None,
) -> dict[str, Any]:
    """
    Scan extracted frames against a median background image to locate the runner's
    bounding box across the video and identify the active entry/exit frame range.
    """
    frames_dir = Path(frames_dir)
    frame_paths = sorted(frames_dir.glob("frame_*.jpg"))
    if not frame_paths:
        raise FileNotFoundError(f"No frame_*.jpg files found in {frames_dir}")

    # Sample up to 25 evenly spaced frames for median static background
    step = max(1, len(frame_paths) // 25)
    sample_imgs = []
    orig_w, orig_h = 0, 0
    for p in frame_paths[::step]:
        with Image.open(p) as im:
            orig_w, orig_h = im.size
            small = im.resize((orig_w // downsample, orig_h // downsample), Image.Resampling.BILINEAR).convert("L")
            sample_imgs.append(np.asarray(small, dtype=np.float32))
    bg = np.median(np.stack(sample_imgs, axis=0), axis=0)

    detections = []
    for idx, p in enumerate(frame_paths, start=1):
        with Image.open(p) as im:
            small = im.resize((orig_w // downsample, orig_h // downsample), Image.Resampling.BILINEAR).convert("L")
            arr = np.asarray(small, dtype=np.float32)
        mask = np.abs(arr - bg) > diff_thresh
        # Suppress top/bottom border noise
        ys, xs = np.where(mask)
        if len(xs) >= min_pixels:
            x0, x1 = int(xs.min() * downsample), int(xs.max() * downsample)
            y0, y1 = int(ys.min() * downsample), int(ys.max() * downsample)
            cx = float(np.median(xs) * downsample)
            cy = float(np.median(ys) * downsample)
            detections.append({
                "frame": idx,
                "active": True,
                "area_ds": int(len(xs)),
                "bbox": [x0, y0, x1, y1],
                "cx": round(cx, 1),
                "cy": round(cy, 1),
            })
        else:
            detections.append({"frame": idx, "active": False, "area_ds": int(len(xs))})

    active_frames = [d["frame"] for d in detections if d["active"]]
    result = {
        "frame_count": len(frame_paths),
        "width": orig_w,
        "height": orig_h,
        "first_active_frame": active_frames[0] if active_frames else None,
        "last_active_frame": active_frames[-1] if active_frames else None,
        "active_frame_count": len(active_frames),
        "detections": detections,
    }
    if out_json:
        out_path = Path(out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def estimate_camera_drift_ncc(
    frames_dir: str | Path,
    ref_frame: int,
    frame_range: tuple[int, int],
    anchor_box: tuple[int, int, int, int],
    search_pad: int = 60,
    out_json: str | Path | None = None,
) -> dict[str, Any]:
    """
    Estimate handheld camera translation (dx, dy) relative to ref_frame via normalized
    cross-correlation (NCC) on a high-contrast static background patch (e.g., building/light).
    """
    frames_dir = Path(frames_dir)
    ax0, ay0, ax1, ay1 = anchor_box

    with Image.open(frames_dir / f"frame_{ref_frame:04d}.jpg") as im:
        ref_gray = np.asarray(im.convert("L"), dtype=np.float32)
    tpl = ref_gray[ay0:ay1, ax0:ax1]
    tpl_z = tpl - tpl.mean()
    tpl_norm = float(np.sqrt(np.sum(tpl_z ** 2)) + 1e-9)
    th, tw = tpl.shape

    shifts: dict[str, dict[str, float]] = {}
    for f_idx in range(frame_range[0], frame_range[1] + 1):
        fp = frames_dir / f"frame_{f_idx:04d}.jpg"
        if not fp.exists():
            continue
        with Image.open(fp) as im:
            gray = np.asarray(im.convert("L"), dtype=np.float32)
        sy0 = max(0, ay0 - search_pad)
        sx0 = max(0, ax0 - search_pad)
        sy1 = min(gray.shape[0], ay1 + search_pad)
        sx1 = min(gray.shape[1], ax1 + search_pad)
        roi = gray[sy0:sy1, sx0:sx1]

        # Fast coarse-to-fine NCC (stride 2 then local 3x3 refine)
        best_score, best_y, best_x = -2.0, ay0 - sy0, ax0 - sx0
        rh, rw = roi.shape
        for yy in range(0, rh - th + 1, 2):
            for xx in range(0, rw - tw + 1, 2):
                patch = roi[yy:yy + th, xx:xx + tw]
                pz = patch - patch.mean()
                denom = float(np.sqrt(np.sum(pz ** 2)) * tpl_norm + 1e-9)
                score = float(np.sum(pz * tpl_z) / denom)
                if score > best_score:
                    best_score, best_y, best_x = score, yy, xx

        # 1-pixel refine around coarse peak
        r_y0, r_y1 = max(0, best_y - 2), min(rh - th, best_y + 2)
        r_x0, r_x1 = max(0, best_x - 2), min(rw - tw, best_x + 2)
        for yy in range(r_y0, r_y1 + 1):
            for xx in range(r_x0, r_x1 + 1):
                patch = roi[yy:yy + th, xx:xx + tw]
                pz = patch - patch.mean()
                denom = float(np.sqrt(np.sum(pz ** 2)) * tpl_norm + 1e-9)
                score = float(np.sum(pz * tpl_z) / denom)
                if score > best_score:
                    best_score, best_y, best_x = score, yy, xx

        dx = float((sx0 + best_x) - ax0)
        dy = float((sy0 + best_y) - ay0)
        shifts[str(f_idx)] = {"dx": round(dx, 2), "dy": round(dy, 2), "ncc": round(best_score, 4)}

    dxs = [v["dx"] for v in shifts.values()]
    dys = [v["dy"] for v in shifts.values()]
    out = {
        "ref_frame": ref_frame,
        "anchor_box": list(anchor_box),
        "dx_ptp": round(max(dxs) - min(dxs), 2) if dxs else 0.0,
        "dy_ptp": round(max(dys) - min(dys), 2) if dys else 0.0,
        "shifts": shifts,
    }
    if out_json:
        Path(out_json).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def make_contact_sheet(
    frames_dir: str | Path,
    frame_indices: list[int],
    out_path: str | Path,
    cols: int = 5,
    thumb_size: tuple[int, int] = (384, 216),
    crop_boxes: dict[int, tuple[int, int, int, int]] | None = None,
) -> Path:
    """Create a numbered contact sheet of selected frames for rapid gait-event identification."""
    frames_dir = Path(frames_dir)
    tw, th = thumb_size
    rows = (len(frame_indices) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (15, 20, 30))
    draw = ImageDraw.Draw(canvas)
    font = _load_font(20)

    for idx, f_num in enumerate(frame_indices):
        fp = frames_dir / f"frame_{f_num:04d}.jpg"
        if not fp.exists():
            continue
        with Image.open(fp) as im:
            if crop_boxes and f_num in crop_boxes:
                im = im.crop(crop_boxes[f_num])
            im = im.resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, cols)
        ox, oy = c * tw, r * th
        canvas.paste(im, (ox, oy))
        draw.rectangle([ox + 4, oy + 4, ox + 92, oy + 32], fill=(10, 14, 24))
        draw.text((ox + 10, oy + 6), f"F{f_num:04d}", fill=(250, 204, 21), font=font)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92)
    return out_path


def make_pixel_grid_crop(
    frame_path: str | Path,
    crop_box: tuple[int, int, int, int],
    out_path: str | Path,
    grid_step: int = 50,
    title: str = "",
) -> Path:
    """Save a 1:1 native-resolution crop overlaid with true full-frame pixel coordinates."""
    x0, y0, x1, y1 = crop_box
    with Image.open(frame_path) as im:
        crop = im.crop(crop_box).convert("RGB")
    draw = ImageDraw.Draw(crop)
    font = _load_font(14)
    w, h = crop.size

    # Draw vertical & horizontal full-frame coordinate gridlines
    first_x = ((x0 + grid_step - 1) // grid_step) * grid_step
    for gx in range(first_x, x1, grid_step):
        lx = gx - x0
        draw.line([(lx, 0), (lx, h)], fill=(56, 189, 248), width=1)
        draw.rectangle([lx + 2, 2, lx + 44, 20], fill=(15, 23, 42))
        draw.text((lx + 4, 3), str(gx), fill=(186, 230, 253), font=font)

    first_y = ((y0 + grid_step - 1) // grid_step) * grid_step
    for gy in range(first_y, y1, grid_step):
        ly = gy - y0
        draw.line([(0, ly), (w, ly)], fill=(250, 204, 21), width=1)
        draw.rectangle([2, ly + 2, 46, ly + 20], fill=(15, 23, 42))
        draw.text((4, ly + 3), str(gy), fill=(254, 240, 138), font=font)

    if title:
        draw.rectangle([0, h - 28, w, h], fill=(15, 23, 42))
        draw.text((8, h - 24), title, fill=(248, 250, 252), font=font)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    crop.save(out_path, quality=95)
    return out_path
