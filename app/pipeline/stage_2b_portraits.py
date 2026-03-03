"""Stage 2b: Character Portrait Generation.

Generates a high-quality reference portrait for each prominent character,
uploads to media.pollinations.ai, and stores the URL in the Character model.
These portraits are used as visual references during scene image generation
with vision-capable models (klein, gptimage) for character consistency.
"""
import asyncio
import logging
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.character import Character
from app.services.pollinations import generate_image, upload_media, VISION_MODELS
from app.utils.prompt_builder import MANHWA_STYLE_PREFIX

logger = logging.getLogger(__name__)

PORTRAIT_PROMPT_TEMPLATE = (
    "{style_prefix}, character portrait sheet, front-facing bust shot, "
    "{visual_prompt}, clean white background, reference sheet style, "
    "sharp details, no background elements, studio lighting, "
    "high detail face and eyes, character design reference"
)

# Only generate portraits for prominent roles
PROMINENT_ROLES = {"protagonist", "antagonist", "supporting"}

# Use klein-large for portraits — scene images also use klein-large with this
# portrait as reference. Same model = same style space = consistent characters.
PORTRAIT_MODEL = "klein-large"
PORTRAIT_SEED = 42


async def run_portrait_generation(
    project_id: int,
    characters: list[Character],
    project_dir: str,
    db: AsyncSession,
    on_progress: callable = None,
) -> list[Character]:
    """Generate reference portraits for prominent characters.

    Skips characters that already have a portrait_url.
    Returns the updated character list.
    """
    # Filter to prominent characters without portraits
    targets = [
        c for c in characters
        if c.role in PROMINENT_ROLES
        and c.visual_prompt
        and not c.portrait_url
    ]

    if not targets:
        if on_progress:
            await on_progress("All characters already have portraits", 100)
        return characters

    total = len(targets)
    if on_progress:
        await on_progress(f"Generating {total} character portraits...", 0)

    portrait_dir = Path(project_dir) / "portraits"
    portrait_dir.mkdir(parents=True, exist_ok=True)

    completed = 0

    for char in targets:
        if on_progress:
            pct = int((completed / max(total, 1)) * 90)
            await on_progress(f"[{completed + 1}/{total}] Painting {char.name}...", pct)

        portrait_path = str(portrait_dir / f"{char.name.replace(' ', '_')}_portrait.png")

        try:
            # Generate portrait image
            prompt = PORTRAIT_PROMPT_TEMPLATE.format(
                style_prefix=MANHWA_STYLE_PREFIX,
                visual_prompt=char.visual_prompt,
            )

            await generate_image(
                prompt=prompt,
                output_path=portrait_path,
                model=PORTRAIT_MODEL,
                width=768,
                height=1024,  # Portrait orientation
                seed=PORTRAIT_SEED,
            )

            # Upload to media.pollinations.ai for permanent URL
            portrait_url = await upload_media(portrait_path)
            char.portrait_url = portrait_url
            char.reference_image_path = portrait_path

            logger.info("Portrait generated for %s: %s", char.name, portrait_url)

        except Exception as e:
            logger.warning("Portrait generation failed for %s: %s", char.name, e)
            # Non-fatal — character just won't have a portrait reference

        completed += 1

    # Persist portrait URLs to database
    try:
        await db.commit()
        for char in characters:
            await db.refresh(char)
    except Exception as e:
        logger.warning("Failed to persist portrait URLs: %s", e)

    if on_progress:
        success_count = sum(1 for c in targets if c.portrait_url)
        await on_progress(f"{success_count}/{total} portraits generated", 100)

    return characters
