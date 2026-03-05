"""Stage 3: Scene Parsing — convert chapter text to e-konte storyboard JSON."""
import re
from app.models.chapter import Chapter
from app.models.character import Character
from app.services.llm import call_gemini_json
from app.templates.storyboard_prompt import (
    STORYBOARD_SYSTEM,
    STORYBOARD_PROMPT,
    format_characters_block,
)


def _estimate_duration(dialogue: dict | None, action: str | None) -> float:
    """Estimate cut duration based on content."""
    if dialogue:
        text = dialogue.get("text") or ""
        if not text:
            return 2.0
        if dialogue.get("is_narration") or dialogue.get("is_inner_thought"):
            dur = len(text) / 12 + 0.5
        else:
            dur = len(text) / 15 + 0.5
        return max(0.5, min(dur, 12.0))
    if action:
        return max(2.0, min(len(action) / 20, 5.0))
    return 2.0


def _normalize_cuts(storyboard: dict) -> dict:
    """Normalize storyboard to use 'cuts' consistently.

    The new e-konte format uses 'cuts', but the old format used 'shots'.
    This function ensures we always have a 'cuts' key on each scene,
    while keeping 'shots' as an alias for backward compatibility.
    """
    for scene in storyboard.get("scenes", []):
        # If scene has 'shots' but not 'cuts', rename
        if "shots" in scene and "cuts" not in scene:
            scene["cuts"] = scene.pop("shots")
        # If scene has 'cuts', also set 'shots' alias for backward compat
        if "cuts" in scene:
            scene["shots"] = scene["cuts"]
        # Handle cut_id vs shot_id
        for cut in scene.get("cuts", []):
            if "shot_id" in cut and "cut_id" not in cut:
                cut["cut_id"] = cut["shot_id"]
            elif "cut_id" in cut and "shot_id" not in cut:
                cut["shot_id"] = cut["cut_id"]
    return storyboard


def _validate_storyboard(storyboard: dict, character_names: set[str]) -> dict:
    """Post-process storyboard: fix IDs, validate characters, recalc durations."""
    cut_counter = 0

    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            cut_counter += 1
            cut_id = f"C{cut_counter:02d}"
            cut["cut_id"] = cut_id
            cut["shot_id"] = cut_id  # Backward compat alias

            # Coerce characters_present to list
            chars_present = cut.get("characters_present", [])
            if isinstance(chars_present, str):
                chars_present = [chars_present]
            valid_chars = [c for c in chars_present if c in character_names]
            cut["characters_present"] = valid_chars

            if cut.get("focal_character") and cut["focal_character"] not in character_names:
                cut["focal_character"] = valid_chars[0] if valid_chars else None

            # Enforce: on-screen speaker should be focal_character
            dialogue = cut.get("dialogue")
            if dialogue and dialogue.get("text"):
                speaker = dialogue.get("speaker", "")
                is_offscreen = dialogue.get("is_offscreen", False)
                is_narration = dialogue.get("is_narration", False)
                is_thought = dialogue.get("is_inner_thought", False)

                if (speaker != "Narrator"
                    and speaker in character_names
                    and not is_offscreen
                    and not is_narration
                    and not is_thought):
                    # Speaker is on-screen → must be in characters_present and focal
                    if speaker not in valid_chars:
                        valid_chars.append(speaker)
                        cut["characters_present"] = valid_chars
                    if not cut.get("focal_character") or cut["focal_character"] != speaker:
                        cut["focal_character"] = speaker

            # Coerce dialogue: if string, wrap as narration
            dialogue = cut.get("dialogue")
            if isinstance(dialogue, str):
                cut["dialogue"] = {
                    "text": dialogue,
                    "speaker": "Narrator",
                    "is_narration": True,
                }

            # Coerce duration_sec to float
            try:
                cut["duration_sec"] = float(cut.get("duration_sec", 0))
            except (TypeError, ValueError):
                cut["duration_sec"] = 0

            # Recalculate duration
            cut["duration_sec"] = _estimate_duration(
                cut.get("dialogue"), cut.get("action_description")
            )

            # Ensure effects is a list
            if not isinstance(cut.get("effects"), list):
                cut["effects"] = []

            # Default camera movement
            if not cut.get("camera_movement"):
                cut["camera_movement"] = "FIX"

            # Ensure video_prompt exists (backfill from action + camera if missing)
            if not cut.get("video_prompt"):
                parts = []
                if cut.get("action_description"):
                    parts.append(cut["action_description"])
                camera = cut.get("camera_movement", "FIX")
                if camera != "FIX":
                    parts.append(f"camera: {camera}")
                cut["video_prompt"] = ", ".join(parts) if parts else "subtle idle animation, atmospheric motion"

            # Ensure transition_out exists
            if not cut.get("transition_out"):
                cut["transition_out"] = "cut"

            # Ensure emotional_beat exists
            if not cut.get("emotional_beat"):
                cut["emotional_beat"] = "setup"

    # Narration backfill: ensure every cut has dialogue
    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            dialogue = cut.get("dialogue")
            has_text = dialogue and dialogue.get("text")
            if not has_text:
                action = cut.get("action_description", "")
                if action:
                    cut["dialogue"] = {
                        "speaker": "Narrator",
                        "text": action,
                        "is_narration": True,
                        "emotion": "neutral",
                        "delivery": "normal",
                    }

    return storyboard


def _enforce_cut_limit(storyboard: dict, max_cuts: int = 12) -> dict:
    """If total cut count exceeds max_cuts, keep the highest-scoring cuts."""
    all_cuts = []
    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            # Score: dialogue=3, establishing=2, narration=1, reaction/empty=0
            # Bonus for climax/tension_peak emotional beats
            score = 0
            dialogue = cut.get("dialogue")
            if dialogue and dialogue.get("text"):
                if dialogue.get("is_narration"):
                    score = 1
                else:
                    score = 3
            if cut.get("shot_type") == "establishing":
                score = max(score, 2)
            # Emotional beat bonus
            beat = cut.get("emotional_beat", "")
            if beat in ("climax", "tension_peak"):
                score += 2
            elif beat in ("rising_tension", "resolution"):
                score += 1
            all_cuts.append((scene["scene_id"], cut, score))

    total = len(all_cuts)
    if total <= max_cuts:
        return storyboard

    # Sort by score descending, keep top max_cuts, then restore original order
    indexed = [(i, sid, cut, score) for i, (sid, cut, score) in enumerate(all_cuts)]
    indexed.sort(key=lambda x: x[3], reverse=True)
    kept = sorted(indexed[:max_cuts], key=lambda x: x[0])  # restore order

    # Rebuild scenes with only kept cuts
    kept_by_scene: dict[str, list] = {}
    for _, sid, cut, _ in kept:
        kept_by_scene.setdefault(sid, []).append(cut)

    new_scenes = []
    for scene in storyboard.get("scenes", []):
        sid = scene["scene_id"]
        if sid in kept_by_scene:
            scene["cuts"] = kept_by_scene[sid]
            scene["shots"] = scene["cuts"]  # Backward compat
            new_scenes.append(scene)

    storyboard["scenes"] = new_scenes

    # Re-number cut IDs
    counter = 0
    for scene in storyboard["scenes"]:
        for cut in scene.get("cuts", scene.get("shots", [])):
            counter += 1
            cut["cut_id"] = f"C{counter:02d}"
            cut["shot_id"] = f"C{counter:02d}"

    return storyboard


async def run_scene_parse(
    chapters: list[Chapter],
    characters: list[Character],
    on_progress: callable = None,
) -> dict:
    """Parse chapter text into an e-konte storyboard JSON using Gemini."""
    if on_progress:
        await on_progress("AI Director is composing the e-konte...", 0)

    # Prepare character data
    char_data = [
        {"name": c.name, "role": c.role, "visual_prompt": c.visual_prompt}
        for c in characters
    ]
    char_names = {c.name for c in characters}
    characters_block = format_characters_block(char_data)

    # Combine chapter text (limit to ~15k chars for Gemini)
    combined_text = "\n\n".join(ch.source_text for ch in chapters)
    if len(combined_text) > 15000:
        combined_text = combined_text[:15000] + "\n\n[Text truncated for processing]"

    prompt = STORYBOARD_PROMPT.format(
        characters_block=characters_block,
        chapter_text=combined_text,
    )

    if on_progress:
        await on_progress("Composing storyboard...", 20)

    storyboard = await call_gemini_json(prompt, system_instruction=STORYBOARD_SYSTEM, max_tokens=32768)

    # Gemini may return the scenes array directly instead of {"scenes": [...]}
    if not isinstance(storyboard, dict) or "scenes" not in storyboard:
        if isinstance(storyboard, list):
            storyboard = {"scenes": storyboard}
        else:
            raise ValueError("Storyboard must be a dict with 'scenes' key")

    scene_count = len(storyboard.get("scenes", []))
    raw_cuts = sum(
        len(s.get("cuts", s.get("shots", [])))
        for s in storyboard.get("scenes", [])
    )

    if on_progress:
        await on_progress(f"Validating {scene_count} scenes, {raw_cuts} cuts...", 80)

    # Normalize cuts/shots naming
    storyboard = _normalize_cuts(storyboard)

    # Post-process
    storyboard = _validate_storyboard(storyboard, char_names)
    storyboard = _enforce_cut_limit(storyboard, max_cuts=20)

    total_cuts = sum(
        len(scene.get("cuts", scene.get("shots", [])))
        for scene in storyboard.get("scenes", [])
    )
    total_duration = sum(
        cut.get("duration_sec", 2)
        for scene in storyboard.get("scenes", [])
        for cut in scene.get("cuts", scene.get("shots", []))
    )

    storyboard["metadata"] = {
        "total_shots": total_cuts,
        "total_cuts": total_cuts,
        "total_duration_estimate": round(total_duration, 1),
        "scene_count": len(storyboard.get("scenes", [])),
    }

    if on_progress:
        mins = int(total_duration // 60)
        secs = int(total_duration % 60)
        await on_progress(
            f"E-konte ready — {total_cuts} cuts, ~{mins}:{secs:02d}",
            100,
        )

    return storyboard
