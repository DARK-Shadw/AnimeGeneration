"""Novel search, URL resolution, and PDF upload endpoints."""
import os
import tempfile
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from pydantic import BaseModel
from app.services.auth import get_current_user
from app.models.user import User
from app.services.scraper import search_novels, resolve_novel_url, extract_text_from_pdf

router = APIRouter(prefix="/api/novels", tags=["novels"])


class SearchResult(BaseModel):
    title: str
    url: str
    source: str


class NovelInfo(BaseModel):
    title: str
    author: str | None = None
    cover_url: str | None = None
    synopsis: str | None = None
    chapters: list[dict] = []
    source: str = ""


@router.get("/search", response_model=list[SearchResult])
async def search(
    q: str = Query(..., min_length=2),
    user: User = Depends(get_current_user),
):
    results = await search_novels(q)
    return [SearchResult(title=r.title, url=r.url, source=r.source) for r in results]


@router.post("/resolve-url", response_model=NovelInfo)
async def resolve_url(
    data: dict,
    user: User = Depends(get_current_user),
):
    url = data.get("url", "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required")

    result = await resolve_novel_url(url)
    if not result:
        raise HTTPException(status_code=404, detail="Could not resolve novel from URL")

    return NovelInfo(
        title=result.title,
        author=result.author,
        cover_url=result.cover_url,
        synopsis=result.synopsis,
        chapters=result.chapters,
        source=result.source,
    )


@router.post("/upload-pdf", response_model=list[dict])
async def upload_pdf(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    # Save to temp file
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        chapters = await extract_text_from_pdf(tmp_path)
        if not chapters:
            raise HTTPException(status_code=422, detail="Could not extract text from PDF")
        return chapters
    finally:
        os.unlink(tmp_path)
