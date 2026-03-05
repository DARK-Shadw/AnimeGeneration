"""Map characters to Edge TTS voices based on gender and age."""

# Voice pools organized by (gender, age_category)
VOICE_POOLS: dict[tuple[str, str], list[dict]] = {
    ("male", "child"): [
        {"name": "en-US-AndrewMultilingualNeural", "rate": "+10%", "pitch": "+15Hz"},
    ],
    ("male", "teen"): [
        {"name": "en-US-AndrewMultilingualNeural", "rate": "+5%", "pitch": "+5Hz"},
        {"name": "en-US-BrianMultilingualNeural", "rate": "+5%", "pitch": "+5Hz"},
    ],
    ("male", "young_adult"): [
        {"name": "en-US-AndrewMultilingualNeural", "rate": "+0%", "pitch": "+0Hz"},
        {"name": "en-US-BrianMultilingualNeural", "rate": "+0%", "pitch": "+0Hz"},
        {"name": "en-US-GuyNeural", "rate": "+0%", "pitch": "+0Hz"},
    ],
    ("male", "adult"): [
        {"name": "en-US-GuyNeural", "rate": "+0%", "pitch": "+0Hz"},
        {"name": "en-US-ChristopherNeural", "rate": "+0%", "pitch": "+0Hz"},
        {"name": "en-US-EricNeural", "rate": "+0%", "pitch": "+0Hz"},
    ],
    ("male", "elder"): [
        {"name": "en-US-RogerNeural", "rate": "-5%", "pitch": "-10Hz"},
        {"name": "en-US-SteffanNeural", "rate": "-5%", "pitch": "-10Hz"},
    ],
    ("female", "child"): [
        {"name": "en-US-AnaNeural", "rate": "+5%", "pitch": "+5Hz"},
    ],
    ("female", "teen"): [
        {"name": "en-US-JennyNeural", "rate": "+5%", "pitch": "+5Hz"},
        {"name": "en-US-AriaNeural", "rate": "+5%", "pitch": "+5Hz"},
    ],
    ("female", "young_adult"): [
        {"name": "en-US-JennyNeural", "rate": "+0%", "pitch": "+0Hz"},
        {"name": "en-US-AriaNeural", "rate": "+0%", "pitch": "+0Hz"},
        {"name": "en-US-EmmaNeural", "rate": "+0%", "pitch": "+0Hz"},
    ],
    ("female", "adult"): [
        {"name": "en-US-AriaNeural", "rate": "+0%", "pitch": "+0Hz"},
        {"name": "en-US-EmmaMultilingualNeural", "rate": "+0%", "pitch": "+0Hz"},
        {"name": "en-US-MichelleNeural", "rate": "+0%", "pitch": "+0Hz"},
    ],
    ("female", "elder"): [
        {"name": "en-US-MichelleNeural", "rate": "-5%", "pitch": "-10Hz"},
    ],
}

# Track assigned voices to avoid duplicates within a project
_assigned: dict[int, set[str]] = {}  # project_id -> set of voice keys


def assign_voice(
    project_id: int,
    gender: str | None,
    age_category: str | None,
    is_narrator: bool = False,
) -> dict:
    """Assign a unique voice config for a character."""
    if is_narrator:
        return {
            "voice_name": "en-US-GuyNeural",
            "rate": "-5%",
            "pitch": "-5Hz",
            "style": "narration-professional",
        }

    gender = gender or "male"
    age = age_category or "young_adult"
    pool = VOICE_POOLS.get((gender, age), VOICE_POOLS.get((gender, "young_adult"), []))

    if project_id not in _assigned:
        _assigned[project_id] = set()

    # Find unassigned voice
    for voice in pool:
        key = f"{voice['name']}_{voice['rate']}_{voice['pitch']}"
        if key not in _assigned[project_id]:
            _assigned[project_id].add(key)
            return {
                "voice_name": voice["name"],
                "rate": voice["rate"],
                "pitch": voice["pitch"],
                "style": "default",
            }

    # Pool exhausted — create pitch-shifted variant
    base = pool[0] if pool else {"name": "en-US-GuyNeural", "rate": "+0%", "pitch": "+0Hz"}
    shift = len(_assigned[project_id]) * 3
    variant = {
        "voice_name": base["name"],
        "rate": base["rate"],
        "pitch": f"+{shift}Hz",
        "style": "default",
    }
    key = f"{variant['voice_name']}_{variant['rate']}_{variant['pitch']}"
    _assigned[project_id].add(key)
    return variant


def clear_project_voices(project_id: int):
    """Clear assigned voices for a project (on regeneration)."""
    _assigned.pop(project_id, None)
