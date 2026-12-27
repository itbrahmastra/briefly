from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sqlite3
import time
import urllib.request
import urllib.error
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

import feedparser
from bs4 import BeautifulSoup
import trafilatura

import shutil
import sys

# Directory resolution for development and standalone PyInstaller bundles
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    BUNDLE_DIR = Path(sys._MEIPASS)
    DATA_DIR = Path.home() / "Library" / "Application Support" / "Briefly"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
else:
    BUNDLE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BUNDLE_DIR

APP_DIR = BUNDLE_DIR
DB_PATH = Path(os.getenv("BRIEFING_DB", DATA_DIR / "briefing.db"))
DEFAULT_OPML = BUNDLE_DIR / "personal_technology_scientific_intelligence.opml"
OPML_PATH = Path(os.getenv("BRIEFING_OPML", DATA_DIR / "personal_technology_scientific_intelligence.opml"))

# If in frozen bundle and user OPML doesn't exist yet, seed from bundle
if not OPML_PATH.exists() and DEFAULT_OPML.exists():
    try:
        shutil.copy(DEFAULT_OPML, OPML_PATH)
    except Exception:
        OPML_PATH = DEFAULT_OPML

# If initial database exists in bundle but not in DATA_DIR, copy it
if not DB_PATH.exists() and (BUNDLE_DIR / "briefing.db").exists():
    try:
        shutil.copy(BUNDLE_DIR / "briefing.db", DB_PATH)
    except Exception:
        pass

OUTPUT_DIR = Path(os.getenv("BRIEFING_OUTPUT", DATA_DIR / "briefings"))

# Category mapping from OPML folder names to canonical intelligence categories
FEED_CATEGORY_MAP = {
    "01 - AI, LLMs & Machine Learning": "AI / LLMs",
    "02 - Cybersecurity, Hacking & Breaches": "Cybersecurity",
    "03 - Networking & Internet Infrastructure": "Networking",
    "04 - Medical Breakthroughs & Healthcare AI": "Medical breakthroughs",
    "05 - Robotics & Autonomous Systems": "Robotics",
    "06 - Science & Fundamental Research": "Scientific breakthroughs",
    "07 - Engineering, Cloud & Computing": "Cloud / DevOps",
}

# Domain taxonomy and high-signal terms.
CATEGORY_RULES = {
    "AI / LLMs": [
        "artificial intelligence", "llm", "large language model", "generative ai",
        "agentic", "reasoning model", "multimodal", "inference", "fine-tuning",
        "transformer", "machine learning", "deep learning", "neural network",
        "diffusion model", "reinforcement learning", "rlhf", "mixture of experts", "moe"
    ],
    "Cybersecurity": [
        "cve-", "zero-day", "zero day", "ransomware", "malware", "phishing",
        "exploit", "remote code execution", "rce", "privilege escalation",
        "threat actor", "breach", "vulnerability", "patch", "botnet",
        "apt", "backdoor", "infostealer", "data exfiltration", "cyberattack"
    ],
    "Networking": [
        "bgp", "evpn", "vxlan", "sd-wan", "sase", "ztna", "ipv6", "dns",
        "routing", "switching", "network automation", "wi-fi", "wifi", "quic",
        "http/3", "ddos", "fiber optic", "asn", "peering", "cdn", "telemetry"
    ],
    "Healthcare AI": [
        "healthcare ai", "medical ai", "clinical ai", "medical imaging",
        "radiology ai", "clinical decision support", "digital health",
        "digital medicine", "clinical workflow", "health informatics"
    ],
    "Scientific breakthroughs": [
        "discovery", "breakthrough", "novel material", "fusion", "quantum",
        "genome", "protein", "molecule", "particle", "physics", "biology", "astronomy",
        "superconductor", "crispr", "nanotechnology"
    ],
    "Programming": [
        "programming language", "compiler", "python", "rust", "golang",
        "software engineering", "open source", "github", "developer",
        "database", "distributed systems", "api", "framework", "architecture"
    ],
    "Inventions & innovation": [
        "patent", "invention", "prototype", "innovation", "new material",
        "battery", "semiconductor", "chip", "manufacturing", "engineering"
    ],
    "Robotics": [
        "robot", "robotics", "humanoid", "autonomous", "slam", "manipulation",
        "reinforcement learning", "industrial automation", "drone", "actuator",
        "quadruped", "robotic arm", "embodied ai"
    ],
    "Data science": [
        "data science", "analytics", "data engineering", "lakehouse",
        "data warehouse", "vector database", "pandas", "spark", "feature store"
    ],
    "Space / Quantum": [
        "nasa", "space", "satellite", "rocket", "launch", "mars", "moon",
        "telescope", "quantum computing", "quantum processor", "qubit", "quantum error correction"
    ],
    "Medical breakthroughs": [
        "clinical trial", "phase i", "phase ii", "phase iii", "fda approval",
        "drug approval", "gene therapy", "immunotherapy", "vaccine", "cancer",
        "therapy", "treatment", "clinical study", "oncology", "neurology"
    ],
    "Cloud / DevOps": [
        "kubernetes", "cloud native", "devops", "platform engineering",
        "container", "docker", "terraform", "observability", "ebpf",
        "serverless", "cloud computing", "infrastructure as code", "ci/cd"
    ],
}

PRIORITY_TERMS = {
    "P0": [
        "actively exploited", "exploited in the wild", "emergency directive",
        "critical vulnerability", "zero-day", "zero day", "ransomware", "data leak"
    ],
    "P1": [
        "breakthrough", "major release", "new model", "clinical trial",
        "phase iii", "fda approval", "critical", "general availability",
        "new standard", "important discovery", "world first"
    ],
    "P2": [
        "research", "benchmark", "architecture", "technical report",
        "open source", "paper", "protocol", "implementation", "tutorial"
    ],
}
PRIORITY_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}


@dataclass
class Feed:
    title: str
    url: str
    category: str


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, url TEXT NOT NULL,
            source TEXT, category TEXT, published TEXT, fetched TEXT,
            summary TEXT, priority TEXT, score INTEGER, content TEXT,
            llm_summary TEXT, is_read INTEGER DEFAULT 0, is_starred INTEGER DEFAULT 0,
            full_content TEXT
        )""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_articles_fetched ON articles(fetched)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_articles_category ON articles(category)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_articles_published ON articles(published)")

        # Migration columns if table existed prior
        cols = {row[1] for row in con.execute("PRAGMA table_info(articles)").fetchall()}
        if "is_read" not in cols:
            con.execute("ALTER TABLE articles ADD COLUMN is_read INTEGER DEFAULT 0")
        if "is_starred" not in cols:
            con.execute("ALTER TABLE articles ADD COLUMN is_starred INTEGER DEFAULT 0")
        if "full_content" not in cols:
            con.execute("ALTER TABLE articles ADD COLUMN full_content TEXT")

        con.execute("CREATE INDEX IF NOT EXISTS idx_articles_is_read ON articles(is_read)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_articles_is_starred ON articles(is_starred)")
        con.commit()


def load_opml(path: Path = OPML_PATH) -> list[Feed]:
    if not path.exists():
        raise FileNotFoundError(f"OPML file not found: {path}")
    root = ET.parse(path).getroot()
    feeds = []

    def walk(node, inherited="Uncategorized"):
        for child in node.findall("outline"):
            category = child.attrib.get("title") or child.attrib.get("text") or inherited
            xml_url = child.attrib.get("xmlUrl")
            if xml_url:
                raw_cat = inherited if inherited != "Uncategorized" else category
                clean_cat = FEED_CATEGORY_MAP.get(raw_cat, raw_cat)
                feeds.append(Feed(
                    title=child.attrib.get("title") or child.attrib.get("text") or urlparse(xml_url).netloc,
                    url=xml_url,
                    category=clean_cat
                ))
            else:
                walk(child, category)

    body = root.find("body")
    if body is not None:
        walk(body)
    return feeds


def clean_text(value: str) -> str:
    if not value:
        return ""
    soup = BeautifulSoup(value, "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()


def parse_date(entry) -> str:
    for key in ("published", "updated", "created"):
        raw = entry.get(key)
        if raw:
            try:
                dt = parsedate_to_datetime(raw)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc).isoformat()
            except Exception:
                pass
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            try:
                return datetime(*value[:6], tzinfo=timezone.utc).isoformat()
            except Exception:
                pass
    return datetime.now(timezone.utc).isoformat()


def article_id(url: str, title: str) -> str:
    return hashlib.sha256((url.strip() or title.strip()).encode("utf-8")).hexdigest()


def classify(text: str, feed_category: str) -> tuple[str, int, str]:
    haystack = text.lower()
    scores = {}
    for category, terms in CATEGORY_RULES.items():
        scores[category] = sum(2 if len(term) > 8 else 1 for term in terms if term in haystack)
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        mapped = FEED_CATEGORY_MAP.get(feed_category, feed_category)
        best = mapped if mapped in CATEGORY_RULES else "Other"
    score = 0
    priority = "P3"
    for level, terms in PRIORITY_TERMS.items():
        hits = sum(1 for term in terms if term in haystack)
        if hits:
            priority = level
            score += hits * (10 if level == "P0" else 5 if level == "P1" else 2)
            break
    score += min(10, scores.get(best, 0))
    if any(x in haystack for x in ["peer-reviewed", "clinical trial", "arxiv", "doi.org"]):
        score += 2
    return best, score, priority


def extract_full_content(url: str, timeout: int = 15) -> Optional[str]:
    """Fetch and extract clean full reader content using trafilatura."""
    try:
        downloaded = trafilatura.fetch_url(url, timeout=timeout)
        if not downloaded:
            return None
        extracted = trafilatura.extract(
            downloaded,
            output_format="html",
            include_images=True,
            include_links=True,
            include_tables=True,
            include_formatting=True
        )
        return extracted
    except Exception:
        return None


def get_or_extract_article_content(aid: str) -> dict:
    """Retrieve article and ensure full reader content is populated."""
    init_db()
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone()
        if not row:
            return {}
        article = dict(row)
        if article.get("full_content") and len(article["full_content"].strip()) > 50:
            return article

        # Extract full content
        full_html = extract_full_content(article["url"])
        if full_html and len(full_html.strip()) > 80:
            con.execute("UPDATE articles SET full_content = ? WHERE id = ?", (full_html, aid))
            con.commit()
            article["full_content"] = full_html
        else:
            fallback = article.get("content") or article.get("summary") or ""
            article["full_content"] = f"<p>{html.escape(fallback)}</p>"
        return article


def fetch_all(days: int = 2, timeout: int = 18, user_agent: str = "Briefly/2.0 (macOS; Reeder)"):
    init_db()
    feeds = load_opml()
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    stats = {"feeds": len(feeds), "ok": 0, "failed": 0, "new": 0, "seen": 0, "errors": []}
    with sqlite3.connect(DB_PATH) as con:
        for feed in feeds:
            try:
                parsed = feedparser.parse(feed.url, request_headers={"User-Agent": user_agent}, response_headers={})
                if getattr(parsed, "bozo", False) and not parsed.entries:
                    raise ValueError(str(getattr(parsed, "bozo_exception", "Feed parse error")))
                stats["ok"] += 1
                for entry in parsed.entries:
                    title = clean_text(entry.get("title", "Untitled"))
                    link = entry.get("link", "").strip()
                    if not link:
                        continue
                    published = parse_date(entry)
                    try:
                        published_dt = datetime.fromisoformat(published)
                    except Exception:
                        published_dt = datetime.now(timezone.utc)
                    if published_dt < cutoff:
                        continue
                    summary = clean_text(entry.get("summary", "") or entry.get("description", ""))
                    content = ""
                    if entry.get("content"):
                        content = clean_text(" ".join(x.get("value", "") for x in entry.get("content", [])))
                    if not summary:
                        summary = content[:700]
                    if not summary:
                        summary = "No feed summary supplied. Open the original article for details."
                    combined = f"{title} {summary} {content}"
                    category, score, priority = classify(combined, feed.category)
                    aid = article_id(link, title)
                    cur = con.execute("""
                        INSERT OR IGNORE INTO articles
                        (id,title,url,source,category,published,fetched,summary,priority,score,content,llm_summary,is_read,is_starred,full_content)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL,0,0,NULL)
                    """, (aid, title, link, feed.title, category, published,
                          datetime.now(timezone.utc).isoformat(), summary[:3000],
                          priority, score, content[:12000]))
                    if cur.rowcount:
                        stats["new"] += 1
                    else:
                        stats["seen"] += 1
            except Exception as exc:
                stats["failed"] += 1
                stats["errors"].append({"source": feed.title, "error": str(exc)[:240]})
            time.sleep(0.08)
        con.commit()
    return stats


def get_articles(days: int = 1, limit: int = 200) -> list[dict]:
    init_db()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute("""
            SELECT * FROM articles WHERE published >= ?
            ORDER BY CASE priority WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 ELSE 3 END,
                     score DESC, published DESC LIMIT ?
        """, (cutoff, limit)).fetchall()
    return [dict(r) for r in rows]


def query_articles(
    category: Optional[str] = None,
    source: Optional[str] = None,
    filter_mode: str = "all",  # all, unread, starred
    priority: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = "published",  # published, priority, score
    limit: int = 100,
    offset: int = 0
) -> Tuple[list[dict], int]:
    """Flexible query engine for Reeder macOS UI with pagination and total count."""
    init_db()
    conditions = []
    params: list[Any] = []

    if category and category != "All":
        conditions.append("category = ?")
        params.append(category)

    if source and source != "All":
        conditions.append("source = ?")
        params.append(source)

    if filter_mode == "unread":
        conditions.append("is_read = 0")
    elif filter_mode == "starred":
        conditions.append("is_starred = 1")

    if priority and priority != "All":
        conditions.append("priority = ?")
        params.append(priority)

    if search:
        search_pattern = f"%{search.strip().lower()}%"
        conditions.append("(LOWER(title) LIKE ? OR LOWER(summary) LIKE ? OR LOWER(source) LIKE ?)")
        params.extend([search_pattern, search_pattern, search_pattern])

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    if sort_by == "priority":
        order_clause = "ORDER BY CASE priority WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 ELSE 3 END, score DESC, published DESC"
    elif sort_by == "score":
        order_clause = "ORDER BY score DESC, published DESC"
    else:
        order_clause = "ORDER BY published DESC"

    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        count_query = f"SELECT COUNT(*) FROM articles {where_clause}"
        total_count = con.execute(count_query, params).fetchone()[0]

        data_query = f"SELECT * FROM articles {where_clause} {order_clause} LIMIT ? OFFSET ?"
        rows = con.execute(data_query, params + [limit, offset]).fetchall()
        return [dict(r) for r in rows], total_count


def get_feeds_summary() -> dict:
    """Returns categories, sources, total counts, and unread counts for sidebar navigation."""
    init_db()
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        
        # Overall counts
        total = con.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
        unread = con.execute("SELECT COUNT(*) FROM articles WHERE is_read = 0").fetchone()[0]
        starred = con.execute("SELECT COUNT(*) FROM articles WHERE is_starred = 1").fetchone()[0]

        # Category counts
        cat_rows = con.execute("""
            SELECT category, COUNT(*) as total, SUM(CASE WHEN is_read = 0 THEN 1 ELSE 0 END) as unread
            FROM articles GROUP BY category ORDER BY unread DESC, total DESC
        """).fetchall()

        # Source counts
        src_rows = con.execute("""
            SELECT source, category, COUNT(*) as total, SUM(CASE WHEN is_read = 0 THEN 1 ELSE 0 END) as unread
            FROM articles GROUP BY source ORDER BY unread DESC, total DESC
        """).fetchall()

        return {
            "total": total,
            "unread": unread,
            "starred": starred,
            "categories": [dict(r) for r in cat_rows],
            "sources": [dict(r) for r in src_rows]
        }


def set_article_read_state(aid: str, is_read: bool):
    init_db()
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE articles SET is_read = ? WHERE id = ?", (1 if is_read else 0, aid))
        con.commit()


def set_article_starred_state(aid: str, is_starred: bool):
    init_db()
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE articles SET is_starred = ? WHERE id = ?", (1 if is_starred else 0, aid))
        con.commit()


def mark_all_articles_read(category: Optional[str] = None, source: Optional[str] = None):
    init_db()
    with sqlite3.connect(DB_PATH) as con:
        if category and category != "All":
            con.execute("UPDATE articles SET is_read = 1 WHERE category = ?", (category,))
        elif source and source != "All":
            con.execute("UPDATE articles SET is_read = 1 WHERE source = ?", (source,))
        else:
            con.execute("UPDATE articles SET is_read = 1")
        con.commit()


def summarize_with_llm(
    article: dict,
    provider: str = "ollama",
    model: str = "llama3.1",
    base_url: str = "http://localhost:11434",
    api_key: Optional[str] = None
) -> str:
    """
    Summarize technical news/research with structured intelligence format.
    Supports local Ollama or Cloud OpenAI/compatible endpoints.
    """
    init_db()
    # Check if summary is already cached
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT llm_summary FROM articles WHERE id = ?", (article["id"],)).fetchone()
        if row and row["llm_summary"] and len(row["llm_summary"].strip()) > 30:
            return row["llm_summary"]

    prompt = f"""You are an elite scientific and technical intelligence analyst. Summarize this technical item with precision:

📌 WHAT HAPPENED:
(2-3 clear, factual sentences explaining the breakthrough, breach, vulnerability, or finding)

🎯 WHY IT MATTERS:
(1-2 sentences on industry impact, security implications, or scientific significance)

🔬 TECHNICAL TAKEAWAY:
(One concrete, high-signal technical takeaway with specific mechanisms, CVEs, architectures, or protocols)

⚠️ EVIDENCE & CAVEATS:
(Specify whether this is a preprint, vendor claim, actively exploited in the wild, peer-reviewed, or early trial)

Article Title: {article.get('title', '')}
Publisher / Source: {article.get('source', '')}
Category: {article.get('category', '')}
URL: {article.get('url', '')}
Content: {article.get('summary', '')[:2500]}
"""

    summary_text = ""
    if provider.lower() == "openai" or (api_key and "ollama" not in provider.lower()):
        key = api_key or os.getenv("OPENAI_API_KEY", "")
        if not key:
            raise ValueError("OpenAI API key is required. Provide an API key or configure local Ollama.")
        url = (base_url.rstrip("/") if base_url and "localhost:11434" not in base_url else "https://api.openai.com/v1") + "/chat/completions"
        payload = json.dumps({
            "model": model or "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "You are a concise, authoritative technical intelligence analyst."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}"
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=60) as response:
            res_json = json.loads(response.read().decode("utf-8"))
            summary_text = res_json["choices"][0]["message"]["content"].strip()
    else:
        # Default: Ollama (local)
        base = base_url.rstrip("/") if base_url else "http://localhost:11434"
        payload = json.dumps({
            "model": model or "llama3.1",
            "prompt": prompt,
            "stream": False
        }).encode("utf-8")
        req = urllib.request.Request(
            base + "/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as response:
                res_json = json.loads(response.read().decode("utf-8"))
                summary_text = res_json.get("response", "").strip()
        except urllib.error.URLError as err:
            raise ConnectionError(f"Could not connect to Ollama at {base}. Is Ollama running? Error: {err}")

    if summary_text:
        with sqlite3.connect(DB_PATH) as con:
            con.execute("UPDATE articles SET llm_summary = ? WHERE id = ?", (summary_text, article["id"]))
            con.commit()

    return summary_text


# Backward-compatible Ollama summary
def ollama_summarize(article: dict, model: str = "llama3.1", base_url: str = "http://localhost:11434"):
    return summarize_with_llm(article, provider="ollama", model=model, base_url=base_url)


def enrich_with_ollama(articles: list[dict], model: str, base_url: str, max_items: int = 20):
    init_db()
    enriched = []
    with sqlite3.connect(DB_PATH) as con:
        for article in articles[:max_items]:
            try:
                summary = summarize_with_llm(article, provider="ollama", model=model, base_url=base_url)
                con.execute("UPDATE articles SET llm_summary=? WHERE id=?", (summary, article["id"]))
                article["llm_summary"] = summary
                enriched.append(article["id"])
            except Exception as exc:
                article["llm_error"] = str(exc)
        con.commit()
    return enriched


def render_markdown(articles: list[dict], generated_at: Optional[datetime] = None) -> str:
    generated_at = generated_at or datetime.now().astimezone()
    lines = [
        "# Daily Technology & Scientific Intelligence Briefing",
        f"**Generated:** {generated_at.strftime('%Y-%m-%d %H:%M %Z')}",
        f"**Articles:** {len(articles)}",
        "",
        "> Automated monitoring is not a substitute for reading primary sources. Verify important claims, especially security and medical claims, at the original source.",
        "",
    ]
    if not articles:
        lines += ["No articles were collected for this reporting window. Try increasing the lookback period or checking feed connectivity."]
        return "\n".join(lines)
    counts = {}
    for a in articles:
        counts[a["category"]] = counts.get(a["category"], 0) + 1
    lines += ["## Coverage", ""]
    for category, count in sorted(counts.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"- **{category}:** {count}")
    lines += ["", "## Priority developments", ""]
    for level in ("P0", "P1", "P2", "P3"):
        group = [a for a in articles if a["priority"] == level]
        if not group:
            continue
        lines += [f"### {level}", ""]
        for a in group:
            summary = a.get("llm_summary") or a["summary"]
            lines += [
                f"#### [{a['title']}]({a['url']})",
                f"**{a['category']} · {a['source']} · Score {a['score']}**",
                "",
                summary,
                "",
                f"*Published: {a['published']}*",
                "",
            ]
    lines += [
        "## Reading and verification notes", "",
        "- Treat arXiv and other preprints as preliminary until independently validated or peer reviewed.",
        "- For vulnerabilities, verify affected versions, exploit status, mitigations and vendor advisories before acting.",
        "- For medical findings, check study design, sample size, endpoints, trial phase and peer-review status.",
        "- Scores are heuristic triage signals, not a measure of scientific validity.",
        ""
    ]
    return "\n".join(lines)


def markdown_to_html(md: str) -> str:
    try:
        import markdown
        body = markdown.markdown(md, extensions=["tables", "fenced_code"])
    except ImportError:
        body = "<pre>" + html.escape(md) + "</pre>"
    return """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Daily Intelligence Briefing</title><style>
    body{font:16px/1.6 system-ui,-apple-system,BlinkMacSystemFont,sans-serif;max-width:980px;margin:40px auto;padding:0 20px;color:#20242a;background:#fafafa}
    h1,h2,h3{line-height:1.25}a{color:#0071e3;text-decoration:none}a:hover{text-decoration:underline}blockquote{border-left:4px solid #0071e3;padding-left:14px;color:#555}
    code{background:#f2f3f5;padding:2px 5px;border-radius:4px}
    </style></head><body>""" + body + "</body></html>"


def save_report(articles: list[dict]) -> tuple[Path, Path]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now().astimezone()
    stem = "briefing-" + now.strftime("%Y-%m-%d")
    md = render_markdown(articles, now)
    md_path = OUTPUT_DIR / f"{stem}.md"
    html_path = OUTPUT_DIR / f"{stem}.html"
    md_path.write_text(md, encoding="utf-8")
    html_path.write_text(markdown_to_html(md), encoding="utf-8")
    return md_path, html_path


def run_daily(days: int = 1, use_ollama: bool = False, model: str = "llama3.1",
              base_url: str = "http://localhost:11434", max_summaries: int = 20):
    stats = fetch_all(days=max(days, 2))
    articles = get_articles(days=days)
    if use_ollama and articles:
        enrich_with_ollama(articles, model, base_url, max_summaries)
        articles = get_articles(days=days)
    md_path, html_path = save_report(articles)
    return stats, articles, md_path, html_path


def main():
    parser = argparse.ArgumentParser(description="Generate a daily technology and science RSS briefing.")
    parser.add_argument("--days", type=int, default=1, help="Lookback window in days (default: 1)")
    parser.add_argument("--ollama", action="store_true", help="Use a local Ollama model for richer summaries")
    parser.add_argument("--model", default=os.getenv("OLLAMA_MODEL", "llama3.1"))
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_URL", "http://localhost:11434"))
    parser.add_argument("--max-summaries", type=int, default=20)
    args = parser.parse_args()
    stats, articles, md_path, html_path = run_daily(args.days, args.ollama, args.model, args.ollama_url, args.max_summaries)
    print(json.dumps(stats, indent=2))
    print(f"Articles in briefing: {len(articles)}")
    print(f"Markdown: {md_path}")
    print(f"HTML: {html_path}")


if __name__ == "__main__":
    main()
