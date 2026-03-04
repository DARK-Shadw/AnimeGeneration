"""Stage 5: TTS Generation — generate voice clips for all dialogue/narration.

Dual-engine dispatch:
- Characters with voice_reference_path → Pocket TTS (anime voice cloning)
- Narration + characters without voice_reference_path → Edge TTS (fast, free)
"""
import asyncio
import logging
from pathlib import Path
from app.models.character import Character
from app.services.tts import generate_tts_batch

logger = logging.getLogger(__name__)

# Narrator voice config (always Edge TTS)
NARRATOR_VOICE = {
    "voice_name": "en-US-GuyNeural",
    "rate": "-5%",
    "pitch": "-5Hz",
}


async def _generate_pocket_tts_items(items: list[dict]) -> list[dict]:
    """Generate TTS clips using Pocket TTS (sequential, CPU-bound).

    Pocket TTS is single-threaded internally so we process one at a time
    via asyncio.to_thread() to avoid blocking the event loop.
    """
    from app.services.pocket_tts_service import PocketTTSService

    results = []
    for item in items:
        try:
            result = await PocketTTSService.generate(
                text=item["text"],
                voice_ref=item["voice_ref"],
                output_path=item["output_path"],
            )
            result["shot_id"] = item.get("shot_id")
            result["word_timestamps"] = []  # Pocket TTS doesn't provide word timing
            results.append(result)
        except Exception as e:
            logger.warning(
                "Pocket TTS failed for %s: %s — falling back to Edge TTS",
                item.get("shot_id"), e,
            )
            # Fallback: use Edge TTS for this item
            fallback_result = await _edge_tts_fallback(item)
            results.append(fallback_result)

    return results


async def _edge_tts_fallback(item: dict) -> dict:
    """Generate a single clip via Edge TTS as fallback."""
    from app.services.tts import generate_tts

    # Change extension to .mp3 for Edge TTS
    output_path = item["output_path"]
    if output_path.endswith(".wav"):
        output_path = output_path[:-4] + ".mp3"

    vc = item.get("voice_config") or NARRATOR_VOICE
    result = await generate_tts(
        text=item["text"],
        output_path=output_path,
        voice_name=vc.get("voice_name", "en-US-GuyNeural"),
        rate=vc.get("rate", "+0%"),
        pitch=vc.get("pitch", "+0Hz"),
        emotion=item.get("emotion", "neutral"),
    )
    result["shot_id"] = item.get("shot_id")
    return result


async def run_tts_generation(
    storyboard: dict,
    characters: list[Character],
    project_dir: str,
    on_progress: callable = None,
    resume: bool = False,
) -> dict:
    """Generate TTS for all cuts with dialogue/narration.

    Dispatches to Pocket TTS (cloned anime voices) or Edge TTS based on
    whether the character has a voice_reference_path set.

    Returns updated storyboard with tts_path and actual_duration_sec set.
    If resume=True, skip cuts whose audio files already exist on disk.
    """
    if on_progress:
        await on_progress("Preparing voice clips...", 0)

    # Build character maps
    char_voices = {}  # name -> Edge TTS voice config
    char_voice_refs = {}  # name -> Pocket TTS voice ref (safetensors path or preset name)
    for c in characters:
        if c.voice_reference_path:
            ref = c.voice_reference_path
            # Accept both file paths (if they exist) and preset names
            if Path(ref).exists() or not ref.endswith((".safetensors", ".wav")):
                char_voice_refs[c.name] = ref
        if c.voice_config_json:
            char_voices[c.name] = c.voice_config_json

    audio_dir = Path(project_dir) / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    # Collect TTS tasks, split by engine
    edge_items = []
    pocket_items = []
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

            # Determine engine: Pocket TTS for characters with voice refs, else Edge TTS
            use_pocket = (
                not is_narration
                and speaker != "Narrator"
                and speaker in char_voice_refs
            )

            # File extension: .wav for Pocket TTS, .mp3 for Edge TTS
            ext = ".wav" if use_pocket else ".mp3"
            output_path = str(audio_dir / f"{cut_id}{ext}")

            # Resume: skip if audio file already exists (check both extensions)
            if resume:
                wav_path = str(audio_dir / f"{cut_id}.wav")
                mp3_path = str(audio_dir / f"{cut_id}.mp3")
                if Path(wav_path).exists() or Path(mp3_path).exists():
                    cut["tts_path"] = wav_path if Path(wav_path).exists() else mp3_path
                    skipped += 1
                    continue

            if use_pocket:
                pocket_items.append({
                    "shot_id": cut_id,
                    "text": dialogue["text"],
                    "output_path": output_path,
                    "voice_ref": char_voice_refs[speaker],
                    "voice_config": char_voices.get(speaker, NARRATOR_VOICE),
                    "emotion": dialogue.get("emotion", "neutral"),
                })
            else:
                voice_config = NARRATOR_VOICE if (is_narration or speaker == "Narrator") else char_voices.get(speaker, NARRATOR_VOICE)
                edge_items.append({
                    "shot_id": cut_id,
                    "text": dialogue["text"],
                    "output_path": output_path,
                    "voice_config": voice_config,
                    "emotion": dialogue.get("emotion", "neutral"),
                })

    total_items = len(edge_items) + len(pocket_items)
    if total_items == 0:
        if on_progress:
            msg = "No dialogue found" if skipped == 0 else f"All {skipped} voice clips cached"
            await on_progress(msg, 100)
        return storyboard

    if on_progress:
        skip_msg = f" ({skipped} cached)" if skipped else ""
        engine_msg = ""
        if pocket_items and edge_items:
            engine_msg = f" [{len(pocket_items)} anime + {len(edge_items)} standard]"
        elif pocket_items:
            engine_msg = f" [{len(pocket_items)} anime voices]"
        await on_progress(f"Recording {total_items} voice clips{engine_msg}{skip_msg}...", 10)

    # Generate clips — Pocket TTS (sequential) and Edge TTS (concurrent) in parallel
    pocket_results = []
    edge_results = []

    if pocket_items and edge_items:
        # Run both engines in parallel
        pocket_results, edge_results = await asyncio.gather(
            _generate_pocket_tts_items(pocket_items),
            generate_tts_batch(edge_items),
        )
    elif pocket_items:
        pocket_results = await _generate_pocket_tts_items(pocket_items)
    else:
        edge_results = await generate_tts_batch(edge_items)

    all_results = pocket_results + edge_results

    # Map results back to cuts
    result_map = {r["shot_id"]: r for r in all_results if r.get("shot_id")}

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
        pocket_count = len(pocket_results)
        edge_count = len(edge_results)
        detail = f"{len(all_results)} voice clips recorded"
        if pocket_count > 0:
            detail += f" ({pocket_count} anime, {edge_count} standard)"
        await on_progress(detail, 100)

    logger.info(
        "TTS complete: %d pocket + %d edge = %d total (%d cached)",
        len(pocket_results), len(edge_results), len(all_results), skipped,
    )
    return storyboard
