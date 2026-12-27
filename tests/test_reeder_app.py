import pytest
from fastapi.testclient import TestClient

import briefing
import api

client = TestClient(api.app)


def test_enhanced_opml_sources():
    """Verify that OPML contains comprehensive feeds across all required domains."""
    feeds = briefing.load_opml()
    assert len(feeds) >= 70, f"Expected at least 70 feeds, found {len(feeds)}"

    categories = {f.category for f in feeds}
    # Check all requested fields
    assert "AI / LLMs" in categories
    assert "Cybersecurity" in categories
    assert "Networking" in categories
    assert "Medical breakthroughs" in categories
    assert "Robotics" in categories

    feed_titles = {f.title for f in feeds}
    # Check key high-signal sources
    assert any("OpenAI" in t for t in feed_titles)
    assert any("Hacker News" in t or "The Hacker News" in t for t in feed_titles)
    assert any("Cloudflare" in t for t in feed_titles)
    assert any("Nature Medicine" in t or "Lancet" in t or "NEJM" in t for t in feed_titles)
    assert any("IEEE Spectrum" in t or "Robot" in t for t in feed_titles)


def test_database_initialization_and_schema():
    """Ensure database initializes with is_read, is_starred, and full_content."""
    briefing.init_db()
    summary = briefing.get_feeds_summary()
    assert "total" in summary
    assert "unread" in summary
    assert "starred" in summary
    assert "categories" in summary
    assert "sources" in summary


def test_article_queries_and_filtering():
    """Verify article querying by category, unread, and search."""
    articles, total = briefing.query_articles(limit=10)
    assert isinstance(articles, list)
    assert total >= 0

    if articles:
        test_id = articles[0]["id"]
        # Toggle read
        briefing.set_article_read_state(test_id, True)
        updated, _ = briefing.query_articles(filter_mode="unread", limit=200)
        assert not any(a["id"] == test_id for a in updated)

        briefing.set_article_read_state(test_id, False)
        restored, _ = briefing.query_articles(filter_mode="unread", limit=200)
        assert any(a["id"] == test_id for a in restored)

        # Toggle star
        briefing.set_article_starred_state(test_id, True)
        starred, _ = briefing.query_articles(filter_mode="starred", limit=200)
        assert any(a["id"] == test_id for a in starred)


def test_full_content_reader_extraction():
    """Verify Trafilatura reader extraction on sample article or fallback."""
    articles, _ = briefing.query_articles(limit=1)
    if articles:
        aid = articles[0]["id"]
        res = briefing.get_or_extract_article_content(aid)
        assert "full_content" in res
        assert len(res["full_content"]) > 0


def test_fastapi_endpoints():
    """Integration test of all REST API endpoints."""
    # 1. Feeds overview
    r_feeds = client.get("/api/feeds")
    assert r_feeds.status_code == 200
    data = r_feeds.json()
    assert data["ok"] is True
    assert "categories" in data["data"]

    # 2. Articles list
    r_arts = client.get("/api/articles?limit=5")
    assert r_arts.status_code == 200
    arts_data = r_arts.json()
    assert arts_data["ok"] is True
    assert len(arts_data["articles"]) <= 5

    if arts_data["articles"]:
        first_id = arts_data["articles"][0]["id"]

        # 3. Get single article with full content
        r_single = client.get(f"/api/articles/{first_id}")
        assert r_single.status_code == 200
        single_data = r_single.json()
        assert single_data["ok"] is True
        assert "full_content" in single_data["article"]

        # 4. Update star state
        r_star = client.post(f"/api/articles/{first_id}/star", json={"is_starred": True})
        assert r_star.status_code == 200
        assert r_star.json()["is_starred"] is True

        # 5. Update read state
        r_read = client.post(f"/api/articles/{first_id}/read", json={"is_read": True})
        assert r_read.status_code == 200
        assert r_read.json()["is_read"] is True

    # 6. Index HTML endpoint
    r_idx = client.get("/")
    assert r_idx.status_code == 200
    assert "Briefly — Reeder" in r_idx.text


def test_briefing_generation():
    """Test daily briefing generation endpoint."""
    r = client.post("/api/briefing/generate?days=3")
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert "markdown" in data
    assert "# Daily Technology & Scientific Intelligence Briefing" in data["markdown"]
