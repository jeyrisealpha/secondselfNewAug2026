# SecondSelf — System Architecture

> **Your Personal AI Second Brain**  
> Capture → Classify → Link → Visualize → Ask → Deploy

---

## 1. Executive Summary

SecondSelf is a personal knowledge system that turns scattered notes, links, and files into a self-organizing, queryable brain. Unlike traditional notes apps, it uses AI to classify content (PARA), auto-link related items via embeddings, render an interactive knowledge graph, and answer natural-language questions from your own accumulated knowledge.

The system is built incrementally over four weeks, with each week's output feeding the next. The final product is a Streamlit web app deployed to a public URL.

---

## 2. Design Principles

| Principle | Description |
|-----------|-------------|
| **Capture first** | One command saves anything; no friction at input |
| **AI organizes** | Humans capture; the system classifies, tags, and links |
| **Local-first storage** | Notes live as plain files in `raw/` and `wiki/` — no database required for MVP |
| **Incremental build** | Each week is a shippable milestone with real data, not dummy fixtures |
| **Free-tier AI** | Groq/Llama 3 for classification; sentence-transformers locally for embeddings |
| **Single deployable app** | Week 4 unifies graph + Q&A in one Streamlit experience |

---

## 3. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           USER INTERACTION LAYER                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐ │
│  │ CLI Capture  │  │ Streamlit UI │  │ Graph View   │  │ Ask Search Bar   │ │
│  │ capture.py   │  │ app.py       │  │ (vis-network)│  │ ask.py           │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └────────┬─────────┘ │
└─────────┼─────────────────┼─────────────────┼───────────────────┼─────────┘
          │                 │                 │                   │
┌─────────▼─────────────────▼─────────────────▼───────────────────▼─────────┐
│                         PROCESSING PIPELINE                                  │
│  ┌────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ Capture    │→ │ Classify    │→ │ Link        │→ │ Graph Builder       │ │
│  │ Module     │  │ (PARA+LLM)  │  │ (Embeddings)│  │ build_graph.py      │ │
│  └────────────┘  └─────────────┘  └─────────────┘  └─────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
          │                 │                 │                   │
┌─────────▼─────────────────▼─────────────────▼───────────────────▼─────────┐
│                           DATA LAYER                                         │
│  ┌────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ raw/       │  │ wiki/       │  │ graph.json  │  │ embeddings cache    │ │
│  │ (captures) │  │ (organized) │  │ (nodes/edges)│ │ (optional .npy/.pkl)│ │
│  └────────────┘  └─────────────┘  └─────────────┘  └─────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
          │
┌─────────▼───────────────────────────────────────────────────────────────────┐
│                         EXTERNAL SERVICES                                    │
│  ┌────────────────────┐  ┌────────────────────┐  ┌────────────────────────┐ │
│  │ Groq API           │  │ sentence-transformers│  │ Streamlit Cloud /     │ │
│  │ (Llama 3 classify  │  │ (local embeddings)  │  │ HF Spaces (deploy)    │ │
│  │  + Q&A synthesis)  │  │                      │  │                       │ │
│  └────────────────────┘  └────────────────────┘  └────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. System Data Flow

### 4.1 End-to-End Pipeline

```
[User Input: note | URL | file]
        │
        ▼
┌───────────────────┐
│  capture.py       │  → raw/{timestamp}_{uuid}.{ext}
│  - timestamp      │     metadata: id, captured_at, source_type
│  - unique ID      │
│  - raw content    │
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  classify.py      │  → wiki/{para_category}/{slug}.md
│  - Groq/Llama 3   │     frontmatter: category, tags, summary, links
│  - PARA category  │
│  - tags, summary  │
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  link.py          │  → updates wiki/*.md with [[related-note]] links
│  - embed note     │     similarity threshold (e.g. 0.75)
│  - compare corpus │
│  - insert links   │
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  build_graph.py   │  → graph.json { nodes[], edges[] }
│  - parse wiki     │
│  - extract links  │
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  app.py           │  → Interactive UI + ask()
│  - render graph   │
│  - Q&A search     │
└───────────────────┘
```

### 4.2 Ask Flow (Retrieval-Augmented Generation)

```
[User Question]
        │
        ▼
┌───────────────────┐
│  Embed question   │  sentence-transformers
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  Top-K retrieval  │  cosine similarity vs wiki note embeddings
│  (K = 5–10)       │
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  Build context    │  concatenate retrieved note content + metadata
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  LLM synthesis    │  Groq/Llama 3 with system prompt:
│  ask()            │  "Answer ONLY from provided context"
└─────────┬─────────┘
          │
          ▼
[Answer + source citations]
```

---

## 5. Component Architecture

### 5.1 Week 1 — Capture Module (`capture.py`)

**Purpose:** Single entry point for ingesting any content type into `raw/`.

**Responsibilities:**
- Accept CLI arguments: `--note`, `--url`, `--file`
- Generate ISO 8601 timestamp + UUID v4
- Normalize and persist raw content with consistent naming
- Support text notes, URLs (fetch title/snippet optional), and binary files (PDF, images)

**Interface:**

```python
def capture_note(text: str) -> str: ...
def capture_url(url: str) -> str: ...
def capture_file(path: str) -> str: ...
def capture(content_type: str, content: str | Path) -> CaptureRecord: ...
```

**Data Model — Raw Capture:**

```yaml
# Stored as raw/{timestamp}_{id}.md or .txt or original extension
---
id: "550e8400-e29b-41d4-a716-446655440000"
captured_at: "2026-07-23T18:30:00Z"
source_type: note | url | file
original_filename: null | "doc.pdf"
---
{raw content body}
```

**File Naming Convention:**
```
raw/20260723_183000_550e8400-e29b-41d4-a716-446655440000.md
```

---

### 5.2 Week 2 — Classification Module (`classify.py`)

**Purpose:** Transform raw captures into organized wiki notes using PARA + LLM.

**PARA Framework Mapping:**

| Category | Meaning | Example |
|----------|---------|---------|
| **Projects** | Active work with deadlines | "Build SecondSelf app" |
| **Areas** | Ongoing responsibilities | "Health", "Finances" |
| **Resources** | Reference material | "Python async patterns" |
| **Archives** | Inactive/completed | "Old job notes" |

**LLM Prompt Structure:**

```
System: You are a knowledge organizer. Classify content using PARA.
Return JSON: { "category": "...", "tags": [...], "summary": "..." }

User: {raw capture content}
```

**Interface:**

```python
def classify_raw(raw_path: Path) -> ClassificationResult: ...
def process_all_unclassified() -> list[Path]: ...
def move_to_wiki(raw_path: Path, result: ClassificationResult) -> Path: ...
```

**Wiki Note Format:**

```markdown
---
id: "550e8400-e29b-41d4-a716-446655440000"
category: Resources
tags: [python, async, reference]
summary: "Notes on Python asyncio patterns"
links: []
source_raw: "raw/20260723_183000_550e8400....md"
created_at: "2026-07-23T18:35:00Z"
---

# {auto-generated or first-line title}

{processed content}

## Related
<!-- auto-populated by link.py -->
```

**Wiki Folder Structure:**

```
wiki/
├── Projects/
├── Areas/
├── Resources/
└── Archives/
```

---

### 5.3 Week 2 — Linking Module (`link.py`)

**Purpose:** Discover semantic relationships and insert bidirectional links.

**Embedding Strategy:**

| Aspect | Choice |
|--------|--------|
| Model | `all-MiniLM-L6-v2` (384-dim, fast, good quality) |
| Input text | title + summary + first 512 tokens of body |
| Similarity | cosine similarity |
| Threshold | 0.75 (tunable) |
| Max links per note | 5 (prevent graph clutter) |

**Interface:**

```python
def embed_text(text: str) -> np.ndarray: ...
def embed_note(note_path: Path) -> np.ndarray: ...
def find_similar(note_embedding: np.ndarray, corpus: list) -> list[tuple[Path, float]]: ...
def insert_links(note_path: Path, related: list[Path]) -> None: ...
def process_wiki() -> None: ...
```

**Link Format (Markdown wikilinks):**

```markdown
## Related
- [[Resources/python-async-patterns]]
- [[Projects/secondself-build]]
```

**Embedding Cache (optional optimization):**

```
.cache/
├── embeddings.npy      # matrix of all note embeddings
└── note_index.json     # path → row index mapping
```

---

### 5.4 Week 3 — Graph Builder (`build_graph.py`)

**Purpose:** Convert wiki notes + links into a portable graph JSON for visualization.

**Graph Schema:**

```json
{
  "nodes": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "label": "Python Async Patterns",
      "category": "Resources",
      "tags": ["python", "async"],
      "summary": "Notes on Python asyncio patterns",
      "content_preview": "First 200 chars...",
      "path": "wiki/Resources/python-async-patterns.md"
    }
  ],
  "edges": [
    {
      "source": "uuid-a",
      "target": "uuid-b",
      "type": "wikilink | semantic",
      "weight": 0.82
    }
  ],
  "metadata": {
    "generated_at": "2026-07-23T20:00:00Z",
    "node_count": 15,
    "edge_count": 23
  }
}
```

**Interface:**

```python
def parse_wiki_notes(wiki_dir: Path) -> list[Node]: ...
def extract_links(note: Node) -> list[Edge]: ...
def build_graph(wiki_dir: Path) -> Graph: ...
def export_json(graph: Graph, output: Path) -> None: ...
```

**Edge Types:**
- `wikilink` — explicit `[[note]]` references in markdown
- `semantic` — embedding similarity above threshold (from link.py metadata)

---

### 5.5 Week 3 — Graph Visualization (Frontend in `app.py`)

**Purpose:** Render an interactive, explorable knowledge graph.

**Technology:** vis-network (recommended) or Cytoscape.js embedded via Streamlit `components.html`

**Visual Design:**

| Element | Behavior |
|---------|----------|
| Nodes | Sized by link count; colored by PARA category |
| Edges | Curved lines; opacity by weight |
| Hover | Popup with title, summary, tags, content preview |
| Interaction | Drag nodes, zoom, pan, click to focus neighborhood |
| Animation | Subtle pulse on newly added nodes (optional) |

**Category Color Map:**

```
Projects  → #FF6B6B (red)
Areas     → #4ECDC4 (teal)
Resources → #45B7D1 (blue)
Archives  → #96CEB4 (green)
```

**Streamlit Integration Pattern:**

```python
import streamlit.components.v1 as components

def render_graph(graph_json: dict) -> None:
    html = generate_vis_network_html(graph_json)
    components.html(html, height=600, scrolling=False)
```

---

### 5.6 Week 4 — Ask Module (`ask.py`)

**Purpose:** Natural-language Q&A over personal knowledge via RAG.

**RAG Pipeline Steps:**

1. **Query embedding** — same model as link.py for consistency
2. **Retrieval** — top-K notes by cosine similarity (K=5–10)
3. **Context assembly** — format retrieved notes with titles and summaries
4. **LLM synthesis** — Groq with strict grounding prompt
5. **Response** — answer text + list of source note paths

**Interface:**

```python
def retrieve(question: str, k: int = 7) -> list[RetrievedNote]: ...
def synthesize(question: str, context: list[RetrievedNote]) -> Answer: ...
def ask(question: str) -> Answer: ...
```

**System Prompt (grounding):**

```
You are SecondSelf, answering questions using ONLY the user's personal notes
provided below. If the notes don't contain enough information, say so clearly.
Always cite which notes you used. Do not invent facts.
```

**Answer Model:**

```python
@dataclass
class Answer:
    text: str
    sources: list[SourceNote]  # path, title, relevance_score
    confidence: str            # "high" | "partial" | "insufficient"
```

---

### 5.7 Week 4 — Streamlit App (`app.py`)

**Purpose:** Unified web UI combining graph visualization and Q&A.

**Layout:**

```
┌────────────────────────────────────────────────────────────┐
│  🧠 SecondSelf — Your Personal AI Second Brain             │
├────────────────────────────────────────────────────────────┤
│  [Ask anything about your knowledge...        ] [Ask]      │
│  Answer panel (expandable sources)                         │
├────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────┐  │
│  │                                                      │  │
│  │           Interactive Knowledge Graph                │  │
│  │           (vis-network, 600px height)                │  │
│  │                                                      │  │
│  └──────────────────────────────────────────────────────┘  │
├────────────────────────────────────────────────────────────┤
│  Sidebar: Stats | Rebuild Graph | Settings                 │
│  - Total notes: 15    - Categories breakdown               │
│  - [Refresh Graph]  - Similarity threshold slider        │
└────────────────────────────────────────────────────────────┘
```

**App Responsibilities:**
- Load `graph.json` on startup
- Render graph via embedded HTML/JS
- Wire search bar to `ask()`
- Display answers with clickable source links
- Sidebar stats and pipeline refresh triggers

---

## 6. Repository Structure

```
secondself/
├── raw/                          # Week 1: immutable raw captures
│   └── {timestamp}_{uuid}.{ext}
├── wiki/                         # Week 2: organized, linked notes
│   ├── Projects/
│   ├── Areas/
│   ├── Resources/
│   └── Archives/
├── .cache/                       # Optional: embedding cache
│   ├── embeddings.npy
│   └── note_index.json
├── capture.py                    # Week 1: CLI capture entry point
├── classify.py                   # Week 2.1: PARA classification
├── link.py                       # Week 2.2: embedding + auto-link
├── build_graph.py                # Week 3.1: wiki → graph.json
├── graph.json                    # Week 3: exported graph (generated)
├── ask.py                        # Week 4.1: RAG Q&A
├── app.py                        # Week 4.2: Streamlit UI
├── pipeline.py                   # Optional: orchestrate full pipeline
├── config.py                     # Shared constants, paths, thresholds
├── requirements.txt
├── .env.example                  # GROQ_API_KEY placeholder
├── .gitignore
├── README.md
├── architecture.md               # This document
├── implementation-plan.md
└── edge-case.md
```

---

## 7. Technology Stack

| Layer | Technology | Rationale |
|-------|------------|-----------|
| Language | Python 3.10+ | Ecosystem for ML, LLM, Streamlit |
| Capture CLI | `argparse` / `click` | Simple one-command interface |
| LLM | Groq API + Llama 3 | Free tier, fast inference |
| Embeddings | `sentence-transformers` | Local, free, no API cost |
| Vector ops | `numpy`, `scikit-learn` | Cosine similarity |
| Graph viz | vis-network (JS) | Force-directed, hover, drag |
| Web UI | Streamlit | Rapid full-stack in Python |
| Deployment | Streamlit Cloud / HF Spaces | Free public URL |
| File format | Markdown + YAML frontmatter | Human-readable, git-friendly |

**Core Dependencies (`requirements.txt`):**

```
streamlit>=1.28.0
groq>=0.4.0
sentence-transformers>=2.2.0
numpy>=1.24.0
scikit-learn>=1.3.0
python-frontmatter>=1.0.0
python-dotenv>=1.0.0
requests>=2.31.0
PyPDF2>=3.0.0          # optional: PDF text extraction
```

---

## 8. Configuration & Environment

**`config.py` — Central Constants:**

```python
RAW_DIR = Path("raw")
WIKI_DIR = Path("wiki")
GRAPH_PATH = Path("graph.json")
CACHE_DIR = Path(".cache")

SIMILARITY_THRESHOLD = 0.75
MAX_LINKS_PER_NOTE = 5
RETRIEVAL_TOP_K = 7

GROQ_MODEL = "llama3-8b-8192"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

PARA_CATEGORIES = ["Projects", "Areas", "Resources", "Archives"]
```

**Environment Variables:**

```
GROQ_API_KEY=gsk_...          # Required for classify + ask
STREAMLIT_SERVER_PORT=8501    # Optional local override
```

---

## 9. Module Dependencies (Import Graph)

```
app.py
 ├── ask.py
 │    ├── link.py (embeddings)
 │    └── classify.py (note parsing)
 ├── build_graph.py
 └── config.py

pipeline.py (optional orchestrator)
 ├── capture.py
 ├── classify.py
 ├── link.py
 └── build_graph.py

capture.py → config.py
classify.py → config.py, groq
link.py → config.py, sentence-transformers
build_graph.py → config.py
ask.py → config.py, link.py, groq
```

---

## 10. Deployment Architecture

### 10.1 Local Development

```bash
# Capture
python capture.py --note "My idea about async Python"

# Process pipeline
python classify.py --all
python link.py --all
python build_graph.py

# Run app
streamlit run app.py
```

### 10.2 Streamlit Cloud Deployment

```
GitHub Repo
    │
    ▼
Streamlit Cloud (connects to repo)
    │
    ├── Reads requirements.txt
    ├── Sets secrets: GROQ_API_KEY
    ├── Runs: streamlit run app.py
    │
    ▼
Public URL: https://secondself-username.streamlit.app
```

**Deployment Considerations:**

| Concern | Approach |
|---------|----------|
| API keys | Streamlit Secrets / HF Spaces env vars |
| Pre-built graph | Commit `graph.json` + `wiki/` or rebuild on startup |
| Embedding model | First run downloads ~90MB model (cache in deployment) |
| File writes | Read-only in cloud; capture happens locally, push wiki to repo |
| Cold start | Pre-warm embeddings cache; lazy-load model |

### 10.3 Recommended Deploy Strategy (MVP)

1. **Capture + classify locally** — CLI workflow on your machine
2. **Commit processed `wiki/` + `graph.json`** to GitHub
3. **Deploy read-only Streamlit app** — graph view + ask() over committed knowledge
4. **Future:** Add upload/capture in Streamlit for full cloud pipeline

---

## 11. Security & Privacy

| Area | Mitigation |
|------|------------|
| API keys | Never commit `.env`; use `.env.example` |
| Personal notes | Repo can be private; deploy with auth if needed |
| LLM data | Groq API — review their data policy; avoid sensitive content in prompts |
| Public deploy | Only deploy notes you're comfortable sharing publicly |
| File uploads | Validate extensions; size limits on capture |

---

## 12. Observability & Testing Strategy

**Per-Week Validation:**

| Week | Test |
|------|------|
| 1 | 10+ real captures in `raw/` with valid IDs/timestamps |
| 2 | 15+ wiki notes with PARA categories, tags, auto-links |
| 3 | `graph.json` valid; graph renders with hover/drag/zoom |
| 4 | 5+ real questions answered with correct source citations |

**Smoke Test Script (Week 4):**

```python
# tests/smoke_test.py
assert ask("What projects am I working on?").sources
assert len(json.load(open("graph.json"))["nodes"]) >= 15
```

---

## 13. Performance Considerations

| Operation | Expected Scale (MVP) | Strategy |
|-----------|---------------------|----------|
| Embedding 50 notes | < 5 seconds | Batch encode |
| Classify 1 note | 1–3 seconds | Groq API call |
| Build graph | < 1 second | Parse markdown locally |
| Ask query | 2–5 seconds | Retrieve + 1 LLM call |
| Graph render | < 2 seconds | Pre-built JSON, client-side JS |

**Bottleneck mitigation at scale (future):**
- FAISS index for embeddings beyond 500 notes
- Incremental graph updates instead of full rebuild
- Background job queue for classification

---

## 14. Extension Points (Post-MVP)

- **Sync capture from mobile** — webhook or Telegram bot → `capture.py`
- **PDF/image OCR** — extract text before classification
- **Periodic re-linking** — cron job re-runs `link.py` on corpus growth
- **Multi-user** — SQLite/Postgres instead of flat files
- **Plugin sources** — browser extension, Readwise import, Notion export
- **Graph filters** — filter by category, tag, date range in UI

---

## 15. Architecture Decision Records (ADRs)

### ADR-001: File-based storage over database

**Decision:** Use `raw/` and `wiki/` markdown files instead of SQLite/Postgres.  
**Rationale:** Simpler MVP, git-versioned, human-readable, zero infra. Sufficient for personal use (<500 notes).

### ADR-002: Groq for LLM, local for embeddings

**Decision:** Groq API for classification and Q&A; sentence-transformers locally for embeddings.  
**Rationale:** Minimize cost; embeddings are deterministic and benefit from local caching.

### ADR-003: vis-network over native Streamlit charts

**Decision:** Embed vis-network via `components.html` rather than Streamlit-native viz.  
**Rationale:** Force-directed graphs with hover/drag require full JS graph library capabilities.

### ADR-004: PARA as classification schema

**Decision:** Fixed four-category PARA framework for all notes.  
**Rationale:** Well-known productivity framework; constrains LLM output for consistency.

### ADR-005: Wikilink format for relationships

**Decision:** Store links as `[[path/to/note]]` in markdown.  
**Rationale:** Portable, readable, parseable; works with or without graph viz.

---

## 16. Milestone → Architecture Mapping

| Week | Milestone | Architecture Components |
|------|-----------|------------------------|
| 1 | The Archivist | `raw/`, `capture.py`, CaptureRecord model |
| 2 | The Librarian | `classify.py`, `link.py`, `wiki/`, embeddings |
| 3 | The Cartographer | `build_graph.py`, `graph.json`, vis-network |
| 4 | The Oracle | `ask.py`, `app.py`, Streamlit Cloud deploy |

---

*Document version: 1.0 — aligned with PROBLEM_STATEMENT.md*
