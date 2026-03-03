"""Novel scraping service — direct web search + lncrawl for URL resolution."""
import asyncio
import logging
import re
import sys
import io
from pathlib import Path
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor

logging.getLogger("lncrawl").setLevel(logging.ERROR)

_executor = ThreadPoolExecutor(max_workers=2)
_sources_loaded = False


@dataclass
class NovelSearchResult:
    title: str
    url: str
    source: str


@dataclass
class NovelMetadata:
    title: str
    author: str | None
    cover_url: str | None
    synopsis: str | None
    chapters: list[dict]
    source: str


def _ensure_sources():
    """Load lncrawl sources once (suppressing import warnings and tqdm spam)."""
    global _sources_loaded
    if not _sources_loaded:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            logging.disable(logging.CRITICAL)
            old_stderr = sys.stderr
            sys.stderr = io.StringIO()
            try:
                from lncrawl.core.sources import load_sources
                load_sources()
            finally:
                sys.stderr = old_stderr
                logging.disable(logging.NOTSET)
        _sources_loaded = True


_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
}


async def search_novels(query: str) -> list[NovelSearchResult]:
    """Search for novels across multiple sources in parallel."""
    import httpx
    from bs4 import BeautifulSoup

    seen_titles: dict[str, int] = {}  # lowercase title -> index in results
    results: list[NovelSearchResult] = []

    def _add(title: str, url: str, source: str):
        title = title.strip()
        key = title.lower()
        if not key:
            return
        if key in seen_titles:
            # Prefer non-ALL-CAPS version
            idx = seen_titles[key]
            if results[idx].title.isupper() and not title.isupper():
                results[idx] = NovelSearchResult(title=title, url=url, source=source)
        else:
            seen_titles[key] = len(results)
            results.append(NovelSearchResult(title=title, url=url, source=source))

    async def _search_freewebnovel(client: httpx.AsyncClient):
        try:
            resp = await client.get(
                "https://freewebnovel.com/search/",
                params={"searchkey": query},
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                for item in soup.select(".li-row")[:10]:
                    a = item.select_one("h3.tit a") or item.select_one("h3 a") or item.select_one("a")
                    if a:
                        title = a.get_text(strip=True)
                        href = a.get("href", "")
                        if href and not href.startswith("http"):
                            href = "https://freewebnovel.com" + href
                        if title:
                            _add(title, href, "FreeWebNovel")
        except Exception:
            pass

    async def _search_allnovel(client: httpx.AsyncClient):
        try:
            resp = await client.get(
                "https://allnovel.org/search",
                params={"keyword": query},
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                for item in soup.select(".truyen-title a, h3.truyen-title a")[:10]:
                    title = item.get_text(strip=True)
                    href = item.get("href", "")
                    if href and not href.startswith("http"):
                        href = "https://allnovel.org" + href
                    if title:
                        _add(title, href, "AllNovel")
        except Exception:
            pass

    async def _search_royalroad(client: httpx.AsyncClient):
        try:
            resp = await client.get(
                "https://www.royalroad.com/fictions/search",
                params={"title": query},
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                for item in soup.select(".fiction-list-item")[:10]:
                    title_el = item.select_one("h2.fiction-title a, .fiction-title a")
                    if title_el:
                        title = title_el.get_text(strip=True)
                        href = title_el.get("href", "")
                        if href and not href.startswith("http"):
                            href = "https://www.royalroad.com" + href
                        if title:
                            _add(title, href, "Royal Road")
        except Exception:
            pass

    async def _search_novelfire(client: httpx.AsyncClient):
        try:
            resp = await client.get(
                "https://novelfire.net/search",
                params={"keyword": query},
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                for item in soup.select("ul.novel-list li")[:10]:
                    a = item.select_one("a")
                    if a:
                        title = a.get_text(strip=True)
                        title = re.sub(r"Rank\s*\d+.*", "", title).strip()
                        title = re.sub(r"\d+\s*Chapters?$", "", title).strip()
                        href = a.get("href", "")
                        if href and not href.startswith("http"):
                            href = "https://novelfire.net" + href
                        if title:
                            _add(title, href, "NovelFire")
        except Exception:
            pass

    async with httpx.AsyncClient(
        timeout=12.0, follow_redirects=True, headers=_HEADERS,
    ) as client:
        await asyncio.gather(
            _search_freewebnovel(client),
            _search_allnovel(client),
            _search_novelfire(client),
            _search_royalroad(client),
        )

    return results


async def resolve_novel_url(url: str) -> NovelMetadata | None:
    """Given a novel URL, fetch metadata and chapter list via lncrawl."""
    loop = asyncio.get_event_loop()
    try:
        result = await asyncio.wait_for(
            loop.run_in_executor(_executor, _resolve_url_sync, url),
            timeout=60.0,
        )
        if result:
            return NovelMetadata(**result)
        return None
    except (asyncio.TimeoutError, Exception):
        return None


def _resolve_url_sync(url: str) -> dict | None:
    """Synchronous URL resolve using lncrawl library."""
    _ensure_sources()

    from lncrawl.core.sources import crawler_list

    for pattern, crawler_class in crawler_list.items():
        try:
            if re.search(pattern, url):
                crawler = crawler_class()
                crawler.novel_url = url
                crawler.initialize()
                crawler.read_novel_info()

                chapters = []
                idx = 0
                for vol in getattr(crawler, 'volumes', []):
                    vol_chapters = vol.get('chapters', []) if isinstance(vol, dict) else getattr(vol, 'chapters', [])
                    for ch in vol_chapters:
                        idx += 1
                        ch_title = ch.get('title', '') if isinstance(ch, dict) else getattr(ch, 'title', '')
                        ch_url = ch.get('url', '') if isinstance(ch, dict) else getattr(ch, 'url', '')
                        chapters.append({"number": idx, "title": ch_title or f"Chapter {idx}", "url": ch_url})

                if not chapters:
                    for i, ch in enumerate(getattr(crawler, 'chapters', [])):
                        ch_title = ch.get('title', '') if isinstance(ch, dict) else getattr(ch, 'title', '')
                        ch_url = ch.get('url', '') if isinstance(ch, dict) else getattr(ch, 'url', '')
                        chapters.append({"number": i + 1, "title": ch_title or f"Chapter {i+1}", "url": ch_url})

                return {
                    "title": getattr(crawler, 'novel_title', 'Unknown'),
                    "author": getattr(crawler, 'novel_author', None),
                    "cover_url": getattr(crawler, 'novel_cover', None),
                    "synopsis": getattr(crawler, 'novel_summary', None) or getattr(crawler, 'novel_synopsis', None),
                    "chapters": chapters,
                    "source": url,
                }
        except Exception:
            continue

    return None


async def extract_text_from_pdf(pdf_path: str) -> list[dict]:
    """Extract text from PDF using PyMuPDF."""
    import pymupdf

    doc = pymupdf.open(pdf_path)
    full_text = ""
    for page in doc:
        full_text += page.get_text() + "\n"
    doc.close()

    chapters = []
    chapter_splits = re.split(r'(?i)(chapter\s+\d+[^\n]*)', full_text)

    if len(chapter_splits) <= 1:
        chapters.append({"number": 1, "title": "Chapter 1", "text": full_text.strip()})
    else:
        for i in range(1, len(chapter_splits), 2):
            title = chapter_splits[i].strip()
            text = chapter_splits[i + 1].strip() if i + 1 < len(chapter_splits) else ""
            num_match = re.search(r'(\d+)', title)
            number = int(num_match.group(1)) if num_match else (len(chapters) + 1)
            chapters.append({"number": number, "title": title, "text": text})

    return chapters
