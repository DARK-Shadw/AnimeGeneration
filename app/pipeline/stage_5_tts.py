"""Stage 5: TTS Generation — generate voice clips for all dialogue/narration."""
import asyncio
from pathlib import Path
from app.models.character import Character
from app.services.tts import generate_tts_batch

# Narrator voice config
NARRATOR_VOICE = {
    "voice_name": "en-US-GuyNeural",
    "rate": "-5%",
    "pitch": "-5Hz",
}


async def run_tts_generation(
    storyboard: dict,
    characters: list[Character],
    project_dir: str,
    on_progress: callable = None,
    resume: bool = False,
) -> dict:
    """Generate TTS for all cuts with dialogue/narration.

    Returns updated storyboard with tts_path and actual_duration_sec set.
    If resume=True, skip cuts whose audio files already exist on disk.
    """
    if on_progress:
        await on_progress("Preparing voice clips...", 0)

    # Build character voice map
    char_voices = {}
    for c in characters:
        if c.voice_config_json:
            char_voices[c.name] = c.voice_config_json

    audio_dir = Path(project_dir) / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    # Collect TTS tasks, skipping existing files on resume
    tts_items = []
    skipped = 0
    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            cut_id = cut.get("cut_id") or cut.get("shot_id")
            dialogue = cut.get("dialogue")
            if not dialogue or not dialogue.get("text"):
                # Belt-and-suspenders: create narration from action_description
                action = cut.get("action_description", "")
                if not action:
                    continue  # truly empty — skip
                dialogue = {
                    "speaker": "Narrator",
                    "text": action,
                    "is_narration": True,
                    "emotion": "neutral",
                    "delivery": "normal",
                }
                cut["dialogue"] = dialogue

            speaker = dialogue.get("speaker", "Narrator")
            is_narration = dialogue.get("is_narration", False)

            # Get voice config
            if is_narration or speaker == "Narrator":
                voice_config = NARRATOR_VOICE
            else:
                voice_config = char_voices.get(speaker, NARRATOR_VOICE)

            output_path = str(audio_dir / f"{cut_id}.mp3")

            # Resume: skip if audio file already exists
            if resume and Path(output_path).exists():
                cut["tts_path"] = output_path
                skipped += 1
                continue

            tts_items.append({
                "shot_id": cut_id,  # Keep as shot_id for batch compatibility
                "text": dialogue["text"],
                "output_path": output_path,
                "voice_config": voice_config,
                "emotion": dialogue.get("emotion", "neutral"),
            })

    if not tts_items:
        if on_progress:
            msg = "No dialogue found" if skipped == 0 else f"All {skipped} voice clips cached"
            await on_progress(msg, 100)
        return storyboard

    if on_progress:
        skip_msg = f" ({skipped} cached)" if skipped else ""
        await on_progress(f"Recording {len(tts_items)} voice clips{skip_msg}...", 10)

    # Generate all TTS clips
    results = await generate_tts_batch(tts_items)

    # Map results back to cuts
    result_map = {r["shot_id"]: r for r in results if r.get("shot_id")}

    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            cut_id = cut.get("cut_id") or cut.get("shot_id")
            if cut_id in result_map:
                r = result_map[cut_id]
                cut["tts_path"] = r["path"]
                cut["word_timestamps"] = r.get("word_timestamps", [])
                # Audio-first: actual TTS duration overrides estimate
                if r.get("duration_sec"):
                    cut["actual_duration_sec"] = r["duration_sec"]
                    cut["duration_sec"] = max(r["duration_sec"] + 0.3, cut.get("duration_sec", 2.0))

    if on_progress:
        await on_progress(f"{len(results)} voice clips recorded", 100)

    return storyboard
