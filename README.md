# Briefly ⚡️

> A beautiful, distraction-free macOS RSS reader inspired by [Reeder](https://reederapp.com/), featuring **100% complete feed extraction** (no truncated feeds or paywalls), on-demand **AI executive briefings**, and a curated library of **82 high-signal intelligence feeds** across AI, Cybersecurity, Networking, Medical Breakthroughs, and Robotics.

![Briefly macOS Architecture](https://img.shields.io/badge/macOS-Briefly%20(Reeder%20Style)-0071e3?style=flat&logo=apple)
![Complete Feeds](https://img.shields.io/badge/Feeds-100%25%20Complete%20Extraction-success)
![No Subscription](https://img.shields.io/badge/Subscription-None%20(100%25%20Free)-green)
![Local LLM](https://img.shields.io/badge/AI-Ollama%20%7C%20OpenAI-purple)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)

---

## ✨ Features

- **macOS Native 3-Pane Reeder Experience**:
  - **Sidebar**: Smart feeds (*All Articles*, *Unread*, *Starred*, *Daily Briefing*), collapsible category folders, and individual subscriptions with live unread counts.
  - **Article Stream**: Instant live search (<kbd>/</kbd>), filter tabs (*All* / *Unread* / *Starred*), triage priority badges (`P0` Critical, `P1` Major, `P2` Research), and sort controls.
  - **Reader View**: Magazine-quality typography (SF Pro, New York Serif, SF Mono) with responsive imagery, distraction-free reading, and font size scaling (<kbd>A-</kbd> / <kbd>A+</kbd>).

- **100% Complete Feeds (Zero Paywall / Truncation)**:
  - Built-in full article reader extraction powered by **Trafilatura**. Even if an RSS feed only publishes a 2-line snippet, clicking an article instantly fetches and renders the complete, clean article body without ads, trackers, or popups.

- **✨ AI Intelligence Briefings on Demand**:
  - One-click or <kbd>B</kbd> key to trigger an executive intelligence summary of any article with structured sections:
    - 📌 **WHAT HAPPENED**
    - 🎯 **WHY IT MATTERS**
    - 🔬 **TECHNICAL TAKEAWAY**
    - ⚠️ **EVIDENCE & CAVEATS**
  - Works out-of-the-box with **Local Ollama** (`llama3.1`, `deepseek-r1`, `mistral`, `phi4`) for 100% privacy and zero API keys needed, as well as cloud **OpenAI / compatible** endpoints (`gpt-4o-mini`, `gpt-4o`).
  - **Daily Executive Briefing**: Generates domain-classified intelligence reports exportable to Markdown and HTML.

- **Classic Reeder Keyboard Shortcuts**:
  - <kbd>J</kbd> / <kbd>↓</kbd>: Next article
  - <kbd>K</kbd> / <kbd>↑</kbd>: Previous article
  - <kbd>S</kbd>: Toggle star / bookmark
  - <kbd>M</kbd> or <kbd>U</kbd>: Toggle read / unread
  - <kbd>B</kbd>: Generate AI intelligence briefing
  - <kbd>O</kbd>: Open original link in Safari
  - <kbd>R</kbd>: Refresh all feeds in the background
  - <kbd>/</kbd>: Focus search bar
  - <kbd>Shift + A</kbd>: Mark all articles in current view as read
  - <kbd>?</kbd>: Keyboard shortcuts cheat-sheet

- **Expanded 82-Feed Intelligence OPML**:
  - **AI / LLMs & Machine Learning**: OpenAI, Google DeepMind, Google Research, Hugging Face, Microsoft Research, Lil'Log (Lilian Weng), Ahead of AI (Sebastian Raschka), The Gradient, BAIR, Stanford HAI, Latent Space, Simon Willison, Jay Alammar, MIT AI News, arXiv (`cs.AI`, `cs.LG`, `cs.CL`, `cs.CV`).
  - **Cybersecurity, Hacking & Breaches**: Krebs on Security, The Hacker News, BleepingComputer, Google Project Zero, Schneier on Security, CISA Cybersecurity Advisories, SANS Internet Storm Center, Unit 42, SentinelOne Labs, Microsoft Threat Intelligence, Troy Hunt (Have I Been Pwned), Check Point Research, Sophos X-Ops, The DFIR Report, PortSwigger Research, Dark Reading, SecurityWeek, Citizen Lab, Red Canary.
  - **Networking & Infrastructure**: Cloudflare Blog, Tailscale, APNIC, RIPE Labs, Packet Pushers, Fastly, Cisco Networking, Daniel Stenberg (cURL / HTTP/3), Internet Society (ISOC), ipSpace.
  - **Medical Breakthroughs & Healthcare AI**: Nature Medicine, New England Journal of Medicine (NEJM), The Lancet, STAT News, Science Translational Medicine, NIH News Releases, Fierce Biotech, Medical Xpress, JMIR, ScienceDaily Health & Medicine.
  - **Robotics & Autonomous Systems**: IEEE Spectrum Robotics, The Robot Report, RoboHub, Boston Dynamics, Robotics Business Review, ROS Discourse, arXiv `cs.RO`.
  - **Science & Computing**: Nature, Quanta Magazine, Phys.org, NASA, GitHub Blog, Hacker News, InfoQ, Kubernetes, Docker, AWS ML, MIT Technology Review.

---

## 🚀 Getting Started

### 1. Installation

```bash
# Clone the repository
git clone https://github.com/itbrahmastra/briefly.git
cd briefly

# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## 🖥 Running Briefly

### Option A: Launch Native macOS Window (PyWebView Cocoa)

```bash
python3 mac_reader.py
```
This launches a native Cocoa window using WebKit with native traffic lights, dark mode vibrancy support, and keyboard shortcuts.

### Option B: Launch in Web Browser (Safari / Chrome)

```bash
python3 mac_reader.py --browser
```
Opens Briefly in your default browser at `http://127.0.0.1:8520`.

### Option C: Run Headless CLI Briefing Generator

```bash
# Generate today's briefing
python3 briefing.py --days 1

# Generate briefing with Ollama summaries
python3 briefing.py --days 1 --ollama --model llama3.1
```
Reports are automatically saved to `briefings/` as both `.md` and `.html`.

---

## 📦 Compiling Standalone macOS App (`Briefly.app`)

To compile Briefly into an independent macOS `.app` that can be dragged into `/Applications` or pinned to your Dock:

```bash
# Build the standalone macOS app
pyinstaller Briefly.spec --clean --noconfirm
```

The compiled application will be in **`dist/Briefly.app`**.

To test and open the app:
```bash
open dist/Briefly.app
```

---

## 🤖 AI Briefing Configuration

Briefly supports both local and cloud LLMs for one-click summarization:

### 1. Local Ollama (Recommended — 100% Free & Private)
1. Install Ollama from [ollama.com](https://ollama.com/).
2. Pull your model:
   ```bash
   ollama pull llama3.1
   # or
   ollama pull mistral
   # or
   ollama pull deepseek-r1
   ```
3. In Briefly, click **Preferences** (bottom left) and verify the Host URL (`http://localhost:11434`) and Model (`llama3.1`).

### 2. Cloud OpenAI / Compatible API
1. In Briefly, click **Preferences**.
2. Select **OpenAI / Compatible API**.
3. Enter your API key (`sk-...`) and model (`gpt-4o-mini` or `gpt-4o`).

---

## 🧪 Testing

Run the automated test suite:

```bash
PYTHONPATH=. .venv/bin/pytest tests/test_reeder_app.py -v
```

---

## 📂 Project Structure

```
briefly/
├── mac_reader.py                  # macOS App launcher (PyWebView + FastAPI)
├── api.py                         # FastAPI backend REST API
├── briefing.py                    # Feed engine, classifier, SQLite & LLM summarizer
├── Briefly.spec                   # PyInstaller configuration for Briefly.app
├── personal_technology_...opml    # 82 curated high-signal intelligence feeds
├── static/
│   ├── index.html                 # 3-pane macOS Reeder UI
│   ├── style.css                  # Apple design system, SF Pro typography & translucency
│   ├── app.js                     # State management, shortcuts, reader & AI briefing
│   ├── icon.icns                  # macOS high-resolution app icon
│   └── icon.png                   # 512x512 logo
├── tests/
│   └── test_reeder_app.py         # Unit & integration tests
├── requirements.txt               # Dependencies
└── README.md                      # Documentation
```

---

## 📄 License

MIT License. Feel free to use, modify, and distribute.
