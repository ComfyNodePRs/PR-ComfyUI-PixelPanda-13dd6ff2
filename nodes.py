"""PixelPanda ComfyUI nodes.

Each node sends the input IMAGE to the PixelPanda API (https://pixelpanda.ai)
and returns the processed IMAGE. Set your API key on the node or via the
PIXELPANDA_API_KEY environment variable. Every operation costs 1 credit
(8x upscale: 2). Get a key at https://pixelpanda.ai/profile.
"""
import base64
import io
import json
import os
import ssl
import urllib.error
import urllib.request

import numpy as np
import torch
from PIL import Image

API_BASE = "https://pixelpanda.ai/api/v2"
_TIMEOUT = 300


def _ssl_context():
    """python.org macOS builds ship without CA certs; prefer certifi's bundle when available."""
    try:
        import certifi  # optional, present in nearly every ComfyUI env
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _urlopen(req):
    return urllib.request.urlopen(req, timeout=_TIMEOUT, context=_ssl_context())


class PixelPandaError(RuntimeError):
    pass


def _resolve_key(api_key: str) -> str:
    key = (api_key or "").strip() or os.environ.get("PIXELPANDA_API_KEY", "").strip()
    if not key:
        raise PixelPandaError(
            "PixelPanda API key missing. Set it on the node or export "
            "PIXELPANDA_API_KEY. Get a key at https://pixelpanda.ai/profile"
        )
    return key


def _tensor_to_png_b64(image: torch.Tensor) -> str:
    # ComfyUI IMAGE: [batch, H, W, C] float 0..1 — take the first frame.
    arr = (image[0].cpu().numpy() * 255.0).clip(0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _png_url_to_tensor(url: str) -> torch.Tensor:
    req = urllib.request.Request(url, headers={"User-Agent": "pixelpanda-comfyui/1.0"})
    with _urlopen(req) as resp:
        data = resp.read()
    img = Image.open(io.BytesIO(data))
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA" if "A" in img.mode or img.mode == "P" else "RGB")
    arr = np.asarray(img).astype(np.float32) / 255.0
    if arr.ndim == 2:  # grayscale safety
        arr = np.stack([arr] * 3, axis=-1)
    if arr.shape[-1] == 4:  # composite alpha over white so downstream RGB nodes work
        rgb, a = arr[..., :3], arr[..., 3:4]
        arr = rgb * a + (1.0 - a)
    return torch.from_numpy(arr)[None, ...]


def _call(path: str, body: dict, api_key: str) -> dict:
    req = urllib.request.Request(
        API_BASE + path,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + _resolve_key(api_key),
            "Content-Type": "application/json",
            "User-Agent": "pixelpanda-comfyui/1.0",
        },
        method="POST",
    )
    try:
        with _urlopen(req) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read().decode()).get("detail", "")
        except Exception:
            detail = ""
        if e.code == 401:
            raise PixelPandaError("Invalid PixelPanda API key.") from None
        if e.code == 402:
            raise PixelPandaError(
                "Not enough PixelPanda credits — top up at https://pixelpanda.ai/pricing"
            ) from None
        raise PixelPandaError(f"PixelPanda API error {e.code}: {detail}") from None
    if not data.get("result_url"):
        raise PixelPandaError("PixelPanda API returned no image.")
    print(
        f"[PixelPanda] {path} ok — credits used: {data.get('credits_used')}, "
        f"remaining: {data.get('credits_remaining')}"
    )
    return data


class _Base:
    CATEGORY = "image/PixelPanda"
    FUNCTION = "run"
    RETURN_TYPES = ("IMAGE",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "api_key": ("STRING", {"default": "", "multiline": False,
                                       "tooltip": "pk_live_… key, or leave blank to use $PIXELPANDA_API_KEY"}),
            }
        }


class PixelPandaRemoveBackground(_Base):
    """Remove the background (1 credit). Transparent areas are composited on white."""

    def run(self, image, api_key=""):
        data = _call("/remove-background", {"image_base64": _tensor_to_png_b64(image)}, api_key)
        return (_png_url_to_tensor(data["result_url"]),)


class PixelPandaUpscale(_Base):
    """AI upscale 2x/4x (1 credit) or 8x (2 credits)."""

    @classmethod
    def INPUT_TYPES(cls):
        base = super().INPUT_TYPES()
        base["required"]["scale"] = ([2, 4, 8], {"default": 4})
        base["required"]["quality"] = (["fast", "balanced", "high"], {"default": "balanced"})
        return base

    def run(self, image, scale=4, quality="balanced", api_key=""):
        data = _call("/upscale", {"image_base64": _tensor_to_png_b64(image),
                                  "scale": int(scale), "quality": quality}, api_key)
        return (_png_url_to_tensor(data["result_url"]),)


class PixelPandaEnhance(_Base):
    """AI enhance / unblur (1 credit)."""

    def run(self, image, api_key=""):
        data = _call("/enhance", {"image_base64": _tensor_to_png_b64(image)}, api_key)
        return (_png_url_to_tensor(data["result_url"]),)


class PixelPandaRemoveText(_Base):
    """Remove text & watermarks (1 credit)."""

    def run(self, image, api_key=""):
        data = _call("/remove-text", {"image_base64": _tensor_to_png_b64(image)}, api_key)
        return (_png_url_to_tensor(data["result_url"]),)


class PixelPandaEditWithPrompt(_Base):
    """Text-prompt image edit via FLUX Kontext Pro (2 credits)."""

    @classmethod
    def INPUT_TYPES(cls):
        base = super().INPUT_TYPES()
        base["required"]["prompt"] = ("STRING", {"default": "", "multiline": True})
        base["required"]["strength"] = ("FLOAT", {"default": 0.75, "min": 0.0, "max": 1.0, "step": 0.05})
        return base

    def run(self, image, prompt="", strength=0.75, api_key=""):
        data = _call("/edit", {"image_base64": _tensor_to_png_b64(image),
                               "prompt": prompt, "strength": float(strength)}, api_key)
        return (_png_url_to_tensor(data["result_url"]),)


NODE_CLASS_MAPPINGS = {
    "PixelPandaRemoveBackground": PixelPandaRemoveBackground,
    "PixelPandaUpscale": PixelPandaUpscale,
    "PixelPandaEnhance": PixelPandaEnhance,
    "PixelPandaRemoveText": PixelPandaRemoveText,
    "PixelPandaEditWithPrompt": PixelPandaEditWithPrompt,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PixelPandaRemoveBackground": "PixelPanda: Remove Background",
    "PixelPandaUpscale": "PixelPanda: AI Upscale",
    "PixelPandaEnhance": "PixelPanda: AI Enhance",
    "PixelPandaRemoveText": "PixelPanda: Remove Text/Watermark",
    "PixelPandaEditWithPrompt": "PixelPanda: Edit with Prompt",
}
