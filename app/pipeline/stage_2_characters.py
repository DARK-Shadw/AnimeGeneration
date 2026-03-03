"""Stage 2: Character Extraction & Enrichment."""
import json
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.character import Character
from app.models.chapter import Chapter
from app.services.llm import call_gemini_json
from app.services.fandom import search_fandom_wiki
from app.utils.voice_mapper import assign_voice
from app.utils.prompt_builder import build_character_visual_prompt

CHARACTER_EXTRACTION_PROMPT = """You are an expert manhwa/webtoon character designer. Analyze the following novel chapter text and extract ALL named characters with COMPLETE visual designs.

CRITICAL RULES:
1. NEVER output "unknown" for ANY visual field. If the text doesn't describe a trait, INVENT a distinctive, fitting appearance based on the character's role, personality, and name origin.
2. Every character must be VISUALLY DISTINCT from all others — no two characters should share the same hair color + style combination.
3. Use SPECIFIC colors, not vague ones: "platinum silver" not "light", "deep crimson" not "red", "midnight blue" not "dark blue".
4. Clothing should be detailed: "black high-collar military coat with silver trim and crimson epaulettes" not "dark clothes".

For each character, provide:
- name: The character's primary name
- aliases: Other names/titles they go by (list)
- role: protagonist, antagonist, supporting, or minor
- gender: male, female, or unknown (guess from name/context if possible)
- age_category: child, teen, young_adult, adult, or elder
- hair_color: specific color (e.g. "jet black", "platinum silver", "deep crimson", "ash blonde")
- hair_style: specific style (e.g. "long flowing with side-swept bangs", "short spiky undercut", "waist-length straight with center part")
- eye_color: specific color (e.g. "golden amber", "deep violet", "ice blue", "emerald green")
- skin_tone: specific tone (e.g. "fair porcelain", "warm olive", "deep bronze", "pale ivory")
- height: tall, average, or short
- build: muscular, athletic, slim, average, or heavyset
- clothing: detailed outfit description with colors and accessories
- distinctive_features: scars, tattoos, accessories, jewelry, etc. (invent something unique if none mentioned)
- color_palette: 3 main colors associated with this character (e.g. ["black", "crimson", "silver"])
- personality_notes: brief personality traits relevant to voice acting

Return a JSON array of character objects. Include EVERY named character that appears, even briefly.

Chapter text:
{chapter_text}"""


CHARACTER_DEDUP_PROMPT = """Review these character visual designs and fix any that look too similar. Two characters should NEVER share the same hair color + style combination.

Current characters:
{characters_json}

Rules:
1. If two characters have similar hair (same color family AND similar style), change ONE of them to be distinct.
2. Ensure color_palette entries don't overlap too much between characters.
3. Keep changes minimal — only modify what's needed for visual distinction.
4. Return the FULL array with corrections applied.

Return a JSON array of all characters (modified where needed)."""


async def run_character_extraction(
    project_id: int,
    project_title: str,
    chapters: list[Chapter],
    db: AsyncSession,
    on_progress: callable = None,
) -> list[Character]:
    """Extract characters from chapters, enrich with wiki data, assign voices."""

    if on_progress:
        await on_progress("Analyzing chapter text for characters...", 0)

    # Check for existing characters
    existing = await db.execute(
        select(Character).where(Character.project_id == project_id)
    )
    existing_chars = {c.name.lower(): c for c in existing.scalars().all()}

    # Combine chapter texts for extraction (first 3 chapters for efficiency)
    combined_text = "\n\n---\n\n".join(
        ch.source_text[:5000] for ch in chapters[:3]
    )

    # Call Gemini for character extraction
    prompt = CHARACTER_EXTRACTION_PROMPT.format(chapter_text=combined_text[:15000])
    extracted = await call_gemini_json(prompt)

    # Gemini may return {"characters": [...]} instead of [...]
    if isinstance(extracted, dict):
        extracted = extracted.get("characters", [extracted])
    if not isinstance(extracted, list):
        extracted = [extracted]

    # Visual deduplication pass — ensure all characters look distinct
    if len(extracted) > 1:
        if on_progress:
            await on_progress("Ensuring visual distinctness...", 12)
        import json as _json
        dedup_prompt = CHARACTER_DEDUP_PROMPT.format(
            characters_json=_json.dumps(extracted, indent=2)
        )
        try:
            deduped = await call_gemini_json(dedup_prompt)
            if isinstance(deduped, dict):
                deduped = deduped.get("characters", [deduped])
            if isinstance(deduped, list) and len(deduped) == len(extracted):
                extracted = deduped
        except Exception:
            pass  # dedup is nice-to-have, not critical

    total = len(extracted)
    characters = []

    if on_progress and total:
        await on_progress(f"Discovered {total} characters", 15)

    for i, char_data in enumerate(extracted):
        name = char_data.get("name", "").strip()
        if not name or name.lower() in existing_chars:
            if name.lower() in existing_chars:
                characters.append(existing_chars[name.lower()])
            continue

        if on_progress:
            pct = int(20 + (i / max(total, 1)) * 60)
            await on_progress(f"Enriching {name} ({i+1}/{total})", pct)

        # Try fandom wiki enrichment
        wiki_data = await search_fandom_wiki(project_title, name)
        if wiki_data and wiki_data.get("description"):
            # Merge wiki appearance data (prefer wiki, more detailed)
            char_data["wiki_appearance"] = wiki_data["description"]

        # Build visual prompt
        visual_prompt = build_character_visual_prompt(char_data)

        # Assign voice
        voice_config = assign_voice(
            project_id,
            char_data.get("gender"),
            char_data.get("age_category"),
        )

        # Normalize aliases (Gemini may return a comma-separated string)
        aliases = char_data.get("aliases", [])
        if isinstance(aliases, str):
            aliases = [a.strip() for a in aliases.split(",") if a.strip()]

        # Create character record
        character = Character(
            project_id=project_id,
            name=name,
            aliases_json=aliases,
            role=char_data.get("role", "supporting"),
            gender=char_data.get("gender"),
            age_category=char_data.get("age_category"),
            visual_prompt=visual_prompt,
            voice_config_json=voice_config,
            wiki_data_json=wiki_data,
        )
        db.add(character)
        characters.append(character)

    await db.commit()
    for ch in characters:
        await db.refresh(ch)

    if on_progress:
        await on_progress(f"{len(characters)} characters ready", 100)

    return characters
