/**
 * Reeder macOS Intelligence App
 * Complete macOS 3-pane client with full feed extraction, AI briefing, and shortcuts.
 */

(function () {
  "use strict";

  // App State
  const state = {
    currentView: "all", // all, unread, starred, briefing
    currentCategory: null,
    currentSource: null,
    currentFilter: "all", // all, unread, starred
    currentSort: "published",
    searchQuery: "",
    articles: [],
    totalArticles: 0,
    selectedArticleId: null,
    selectedArticle: null,
    isLoadingArticles: false,
    hasMore: false,
    offset: 0,
    limit: 50,
    readerModeFull: true,
    isFetchingFeeds: false,
    settings: {
      theme: "theme-system",
      font: "font-sans",
      fontSize: "font-size-md",
      provider: "ollama",
      ollamaUrl: "http://localhost:11434",
      ollamaModel: "llama3.1",
      openAiKey: "",
      openAiModel: "gpt-4o-mini",
      fetchDays: 2
    }
  };

  // DOM Elements
  const el = {
    // Nav & Badges
    badgeAll: document.getElementById("badgeAll"),
    badgeUnread: document.getElementById("badgeUnread"),
    badgeStarred: document.getElementById("badgeStarred"),
    navAll: document.getElementById("navAll"),
    navUnread: document.getElementById("navUnread"),
    navStarred: document.getElementById("navStarred"),
    navBriefing: document.getElementById("navBriefing"),
    categoryList: document.getElementById("categoryList"),
    sourceList: document.getElementById("sourceList"),
    categoriesCount: document.getElementById("categoriesCount"),
    sourcesCount: document.getElementById("sourcesCount"),
    sidebarStatus: document.getElementById("sidebarStatus"),
    btnRefresh: document.getElementById("btnRefresh"),
    btnMarkAllRead: document.getElementById("btnMarkAllRead"),
    btnSettings: document.getElementById("btnSettings"),
    btnHelp: document.getElementById("btnHelp"),
    sidebarPane: document.getElementById("sidebarPane"),
    btnToggleSidebar: document.getElementById("btnToggleSidebar"),

    // List Pane
    searchInput: document.getElementById("searchInput"),
    btnClearSearch: document.getElementById("btnClearSearch"),
    filterSegment: document.getElementById("filterSegment"),
    sortSelect: document.getElementById("sortSelect"),
    contextLabel: document.getElementById("contextLabel"),
    contextCount: document.getElementById("contextCount"),
    articleList: document.getElementById("articleList"),

    // Reader Pane
    readerScrollView: document.getElementById("readerScrollView"),
    readerEmptyState: document.getElementById("readerEmptyState"),
    articleDetail: document.getElementById("articleDetail"),
    briefingViewContainer: document.getElementById("briefingViewContainer"),
    briefingMarkdownContent: document.getElementById("briefingMarkdownContent"),
    btnGenerateBriefingNow: document.getElementById("btnGenerateBriefingNow"),
    btnDownloadBriefingMd: document.getElementById("btnDownloadBriefingMd"),

    // Article Details
    detailSource: document.getElementById("detailSource"),
    detailDate: document.getElementById("detailDate"),
    detailCategory: document.getElementById("detailCategory"),
    detailPriority: document.getElementById("detailPriority"),
    detailTitle: document.getElementById("detailTitle"),
    detailUrlLink: document.getElementById("detailUrlLink"),
    detailUrlText: document.getElementById("detailUrlText"),
    articleBodyContent: document.getElementById("articleBodyContent"),
    aiBriefingCard: document.getElementById("aiBriefingCard"),
    briefingCardBody: document.getElementById("briefingCardBody"),
    briefingModelBadge: document.getElementById("briefingModelBadge"),
    btnSummarizeArticle: document.getElementById("btnSummarizeArticle"),
    summarizeBtnText: document.getElementById("summarizeBtnText"),
    btnFullReaderMode: document.getElementById("btnFullReaderMode"),

    // Reader Tools
    btnToggleStar: document.getElementById("btnToggleStar"),
    starIcon: document.getElementById("starIcon"),
    btnToggleRead: document.getElementById("btnToggleRead"),
    btnOpenBrowser: document.getElementById("btnOpenBrowser"),
    btnCopyLink: document.getElementById("btnCopyLink"),
    btnFontDecr: document.getElementById("btnFontDecr"),
    btnFontIncr: document.getElementById("btnFontIncr"),
    fontFamilySelect: document.getElementById("fontFamilySelect"),

    // Modals & Toasts
    settingsModal: document.getElementById("settingsModal"),
    btnCloseSettings: document.getElementById("btnCloseSettings"),
    btnSaveSettings: document.getElementById("btnSaveSettings"),
    themeSegment: document.getElementById("themeSegment"),
    settingProvider: document.getElementById("settingProvider"),
    ollamaSettings: document.getElementById("ollamaSettings"),
    openaiSettings: document.getElementById("openaiSettings"),
    settingOllamaUrl: document.getElementById("settingOllamaUrl"),
    settingOllamaModel: document.getElementById("settingOllamaModel"),
    settingOpenAiKey: document.getElementById("settingOpenAiKey"),
    settingOpenAiModel: document.getElementById("settingOpenAiModel"),
    settingFetchDays: document.getElementById("settingFetchDays"),

    helpModal: document.getElementById("helpModal"),
    btnCloseHelp: document.getElementById("btnCloseHelp"),
    toastContainer: document.getElementById("toastContainer")
  };

  // --------------------------------------------------------------------------
  // Helpers
  // --------------------------------------------------------------------------
  function showToast(message, duration = 3000) {
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = message;
    el.toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transform = "translateY(10px)";
      toast.style.transition = "all 0.25s ease";
      setTimeout(() => toast.remove(), 250);
    }, duration);
  }

  function formatRelativeDate(isoStr) {
    if (!isoStr) return "";
    try {
      const date = new Date(isoStr);
      const now = new Date();
      const diffMs = now - date;
      const diffMins = Math.floor(diffMs / 60000);
      const diffHours = Math.floor(diffMins / 60);
      const diffDays = Math.floor(diffHours / 24);

      if (diffMins < 1) return "Just now";
      if (diffMins < 60) return `${diffMins}m ago`;
      if (diffHours < 24) return `${diffHours}h ago`;
      if (diffDays === 1) return "Yesterday";
      if (diffDays < 7) return `${diffDays}d ago`;
      return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
    } catch (e) {
      return isoStr.slice(0, 10);
    }
  }

  function escapeHtml(str) {
    if (!str) return "";
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // Simple Markdown parser for Briefings
  function parseMarkdown(md) {
    if (!md) return "";
    let html = escapeHtml(md);

    // Headers
    html = html.replace(/^### (.*$)/gim, "<h3>$1</h3>");
    html = html.replace(/^## (.*$)/gim, "<h2>$1</h2>");
    html = html.replace(/^# (.*$)/gim, "<h1>$1</h1>");

    // Bold & Italic
    html = html.replace(/\*\*(.*?)\*\*/gim, "<strong>$1</strong>");
    html = html.replace(/\*(.*?)\*/gim, "<em>$1</em>");

    // Links [text](url)
    html = html.replace(/\[(.*?)\]\((.*?)\)/gim, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');

    // Blockquotes
    html = html.replace(/^\> (.*$)/gim, "<blockquote>$1</blockquote>");

    // Unordered lists
    html = html.replace(/^\- (.*$)/gim, "<li>$1</li>");
    html = html.replace(/(<li>.*<\/li>)/gim, "<ul>$1</ul>");
    html = html.replace(/<\/ul>\s*<ul>/gim, "");

    // Paragraphs
    html = html.replace(/\n\n+/g, "</p><p>");
    html = `<p>${html}</p>`;
    return html;
  }

  // --------------------------------------------------------------------------
  // Preferences & LocalStorage
  // --------------------------------------------------------------------------
  function loadPreferences() {
    const saved = localStorage.getItem("reeder_settings");
    if (saved) {
      try {
        state.settings = { ...state.settings, ...JSON.parse(saved) };
      } catch (e) {}
    }
    applyTheme(state.settings.theme);
    applyFont(state.settings.font);
    applyFontSize(state.settings.fontSize);

    // Sync input fields
    el.settingProvider.value = state.settings.provider;
    el.settingOllamaUrl.value = state.settings.ollamaUrl;
    el.settingOllamaModel.value = state.settings.ollamaModel;
    el.settingOpenAiKey.value = state.settings.openAiKey;
    el.settingOpenAiModel.value = state.settings.openAiModel;
    el.settingFetchDays.value = state.settings.fetchDays;
    el.fontFamilySelect.value = state.settings.font;

    updateProviderSettingVisibility();
  }

  function savePreferences() {
    state.settings.provider = el.settingProvider.value;
    state.settings.ollamaUrl = el.settingOllamaUrl.value.trim();
    state.settings.ollamaModel = el.settingOllamaModel.value.trim() || "llama3.1";
    state.settings.openAiKey = el.settingOpenAiKey.value.trim();
    state.settings.openAiModel = el.settingOpenAiModel.value.trim() || "gpt-4o-mini";
    state.settings.fetchDays = parseInt(el.settingFetchDays.value, 10) || 2;

    localStorage.setItem("reeder_settings", JSON.stringify(state.settings));
    el.settingsModal.style.display = "none";
    showToast("Preferences saved");
  }

  function applyTheme(themeClass) {
    document.documentElement.classList.remove("theme-system", "theme-dark", "theme-light");
    document.documentElement.classList.add(themeClass);
    document.body.classList.remove("theme-system", "theme-dark", "theme-light");
    document.body.classList.add(themeClass);
    state.settings.theme = themeClass;

    document.querySelectorAll("#themeSegment .segment-btn").forEach(btn => {
      btn.classList.toggle("active", btn.dataset.theme === themeClass);
    });
  }

  function applyFont(fontClass) {
    document.body.classList.remove("font-sans", "font-serif", "font-mono");
    document.body.classList.add(fontClass);
    state.settings.font = fontClass;
    el.fontFamilySelect.value = fontClass;
  }

  function applyFontSize(sizeClass) {
    document.body.classList.remove("font-size-sm", "font-size-md", "font-size-lg", "font-size-xl");
    document.body.classList.add(sizeClass);
    state.settings.fontSize = sizeClass;
  }

  function updateProviderSettingVisibility() {
    const isOllama = el.settingProvider.value === "ollama";
    el.ollamaSettings.style.display = isOllama ? "block" : "none";
    el.openaiSettings.style.display = isOllama ? "none" : "block";
  }

  // --------------------------------------------------------------------------
  // API Calls: Feeds & Navigation
  // --------------------------------------------------------------------------
  async function loadFeeds() {
    try {
      const res = await fetch("/api/feeds");
      const data = await res.json();
      if (!data.ok) return;

      const summary = data.data;
      el.badgeAll.textContent = summary.total;
      el.badgeUnread.textContent = summary.unread;
      el.badgeStarred.textContent = summary.starred;
      el.categoriesCount.textContent = `(${summary.categories.length})`;
      el.sourcesCount.textContent = `(${summary.sources.length})`;

      renderCategoryNav(summary.categories);
      renderSourceNav(summary.sources);

      if (data.fetch_state && data.fetch_state.is_fetching) {
        setRefreshSpinning(true);
      } else {
        setRefreshSpinning(false);
      }
    } catch (err) {
      console.error("Failed to load feeds:", err);
    }
  }

  function renderCategoryNav(categories) {
    el.categoryList.innerHTML = "";
    categories.forEach(cat => {
      const li = document.createElement("li");
      li.className = "nav-item";
      if (state.currentCategory === cat.category) li.classList.add("active");

      li.innerHTML = `
        <span class="nav-icon">📁</span>
        <span class="nav-title">${escapeHtml(cat.category)}</span>
        <span class="nav-badge ${cat.unread > 0 ? "badge-unread" : ""}">${cat.unread > 0 ? cat.unread : cat.total}</span>
      `;

      li.addEventListener("click", () => {
        selectNavCategory(cat.category);
      });
      el.categoryList.appendChild(li);
    });
  }

  function renderSourceNav(sources) {
    el.sourceList.innerHTML = "";
    sources.forEach(src => {
      const li = document.createElement("li");
      li.className = "nav-item";
      if (state.currentSource === src.source) li.classList.add("active");

      li.innerHTML = `
        <span class="nav-icon">📰</span>
        <span class="nav-title">${escapeHtml(src.source)}</span>
        <span class="nav-badge ${src.unread > 0 ? "badge-unread" : ""}">${src.unread > 0 ? src.unread : src.total}</span>
      `;

      li.addEventListener("click", () => {
        selectNavSource(src.source);
      });
      el.sourceList.appendChild(li);
    });
  }

  function clearActiveNavs() {
    document.querySelectorAll(".sidebar-nav .nav-item").forEach(item => {
      item.classList.remove("active");
    });
  }

  function selectNavView(viewName) {
    clearActiveNavs();
    state.currentView = viewName;
    state.currentCategory = null;
    state.currentSource = null;
    state.offset = 0;

    if (viewName === "all") {
      el.navAll.classList.add("active");
      el.contextLabel.textContent = "All Articles";
      state.currentFilter = "all";
      syncFilterButtons();
      switchToArticleView();
      loadArticles(true);
    } else if (viewName === "unread") {
      el.navUnread.classList.add("active");
      el.contextLabel.textContent = "Unread Articles";
      state.currentFilter = "unread";
      syncFilterButtons();
      switchToArticleView();
      loadArticles(true);
    } else if (viewName === "starred") {
      el.navStarred.classList.add("active");
      el.contextLabel.textContent = "Starred Articles";
      state.currentFilter = "starred";
      syncFilterButtons();
      switchToArticleView();
      loadArticles(true);
    } else if (viewName === "briefing") {
      el.navBriefing.classList.add("active");
      switchToBriefingView();
    }
  }

  function selectNavCategory(catName) {
    clearActiveNavs();
    state.currentView = "category";
    state.currentCategory = catName;
    state.currentSource = null;
    state.offset = 0;
    el.contextLabel.textContent = catName;

    // Highlight category in list
    document.querySelectorAll("#categoryList .nav-item").forEach(elItem => {
      if (elItem.querySelector(".nav-title").textContent === catName) {
        elItem.classList.add("active");
      }
    });

    switchToArticleView();
    loadArticles(true);
  }

  function selectNavSource(sourceName) {
    clearActiveNavs();
    state.currentView = "source";
    state.currentCategory = null;
    state.currentSource = sourceName;
    state.offset = 0;
    el.contextLabel.textContent = sourceName;

    document.querySelectorAll("#sourceList .nav-item").forEach(elItem => {
      if (elItem.querySelector(".nav-title").textContent === sourceName) {
        elItem.classList.add("active");
      }
    });

    switchToArticleView();
    loadArticles(true);
  }

  function syncFilterButtons() {
    document.querySelectorAll("#filterSegment .segment-btn").forEach(btn => {
      btn.classList.toggle("active", btn.dataset.filter === state.currentFilter);
    });
  }

  function switchToArticleView() {
    el.briefingViewContainer.style.display = "none";
    if (state.selectedArticle) {
      el.articleDetail.style.display = "block";
      el.readerEmptyState.style.display = "none";
    } else {
      el.articleDetail.style.display = "none";
      el.readerEmptyState.style.display = "flex";
    }
  }

  function switchToBriefingView() {
    el.articleDetail.style.display = "none";
    el.readerEmptyState.style.display = "none";
    el.briefingViewContainer.style.display = "block";
    loadLatestDailyBriefing();
  }

  // --------------------------------------------------------------------------
  // API Calls: Articles
  // --------------------------------------------------------------------------
  async function loadArticles(reset = false) {
    if (state.isLoadingArticles) return;
    state.isLoadingArticles = true;

    if (reset) {
      state.offset = 0;
      el.articleList.innerHTML = `
        <div class="loading-state">
          <div class="spinner"></div>
          <p>Loading intelligence articles...</p>
        </div>`;
    }

    try {
      const params = new URLSearchParams({
        filter: state.currentFilter,
        sort: state.currentSort,
        limit: state.limit,
        offset: state.offset
      });

      if (state.currentCategory) params.append("category", state.currentCategory);
      if (state.currentSource) params.append("source", state.currentSource);
      if (state.searchQuery.trim()) params.append("search", state.searchQuery.trim());

      const res = await fetch(`/api/articles?${params.toString()}`);
      const data = await res.json();

      if (!data.ok) throw new Error("Could not fetch articles");

      state.totalArticles = data.total;
      state.hasMore = data.has_more;
      el.contextCount.textContent = `${data.total} item${data.total === 1 ? "" : "s"}`;

      if (reset) {
        state.articles = data.articles;
        renderArticleList(data.articles);
        // Automatically select the first article if none selected
        if (data.articles.length > 0 && !state.selectedArticleId) {
          selectArticle(data.articles[0].id);
        } else if (data.articles.length === 0) {
          state.selectedArticle = null;
          state.selectedArticleId = null;
          el.articleDetail.style.display = "none";
          el.readerEmptyState.style.display = "flex";
        }
      } else {
        state.articles.push(...data.articles);
        appendArticleCards(data.articles);
      }
    } catch (err) {
      console.error(err);
      if (reset) {
        el.articleList.innerHTML = `
          <div class="loading-state">
            <p>Error loading articles: ${escapeHtml(err.message)}</p>
          </div>`;
      }
    } finally {
      state.isLoadingArticles = false;
    }
  }

  function renderArticleList(articles) {
    el.articleList.innerHTML = "";
    if (articles.length === 0) {
      el.articleList.innerHTML = `
        <div class="loading-state">
          <p>No articles match this filter.</p>
        </div>`;
      return;
    }
    appendArticleCards(articles);
  }

  function appendArticleCards(articles) {
    const fragment = document.createDocumentFragment();

    articles.forEach(article => {
      const card = document.createElement("div");
      card.className = "article-card";
      card.id = `card-${article.id}`;
      if (article.id === state.selectedArticleId) card.classList.add("selected");

      const isRead = article.is_read === 1;
      const isStarred = article.is_starred === 1;
      const priorityClass = (article.priority || "P3").toLowerCase();

      card.innerHTML = `
        <div class="card-top-row">
          <div class="card-source-info">
            ${!isRead ? '<span class="unread-dot"></span>' : ""}
            <span class="card-source">${escapeHtml(article.source || "Feed")}</span>
          </div>
          <div class="card-badges">
            <span class="priority-tag ${priorityClass}">${escapeHtml(article.priority || "P3")}</span>
          </div>
        </div>
        <h3 class="card-title">${escapeHtml(article.title)}</h3>
        <p class="card-snippet">${escapeHtml(article.summary || "")}</p>
        <div class="card-footer-row">
          <span class="card-time">${formatRelativeDate(article.published)}</span>
          <button class="card-star-btn ${isStarred ? "starred" : ""}" data-id="${article.id}" title="Toggle Star">
            <svg viewBox="0 0 24 24"><path d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z"/></svg>
          </button>
        </div>
      `;

      card.addEventListener("click", (e) => {
        if (e.target.closest(".card-star-btn")) {
          e.stopPropagation();
          toggleStarArticle(article.id);
          return;
        }
        selectArticle(article.id);
      });

      fragment.appendChild(card);
    });

    el.articleList.appendChild(fragment);
  }

  // --------------------------------------------------------------------------
  // Article Selection & Reader View (100% Complete Feed Extraction)
  // --------------------------------------------------------------------------
  async function selectArticle(articleId) {
    if (!articleId) return;
    state.selectedArticleId = articleId;

    // Visual selection in list
    document.querySelectorAll(".article-card").forEach(c => c.classList.remove("selected"));
    const activeCard = document.getElementById(`card-${articleId}`);
    if (activeCard) {
      activeCard.classList.add("selected");
      // Remove unread dot from card immediately
      const dot = activeCard.querySelector(".unread-dot");
      if (dot) dot.remove();
      // Scroll into view if needed
      activeCard.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }

    // Switch to detail view
    el.readerEmptyState.style.display = "none";
    el.articleDetail.style.display = "block";
    el.briefingViewContainer.style.display = "none";

    // Show loading skeleton in content wrap
    el.articleBodyContent.innerHTML = `
      <div class="loading-state">
        <div class="spinner"></div>
        <p>Extracting 100% full reader content...</p>
      </div>`;
    el.aiBriefingCard.style.display = "none";

    try {
      const res = await fetch(`/api/articles/${articleId}`);
      const data = await res.json();
      if (!data.ok) throw new Error("Article could not be loaded");

      const article = data.article;
      state.selectedArticle = article;

      // Update Header
      el.detailSource.textContent = article.source || "Feed";
      el.detailDate.textContent = formatRelativeDate(article.published);
      el.detailCategory.textContent = article.category || "General";
      el.detailPriority.textContent = article.priority || "P3";
      el.detailPriority.className = `detail-priority-badge ${article.priority.toLowerCase()}`;
      el.detailTitle.textContent = article.title;
      el.detailUrlLink.href = article.url;
      el.detailUrlText.textContent = article.url;

      // Update Star & Read toolbar states
      updateToolbarArticleStates(article);

      // Render AI Summary if present
      renderArticleAiSummary(article);

      // Render 100% complete article content
      renderArticleContent(article);

      // Scroll reader to top
      el.readerScrollView.scrollTop = 0;

      // Decrement unread counter in badge
      const curUnread = parseInt(el.badgeUnread.textContent, 10);
      if (curUnread > 0) el.badgeUnread.textContent = curUnread - 1;
    } catch (err) {
      console.error(err);
      el.articleBodyContent.innerHTML = `<p class="error">Failed to load article content: ${escapeHtml(err.message)}</p>`;
    }
  }

  function renderArticleContent(article) {
    if (state.readerModeFull && article.full_content && article.full_content.length > 50) {
      el.articleBodyContent.innerHTML = article.full_content;
    } else {
      // Fallback to feed content or summary
      const text = article.content || article.summary || "No content supplied in feed.";
      el.articleBodyContent.innerHTML = `<p>${escapeHtml(text)}</p>`;
    }
  }

  function updateToolbarArticleStates(article) {
    const isStarred = article.is_starred === 1;
    el.starIcon.setAttribute("fill", isStarred ? "var(--accent-gold)" : "currentColor");
    el.btnToggleStar.classList.toggle("starred", isStarred);

    const readIndicator = el.btnToggleRead.querySelector(".read-indicator-icon");
    if (readIndicator) {
      readIndicator.classList.toggle("unread", article.is_read === 0);
    }
  }

  function renderArticleAiSummary(article) {
    if (article.llm_summary && article.llm_summary.trim().length > 30) {
      el.aiBriefingCard.style.display = "block";
      el.briefingModelBadge.textContent = state.settings.provider === "openai" ? state.settings.openAiModel : state.settings.ollamaModel;

      // Format structured sections nicely
      let formatted = escapeHtml(article.llm_summary);
      formatted = formatted.replace(/(📌 WHAT HAPPENED:?)/g, "<h5>📌 What Happened</h5>");
      formatted = formatted.replace(/(🎯 WHY IT MATTERS:?)/g, "<h5>🎯 Why It Matters</h5>");
      formatted = formatted.replace(/(🔬 TECHNICAL TAKEAWAY:?)/g, "<h5>🔬 Technical Takeaway</h5>");
      formatted = formatted.replace(/(⚠️ EVIDENCE &amp; CAVEATS:?)/g, "<h5>⚠️ Evidence &amp; Caveats</h5>");
      formatted = formatted.replace(/\n\n+/g, "</p><p>");
      el.briefingCardBody.innerHTML = `<p>${formatted}</p>`;
      el.summarizeBtnText.textContent = "Re-summarize";
    } else {
      el.aiBriefingCard.style.display = "none";
      el.summarizeBtnText.textContent = "AI Briefing";
    }
  }

  // --------------------------------------------------------------------------
  // LLM Summarization Action ("✨ AI Briefing")
  // --------------------------------------------------------------------------
  async function triggerAiSummary() {
    if (!state.selectedArticle) {
      showToast("Select an article first");
      return;
    }

    const article = state.selectedArticle;
    el.btnSummarizeArticle.disabled = true;
    el.summarizeBtnText.textContent = "Analyzing...";
    showToast(`Generating AI briefing via ${state.settings.provider}...`);

    try {
      const payload = {
        provider: state.settings.provider,
        model: state.settings.provider === "openai" ? state.settings.openAiModel : state.settings.ollamaModel,
        base_url: state.settings.ollamaUrl,
        api_key: state.settings.openAiKey
      };

      const res = await fetch(`/api/articles/${article.id}/summarize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const data = await res.json();

      if (!data.ok) {
        throw new Error(data.error || "LLM request failed");
      }

      article.llm_summary = data.summary;
      renderArticleAiSummary(article);
      showToast("✨ AI Intelligence Briefing generated!");
    } catch (err) {
      console.error(err);
      showToast(`AI Briefing error: ${err.message}`, 4500);
    } finally {
      el.btnSummarizeArticle.disabled = false;
      el.summarizeBtnText.textContent = article.llm_summary ? "Re-summarize" : "AI Briefing";
    }
  }

  // --------------------------------------------------------------------------
  // Article State Updates (Star / Read)
  // --------------------------------------------------------------------------
  async function toggleStarArticle(articleId) {
    const article = state.articles.find(a => a.id === articleId) || state.selectedArticle;
    if (!article) return;

    const newStarred = article.is_starred === 1 ? 0 : 1;
    article.is_starred = newStarred;

    // Visual updates on card
    const card = document.getElementById(`card-${articleId}`);
    if (card) {
      const starBtn = card.querySelector(".card-star-btn");
      if (starBtn) starBtn.classList.toggle("starred", newStarred === 1);
    }

    // Visual update on toolbar if selected
    if (state.selectedArticle && state.selectedArticle.id === articleId) {
      updateToolbarArticleStates(article);
    }

    // Update starred count badge
    const curStarred = parseInt(el.badgeStarred.textContent, 10);
    el.badgeStarred.textContent = newStarred === 1 ? curStarred + 1 : Math.max(0, curStarred - 1);

    try {
      await fetch(`/api/articles/${articleId}/star`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_starred: newStarred === 1 })
      });
    } catch (e) {
      console.error(e);
    }
  }

  async function toggleReadArticle(articleId) {
    const article = state.articles.find(a => a.id === articleId) || state.selectedArticle;
    if (!article) return;

    const newRead = article.is_read === 1 ? 0 : 1;
    article.is_read = newRead;

    const card = document.getElementById(`card-${articleId}`);
    if (card) {
      const srcInfo = card.querySelector(".card-source-info");
      const dot = card.querySelector(".unread-dot");
      if (newRead === 0 && !dot && srcInfo) {
        const newDot = document.createElement("span");
        newDot.className = "unread-dot";
        srcInfo.prepend(newDot);
      } else if (newRead === 1 && dot) {
        dot.remove();
      }
    }

    if (state.selectedArticle && state.selectedArticle.id === articleId) {
      updateToolbarArticleStates(article);
    }

    const curUnread = parseInt(el.badgeUnread.textContent, 10);
    el.badgeUnread.textContent = newRead === 0 ? curUnread + 1 : Math.max(0, curUnread - 1);

    try {
      await fetch(`/api/articles/${articleId}/read`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_read: newRead === 1 })
      });
    } catch (e) {
      console.error(e);
    }
  }

  async function markAllAsRead() {
    const targetCategory = state.currentCategory;
    const targetSource = state.currentSource;

    try {
      await fetch("/api/mark-all-read", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ category: targetCategory, source: targetSource })
      });
      showToast("Marked all as read");
      loadFeeds();
      loadArticles(true);
    } catch (err) {
      showToast("Failed to mark read");
    }
  }

  // --------------------------------------------------------------------------
  // Feed Refresh
  // --------------------------------------------------------------------------
  function setRefreshSpinning(spinning) {
    state.isFetchingFeeds = spinning;
    el.btnRefresh.classList.toggle("spinning", spinning);
    el.sidebarStatus.textContent = spinning ? "Fetching feeds..." : "Updated";
  }

  async function triggerRefreshFeeds() {
    if (state.isFetchingFeeds) {
      showToast("Refresh already in progress...");
      return;
    }

    setRefreshSpinning(true);
    showToast("Checking 80+ intelligence feeds in background...");

    try {
      await fetch("/api/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ days: state.settings.fetchDays })
      });

      // Poll refresh status
      pollRefreshStatus();
    } catch (err) {
      setRefreshSpinning(false);
      showToast("Refresh failed to start");
    }
  }

  function pollRefreshStatus() {
    const interval = setInterval(async () => {
      try {
        const res = await fetch("/api/refresh/status");
        const data = await res.json();
        if (data.ok && data.fetch_state) {
          if (!data.fetch_state.is_fetching) {
            clearInterval(interval);
            setRefreshSpinning(false);
            const stats = data.fetch_state.last_stats;
            const newCount = stats ? stats.new : 0;
            showToast(`Feed refresh complete! (${newCount} new articles)`);
            loadFeeds();
            loadArticles(true);
          }
        }
      } catch (e) {
        clearInterval(interval);
        setRefreshSpinning(false);
      }
    }, 2000);
  }

  // --------------------------------------------------------------------------
  // Daily Executive Briefing
  // --------------------------------------------------------------------------
  async function loadLatestDailyBriefing() {
    el.briefingMarkdownContent.innerHTML = `
      <div class="loading-state">
        <div class="spinner"></div>
        <p>Loading executive briefing report...</p>
      </div>`;

    try {
      const res = await fetch("/api/briefing/latest");
      const data = await res.json();

      if (data.ok && data.markdown) {
        renderBriefingMarkdown(data.markdown);
      } else {
        // Generate one automatically
        generateDailyBriefing();
      }
    } catch (err) {
      generateDailyBriefing();
    }
  }

  async function generateDailyBriefing() {
    el.btnGenerateBriefingNow.disabled = true;
    el.briefingMarkdownContent.innerHTML = `
      <div class="loading-state">
        <div class="spinner"></div>
        <p>Synthesizing daily technology & scientific intelligence briefing...</p>
      </div>`;

    try {
      const res = await fetch("/api/briefing/generate?days=1", { method: "POST" });
      const data = await res.json();
      if (!data.ok) throw new Error("Briefing synthesis failed");

      renderBriefingMarkdown(data.markdown);
      showToast(`Daily briefing ready! (${data.articles_count} stories categorized)`);
    } catch (err) {
      el.briefingMarkdownContent.innerHTML = `<p class="error">Failed to generate briefing: ${escapeHtml(err.message)}</p>`;
    } finally {
      el.btnGenerateBriefingNow.disabled = false;
    }
  }

  function renderBriefingMarkdown(md) {
    el.briefingMarkdownContent.innerHTML = parseMarkdown(md);

    el.btnDownloadBriefingMd.onclick = () => {
      const blob = new Blob([md], { type: "text/markdown" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `briefing-${new Date().toISOString().slice(0, 10)}.md`;
      a.click();
    };
  }

  // --------------------------------------------------------------------------
  // Keyboard Navigation (Reeder shortcuts)
  // --------------------------------------------------------------------------
  function setupKeyboardShortcuts() {
    window.addEventListener("keydown", (e) => {
      // Ignore if typing inside input or textarea
      if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
        if (e.key === "Escape") document.activeElement.blur();
        return;
      }

      if (e.key === "Escape") {
        el.settingsModal.style.display = "none";
        el.helpModal.style.display = "none";
        return;
      }

      const key = e.key.toLowerCase();

      // Next article (J or ArrowDown)
      if (key === "j" || e.key === "ArrowDown") {
        e.preventDefault();
        navigateArticles(1);
      }
      // Previous article (K or ArrowUp)
      else if (key === "k" || e.key === "ArrowUp") {
        e.preventDefault();
        navigateArticles(-1);
      }
      // Toggle Star (S)
      else if (key === "s") {
        e.preventDefault();
        if (state.selectedArticleId) toggleStarArticle(state.selectedArticleId);
      }
      // Toggle Read / Unread (M or U)
      else if (key === "m" || key === "u") {
        e.preventDefault();
        if (state.selectedArticleId) toggleReadArticle(state.selectedArticleId);
      }
      // AI Briefing (B)
      else if (key === "b") {
        e.preventDefault();
        triggerAiSummary();
      }
      // Open in Browser (O)
      else if (key === "o") {
        e.preventDefault();
        if (state.selectedArticle && state.selectedArticle.url) {
          window.open(state.selectedArticle.url, "_blank");
        }
      }
      // Refresh (R)
      else if (key === "r") {
        e.preventDefault();
        triggerRefreshFeeds();
      }
      // Search Focus (/)
      else if (e.key === "/") {
        e.preventDefault();
        el.searchInput.focus();
      }
      // Help Modal (?)
      else if (e.key === "?") {
        e.preventDefault();
        el.helpModal.style.display = el.helpModal.style.display === "none" ? "flex" : "none";
      }
      // Mark All Read (Shift + A)
      else if (e.shiftKey && key === "a") {
        e.preventDefault();
        markAllAsRead();
      }
    });
  }

  function navigateArticles(direction) {
    if (!state.articles.length) return;
    const currentIndex = state.articles.findIndex(a => a.id === state.selectedArticleId);
    let nextIndex = currentIndex + direction;

    if (nextIndex < 0) nextIndex = 0;
    if (nextIndex >= state.articles.length) nextIndex = state.articles.length - 1;

    if (nextIndex !== currentIndex && state.articles[nextIndex]) {
      selectArticle(state.articles[nextIndex].id);
    }
  }

  // --------------------------------------------------------------------------
  // Event Listeners Initialization
  // --------------------------------------------------------------------------
  function setupEventListeners() {
    // Sidebar Views
    el.navAll.addEventListener("click", () => selectNavView("all"));
    el.navUnread.addEventListener("click", () => selectNavView("unread"));
    el.navStarred.addEventListener("click", () => selectNavView("starred"));
    el.navBriefing.addEventListener("click", () => selectNavView("briefing"));

    // Actions
    el.btnRefresh.addEventListener("click", triggerRefreshFeeds);
    el.btnMarkAllRead.addEventListener("click", markAllAsRead);
    el.btnGenerateBriefingNow.addEventListener("click", generateDailyBriefing);

    // Sidebar Toggle
    el.btnToggleSidebar.addEventListener("click", () => {
      el.sidebarPane.classList.toggle("collapsed");
    });

    // Reader Toolbar
    el.btnSummarizeArticle.addEventListener("click", triggerAiSummary);
    el.btnToggleStar.addEventListener("click", () => {
      if (state.selectedArticleId) toggleStarArticle(state.selectedArticleId);
    });
    el.btnToggleRead.addEventListener("click", () => {
      if (state.selectedArticleId) toggleReadArticle(state.selectedArticleId);
    });
    el.btnOpenBrowser.addEventListener("click", () => {
      if (state.selectedArticle && state.selectedArticle.url) {
        window.open(state.selectedArticle.url, "_blank");
      }
    });
    el.btnCopyLink.addEventListener("click", () => {
      if (state.selectedArticle && state.selectedArticle.url) {
        navigator.clipboard.writeText(state.selectedArticle.url);
        showToast("Link copied to clipboard");
      }
    });

    // 100% Complete Feed / Full Reader Mode Toggle
    el.btnFullReaderMode.addEventListener("click", () => {
      state.readerModeFull = !state.readerModeFull;
      el.btnFullReaderMode.classList.toggle("mode-active", state.readerModeFull);
      showToast(state.readerModeFull ? "100% Complete Reader View enabled" : "Feed summary view enabled");
      if (state.selectedArticle) renderArticleContent(state.selectedArticle);
    });

    // Font family & Size
    el.fontFamilySelect.addEventListener("change", (e) => {
      applyFont(e.target.value);
      localStorage.setItem("reeder_settings", JSON.stringify(state.settings));
    });

    const fontSizes = ["font-size-sm", "font-size-md", "font-size-lg", "font-size-xl"];
    el.btnFontDecr.addEventListener("click", () => {
      const idx = fontSizes.indexOf(state.settings.fontSize);
      if (idx > 0) {
        applyFontSize(fontSizes[idx - 1]);
        localStorage.setItem("reeder_settings", JSON.stringify(state.settings));
      }
    });
    el.btnFontIncr.addEventListener("click", () => {
      const idx = fontSizes.indexOf(state.settings.fontSize);
      if (idx < fontSizes.length - 1) {
        applyFontSize(fontSizes[idx + 1]);
        localStorage.setItem("reeder_settings", JSON.stringify(state.settings));
      }
    });

    // Filters & Sorting
    el.filterSegment.addEventListener("click", (e) => {
      const btn = e.target.closest(".segment-btn");
      if (!btn) return;
      state.currentFilter = btn.dataset.filter;
      syncFilterButtons();
      loadArticles(true);
    });

    el.sortSelect.addEventListener("change", (e) => {
      state.currentSort = e.target.value;
      loadArticles(true);
    });

    // Search with debounce
    let searchTimeout;
    el.searchInput.addEventListener("input", (e) => {
      clearTimeout(searchTimeout);
      searchTimeout = setTimeout(() => {
        state.searchQuery = e.target.value;
        loadArticles(true);
      }, 250);
    });

    el.btnClearSearch.addEventListener("click", () => {
      el.searchInput.value = "";
      state.searchQuery = "";
      loadArticles(true);
    });

    // Infinite scroll on article cards
    el.articleList.addEventListener("scroll", () => {
      if (state.isLoadingArticles || !state.hasMore) return;
      const { scrollTop, scrollHeight, clientHeight } = el.articleList;
      if (scrollTop + clientHeight >= scrollHeight - 120) {
        state.offset += state.limit;
        loadArticles(false);
      }
    });

    // Modals
    el.btnSettings.addEventListener("click", () => {
      el.settingsModal.style.display = "flex";
    });
    el.btnCloseSettings.addEventListener("click", () => {
      el.settingsModal.style.display = "none";
    });
    el.btnSaveSettings.addEventListener("click", savePreferences);
    el.settingProvider.addEventListener("change", updateProviderSettingVisibility);

    el.themeSegment.addEventListener("click", (e) => {
      const btn = e.target.closest(".segment-btn");
      if (btn) applyTheme(btn.dataset.theme);
    });

    el.btnHelp.addEventListener("click", () => {
      el.helpModal.style.display = "flex";
    });
    el.btnCloseHelp.addEventListener("click", () => {
      el.helpModal.style.display = "none";
    });

    // Close modals when clicking overlay
    [el.settingsModal, el.helpModal].forEach(modal => {
      modal.addEventListener("click", (e) => {
        if (e.target === modal) modal.style.display = "none";
      });
    });
  }

  // --------------------------------------------------------------------------
  // Application Boot
  // --------------------------------------------------------------------------
  function init() {
    loadPreferences();
    setupEventListeners();
    setupKeyboardShortcuts();
    loadFeeds();
    loadArticles(true);
  }

  // Launch on DOM ready
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

})();
