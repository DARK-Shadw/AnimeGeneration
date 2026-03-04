"""Stage 4: Image Generation — bulk generate images for all storyboard cuts."""
import asyncio
from pathlib import Path
from app.models.character import Character
from app.services.image_gen import generate_image
from app.utils.prompt_builder import build_image_prompt


async def run_image_generation(
    storyboard: dict,
    characters: list[Character],
    project_dir: str,
    on_progress: callable = None,
    resume: bool = False,
) -> dict:
    """Generate images for all cuts in the storyboard.

    Returns updated storyboard with image_path set on each cut.
    If resume=True, skip cuts whose image files already exist on disk.

    Uses Pollinations as primary provider with vision-capable models
    for characters that have portrait references (for consistency).
    """
    # Support both new "cuts" and legacy "shots" format
    all_cuts = []
    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            all_cuts.append(cut)

    total = len(all_cuts)
    if on_progress:
        await on_progress(f"Preparing {total} images...", 0)

    # Build character prompt map and portrait URL map
    char_prompts = {c.name: c.visual_prompt for c in characters if c.visual_prompt}
    char_portraits = {c.name: c.portrait_url for c in characters if c.portrait_url}

    completed = 0
    skipped = 0
    errors = []

    img_dir = Path(project_dir) / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    async def generate_one(cut: dict) -> None:
        nonlocal completed, skipped
        cut_id = cut.get("cut_id") or cut.get("shot_id", "S00")
        output_path = str(img_dir / f"{cut_id}.png")

        # Resume: skip if file already exists on disk
        if resume and Path(output_path).exists():
            cut["image_path"] = output_path
            skipped += 1
            completed += 1
            if on_progress:
                pct = int((completed / max(total, 1)) * 100)
                await on_progress(f"[{completed}/{total}] {cut_id} (cached)", pct)
            return

        # Build prompt
        prompt = build_image_prompt(cut, char_prompts)

        # Use klein-large for ALL shots to maintain consistent aesthetics.
        # Same model + same seed = uniform art style across entire episode.
        # grok-imagine only used as fallback if klein-large fails.
        provider = "pollinations"
        pollinations_model = "klein-large"
        reference_url = None
        seed = 42  # Locked seed for style consistency

        # Pass portrait reference for character shots
        focal = cut.get("focal_character")
        if focal and focal in char_portraits:
            reference_url = char_portraits[focal]
        else:
            # Wide/establishing: use any present character's portrait as ref
            for c in cut.get("characters_present", []):
                if c in char_portraits:
                    reference_url = char_portraits[c]
                    break

        try:
            await generate_image(
                prompt=prompt,
                output_path=output_path,
                provider=provider,
                seed=seed,
                pollinations_model=pollinations_model,
                reference_image_url=reference_url,
            )
            cut["image_path"] = output_path
        except Exception as e:
            # Fallback: retry with grok-imagine (no reference) if klein-large failed
            if pollinations_model == "klein-large":
                try:
                    await generate_image(
                        prompt=prompt,
                        output_path=output_path,
                        provider=provider,
                        seed=seed,
                        pollinations_model="grok-imagine",
                        reference_image_url=None,
                    )
                    cut["image_path"] = output_path
                    errors.append(f"{cut_id}: klein-large failed, used grok-imagine fallback")
                except Exception as e2:
                    errors.append(f"{cut_id}: {e} | fallback also failed: {e2}")
                    cut["image_path"] = None
            else:
                errors.append(f"{cut_id}: {e}")
                cut["image_path"] = None

        completed += 1
        if on_progress:
            pct = int((completed / max(total, 1)) * 100)
            prompt_preview = prompt[:40].rstrip() + "..." if len(prompt) > 40 else prompt
            await on_progress(f"[{completed}/{total}] {prompt_preview}", pct)

    # Run with concurrency limit (semaphores are in the image_gen service)
    await asyncio.gather(*[generate_one(cut) for cut in all_cuts])

    if on_progress:
        err_suffix = f" ({len(errors)} errors)" if errors else ""
        skip_suffix = f" ({skipped} cached)" if skipped else ""
        await on_progress(f"{total} images generated{skip_suffix}{err_suffix}", 100)

    storyboard["_image_errors"] = errors
    return storyboard
