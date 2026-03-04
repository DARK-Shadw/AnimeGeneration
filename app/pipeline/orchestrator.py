"""Pipeline Orchestrator — runs all stages in sequence.

Stages:
1. Ingest — load chapters from DB
2. Characters — extract + enrich characters
2b. Portraits — generate reference portraits (Pollinations)
2c. Voice Enroll — match characters to AnimeVox voices (Pocket TTS)
3. Scene Parse — Gemini → e-konte storyboard JSON
4. Image Gen — generate images for all cuts (Pollinations + fallback)
5. TTS — generate voice clips (Pocket TTS for main chars, Edge TTS for narration/minor)
6. Video Gen — AI video clips (Pollinations grok-video) with Ken Burns fallback
7. Assembly — concat clips, scene transitions, subtitles, BGM
8. Critic — QA review
"""
import asyncio
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import async_session
from app.models.project import Project
from app.models.character import Character
from app.models.episode import Episode
from app.models.generation_job import GenerationJob
from app.models.critic_result import CriticResult
from app.pipeline.stage_1_ingest import run_ingest
from app.pipeline.stage_2_characters import run_character_extraction
from app.pipeline.stage_2b_portraits import run_portrait_generation
from app.pipeline.stage_2c_voice_enroll import run_voice_enrollment
from app.pipeline.stage_3_scene_parse import run_scene_parse
from app.pipeline.stage_4_image_gen import run_image_generation
from app.pipeline.stage_5_tts import run_tts_generation
from app.pipeline.stage_6_video_gen import run_video_generation
from app.pipeline.stage_6_animation import run_animation as run_ken_burns
from app.pipeline.stage_7_assembly import run_assembly
from app.pipeline.stage_8_critic import run_critic

logger = logging.getLogger(__name__)

STAGES = [
    ("ingest", 3),
    ("characters", 7),
    ("portraits", 8),
    ("voice_enroll", 4),
    ("scene_parse", 8),
    ("image_gen", 28),
    ("tts", 12),
    ("video_gen", 23),
    ("assembly", 12),
    ("critic", 5),
]


async def _update_job(job_id: int, **kwargs):
    """Update a generation job in the database with SQLite retry on lock."""
    for attempt in range(3):
        try:
            async with async_session() as db:
                result = await db.execute(
                    select(GenerationJob).where(GenerationJob.id == job_id)
                )
                job = result.scalar_one_or_none()
                if job:
                    for k, v in kwargs.items():
                        setattr(job, k, v)
                    await db.commit()
            return
        except Exception as e:
            if "database is locked" in str(e) and attempt < 2:
                await asyncio.sleep(0.5 * (attempt + 1))
                continue
            if attempt == 2:
                logger.warning("_update_job failed after retries: %s", e)
            else:
                raise


def _make_progress_callback(job_id: int, stage_name: str, stage_base_pct: float, stage_weight: float):
    """Create a progress callback for a specific stage."""
    async def callback(detail: str, stage_pct: float):
        overall_pct = stage_base_pct + (stage_pct / 100.0) * stage_weight
        await _update_job(
            job_id,
            current_stage=stage_name,
            progress_pct=min(overall_pct, 99.0),
            progress_detail=detail,
        )
    return callback


def _check_pollinations_available() -> bool:
    """Check if Pollinations API key is configured."""
    from app.config import get_settings
    settings = get_settings()
    return bool(settings.pollinations_api_key)


async def run_pipeline(job_id: int, resume: bool = False):
    """Run the complete generation pipeline for a job.

    If resume=True, skip stages whose outputs already exist on disk/DB.
    """
    async with async_session() as db:
        result = await db.execute(
            select(GenerationJob).where(GenerationJob.id == job_id)
        )
        job = result.scalar_one_or_none()
        if not job:
            return

        project_id = job.project_id

        # Get project
        proj_result = await db.execute(
            select(Project).where(Project.id == project_id)
        )
        project = proj_result.scalar_one_or_none()
        if not project:
            await _update_job(job_id, status="failed", error_message="Project not found")
            return

        project_dir = str(Path("workdir/projects") / str(project_id))
        Path(project_dir).mkdir(parents=True, exist_ok=True)

    use_pollinations = _check_pollinations_available()

    try:
        logger.info("Pipeline starting for job %s, project %s (resume=%s, pollinations=%s)",
                     job_id, project_id, resume, use_pollinations)
        await _update_job(
            job_id,
            status="running",
            started_at=datetime.now(timezone.utc),
            progress_detail="Starting pipeline..." if not resume else "Resuming pipeline...",
        )

        # Calculate stage base percentages
        total_weight = sum(w for _, w in STAGES)
        cumulative = 0.0

        # ─── Stage 1: Ingest ───
        logger.info("[Job %s] Stage 1: Ingest", job_id)
        stage_weight = (STAGES[0][1] / total_weight) * 100
        on_progress = _make_progress_callback(job_id, "ingest", cumulative, stage_weight)
        async with async_session() as db:
            chapters = await run_ingest(project_id, db, on_progress)
        cumulative += stage_weight
        logger.info("[Job %s] Stage 1 complete: %d chapters", job_id, len(chapters))

        # ─── Stage 2: Characters ───
        logger.info("[Job %s] Stage 2: Characters", job_id)
        stage_weight = (STAGES[1][1] / total_weight) * 100
        on_progress = _make_progress_callback(job_id, "characters", cumulative, stage_weight)

        if resume:
            async with async_session() as db:
                char_result = await db.execute(
                    select(Character).where(Character.project_id == project_id)
                )
                existing_chars = list(char_result.scalars().all())

            if existing_chars:
                characters = existing_chars
                logger.info("[Job %s] Stage 2 skipped (resume): %d characters exist", job_id, len(characters))
                await on_progress(f"Reusing {len(characters)} existing characters", 100)
            else:
                async with async_session() as db:
                    characters = await run_character_extraction(
                        project_id, project.title, chapters, db, on_progress
                    )
        else:
            async with async_session() as db:
                characters = await run_character_extraction(
                    project_id, project.title, chapters, db, on_progress
                )
        cumulative += stage_weight
        logger.info("[Job %s] Stage 2 complete: %d characters", job_id, len(characters))

        # ─── Stage 2b: Portraits (Pollinations only) ───
        if use_pollinations:
            logger.info("[Job %s] Stage 2b: Portraits", job_id)
            stage_weight = (STAGES[2][1] / total_weight) * 100
            on_progress = _make_progress_callback(job_id, "portraits", cumulative, stage_weight)

            # Skip if all prominent characters already have portraits
            needs_portraits = any(
                c.role in ("protagonist", "antagonist", "supporting") and not c.portrait_url
                for c in characters
            )

            if needs_portraits or not resume:
                async with async_session() as db:
                    # Re-attach characters to this session
                    char_result = await db.execute(
                        select(Character).where(Character.project_id == project_id)
                    )
                    characters = list(char_result.scalars().all())
                    characters = await run_portrait_generation(
                        project_id, characters, project_dir, db, on_progress
                    )
            else:
                await on_progress("All portraits exist", 100)

            cumulative += stage_weight
            portrait_count = sum(1 for c in characters if c.portrait_url)
            logger.info("[Job %s] Stage 2b complete: %d portraits", job_id, portrait_count)
        else:
            cumulative += (STAGES[2][1] / total_weight) * 100
            logger.info("[Job %s] Stage 2b skipped (no Pollinations API key)", job_id)

        # ─── Stage 2c: Voice Enrollment ───
        logger.info("[Job %s] Stage 2c: Voice Enrollment", job_id)
        stage_weight = (STAGES[3][1] / total_weight) * 100
        on_progress = _make_progress_callback(job_id, "voice_enroll", cumulative, stage_weight)

        # Skip if all prominent characters already have voice references
        needs_enrollment = any(
            c.role in ("protagonist", "antagonist", "supporting") and not c.voice_reference_path
            for c in characters
        )

        if needs_enrollment or not resume:
            async with async_session() as db:
                char_result = await db.execute(
                    select(Character).where(Character.project_id == project_id)
                )
                characters = list(char_result.scalars().all())
                characters = await run_voice_enrollment(
                    project_id, characters, project_dir, db, on_progress
                )
        else:
            await on_progress("All voices already enrolled", 100)

        cumulative += stage_weight
        voice_count = sum(1 for c in characters if c.voice_reference_path)
        logger.info("[Job %s] Stage 2c complete: %d voice enrollments", job_id, voice_count)

        # ─── Stage 3: Scene Parse ───
        logger.info("[Job %s] Stage 3: Scene Parse", job_id)
        stage_weight = (STAGES[4][1] / total_weight) * 100
        on_progress = _make_progress_callback(job_id, "scene_parse", cumulative, stage_weight)

        storyboard_path = Path(project_dir) / "storyboard.json"

        if resume and storyboard_path.exists():
            with open(storyboard_path, "r") as f:
                storyboard = json.load(f)
            logger.info("[Job %s] Stage 3 skipped (resume): loaded storyboard from disk", job_id)
            await on_progress("Loaded existing storyboard", 100)
        else:
            storyboard = await run_scene_parse(chapters, characters, on_progress)
            with open(storyboard_path, "w") as f:
                json.dump(storyboard, f)
            logger.info("[Job %s] Stage 3: storyboard saved to disk", job_id)

        cumulative += stage_weight
        scene_count = len(storyboard.get("scenes", []))
        cut_count = sum(
            len(s.get("cuts", s.get("shots", [])))
            for s in storyboard.get("scenes", [])
        )
        logger.info("[Job %s] Stage 3 complete: %d scenes, %d cuts", job_id, scene_count, cut_count)

        # ─── Stage 4 + 5: Image Gen + TTS (parallel) ───
        logger.info("[Job %s] Stage 4+5: Image Gen + TTS (parallel)", job_id)
        img_weight = (STAGES[5][1] / total_weight) * 100
        tts_weight = (STAGES[6][1] / total_weight) * 100
        img_progress = _make_progress_callback(job_id, "image_gen", cumulative, img_weight)
        tts_progress = _make_progress_callback(job_id, "tts", cumulative + img_weight, tts_weight)

        storyboard_img, storyboard_tts = await asyncio.gather(
            run_image_generation(storyboard, characters, project_dir, img_progress, resume=resume),
            run_tts_generation(storyboard, characters, project_dir, tts_progress, resume=resume),
        )

        # Merge TTS data into storyboard (image gen already updated in-place)
        for scene in storyboard.get("scenes", []):
            for cut in scene.get("cuts", scene.get("shots", [])):
                cut_id = cut.get("cut_id") or cut.get("shot_id")
                for tts_scene in storyboard_tts.get("scenes", []):
                    for tts_cut in tts_scene.get("cuts", tts_scene.get("shots", [])):
                        tts_cut_id = tts_cut.get("cut_id") or tts_cut.get("shot_id")
                        if tts_cut_id == cut_id:
                            cut["tts_path"] = tts_cut.get("tts_path")
                            cut["word_timestamps"] = tts_cut.get("word_timestamps")
                            if tts_cut.get("actual_duration_sec"):
                                cut["actual_duration_sec"] = tts_cut["actual_duration_sec"]
                                cut["duration_sec"] = max(
                                    tts_cut["actual_duration_sec"] + 0.3,
                                    cut.get("duration_sec", 2.0)
                                )

        cumulative += img_weight + tts_weight
        logger.info("[Job %s] Stage 4+5 complete", job_id)

        # Persist updated storyboard (now includes image_path, tts_path)
        with open(storyboard_path, "w") as f:
            json.dump(storyboard, f)

        # ─── Stage 6: Video Generation (or Ken Burns fallback) ───
        logger.info("[Job %s] Stage 6: Video Generation", job_id)
        img_count = sum(
            1 for sc in storyboard.get("scenes", [])
            for cut in sc.get("cuts", sc.get("shots", []))
            if cut.get("image_path")
        )
        logger.info("[Job %s] Pre-video: %d cuts have image_path", job_id, img_count)
        stage_weight = (STAGES[7][1] / total_weight) * 100
        on_progress = _make_progress_callback(job_id, "video_gen", cumulative, stage_weight)

        if use_pollinations:
            # Try AI video generation with Ken Burns fallback built-in
            storyboard = await run_video_generation(storyboard, project_dir, on_progress)
        else:
            # Pure Ken Burns animation (legacy path)
            storyboard = await run_ken_burns(storyboard, project_dir, on_progress)

        cumulative += stage_weight
        logger.info("[Job %s] Stage 6 complete", job_id)

        # ─── Stage 7: Assembly ───
        logger.info("[Job %s] Stage 7: Assembly", job_id)
        stage_weight = (STAGES[8][1] / total_weight) * 100
        on_progress = _make_progress_callback(job_id, "assembly", cumulative, stage_weight)

        # Determine episode number
        async with async_session() as db:
            from sqlalchemy import func
            count_result = await db.execute(
                select(func.count()).select_from(Episode).where(Episode.project_id == project_id)
            )
            ep_number = (count_result.scalar() or 0) + 1

        assembly_result = await run_assembly(storyboard, project_dir, ep_number, on_progress)
        cumulative += stage_weight
        logger.info("[Job %s] Stage 7 complete: %s", job_id, assembly_result.get("video_path", "?"))

        # ─── Stage 8: Critic ───
        logger.info("[Job %s] Stage 8: Critic", job_id)
        stage_weight = (STAGES[9][1] / total_weight) * 100
        on_progress = _make_progress_callback(job_id, "critic", cumulative, stage_weight)
        critic_result = await run_critic(storyboard, project_dir, on_progress)

        # Save episode and critic result to DB
        async with async_session() as db:
            episode = Episode(
                project_id=project_id,
                episode_number=ep_number,
                title=storyboard.get("episode_title", f"Episode {ep_number}"),
                chapter_ids_json=[ch.id for ch in chapters],
                storyboard_json=storyboard,
                duration_seconds=assembly_result["duration_seconds"],
                video_path=assembly_result["video_path"],
                status="completed",
            )
            db.add(episode)
            await db.commit()
            await db.refresh(episode)

            critic = CriticResult(
                episode_id=episode.id,
                visual_consistency_score=critic_result.get("visual_consistency_score"),
                pacing_score=critic_result.get("pacing_score"),
                audio_sync_score=critic_result.get("audio_sync_score"),
                overall_score=critic_result.get("overall_score"),
                feedback_json=critic_result.get("feedback"),
            )
            db.add(critic)
            await db.commit()

        # Mark job complete
        await _update_job(
            job_id,
            status="completed",
            progress_pct=100.0,
            progress_detail=f"Episode {ep_number} generated successfully",
            current_stage="completed",
            episode_id=episode.id,
            completed_at=datetime.now(timezone.utc),
        )

    except Exception as e:
        logger.exception("[Job %s] Pipeline failed at stage", job_id)
        await _update_job(
            job_id,
            status="failed",
            error_message=str(e)[:2000],
            progress_detail=f"Failed: {str(e)[:200]}",
        )
