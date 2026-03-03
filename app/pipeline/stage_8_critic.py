"""Stage 8: Critic Agent — AI review of generated storyboard/images."""
import logging
from pathlib import Path
from app.services.llm import call_gemini_json, call_openrouter_vision_json

logger = logging.getLogger(__name__)

CRITIC_PROMPT = """You are an anime quality assurance critic. Review this storyboard for an anime episode and score it.

STORYBOARD METADATA:
- Total shots: {total_shots}
- Total duration: {total_duration}s
- Scenes: {scene_count}

SCENE BREAKDOWN:
{scene_summary}

Score each dimension from 0.0 to 10.0 and provide specific feedback.

Return JSON:
{{
  "visual_consistency_score": float,  // Are character descriptions consistent across shots?
  "pacing_score": float,  // Is the pacing good? Not too fast or slow?
  "audio_sync_score": float,  // Do dialogue durations match the content?
  "overall_score": float,  // Overall quality
  "feedback": {{
    "strengths": ["list of good aspects"],
    "issues": [
      {{"severity": "low/medium/high", "description": "what's wrong", "shot_id": "affected shot or null", "suggestion": "how to fix"}}
    ]
  }}
}}"""

IMAGE_CRITIC_PROMPT = """You are an anime visual quality critic. You are reviewing {image_count} frames from an AI-generated anime episode.

Evaluate these images and return a JSON score card:

{{
  "art_style_consistency": {{
    "score": float (0-10),
    "notes": "Are all images in a consistent anime art style?"
  }},
  "character_consistency": {{
    "score": float (0-10),
    "notes": "Do characters look the same across different shots?"
  }},
  "quality": {{
    "score": float (0-10),
    "notes": "Are there artifacts, weird anatomy, broken faces, extra fingers?"
  }},
  "anime_adherence": {{
    "score": float (0-10),
    "notes": "Does it look like anime vs photorealistic or other styles?"
  }},
  "overall_visual_score": float (0-10),
  "visual_issues": [
    {{"description": "what's wrong", "severity": "low/medium/high"}}
  ]
}}"""


def _build_scene_summary(storyboard: dict) -> str:
    """Build a text summary of the storyboard for the critic."""
    lines = []
    for scene in storyboard.get("scenes", []):
        scene_id = scene.get("scene_id", "?")
        lines.append(f"\nScene {scene_id}: {scene.get('setting', 'unknown')} ({scene.get('mood', 'neutral')})")
        for cut in scene.get("cuts", scene.get("shots", [])):
            cut_id = cut.get("cut_id") or cut.get("shot_id", "?")
            st = cut.get("shot_type", "?")
            dur = cut.get("duration_sec", 0)
            chars = ", ".join(cut.get("characters_present", []))
            dialogue = cut.get("dialogue") or {}
            text_preview = (dialogue.get("text", "")[:50] + "...") if dialogue.get("text") else "no dialogue"
            has_image = "yes" if cut.get("image_path") else "NO"
            beat = cut.get("emotional_beat", "")
            beat_str = f" [{beat}]" if beat else ""
            lines.append(f"  {cut_id}: {st}, {dur:.1f}s, chars=[{chars}], img={has_image}{beat_str}, \"{text_preview}\"")
    return "\n".join(lines)


def _collect_image_paths(storyboard: dict, project_dir: str) -> list[str]:
    """Collect all existing image paths from storyboard cuts."""
    paths = []
    for scene in storyboard.get("scenes", []):
        for cut in scene.get("cuts", scene.get("shots", [])):
            img_path = cut.get("image_path")
            if img_path:
                p = Path(img_path)
                if p.exists():
                    paths.append(str(p.resolve()))
                else:
                    # Try relative to project_dir
                    full = Path(project_dir) / img_path
                    if full.exists():
                        paths.append(str(full.resolve()))
    return paths


def _sample_images(paths: list[str], max_count: int = 6) -> list[str]:
    """Evenly sample up to max_count images from the list."""
    if len(paths) <= max_count:
        return paths
    step = len(paths) / max_count
    return [paths[int(i * step)] for i in range(max_count)]


async def _critique_images(storyboard: dict, project_dir: str) -> dict | None:
    """Run visual critique on generated images via OpenRouter vision."""
    all_images = _collect_image_paths(storyboard, project_dir)
    if not all_images:
        logger.info("No images found for visual critique")
        return None

    sampled = _sample_images(all_images)
    logger.info("Visual critique: %d/%d images sampled", len(sampled), len(all_images))

    prompt = IMAGE_CRITIC_PROMPT.format(image_count=len(sampled))
    result = await call_openrouter_vision_json(
        prompt,
        sampled,
        system_prompt="You are a professional anime art director reviewing AI-generated frames.",
    )

    if not isinstance(result, dict):
        return None

    return result


async def run_critic(
    storyboard: dict,
    project_dir: str,
    on_progress: callable = None,
) -> dict:
    """Run AI critic on the storyboard. Returns critic scores and feedback."""
    if on_progress:
        await on_progress("AI critic reviewing the episode...", 0)

    metadata = storyboard.get("metadata", {})
    scene_summary = _build_scene_summary(storyboard)

    prompt = CRITIC_PROMPT.format(
        total_shots=metadata.get("total_shots", 0),
        total_duration=metadata.get("total_duration_estimate", 0),
        scene_count=metadata.get("scene_count", 0),
        scene_summary=scene_summary[:5000],
    )

    if on_progress:
        await on_progress("Checking storyboard quality...", 20)

    result = await call_gemini_json(prompt)

    # Type-check the result
    if not isinstance(result, dict):
        result = {"overall_score": 5.0, "feedback": {"strengths": [], "issues": []}}

    score = result.get("overall_score", 0)
    if isinstance(score, (int, float)):
        score = max(0, min(10, float(score)))
    else:
        score = 5.0
    result["overall_score"] = score

    # Image critique via OpenRouter vision (non-blocking on failure)
    if on_progress:
        await on_progress("Analyzing generated images...", 50)

    try:
        image_critique = await _critique_images(storyboard, project_dir)
        if image_critique:
            result["image_critique"] = image_critique
            vis_score = image_critique.get("overall_visual_score")
            if isinstance(vis_score, (int, float)):
                vis_score = max(0, min(10, float(vis_score)))
                result["visual_quality_score"] = vis_score
                # Blend into overall: 60% storyboard, 40% visual
                result["overall_score"] = round(score * 0.6 + vis_score * 0.4, 1)
                score = result["overall_score"]
            logger.info("Image critique complete: visual_score=%.1f", result.get("visual_quality_score", 0))
    except Exception as e:
        logger.warning("Image critique failed (non-fatal): %s", e)
        result["image_critique_error"] = str(e)

    if on_progress:
        await on_progress(f"Quality score: {score}/10", 100)

    return result
