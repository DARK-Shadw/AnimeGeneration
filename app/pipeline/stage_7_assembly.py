"""Stage 7: Video Assembly — concat clips, scene-aware transitions, subtitles, BGM."""
import logging
import os
from pathlib import Path
from app.services.ffmpeg import concat_clips, add_subtitles, mix_background_music, get_duration

logger = logging.getLogger(__name__)

# Map storyboard mood keywords to BGM filenames
BGM_MOOD_MAP = {
    "tense": "tense",
    "mysterious": "tense",
    "action": "epic",
    "dramatic": "epic",
    "epic": "epic",
    "calm": "calm",
    "romantic": "calm",
    "comedic": "calm",
    "melancholic": "sad",
    "sad": "sad",
}
BGM_DIR = Path("data/bgm")


# Overlap durations for xfade transitions (seconds eaten from timeline)
TRANSITION_OVERLAP = {
    "cut": 0.0,
    "fade": 1.0,
    "fade_black": 1.0,
    "crossfade": 0.5,
}


def _generate_srt(
    storyboard: dict,
    clip_durations: list[float],
    transitions: list[str],
) -> str:
    """Generate SRT subtitle file using actual clip durations from ffprobe.

    Uses measured clip durations instead of storyboard estimates, and accounts
    for transition overlaps (xfade) that compress the timeline.
    """
    # Collect cuts that have valid clip_paths (same order as clip_durations)
    cuts_with_clips = []
    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            clip_path = cut.get("clip_path")
            if clip_path and os.path.exists(clip_path):
                cuts_with_clips.append(cut)

    lines = []
    srt_idx = 1
    elapsed = 0.0
    prev_duration = 0.0

    for i, (cut, duration) in enumerate(zip(cuts_with_clips, clip_durations)):
        # Advance elapsed time, accounting for transition overlap
        if i > 0:
            overlap = TRANSITION_OVERLAP.get(transitions[i], 0.0) if i < len(transitions) else 0.0
            elapsed += prev_duration - overlap

        dialogue = cut.get("dialogue")
        if dialogue and dialogue.get("text"):
            start = elapsed
            end = elapsed + duration
            lines.append(str(srt_idx))
            lines.append(f"{_srt_time(start)} --> {_srt_time(end)}")

            prefix = ""
            if dialogue.get("is_inner_thought"):
                prefix = "\u266a "  # Musical note for inner thoughts
            elif dialogue.get("is_narration"):
                prefix = ""
            elif dialogue.get("speaker") and dialogue["speaker"] != "Narrator":
                prefix = f"{dialogue['speaker']}: "

            text = dialogue["text"]
            # Wrap long lines
            if len(text) > 60:
                mid = len(text) // 2
                space_pos = text.rfind(" ", 0, mid + 10)
                if space_pos > mid - 15:
                    text = text[:space_pos] + "\n" + text[space_pos + 1:]

            lines.append(f"{prefix}{text}")
            lines.append("")
            srt_idx += 1

        prev_duration = duration

    return "\n".join(lines)


def _srt_time(seconds: float) -> str:
    """Convert seconds to SRT timestamp format."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _build_transition_list(storyboard: dict) -> list[str]:
    """Build a list of transitions for each clip boundary.

    Scene-aware: use the scene's transition_in at scene boundaries,
    'cut' within scenes for continuous feel.
    """
    transitions = []
    prev_scene_id = None

    for scene in storyboard.get("scenes", []):
        scene_id = scene.get("scene_id", "")
        scene_transition = scene.get("transition_in", "cut")
        cuts = scene.get("cuts", scene.get("shots", []))

        for idx, cut in enumerate(cuts):
            if not cut.get("clip_path") or not os.path.exists(cut.get("clip_path", "")):
                continue

            if idx == 0 and prev_scene_id is not None:
                # Scene boundary — use the scene's transition_in
                transitions.append(scene_transition)
            else:
                # Within scene — use cut's transition_out or default to "cut"
                if idx > 0:
                    prev_cut = cuts[idx - 1]
                    trans = prev_cut.get("transition_out", "cut")
                    transitions.append(trans)
                else:
                    transitions.append("cut")  # First clip overall

        prev_scene_id = scene_id

    return transitions


async def run_assembly(
    storyboard: dict,
    project_dir: str,
    episode_number: int = 1,
    on_progress: callable = None,
) -> dict:
    """Assemble all animated clips into a final episode video.

    Returns {video_path, duration_seconds, subtitle_path}.
    """
    if on_progress:
        await on_progress("Assembling episode...", 0)

    episode_dir = Path(project_dir) / "episodes"
    episode_dir.mkdir(parents=True, exist_ok=True)

    # Collect clip paths in order
    clip_paths = []
    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            clip_path = cut.get("clip_path")
            if clip_path and os.path.exists(clip_path):
                clip_paths.append(clip_path)

    if not clip_paths:
        raise ValueError("No animated clips to assemble")

    if on_progress:
        await on_progress(f"Concatenating {len(clip_paths)} clips...", 20)

    # Build scene-aware transitions
    transitions = _build_transition_list(storyboard)

    # Measure actual clip durations via ffprobe (ground truth)
    clip_durations = []
    for path in clip_paths:
        dur = await get_duration(path)
        clip_durations.append(dur if dur > 0 else 2.0)
    logger.info("Clip durations (ffprobe): %s", [round(d, 2) for d in clip_durations])

    # Generate subtitles using actual durations + transition overlaps
    srt_content = _generate_srt(storyboard, clip_durations, transitions)
    srt_path = str(episode_dir / f"episode_{episode_number}.srt")
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(srt_content)

    # Concat all clips with scene-aware transitions
    raw_output = str(episode_dir / f"episode_{episode_number}_raw.mp4")
    await concat_clips(clip_paths, raw_output, transitions=transitions)

    if on_progress:
        await on_progress("Burning subtitles...", 50)

    # Burn subtitles into video
    subbed_output = str(episode_dir / f"episode_{episode_number}_subbed.mp4")
    try:
        await add_subtitles(raw_output, srt_path, subbed_output)
        # Clean up raw
        if os.path.exists(raw_output):
            os.unlink(raw_output)
    except Exception as e:
        logger.warning("Subtitle burning failed, using raw video: %s", e)
        subbed_output = raw_output  # fallback — no crash

    if on_progress:
        await on_progress("Adding background music...", 70)

    # Select BGM based on dominant mood
    final_output = str(episode_dir / f"episode_{episode_number}.mp4")
    bgm_path = _select_bgm(storyboard)

    if bgm_path:
        try:
            await mix_background_music(subbed_output, bgm_path, final_output)
            # Clean up subbed
            if os.path.exists(subbed_output) and subbed_output != final_output:
                os.unlink(subbed_output)
        except Exception as e:
            logger.warning("BGM mixing failed, using video without BGM: %s", e)
            if subbed_output != final_output:
                os.rename(subbed_output, final_output)
    else:
        if subbed_output != final_output:
            os.rename(subbed_output, final_output)

    # Get final duration
    duration = await get_duration(final_output)

    if on_progress:
        mins = int(duration // 60)
        secs = int(duration % 60)
        await on_progress(f"Episode assembled \u2014 {mins}:{secs:02d}", 100)

    return {
        "video_path": final_output,
        "subtitle_path": srt_path,
        "duration_seconds": duration,
    }


def _select_bgm(storyboard: dict) -> str | None:
    """Select a BGM file based on the dominant mood in the storyboard."""
    if not BGM_DIR.exists():
        return None

    # Count mood occurrences
    mood_counts: dict[str, int] = {}
    for scene in storyboard.get("scenes", []):
        mood = scene.get("mood", "").lower()
        bgm_key = BGM_MOOD_MAP.get(mood)
        if bgm_key:
            mood_counts[bgm_key] = mood_counts.get(bgm_key, 0) + 1

    if not mood_counts:
        # Default to calm
        mood_counts = {"calm": 1}

    # Pick the most common mood
    dominant = max(mood_counts, key=mood_counts.get)

    # Look for matching BGM file
    for ext in (".mp3", ".wav", ".ogg", ".m4a"):
        candidate = BGM_DIR / f"{dominant}{ext}"
        if candidate.exists():
            return str(candidate)

    # Fallback: try any available BGM file
    try:
        for f in BGM_DIR.iterdir():
            if f.suffix in (".mp3", ".wav", ".ogg", ".m4a"):
                return str(f)
    except Exception:
        pass

    return None
