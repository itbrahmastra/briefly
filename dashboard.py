import os
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from briefing import (
    APP_DIR, OPML_PATH, OUTPUT_DIR, DB_PATH, load_opml, fetch_all, get_articles,
    run_daily, init_db, enrich_with_ollama, save_report
)

st.set_page_config(page_title="Technology & Scientific Intelligence", page_icon="🧠", layout="wide")
st.title("🧠 Technology & Scientific Intelligence")
st.caption("Daily RSS monitoring · AI · Cybersecurity · Networking · Science · Healthcare · Engineering")

with st.sidebar:
    st.header("Briefing controls")
    days = st.selectbox("Reporting window", [1, 2, 3, 7], index=0, format_func=lambda x: f"Last {x} day(s)")
    st.markdown("**Optional local AI summaries**")
    use_ollama = st.toggle("Enable Ollama summaries", value=False)
    ollama_model = st.text_input("Ollama model", value=os.getenv("OLLAMA_MODEL", "llama3.1"))
    ollama_url = st.text_input("Ollama URL", value=os.getenv("OLLAMA_URL", "http://localhost:11434"))
    max_summaries = st.slider("Maximum AI summaries per run", 1, 50, 20)
    fetch_button = st.button("↻ Fetch feeds and generate briefing", type="primary", use_container_width=True)
    st.divider()
    st.write("**Configuration**")
    st.caption(f"OPML: {OPML_PATH.name}")
    st.caption(f"Database: {DB_PATH.name}")
    st.caption(f"Output: {OUTPUT_DIR.name}/")

if not OPML_PATH.exists():
    st.error(f"OPML file not found: {OPML_PATH}. Put your OPML file beside dashboard.py.")
    st.stop()

try:
    feeds = load_opml()
except Exception as e:
    st.error(f"Could not read OPML: {e}")
    st.stop()

if fetch_button:
    with st.spinner("Fetching RSS feeds, classifying stories and generating the report..."):
        try:
            stats = fetch_all(days=max(days, 2))
            articles = get_articles(days=days)
            if use_ollama and articles:
                enrich_with_ollama(articles, ollama_model, ollama_url, max_summaries)
                articles = get_articles(days=days)
            md_path, html_path = save_report(articles)
            st.session_state["last_stats"] = stats
            st.session_state["last_report"] = str(md_path)
            st.success(f"Finished. {stats['new']} new articles collected; {len(articles)} included in the briefing.")
        except Exception as e:
            st.exception(e)

stats = st.session_state.get("last_stats")
if stats:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("RSS feeds", stats["feeds"])
    c2.metric("Feeds successful", stats["ok"])
    c3.metric("New articles", stats["new"])
    c4.metric("Feed failures", stats["failed"])
    if stats["errors"]:
        with st.expander("Feed errors"):
            st.dataframe(pd.DataFrame(stats["errors"]), use_container_width=True, hide_index=True)

articles = get_articles(days=days, limit=500)
if not articles:
    st.info("No articles are stored for this period yet. Select **Fetch feeds and generate briefing** in the sidebar.")
    st.stop()

df = pd.DataFrame(articles)
counts = df.groupby("category").size().sort_values(ascending=False)
a, b, c = st.columns(3)
a.metric("Articles", len(df))
b.metric("Categories", df["category"].nunique())
c.metric("P0 / P1 items", int(df["priority"].isin(["P0", "P1"]).sum()))

st.subheader("Coverage by topic")
st.bar_chart(counts)

st.subheader("Article explorer")
col1, col2 = st.columns(2)
categories = ["All"] + sorted(df["category"].dropna().unique().tolist())
priorities = ["All", "P0", "P1", "P2", "P3"]
selected_category = col1.selectbox("Topic", categories)
selected_priority = col2.selectbox("Priority", priorities)
filtered = df.copy()
if selected_category != "All":
    filtered = filtered[filtered["category"] == selected_category]
if selected_priority != "All":
    filtered = filtered[filtered["priority"] == selected_priority]
filtered = filtered.sort_values(["score", "published"], ascending=[False, False])

for _, row in filtered.iterrows():
    label = f"{row['priority']} · {row['category']} · {row['title']}"
    with st.expander(label):
        st.caption(f"{row['source']} · Published {row['published']} · Score {row['score']}")
        st.write(row.get("llm_summary") or row["summary"])
        st.link_button("Open original article", row["url"])

st.subheader("Export")
md_path = OUTPUT_DIR / f"briefing-{datetime.now().astimezone().strftime('%Y-%m-%d')}.md"
html_path = OUTPUT_DIR / f"briefing-{datetime.now().astimezone().strftime('%Y-%m-%d')}.html"
if md_path.exists():
    st.download_button("Download Markdown briefing", md_path.read_bytes(), file_name=md_path.name, mime="text/markdown")
if html_path.exists():
    st.download_button("Download HTML briefing", html_path.read_bytes(), file_name=html_path.name, mime="text/html")

st.caption("Priority scores are heuristic triage, not a measure of factual accuracy. Verify important claims against primary sources.")
