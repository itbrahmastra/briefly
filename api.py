from __future__ import annotations

import asyncio
from datetime import datetime
import os
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any

from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import briefing

import sys

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    BUNDLE_DIR = Path(sys._MEIPASS)
else:
    BUNDLE_DIR = Path(__file__).resolve().parent

STATIC_DIR = BUNDLE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    briefing.init_db()
    yield


app = FastAPI(title="Briefly", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Background fetch tracker
fetch_state: Dict[str, Any] = {
    "is_fetching": False,
    "last_fetched": None,
    "last_stats": None,
    "error": None
}


class ReadStateRequest(BaseModel):
    is_read: bool


class StarStateRequest(BaseModel):
    is_starred: bool


class MarkAllReadRequest(BaseModel):
    category: Optional[str] = None
    source: Optional[str] = None


class SummarizeRequest(BaseModel):
    provider: Optional[str] = "ollama"
    model: Optional[str] = "llama3.1"
    base_url: Optional[str] = "http://localhost:11434"
    api_key: Optional[str] = None


class RefreshRequest(BaseModel):
    days: Optional[int] = 2


@app.get("/api/feeds")
def get_feeds():
    """Returns overview of categories, sources, total counts, and unread counts."""
    summary = briefing.get_feeds_summary()
    return {
        "ok": True,
        "data": summary,
        "fetch_state": fetch_state
    }


@app.get("/api/articles")
def list_articles(
    category: Optional[str] = None,
    source: Optional[str] = None,
    filter: str = Query("all"),
    priority: Optional[str] = None,
    search: Optional[str] = None,
    sort: str = Query("published"),
    limit: int = 60,
    offset: int = 0
):
    """Query articles with filters, search, and pagination."""
    articles, total = briefing.query_articles(
        category=category,
        source=source,
        filter_mode=filter,
        priority=priority,
        search=search,
        sort_by=sort,
        limit=limit,
        offset=offset
    )
    return {
        "ok": True,
        "articles": articles,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + len(articles)) < total
    }


@app.get("/api/articles/{article_id}")
def get_article(article_id: str):
    """Get single article with 100% full extracted reader content."""
    article = briefing.get_or_extract_article_content(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    # Mark as read automatically when opened
    briefing.set_article_read_state(article_id, True)
    article["is_read"] = 1
    return {
        "ok": True,
        "article": article
    }


@app.post("/api/articles/{article_id}/read")
def update_read_state(article_id: str, payload: ReadStateRequest):
    briefing.set_article_read_state(article_id, payload.is_read)
    return {"ok": True, "id": article_id, "is_read": payload.is_read}


@app.post("/api/articles/{article_id}/star")
def update_starred_state(article_id: str, payload: StarStateRequest):
    briefing.set_article_starred_state(article_id, payload.is_starred)
    return {"ok": True, "id": article_id, "is_starred": payload.is_starred}


@app.post("/api/articles/{article_id}/summarize")
def summarize_article_endpoint(article_id: str, payload: SummarizeRequest):
    """Generate or retrieve cached structured AI summary for an article."""
    with briefing.sqlite3.connect(briefing.DB_PATH) as con:
        con.row_factory = briefing.sqlite3.Row
        row = con.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Article not found")
        article = dict(row)

    try:
        summary = briefing.summarize_with_llm(
            article,
            provider=payload.provider or "ollama",
            model=payload.model or "llama3.1",
            base_url=payload.base_url or "http://localhost:11434",
            api_key=payload.api_key
        )
        return {
            "ok": True,
            "id": article_id,
            "summary": summary
        }
    except Exception as e:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": str(e)}
        )


@app.post("/api/mark-all-read")
def mark_all_read(payload: MarkAllReadRequest):
    briefing.mark_all_articles_read(category=payload.category, source=payload.source)
    return {"ok": True}


def _run_background_fetch(days: int):
    global fetch_state
    fetch_state["is_fetching"] = True
    fetch_state["error"] = None
    try:
        stats = briefing.fetch_all(days=days)
        fetch_state["last_stats"] = stats
        fetch_state["last_fetched"] = datetime.now().isoformat()
    except Exception as exc:
        fetch_state["error"] = str(exc)
    finally:
        fetch_state["is_fetching"] = False


@app.post("/api/refresh")
def trigger_refresh(background_tasks: BackgroundTasks, payload: RefreshRequest = RefreshRequest()):
    global fetch_state
    if fetch_state["is_fetching"]:
        return {"ok": False, "message": "Feed refresh already in progress"}
    background_tasks.add_task(_run_background_fetch, payload.days or 2)
    return {"ok": True, "message": "Feed refresh started in background"}


@app.get("/api/refresh/status")
def get_refresh_status():
    return {"ok": True, "fetch_state": fetch_state}


@app.post("/api/briefing/generate")
def generate_daily_briefing(days: int = 1):
    """Generate a comprehensive daily Markdown & HTML briefing report."""
    articles = briefing.get_articles(days=days, limit=150)
    md_path, html_path = briefing.save_report(articles)
    return {
        "ok": True,
        "articles_count": len(articles),
        "markdown": md_path.read_text(encoding="utf-8"),
        "html_path": str(html_path),
        "md_path": str(md_path)
    }


@app.get("/api/briefing/latest")
def get_latest_briefing():
    """Retrieve the most recent daily intelligence briefing."""
    briefings = sorted(briefing.OUTPUT_DIR.glob("briefing-*.md"), reverse=True)
    if not briefings:
        return {"ok": False, "message": "No briefings generated yet."}
    latest_md = briefings[0]
    return {
        "ok": True,
        "filename": latest_md.name,
        "markdown": latest_md.read_text(encoding="utf-8")
    }


# Ensure static directory exists and mount static files
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return HTMLResponse("<h1>Briefly is starting up...</h1>")
