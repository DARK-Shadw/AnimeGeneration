"""Test character portrait consistency.

Generates a reference portrait for Ye Chen, then generates 3 scene images
both WITH and WITHOUT the portrait reference. Compare the results.

Cost: ~0.05 pollen (1 portrait + 6 scene images)
"""
import asyncio
import json
import time
from pathlib import Path

import sys
sys.path.insert(0, ".")

from app.services.pollinations import generate_image, upload_media
from app.utils.prompt_builder import build_image_prompt, MANHWA_STYLE_PREFIX

OUTPUT_DIR = Path("test_portrait_output")

# Ye Chen's visual prompt (used for portrait + identity anchor)
YE_CHEN_VISUAL = (
    "young adult male, jet black short messy hair with side-swept bangs, "
    "deep amber eyes, fair skin, athletic build, "
    "wearing white inner sect disciple robes with silver trim, "
    "determined intense expression"
)

CHARACTERS = {"Ye Chen": YE_CHEN_VISUAL}

# 3 different cuts with Ye Chen in different compositions
TEST_CUTS = [
    {
        "label": "C01_back_view",
        "cut_id": "C01",
        "shot_type": "medium_close_up",
        "characters_present": ["Ye Chen"],
        "focal_character": "Ye Chen",
        "image_prompt": (
            "Medium close-up from behind a young man with short, messy jet black hair, "
            "dressed in white inner sect disciple robes with silver trim. His back is to the "
            "viewer, shoulders tensed. His fists are clenched. Soft, warm light from an unseen "
            "source illuminates dust particles in the air. The background is a blurred, grand "
            "hall with ornate pillars."
        ),
        "effects": [],
    },
    {
        "label": "C02_face_reveal",
        "cut_id": "C02",
        "shot_type": "medium",
        "characters_present": ["Ye Chen"],
        "focal_character": "Ye Chen",
        "image_prompt": (
            "Medium shot of a young man with jet black short messy hair and side-swept bangs, "
            "deep amber eyes, and fair skin, dressed in white inner sect disciple robes with "
            "silver trim. His expression is determined and intense, jaw set. His fists are "
            "clenched. He stands in the center of a grand, blurred hall. Warm, soft light "
            "illuminates his face from the front-left."
        ),
        "effects": [],
    },
    {
        "label": "C06_closeup_sweat",
        "cut_id": "C06",
        "shot_type": "close_up",
        "characters_present": ["Ye Chen"],
        "focal_character": "Ye Chen",
        "image_prompt": (
            "Close-up of a young man with jet black short messy hair and side-swept bangs. "
            "Cold sweat drips down his fair-skinned temple. His deep amber eyes are focused "
            "and unyielding, despite the visible strain. His expression is determined. Harsh, "
            "dramatic lighting from above casts a shadow over part of his face, emphasizing "
            "the sweat. The background is blurred into a dark, indistinct mass."
        ),
        "effects": [],
    },
]

# Models: grok-imagine (no vision), klein (has vision for portrait ref)
MODEL_NO_REF = "grok-imagine"   # $0.0025 — no portrait reference
MODEL_WITH_REF = "klein"         # $0.008  — vision-capable, accepts portrait


async def generate_portrait() -> tuple[str, str]:
    """Generate Ye Chen's reference portrait and upload it."""
    portrait_path = str(OUTPUT_DIR / "ye_chen_portrait.png")

    if Path(portrait_path).exists():
        print("  Portrait CACHED, uploading...")
        url = await upload_media(portrait_path)
        return portrait_path, url

    prompt = (
        f"{MANHWA_STYLE_PREFIX}, character portrait sheet, front-facing bust shot, "
        f"{YE_CHEN_VISUAL}, clean white background, reference sheet style, "
        f"sharp details, no background elements, studio lighting, "
        f"high detail face and eyes, character design reference"
    )

    print(f"  Generating portrait ({MODEL_NO_REF})...")
    t0 = time.time()
    await generate_image(
        prompt=prompt,
        output_path=portrait_path,
        model=MODEL_NO_REF,  # Use grok-imagine since imagen-4 is down
        width=768,
        height=1024,
    )
    elapsed = time.time() - t0
    print(f"  OK - portrait saved ({elapsed:.1f}s)")

    print("  Uploading to media.pollinations.ai...")
    url = await upload_media(portrait_path)
    print(f"  URL: {url[:60]}...")

    return portrait_path, url


async def generate_scene(cut: dict, suffix: str, model: str, ref_url: str = None):
    """Generate a scene image for a cut."""
    label = cut["label"]
    output_path = str(OUTPUT_DIR / f"{label}_{suffix}.png")

    if Path(output_path).exists():
        print(f"    CACHED: {output_path}")
        return

    prompt = build_image_prompt(cut, CHARACTERS)

    t0 = time.time()
    await generate_image(
        prompt=prompt,
        output_path=output_path,
        model=model,
        width=1024,
        height=768,
        reference_image_url=ref_url,
    )
    elapsed = time.time() - t0
    print(f"    OK - {label}_{suffix} ({elapsed:.1f}s)")


async def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("CHARACTER PORTRAIT CONSISTENCY TEST")
    print("=" * 70)

    # Step 1: Generate portrait
    print("\n--- STEP 1: Generate Reference Portrait ---")
    portrait_path, portrait_url = await generate_portrait()

    # Step 2: Generate scenes WITHOUT portrait reference
    print(f"\n--- STEP 2: Scenes WITHOUT portrait ref ({MODEL_NO_REF}) ---")
    for cut in TEST_CUTS:
        print(f"  {cut['label']}:")
        await generate_scene(cut, "no_ref", MODEL_NO_REF)
        await asyncio.sleep(6)  # rate limit

    # Step 3: Generate scenes WITH portrait reference
    print(f"\n--- STEP 3: Scenes WITH portrait ref ({MODEL_WITH_REF}) ---")
    for cut in TEST_CUTS:
        print(f"  {cut['label']}:")
        await generate_scene(cut, "with_ref", MODEL_WITH_REF, ref_url=portrait_url)
        await asyncio.sleep(6)  # rate limit

    # Summary
    print(f"\n{'=' * 70}")
    print("RESULTS")
    print(f"{'=' * 70}")
    print(f"\n  Portrait:   {portrait_path}")
    print(f"\n  Compare these side by side:")
    print(f"  {'File':<45} {'Model':<15} {'Reference'}")
    print(f"  {'-'*75}")
    for cut in TEST_CUTS:
        label = cut["label"]
        print(f"  {label}_no_ref.png{' '*(35-len(label))} {MODEL_NO_REF:<15} None")
        print(f"  {label}_with_ref.png{' '*(33-len(label))} {MODEL_WITH_REF:<15} Portrait")

    cost = 0.0025 + (3 * 0.0025) + (3 * 0.008)  # portrait + 3 no_ref + 3 with_ref
    print(f"\n  Total cost: ~{cost:.4f} pollen")
    print(f"\n  Open {OUTPUT_DIR.resolve()} to compare!")
    print(f"  Look for: same hair style, same eye color, same clothing details")
    print(f"  across all 3 compositions for each method.")


if __name__ == "__main__":
    asyncio.run(main())
