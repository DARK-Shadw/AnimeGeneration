"""Stage 1: Text Ingestion — get chapter text into the database."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.chapter import Chapter
from app.models.project import Project


async def run_ingest(
    project_id: int,
    db: AsyncSession,
    on_progress: callable = None,
) -> list[Chapter]:
    """Ensure chapters are loaded for the project. Returns chapter list."""
    if on_progress:
        await on_progress("Loading chapters...", 0)

    result = await db.execute(
        select(Chapter)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.chapter_number)
    )
    chapters = list(result.scalars().all())

    if not chapters:
        raise ValueError("No chapters found for this project. Add chapters first.")

    total_words = sum(len(ch.source_text.split()) for ch in chapters)
    if on_progress:
        await on_progress(
            f"Loaded {len(chapters)} chapter{'s' if len(chapters) != 1 else ''} ({total_words:,} words)",
            100,
        )

    return chapters
