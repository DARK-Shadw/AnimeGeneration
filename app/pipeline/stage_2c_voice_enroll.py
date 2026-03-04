"""Stage 2c: Voice Enrollment — assign AnimeVox voices to prominent characters.

Runs after Stage 2b (portraits), before Stage 3 (scene parse).
Matches each protagonist/antagonist/supporting character to an AnimeVox voice
based on gender, age, and personality traits, then stores the voice state path
for Pocket TTS to use during TTS generation.

Gracefully degrades: if AnimeVox is not set up, all characters fall back to Edge TTS.
"""
import logging
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.character import Character
from app.utils.voice_catalog import match_voice, is_available

logger = logging.getLogger(__name__)

PROMINENT_ROLES = {"protagonist", "antagonist", "supporting"}


async def run_voice_enrollment(
    project_id: int,
    characters: list[Character],
    project_dir: str,
    db: AsyncSession,
    on_progress: callable = None,
) -> list[Character]:
    """Enroll voices for prominent characters using AnimeVox catalog.

    For each protagonist/antagonist/supporting without a voice_reference_path:
    1. Load voice catalog
    2. Match character to best AnimeVox voice (gender + age + traits)
    3. Store voice state path in character model
    4. Persist to DB

    Returns the updated character list.
    """
    if not is_available():
        if on_progress:
            await on_progress("AnimeVox not set up — using Edge TTS for all characters", 100)
        logger.info("Voice enrollment skipped: AnimeVox catalog not found")
        return characters

    # Filter to prominent characters that need voice enrollment
    targets = [
        c for c in characters
        if c.role in PROMINENT_ROLES
        and not c.voice_reference_path  # don't re-enroll
    ]

    if not targets:
        if on_progress:
            await on_progress("All characters already have voices assigned", 100)
        return characters

    total = len(targets)
    if on_progress:
        await on_progress(f"Matching voices for {total} characters...", 0)

    enrolled = 0
    for i, char in enumerate(targets):
        if on_progress:
            pct = int((i / max(total, 1)) * 90)
            await on_progress(f"[{i+1}/{total}] Matching voice for {char.name}...", pct)

        # Extract personality hints from visual_prompt or wiki data
        personality_hints = _extract_personality_hints(char)

        match = match_voice(
            project_id=project_id,
            gender=char.gender or "male",
            age_category=char.age_category or "young_adult",
            role=char.role,
            personality_hints=personality_hints,
        )

        # Determine voice reference: .safetensors path or preset name
        voice_ref = None
        if match:
            if match.get("voice_state_path") and Path(match["voice_state_path"]).exists():
                voice_ref = match["voice_state_path"]
            elif match.get("preset_voice"):
                voice_ref = match["preset_voice"]

        if match and voice_ref:
            char.voice_reference_path = voice_ref
            char.voice_source_json = {
                "source": "animevox",
                "character": match["display_name"],
                "anime": match["source_anime"],
                "voice_id": match["id"],
                "type": "cloned" if voice_ref.endswith(".safetensors") else "preset",
            }
            enrolled += 1
            logger.info(
                "Voice enrolled: %s → %s (%s)",
                char.name, match["display_name"], match["source_anime"],
            )
        else:
            logger.info(
                "No voice match for %s (%s/%s) — will use Edge TTS",
                char.name, char.gender, char.age_category,
            )

    # Persist to database
    if enrolled > 0:
        try:
            await db.commit()
            for char in characters:
                await db.refresh(char)
        except Exception as e:
            logger.warning("Failed to persist voice enrollment: %s", e)

    if on_progress:
        await on_progress(
            f"{enrolled}/{total} characters matched to anime voices", 100
        )

    logger.info(
        "Voice enrollment complete: %d/%d characters enrolled", enrolled, total
    )
    return characters


def _extract_personality_hints(char: Character) -> list[str]:
    """Extract personality keywords from character data for voice matching."""
    hints = []

    # From wiki data
    wiki = char.wiki_data_json or {}
    if isinstance(wiki, dict):
        personality = wiki.get("personality", "")
        if personality:
            # Extract adjectives from personality description
            for word in personality.lower().split():
                word = word.strip(".,;:!?()[]")
                if len(word) > 3:  # skip short words
                    hints.append(word)

    # From role — add implied traits
    role_hints = {
        "protagonist": ["determined", "heroic"],
        "antagonist": ["cold", "menacing", "calculating"],
        "supporting": ["warm", "loyal"],
    }
    hints.extend(role_hints.get(char.role, []))

    return hints[:10]  # cap to avoid noise
