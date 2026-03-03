"""Image generation service — HuggingFace FLUX + NVIDIA NIM + Pollinations."""
import asyncio
import base64
import io
import logging
from pathlib import Path
import httpx
from PIL import Image
from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# Rate limiting semaphores
_hf_semaphore = asyncio.Semaphore(3)
_nvidia_semaphore = asyncio.Semaphore(2)


async def generate_image_hf(
    prompt: str,
    output_path: str,
    model: str = "black-forest-labs/FLUX.1-schnell",
    width: int = 1024,
    height: int = 768,
    seed: int | None = None,
) -> str:
    """Generate image via HuggingFace Inference API."""
    if not settings.hf_api_token:
        raise ValueError("HF_API_TOKEN not configured")

    url = f"https://api-inference.huggingface.co/models/{model}"
    payload: dict = {"inputs": prompt}
    if seed is not None:
        payload["parameters"] = {"seed": seed}

    async with _hf_semaphore:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {settings.hf_api_token}"},
                json=payload,
            )
            resp.raise_for_status()

            # Response is raw image bytes
            img = Image.open(io.BytesIO(resp.content))
            img = img.resize((width, height), Image.LANCZOS)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            img.save(output_path, "PNG")

    return output_path


async def generate_image_nvidia(
    prompt: str,
    output_path: str,
    model: str = "nvidia/flux.1-dev",
    width: int = 1024,
    height: int = 768,
    seed: int | None = None,
) -> str:
    """Generate image via NVIDIA NIM API."""
    if not settings.nvidia_api_key:
        raise ValueError("NVIDIA_API_KEY not configured")

    # Map model names to NVIDIA endpoints
    model_map = {
        "nvidia/flux.1-dev": "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-dev",
        "nvidia/flux.1-schnell": "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-schnell",
    }
    url = model_map.get(model, model_map["nvidia/flux.1-dev"])

    payload = {
        "prompt": prompt,
        "width": width,
        "height": height,
    }
    if seed is not None:
        payload["seed"] = seed

    async with _nvidia_semaphore:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.nvidia_api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

            # NVIDIA returns base64
            b64_image = data.get("image") or data.get("artifacts", [{}])[0].get("base64", "")
            if not b64_image:
                raise ValueError("No image in NVIDIA response")

            img_bytes = base64.b64decode(b64_image)
            img = Image.open(io.BytesIO(img_bytes))
            img = img.resize((width, height), Image.LANCZOS)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            img.save(output_path, "PNG")

    return output_path


async def generate_image_pollinations(
    prompt: str,
    output_path: str,
    model: str = "imagen-4",
    width: int = 1024,
    height: int = 768,
    seed: int | None = None,
    reference_image_url: str | None = None,
) -> str:
    """Generate image via Pollinations API."""
    from app.services.pollinations import generate_image as poll_generate
    return await poll_generate(
        prompt=prompt,
        output_path=output_path,
        model=model,
        width=width,
        height=height,
        seed=seed,
        reference_image_url=reference_image_url,
    )


def _is_blank_image(path: str, threshold: float = 5.0) -> bool:
    """Check if an image is mostly black/blank (avg brightness below threshold)."""
    try:
        img = Image.open(path).convert("RGB")
        pixels = img.getdata()
        avg = sum(sum(p) for p in pixels) / len(pixels) / 3
        if avg < threshold:
            logger.warning("Blank image detected: %s (avg brightness %.1f)", path, avg)
            return True
        return False
    except Exception:
        return False


async def generate_image(
    prompt: str,
    output_path: str,
    provider: str = "pollinations",
    seed: int | None = None,
    width: int = 1024,
    height: int = 768,
    pollinations_model: str = "imagen-4",
    reference_image_url: str | None = None,
) -> str:
    """Generate image with automatic failover and blank-image detection.

    provider: 'pollinations', 'huggingface', 'nvidia_dev', 'nvidia_schnell'
    """
    errors = []

    providers = {
        "pollinations": lambda: generate_image_pollinations(
            prompt, output_path, model=pollinations_model, seed=seed,
            width=width, height=height, reference_image_url=reference_image_url,
        ),
        "huggingface": lambda: generate_image_hf(prompt, output_path, seed=seed, width=width, height=height),
        "nvidia_dev": lambda: generate_image_nvidia(prompt, output_path, model="nvidia/flux.1-dev", seed=seed, width=width, height=height),
        "nvidia_schnell": lambda: generate_image_nvidia(prompt, output_path, model="nvidia/flux.1-schnell", seed=seed, width=width, height=height),
    }

    # Try requested provider first, then failover
    order = [provider] + [p for p in ["pollinations", "huggingface", "nvidia_schnell", "nvidia_dev"] if p != provider]

    for prov in order:
        if prov not in providers:
            continue
        try:
            result = await providers[prov]()
            # Validate: retry with next provider if image is blank/black
            if _is_blank_image(output_path):
                errors.append(f"{prov}: blank/black image")
                continue
            return result
        except Exception as e:
            errors.append(f"{prov}: {e}")

    raise RuntimeError(f"All image providers failed: {'; '.join(errors)}")
