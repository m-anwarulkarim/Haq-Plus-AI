"""Local ONNX salient-object background remover + studio backdrop enhancer (zero paid API cost)."""

import asyncio
import base64
import io
import logging
import os
import threading
import urllib.request
from pathlib import Path
from typing import Literal

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

BackgroundMode = Literal["studio_white", "transparent", "keep_original"]

MODEL_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"
CACHE_DIR = Path(os.environ.get("FASTEMBED_CACHE_PATH", "/home/appuser/.cache/fastembed"))
MODEL_PATH = CACHE_DIR / "u2netp.onnx"

_session_lock = threading.Lock()
_ort_session: ort.InferenceSession | None = None


def _get_ort_session() -> ort.InferenceSession:
    global _ort_session
    if _ort_session is not None:
        return _ort_session
    with _session_lock:
        if _ort_session is not None:
            return _ort_session
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        if not MODEL_PATH.exists() or MODEL_PATH.stat().st_size < 1_000_000:
            tmp_path = MODEL_PATH.with_suffix(".tmp")
            req = urllib.request.Request(
                MODEL_URL,
                headers={"User-Agent": "HaqPlus-AI/1.0"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp, open(tmp_path, "wb") as out:  # noqa: S310
                out.write(resp.read())
            tmp_path.replace(MODEL_PATH)

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        _ort_session = ort.InferenceSession(
            str(MODEL_PATH), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        return _ort_session


def _predict_alpha_mask(rgb_img: Image.Image) -> Image.Image:
    sess = _get_ort_session()
    resized = rgb_img.resize((320, 320), Image.Resampling.BILINEAR)
    arr = np.asarray(resized, dtype=np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    norm = (arr - mean) / std
    chw = np.transpose(norm, (2, 0, 1))[np.newaxis, :, :, :]

    input_name = sess.get_inputs()[0].name
    outputs = sess.run(None, {input_name: chw})
    pred = outputs[0][:, 0, :, :]
    ma, mi = float(np.max(pred)), float(np.min(pred))
    norm_pred = (pred - mi) / (ma - mi + 1e-8)
    mask_arr = (norm_pred.squeeze() * 255.0).clip(0, 255).astype(np.uint8)
    mask = Image.fromarray(mask_arr, mode="L").resize(rgb_img.size, Image.Resampling.LANCZOS)
    return mask.filter(ImageFilter.GaussianBlur(radius=0.7))


def _process_sync(raw_bytes: bytes, mode: BackgroundMode) -> tuple[bytes, int, int, str]:
    img = Image.open(io.BytesIO(raw_bytes))
    # Always fix camera EXIF orientation first so sideways phone photos become upright
    img = ImageOps.exif_transpose(img)
    img.thumbnail((1200, 1200), Image.Resampling.LANCZOS)

    if mode == "keep_original":
        rgb = img.convert("RGB")
        buf = io.BytesIO()
        rgb.save(buf, format="WEBP", quality=86, method=4)
        return buf.getvalue(), rgb.width, rgb.height, "keep_original"

    try:
        rgb = img.convert("RGB")
        alpha = _predict_alpha_mask(rgb)
        cutout = rgb.copy()
        cutout.putalpha(alpha)

        # Trim excess empty space around subject while preserving aspect proportion
        bbox = alpha.point(lambda p: 255 if p > 22 else 0).getbbox()
        if bbox:
            bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
            if bw > 40 and bh > 40:
                cutout = cutout.crop(bbox)

        cw, ch = cutout.size
        # Choose clean 1:1 square for compact items, or 3:4 portrait for tall garments
        if ch > cw * 1.18:
            canvas_w = 960
            canvas_h = 1280
        else:
            canvas_w = 1080
            canvas_h = 1080

        max_fg_w = int(canvas_w * 0.86)
        max_fg_h = int(canvas_h * 0.86)
        scale = min(max_fg_w / max(cw, 1), max_fg_h / max(ch, 1))
        fg_w = max(1, int(cw * scale))
        fg_h = max(1, int(ch * scale))
        fg = cutout.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
        pos_x = (canvas_w - fg_w) // 2
        pos_y = (canvas_h - fg_h) // 2

        if mode == "transparent":
            canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
            canvas.paste(fg, (pos_x, pos_y), fg)
            buf = io.BytesIO()
            canvas.save(buf, format="WEBP", quality=88, method=4)
            return buf.getvalue(), canvas_w, canvas_h, "transparent"

        # studio_white: clean luxury e-commerce studio card (#FFFFFF -> #F6F7F9) + soft contact shadow
        bg = Image.new("RGBA", (canvas_w, canvas_h), (250, 250, 252, 255))
        shadow_alpha = fg.getchannel("A").point(lambda p: int(p * 0.18))
        shadow = Image.new("RGBA", (fg_w, fg_h), (15, 23, 42, 0))
        shadow.putalpha(shadow_alpha)
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))
        bg.paste(shadow, (pos_x, min(canvas_h - fg_h, pos_y + 14)), shadow)
        bg.paste(fg, (pos_x, pos_y), fg)

        final_rgb = bg.convert("RGB")
        buf = io.BytesIO()
        final_rgb.save(buf, format="WEBP", quality=86, method=4)
        return buf.getvalue(), canvas_w, canvas_h, "studio_white"
    except Exception:
        logger.exception("ONNX background cleanup failed; falling back to EXIF-corrected WebP")
        rgb = img.convert("RGB")
        buf = io.BytesIO()
        rgb.save(buf, format="WEBP", quality=86, method=4)
        return buf.getvalue(), rgb.width, rgb.height, "keep_original"


async def clean_product_image(
    raw_bytes: bytes, mode: BackgroundMode = "studio_white"
) -> dict[str, str | int]:
    webp_bytes, width, height, applied = await asyncio.to_thread(_process_sync, raw_bytes, mode)
    return {
        "base64": base64.b64encode(webp_bytes).decode("ascii"),
        "mime_type": "image/webp",
        "width": width,
        "height": height,
        "background_applied": applied,
    }
