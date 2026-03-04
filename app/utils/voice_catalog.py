"""Voice catalog — match characters to cloned anime voices.

Loads voices from multiple catalogs (Genshin Impact, AnimeVox, etc.).

Rule-based matching:
1. Gender (hard filter)
2. Age category (exact > adjacent > any)
3. Vocal traits overlap scoring
4. Duplicate avoidance per project
"""
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

CATALOG_PATHS = [
    Path("data/genshin_voice_catalog.json"),
    Path("data/animevox_catalog.json"),
]

# Age adjacency — allowed fallback pairs
AGE_ADJACENT = {
    "child": {"teen"},
    "teen": {"child", "young_adult"},
    "young_adult": {"teen", "adult"},
    "adult": {"young_adult", "elder"},
    "elder": {"adult"},
}

# Track assigned voices to avoid duplicates within a project
_assigned_voices: dict[int, set[str]] = {}


def _load_catalog() -> list[dict]:
    """Load voice catalogs from disk. Merges all available catalogs."""
    combined = []
    seen_ids = set()
    for path in CATALOG_PATHS:
        if not path.exists():
            continue
        with open(path) as f:
            entries = json.load(f)
        for entry in entries:
            eid = entry.get("id", "")
            if eid not in seen_ids:
                combined.append(entry)
                seen_ids.add(eid)
    if not combined:
        logger.info("No voice catalogs found — voice cloning not set up")
    else:
        logger.info("Loaded %d voices from %d catalog(s)", len(combined),
                     sum(1 for p in CATALOG_PATHS if p.exists()))
    return combined


def _trait_overlap_score(character_hints: list[str], voice_traits: list[str]) -> int:
    """Score how well character personality hints match voice traits.

    Uses both exact matches and semantic similarity via a synonym map.
    """
    if not character_hints or not voice_traits:
        return 0

    # Semantic groupings — traits in the same group are "close"
    TRAIT_GROUPS = {
        "cold": {"cold", "cool", "reserved", "icy", "distant", "stoic"},
        "intense": {"intense", "passionate", "fierce", "burning", "driven"},
        "calm": {"calm", "serene", "tranquil", "composed", "peaceful", "ethereal"},
        "angry": {"angry", "aggressive", "furious", "hostile", "menacing"},
        "cheerful": {"cheerful", "happy", "bubbly", "energetic", "playful", "carefree"},
        "determined": {"determined", "resolute", "earnest", "serious", "focused"},
        "gentle": {"gentle", "soft", "kind", "warm", "caring", "tender"},
        "confident": {"confident", "commanding", "authoritative", "proud", "heroic"},
        "brooding": {"brooding", "melancholic", "dark", "mysterious", "sad"},
        "shy": {"shy", "quiet", "timid", "nervous", "reserved"},
        "calculating": {"calculating", "cunning", "manipulative", "clever", "smart"},
        "brash": {"brash", "loud", "bold", "reckless", "impulsive"},
        "dramatic": {"dramatic", "theatrical", "flamboyant"},
        "innocent": {"innocent", "naive", "pure", "cute"},
        "witty": {"witty", "sarcastic", "laid-back", "quirky"},
    }

    # Build reverse map: trait -> group name
    trait_to_group = {}
    for group_name, members in TRAIT_GROUPS.items():
        for member in members:
            trait_to_group[member] = group_name

    score = 0
    char_lower = [h.lower() for h in character_hints]
    voice_lower = [t.lower() for t in voice_traits]

    for ch in char_lower:
        for vt in voice_lower:
            if ch == vt:
                score += 3  # exact match
            elif trait_to_group.get(ch) == trait_to_group.get(vt) and trait_to_group.get(ch):
                score += 1  # same semantic group

    return score


def match_voice(
    project_id: int,
    gender: str,
    age_category: str,
    role: str,
    personality_hints: list[str] | None = None,
) -> dict | None:
    """Match a character to the best AnimeVox voice.

    Args:
        project_id: Project ID for duplicate avoidance.
        gender: Character gender ("male" or "female").
        age_category: Character age ("child", "teen", "young_adult", "adult", "elder").
        role: Character role ("protagonist", "antagonist", "supporting").
        personality_hints: List of personality traits from character extraction.

    Returns:
        Catalog entry dict if matched, None if no match found.
    """
    catalog = _load_catalog()
    if not catalog:
        return None

    if project_id not in _assigned_voices:
        _assigned_voices[project_id] = set()

    personality_hints = personality_hints or []
    gender = (gender or "male").lower()
    age_category = (age_category or "young_adult").lower()

    # Step 1: Filter by gender (hard requirement) + must have a usable voice
    candidates = [
        e for e in catalog
        if e.get("gender", "").lower() == gender
        and (e.get("voice_state_path") or e.get("preset_voice"))
    ]

    if not candidates:
        logger.warning("No %s voices available in catalog", gender)
        return None

    # Step 2: Remove already-assigned voices
    available = [
        e for e in candidates
        if e["id"] not in _assigned_voices[project_id]
    ]

    if not available:
        logger.warning("All %s voices already assigned for project %d", gender, project_id)
        return None

    # Step 3: Score each candidate
    scored = []
    for entry in available:
        score = 0

        # Age category scoring
        entry_age = entry.get("age_category", "young_adult").lower()
        if entry_age == age_category:
            score += 10  # exact match
        elif age_category in AGE_ADJACENT and entry_age in AGE_ADJACENT[age_category]:
            score += 5  # adjacent match
        else:
            score += 1  # distant match

        # Vocal traits overlap
        traits_score = _trait_overlap_score(personality_hints, entry.get("vocal_traits", []))
        score += traits_score

        # Slight bonus for characters with more clips (better reference quality)
        clip_count = entry.get("clip_count", 0)
        if clip_count >= 500:
            score += 2
        elif clip_count >= 200:
            score += 1

        scored.append((score, entry))

    # Sort by score descending, then by clip count as tiebreaker
    scored.sort(key=lambda x: (x[0], x[1].get("clip_count", 0)), reverse=True)

    best_score, best_entry = scored[0]
    logger.info(
        "Voice match: %s → %s (%s) score=%d",
        f"{gender}/{age_category}", best_entry["display_name"],
        best_entry["source_anime"], best_score,
    )

    # Mark as assigned
    _assigned_voices[project_id].add(best_entry["id"])

    return best_entry


def clear_project_voices(project_id: int):
    """Clear assigned voices for a project (on regeneration)."""
    _assigned_voices.pop(project_id, None)


def get_catalog() -> list[dict]:
    """Get the full voice catalog."""
    return _load_catalog()


def is_available() -> bool:
    """Check if any voice catalog is set up."""
    return any(p.exists() for p in CATALOG_PATHS)
