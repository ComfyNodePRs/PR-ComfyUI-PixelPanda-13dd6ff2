# ComfyUI-PixelPanda

PixelPanda AI image tools as ComfyUI nodes — remove backgrounds, upscale, enhance, strip text/watermarks, and prompt-edit images inside your workflows. Cloud-processed via the [PixelPanda API](https://pixelpanda.ai/api), so no extra models or VRAM.

## Nodes (`image/PixelPanda`)
| Node | Credits |
|---|---|
| PixelPanda: Remove Background | 1 |
| PixelPanda: AI Upscale (2x / 4x / 8x) | 1 / 1 / 2 |
| PixelPanda: AI Enhance | 1 |
| PixelPanda: Remove Text/Watermark | 1 |
| PixelPanda: Edit with Prompt (FLUX Kontext Pro) | 2 |

## Install
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/RyanKramer/ComfyUI-PixelPanda
```
or via ComfyUI-Manager → search "PixelPanda". No extra requirements (uses torch/numpy/Pillow already in ComfyUI).

## API key
Get one at https://pixelpanda.ai/profile. Either paste it into the node's `api_key` field or export `PIXELPANDA_API_KEY` before launching ComfyUI. 1 credit per image; credits never expire; a $1.99 starter pack needs no subscription.

## Typical POD workflow
Generate art → **PixelPanda: AI Upscale 4x** → **PixelPanda: Remove Background** → Save Image → upload to your print-on-demand store.
