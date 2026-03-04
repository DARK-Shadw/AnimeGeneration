"""Stage 6 (Video): AI Video Generation via Pollinations grok-video.

Replaces Ken Burns animation with actual AI-generated video clips.
Each keyframe image is uploaded and used as img2vid reference.

Falls back to Ken Burns (stage_6_animation.py) on failure.
"""
import asyncio
import logging
import math
import os
from pathlib import Path

from app.services.pollinations import generate_video, upload_media
from app.pipeline.stage_6_animation import run_animation as run_ken_burns_fallback
from app.services.ffmpeg import get_duration, mux_audio, rescale_to_landscape

logger = logging.getLogger(__name__)

# Max concurrent video generations (Pollinations rate limiting)
_video_semaphore = asyncio.Semaphore(2)

# Camera movement → video prompt mapping for enhanced motion descriptions
CAMERA_MOTION_MAP = {
    "FIX": "static camera, subtle atmospheric motion",
    "PAN_LEFT": "camera pans smoothly to the left",
    "PAN_RIGHT": "camera pans smoothly to the right",
    "TILT_UP": "camera tilts upward slowly",
    "TILT_DOWN": "camera tilts downward slowly",
    "T.U.": "camera slowly zooms in, tracking toward subject",
    "T.B.": "camera slowly pulls back, revealing more of the scene",
    "DOLLY_LEFT": "camera moves laterally to the left",
    "DOLLY_RIGHT": "camera moves laterally to the right",
    "FOLLOW": "camera follows the character's movement",
    "CRANE_UP": "camera rises upward, bird's eye perspective",
    "CRANE_DOWN": "camera descends from above",
    "SHAKE": "handheld camera shake, intense impact feel",
    # Legacy camera movements (from old storyboard format)
    "static": "subtle idle motion, breathing animation",
    "zoom_in_slow": "camera slowly zooms in",
    "zoom_in_fast": "camera quickly zooms in with urgency",
    "zoom_out": "camera zooms out, revealing the scene",
    "pan_left": "camera pans smoothly to the left",
    "pan_right": "camera pans smoothly to the right",
    "pan_up": "camera tilts upward",
    "pan_down": "camera tilts downward",
    "tilt": "camera tilts with slight rotation",
    "shake": "handheld camera shake, impact",
    "dolly_in": "camera tracks toward subject",
}


ANIME_VIDEO_PREFIX = "anime cel-shading style, 2D manhwa animation, "


def _build_video_prompt(cut: dict) -> str:
    """Build a video generation prompt from cut data.

    Combines the explicit video_prompt (from e-konte storyboard) with
    camera movement description and action description.
    Prepends anime style cue to keep grok-video from going realistic.
    """
    parts = []

    # Use explicit video_prompt if available (new e-konte format)
    video_prompt = cut.get("video_prompt", "")
    if video_prompt:
        parts.append(video_prompt)

    # Add camera movement context
    camera = cut.get("camera_movement", "static")
    camera_desc = CAMERA_MOTION_MAP.get(camera, "subtle camera motion")
    if camera_desc not in (video_prompt or ""):
        parts.append(camera_desc)

    # Add action description for additional motion context
    action = cut.get("action_description", "")
    if action and action not in (video_prompt or ""):
        parts.append(action)

    # If still empty, create a basic motion prompt
    if not parts:
        parts.append("subtle idle animation, slight breathing motion, atmospheric particles floating")

    return ANIME_VIDEO_PREFIX + ", ".join(parts)


async def _generate_video_clip(
    cut: dict,
    clips_dir: Path,
    image_upload_cache: dict,
) -> bool:
    """Generate a video clip for a single cut. Returns True on success."""
    cut_id = cut.get("cut_id") or cut.get("shot_id")
    image_path = cut.get("image_path")
    output_path = str(clips_dir / f"{cut_id}.mp4")

    if not image_path or not Path(image_path).exists():
        logger.warning("No image for %s, skipping video gen", cut_id)
        return False

    # Duration: round UP so video is always >= audio length.
    # grok-video accepts integer seconds 1-10. Rounding up ensures
    # -shortest in mux_audio trims to the exact audio duration.
    tts_duration = cut.get("actual_duration_sec")
    storyboard_duration = cut.get("duration_sec", 3.0)
    target_duration = tts_duration or storyboard_duration
    video_duration = max(1, min(math.ceil(target_duration), 10))

    async with _video_semaphore:
        try:
            # Upload image (with caching to avoid re-uploading)
            if image_path not in image_upload_cache:
                image_url = await upload_media(image_path)
                image_upload_cache[image_path] = image_url
            else:
                image_url = image_upload_cache[image_path]

            # Build video prompt
            video_prompt = _build_video_prompt(cut)

            # Step 1: Generate silent video from grok-video
            silent_path = str(clips_dir / f"{cut_id}_silent.mp4")
            await generate_video(
                prompt=video_prompt,
                output_path=silent_path,
                model="grok-video",
                duration=video_duration,
                image_url=image_url,
            )

            # Step 2: Rescale to landscape (grok-video outputs portrait)
            scaled_path = str(clips_dir / f"{cut_id}_scaled.mp4")
            await rescale_to_landscape(silent_path, scaled_path, 1024, 768)

            # Step 3: Mux TTS audio into the video (or add silent track)
            tts_path = cut.get("tts_path")
            await mux_audio(
                video_path=scaled_path,
                audio_path=tts_path,
                output_path=output_path,
                duration_sec=target_duration,
            )

            # Clean up temp files
            for tmp in [silent_path, scaled_path]:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

            cut["clip_path"] = output_path
            logger.info(
                "Video generated for %s: %s (video=%ds, audio=%.1fs)",
                cut_id, output_path, video_duration,
                tts_duration or 0,
            )
            return True

        except Exception as e:
            logger.error("Video generation failed for %s: %s", cut_id, e)
            cut["_video_error"] = str(e)
            # Clean up partial files
            for p in [str(clips_dir / f"{cut_id}_silent.mp4"),
                       str(clips_dir / f"{cut_id}_scaled.mp4"),
                       output_path]:
                try:
                    os.unlink(p)
                except OSError:
                    pass
            return False


async def run_video_generation(
    storyboard: dict,
    project_dir: str,
    on_progress: callable = None,
) -> dict:
    """Generate AI video clips for all cuts in the storyboard.

    Falls back to Ken Burns animation for any cuts where video generation fails.
    Returns updated storyboard with clip_path set on each cut.
    """
    clips_dir = Path(project_dir) / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    # Collect all cuts that have images
    all_cuts = []
    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            if cut.get("image_path"):
                all_cuts.append(cut)

    total = len(all_cuts)
    if on_progress:
        await on_progress(f"Generating {total} video clips...", 0)

    if total == 0:
        if on_progress:
            await on_progress("No images available for video generation", 100)
        return storyboard

    # Shared upload cache to avoid re-uploading the same image
    image_upload_cache = {}
    completed = 0
    succeeded = 0
    failed_cuts = []

    async def gen_one(cut: dict):
        nonlocal completed, succeeded
        success = await _generate_video_clip(cut, clips_dir, image_upload_cache)
        if success:
            succeeded += 1
        else:
            failed_cuts.append(cut)
        completed += 1
        if on_progress:
            pct = int((completed / max(total, 1)) * 80)
            cut_id = cut.get("cut_id") or cut.get("shot_id")
            status = "OK" if success else "FALLBACK"
            await on_progress(f"[{completed}/{total}] {cut_id} ({status})", pct)

    # Generate videos (limited by semaphore)
    await asyncio.gather(*[gen_one(cut) for cut in all_cuts])

    # Fallback: Ken Burns for failed cuts
    if failed_cuts:
        if on_progress:
            await on_progress(f"Ken Burns fallback for {len(failed_cuts)} clips...", 85)
        logger.info("Falling back to Ken Burns for %d cuts", len(failed_cuts))

        # Create a mini-storyboard with just the failed cuts for Ken Burns
        # We need to set up the fade values and pass to the existing Ken Burns code
        from app.services.ffmpeg import animate_shot
        kb_completed = 0

        for cut in failed_cuts:
            cut_id = cut.get("cut_id") or cut.get("shot_id")
            output = str(clips_dir / f"{cut_id}.mp4")
            duration = cut.get("actual_duration_sec", cut.get("duration_sec", 3.0))
            duration = max(duration, 0.5)

            # Map new camera notation back to Ken Burns presets
            camera = cut.get("camera_movement", "static")
            kb_camera = _map_camera_to_ken_burns(camera)

            try:
                await animate_shot(
                    image_path=cut["image_path"],
                    output_path=output,
                    duration_sec=duration,
                    camera_movement=kb_camera,
                    audio_path=cut.get("tts_path"),
                    fade_in=0.15,
                    fade_out=0.15,
                )
                cut["clip_path"] = output
                cut["_used_fallback"] = True
            except Exception as e:
                logger.error("Ken Burns fallback also failed for %s: %s", cut_id, e)
                cut["clip_path"] = None

            kb_completed += 1

    if on_progress:
        fallback_count = sum(1 for c in failed_cuts if c.get("clip_path"))
        total_success = succeeded + fallback_count
        await on_progress(
            f"{total_success}/{total} clips ready ({succeeded} video, {fallback_count} Ken Burns)",
            100,
        )

    return storyboard


def _map_camera_to_ken_burns(camera: str) -> str:
    """Map professional camera notation to Ken Burns preset names."""
    mapping = {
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
    return mapping.get(camera, camera)  # Pass through if already a Ken Burns name
