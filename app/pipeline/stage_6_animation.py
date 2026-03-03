"""Stage 6 (Fallback): Ken Burns Animation on each cut image.

This is the fallback animation method when Pollinations video generation
is unavailable or fails. Applies Ken Burns zoom/pan effects to static images.
"""
import asyncio
import logging
from pathlib import Path
from app.services.ffmpeg import animate_shot

logger = logging.getLogger(__name__)

# Map professional camera notation to Ken Burns presets
CAMERA_TO_KEN_BURNS = {
    "FIX": "static",
    "PAN_LEFT": "pan_left",
    "PAN_RIGHT": "pan_right",
    "TILT_UP": "pan_up",
    "TILT_DOWN": "pan_down",
    "T.U.": "zoom_in_slow",
    "T.B.": "zoom_out",
    "DOLLY_LEFT": "pan_left",
    "DOLLY_RIGHT": "pan_right",
    "FOLLOW": "pan_right",
    "CRANE_UP": "pan_up",
    "CRANE_DOWN": "pan_down",
    "SHAKE": "shake",
}


async def run_animation(
    storyboard: dict,
    project_dir: str,
    on_progress: callable = None,
) -> dict:
    """Apply Ken Burns animation to all cut images.

    Returns updated storyboard with clip_path set on each cut.
    Supports both new 'cuts' and legacy 'shots' format.
    """
    total_cuts = sum(
        len(s.get("cuts", s.get("shots", [])))
        for s in storyboard.get("scenes", [])
    )
    if on_progress:
        await on_progress(f"Animating {total_cuts} cuts (Ken Burns)...", 0)

    clips_dir = Path(project_dir) / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    # Collect cuts with images, annotating scene position for fades
    cuts = []
    for scene in storyboard.get("scenes", []):
        scene_cuts = [
            c for c in scene.get("cuts", scene.get("shots", []))
            if c.get("image_path")
        ]
        for idx, cut in enumerate(scene_cuts):
            is_first = idx == 0
            is_last = idx == len(scene_cuts) - 1
            if is_first and is_last:
                cut["_fade_in"] = 0.4
                cut["_fade_out"] = 0.4
            elif is_first:
                cut["_fade_in"] = 0.4
                cut["_fade_out"] = 0.15
            elif is_last:
                cut["_fade_in"] = 0.15
                cut["_fade_out"] = 0.4
            else:
                cut["_fade_in"] = 0.15
                cut["_fade_out"] = 0.15
            cuts.append(cut)

    total = len(cuts)
    logger.info("Animation: %d/%d cuts have image_path", total, total_cuts)
    completed = 0
    semaphore = asyncio.Semaphore(2)  # Limit concurrent FFmpeg processes

    async def animate_one(cut: dict) -> None:
        nonlocal completed
        async with semaphore:
            cut_id = cut.get("cut_id") or cut.get("shot_id")
            output = str(clips_dir / f"{cut_id}.mp4")

            # Use actual TTS duration if available (audio-first)
            duration = cut.get("actual_duration_sec", cut.get("duration_sec", 3.0))
            duration = max(duration, 0.5)

            # Map professional camera notation to Ken Burns presets
            camera = cut.get("camera_movement", "static")
            kb_camera = CAMERA_TO_KEN_BURNS.get(camera, camera)

            try:
                await animate_shot(
                    image_path=cut["image_path"],
                    output_path=output,
                    duration_sec=duration,
                    camera_movement=kb_camera,
                    audio_path=cut.get("tts_path"),
                    fade_in=cut.get("_fade_in", 0.0),
                    fade_out=cut.get("_fade_out", 0.0),
                )
                cut["clip_path"] = output
            except Exception as e:
                cut["clip_path"] = None
                cut["_animation_error"] = str(e)
                logger.error("Animation failed for %s: %s", cut_id, e)

            completed += 1
            if on_progress:
                pct = int((completed / max(total, 1)) * 100)
                dur = cut.get("duration_sec", 0)
                await on_progress(f"[{completed}/{total}] {kb_camera} ({dur:.1f}s)", pct)

    await asyncio.gather(*[animate_one(c) for c in cuts])

    if on_progress:
        await on_progress(f"{total} cuts animated", 100)

    return storyboard
