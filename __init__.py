"""PixelPanda nodes for ComfyUI — AI image processing via the PixelPanda API.

Remove backgrounds, upscale, enhance, and strip text/watermarks from images
inside your ComfyUI workflows. https://pixelpanda.ai
"""
from .nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
