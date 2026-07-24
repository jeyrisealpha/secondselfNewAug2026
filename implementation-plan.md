# SecondSelf — Implementation Plan

> Phase-wise build guide aligned with [architecture.md](./architecture.md) and [PROBLEM_STATEMENT.md](./PROBLEM_STATEMENT.md)

---

## Overview

| Phase | Name | Maps To | Deliverable |
|-------|------|---------|-------------|
| **0** | Project Setup | Pre-Week 1 | Repo scaffold, deps, config |
| **1** | Capture Pipeline | Week 1 — The Archivist | `capture.py` + 10+ real captures |
| **2** | Auto-Classification | Week 2.1 — Sorting Hat | `classify.py` + PARA wiki notes |
| **3** | Auto-Linking | Week 2.2 — Connect the Dots | `link.py` + semantic wikilinks |
| **4** | Graph Builder | Week 3.1 — Give It a Shape | `build_graph.py` + `graph.json` |
| **5** | UI + Q&A | Week 3.2 + 4.1 + 4.2 — Brain + Oracle | `ask.py`, `app.py`, graph viz |
| **6** | Local Test — Modules | Validation | Per-module smoke tests pass |
| **7** | Local Test — End-to-End | Validation | Full pipeline on real data |
| **8** | Deploy | Week 4 — Public URL | Live Streamlit Cloud app |
| **9** | Final Verification | Ship | E2E on deployed URL + README |

**Estimated timeline:** 4 weeks (1 phase group per week for Phases 0–5; Phases 6–9 in Week 4)

---

## Phase 0 — Project Setup

**Goal:** Scaffold the repository so every later phase has a consistent foundation.

**Badge:** — (foundation)

### Tasks

- [ ] **0.1** Initialize project directory structure
- [ ] **0.2** Create `requirements.txt` with all core dependencies
- [ ] **0.3** Create `config.py` with shared paths and constants
- [ ] **0.4** Create `.env.example` and `.gitignore`
- [ ] **0.5** Create empty data directories with placeholder files
- [ ] **0.6** Set up Python virtual environment and install deps
- [ ] **0.7** Obtain and configure Groq API key
- [ ] **0.8** Verify environment with a hello-world Groq call

### Files to Create

```
secondself/
├── raw/
│   └── .gitkeep
├── wiki/
│   ├── Projects/.gitkeep
│   ├── Areas/.gitkeep
│   ├── Resources/.gitkeep
│   └── Archives/.gitkeep
├── .cache/                  # gitignored
├── config.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md                # stub only; filled in Phase 9
```

### `config.py` — Minimum Viable Content

```python
from pathlib import Path

RAW_DIR = Path("raw")
WIKI_DIR = Path("wiki")
GRAPH_PATH = Path("graph.json")
CACHE_DIR = Path(".cache")

SIMILARITY_THRESHOLD = 0.75
MAX_LINKS_PER_NOTE = 5
RETRIEVAL_TOP_K = 7

GROQ_MODEL = "llama-3.1-8b-instant"  # or llama3-8b-8192 per Groq availability
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

PARA_CATEGORIES = ["Projects", "Areas", "Resources", "Archives"]
```

### `requirements.txt`

```
streamlit>=1.28.0
groq>=0.4.0
sentence-transformers>=2.2.0
numpy>=1.24.0
scikit-learn>=1.3.0
python-frontmatter>=1.0.0
python-dotenv>=1.0.0
requests>=2.31.0
PyPDF2>=3.0.0
```

### Commands

```bash
# Create venv
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux

pip install -r requirements.txt

# Copy and fill API key
copy .env.example .env
# Edit .env → GROQ_API_KEY=gsk_...
```

### Acceptance Criteria

- [ ] All directories exist (`raw/`, `wiki/{Projects,Areas,Resources,Archives}/`)
- [ ] `pip install -r requirements.txt` succeeds without errors
- [ ] `.env` contains valid `GROQ_API_KEY` (not committed)
- [ ] `config.py` imports cleanly: `python -c "import config"`

### Exit Gate

Phase 0 is done when the repo structure exists, dependencies install, and the Groq API key is verified.

---

## Phase 1 — Capture Pipeline

**Goal:** One command captures any note, link, or file into `raw/` with timestamp + unique ID.

**Maps to:** Week 1 — The Archivist  
**Badge:** 🏅 The Archivist

### Tasks

- [ ] **1.1** Define `CaptureRecord` dataclass (id, timestamp, source_type, path)
- [ ] **1.2** Implement `capture_note(text)` — save plain text
- [ ] **1.3** Implement `capture_url(url)` — save URL + optional fetched metadata
- [ ] **1.4** Implement `capture_file(path)` — copy file with metadata wrapper
- [ ] **1.5** Implement unified CLI with `argparse` (`--note`, `--url`, `--file`)
- [ ] **1.6** Add YAML frontmatter to every capture file
- [ ] **1.7** Capture 10+ real items from your own scattered information

### File to Create

`capture.py`

### Implementation Details

**Naming convention:**
```
raw/20260723_183000_550e8400-e29b-41d4-a716-446655440000.md
```

**Frontmatter schema:**
```yaml
---
id: "<uuid4>"
captured_at: "<ISO8601 UTC>"
source_type: note | url | file
original_filename: null | "<filename>"
---
```

**CLI usage:**
```bash
python capture.py --note "Ideas for SecondSelf graph colors"
python capture.py --url "https://docs.groq.com"
python capture.py --file "C:\Users\me\Documents\research.pdf"
```

### Functions to Implement

| Function | Input | Output |
|----------|-------|--------|
| `generate_id()` | — | UUID string |
| `generate_filename(id, ext)` | id, extension | `raw/{timestamp}_{id}.{ext}` |
| `capture_note(text)` | str | Path to saved file |
| `capture_url(url)` | str | Path to saved file |
| `capture_file(path)` | Path | Path to saved file |
| `save_capture(content, metadata)` | body, dict | Path |

### Test Checklist (Real Data)

Capture at least 10 items mixing:
- [ ] 4+ text notes (ideas, todos, reflections)
- [ ] 3+ URLs (articles, docs, bookmarks)
- [ ] 2+ files (PDF, image, or text file)

### Acceptance Criteria

- [ ] `raw/` and `wiki/` folder structure exists
- [ ] One command captures a note, a link, AND a file
- [ ] Every capture has a timestamp + unique ID in frontmatter
- [ ] 10+ real items in `raw/` (not lorem ipsum test data)
- [ ] Re-running capture never overwrites existing files (new UUID each time)

### Exit Gate

Run `dir raw\` (or `ls raw/`) — confirm 10+ files, each with valid frontmatter.

---

## Phase 2 — Auto-Classification

**Goal:** Raw captures are automatically classified into PARA categories with tags and summaries.

**Maps to:** Week 2.1 — The Sorting Hat  
**Badge:** 🏅 The Librarian (partial)

### Tasks

- [ ] **2.1** Set up Groq client with env-based API key
- [ ] **2.2** Write classification prompt (PARA + JSON output)
- [ ] **2.3** Implement `classify_raw(raw_path)` → `ClassificationResult`
- [ ] **2.4** Implement slug generation from title/summary
- [ ] **2.5** Implement `move_to_wiki()` — write markdown with frontmatter to `wiki/{category}/`
- [ ] **2.6** Implement `process_all_unclassified()` — batch process `raw/`
- [ ] **2.7** Add CLI: `python classify.py --all` and `python classify.py --file raw/...`
- [ ] **2.8** Track processed raw files (via wiki frontmatter `source_raw` field)

### File to Create

`classify.py`

### LLM Prompt Template

```
System:
You are a knowledge organizer. Classify the following capture using the PARA method.
Categories: Projects (active work with deadlines), Areas (ongoing responsibilities),
Resources (reference material), Archives (inactive/completed items).
Return ONLY valid JSON:
{"category": "Projects|Areas|Resources|Archives", "tags": ["tag1","tag2"], "summary": "one line", "title": "short title"}

User:
{raw_capture_content}
```

### Wiki Output Format

```markdown
---
id: "<same uuid from raw>"
category: Resources
tags: [python, async]
summary: "Notes on Python asyncio patterns"
links: []
source_raw: "raw/20260723_183000_....md"
created_at: "2026-07-23T18:35:00Z"
---

# Python Async Patterns

{original content, lightly cleaned}
```

### Functions to Implement

| Function | Purpose |
|----------|---------|
| `load_raw(path)` | Parse raw capture frontmatter + body |
| `call_groq(prompt)` | Send to Groq, parse JSON response |
| `classify_raw(raw_path)` | Full classify pipeline for one file |
| `slugify(title)` | Safe filename from title |
| `move_to_wiki(raw_path, result)` | Write wiki markdown file |
| `is_already_classified(raw_path)` | Check if wiki entry exists |
| `process_all_unclassified()` | Batch classify all raw/ |

### Commands

```bash
python classify.py --all
python classify.py --file raw/20260723_183000_abc.md
```

### Acceptance Criteria

- [ ] Any raw capture → category + tags + summary automatically
- [ ] PARA categorization working (only valid 4 categories)
- [ ] Wiki files land in correct subfolder (`wiki/Projects/`, etc.)
- [ ] Invalid LLM JSON handled gracefully (retry or fallback)
- [ ] Already-classified raw files are skipped on re-run

### Exit Gate

All 10+ raw captures from Phase 1 exist as organized wiki notes with valid frontmatter.

---

## Phase 3 — Auto-Linking

**Goal:** Semantically related notes are automatically linked via embeddings.

**Maps to:** Week 2.2 — Connect the Dots  
**Badge:** 🏅 The Librarian (complete)

### Tasks

- [ ] **3.1** Load sentence-transformers model (lazy singleton)
- [ ] **3.2** Implement `embed_text(text)` and `embed_note(path)`
- [ ] **3.3** Build corpus index of all wiki notes
- [ ] **3.4** Implement cosine similarity search with threshold
- [ ] **3.5** Implement `insert_links(note_path, related_paths)` — update `## Related` section
- [ ] **3.6** Implement bidirectional linking (both notes reference each other)
- [ ] **3.7** Add embedding cache in `.cache/` (optional but recommended)
- [ ] **3.8** Add CLI: `python link.py --all`
- [ ] **3.9** Capture 5+ additional items and re-run full classify + link (target 15+ wiki notes)

### File to Create

`link.py`

### Link Insertion Logic

1. Read note body
2. Find or create `## Related` section at bottom
3. Append wikilinks: `- [[Resources/python-async-patterns]]`
4. Update frontmatter `links: [...]` array
5. Write back to file

### Functions to Implement

| Function | Purpose |
|----------|---------|
| `get_embedding_model()` | Lazy-load sentence-transformers |
| `embed_text(text)` | Return 384-dim numpy array |
| `embed_note(path)` | Embed title + summary + body snippet |
| `build_corpus()` | List all wiki notes with embeddings |
| `find_similar(embedding, corpus, threshold)` | Top matches above threshold |
| `insert_links(note_path, related)` | Write wikilinks to markdown |
| `process_wiki()` | Full link pass over all notes |

### Commands

```bash
python link.py --all
python link.py --file wiki/Resources/my-note.md
```

### Tuning Parameters

| Parameter | Default | Notes |
|-----------|---------|-------|
| `SIMILARITY_THRESHOLD` | 0.75 | Lower = more links |
| `MAX_LINKS_PER_NOTE` | 5 | Prevent cluttered graph |

### Acceptance Criteria

- [ ] Embeddings computed per note
- [ ] Related notes auto-linked (no manual tagging)
- [ ] Links appear in both `## Related` section and frontmatter
- [ ] 15+ real items → organized, linked `wiki/` folder
- [ ] Re-running `link.py --all` is idempotent (no duplicate links)

### Exit Gate

Open 3 random wiki notes — each should have 1+ related links where content overlaps.

---

## Phase 4 — Graph Builder

**Goal:** Convert the linked wiki into a portable `graph.json` for visualization.

**Maps to:** Week 3.1 — Give It a Shape  
**Badge:** 🏅 The Cartographer (partial)

### Tasks

- [ ] **4.1** Implement wiki note parser (frontmatter + body + wikilinks)
- [ ] **4.2** Build `Node` objects from each wiki note
- [ ] **4.3** Extract edges from wikilinks in `## Related` and body
- [ ] **4.4** Resolve wikilink paths to node IDs
- [ ] **4.5** Export clean JSON with metadata block
- [ ] **4.6** Add CLI: `python build_graph.py`
- [ ] **4.7** Validate JSON schema manually or with a quick script

### File to Create

`build_graph.py`

### Output Schema

```json
{
  "nodes": [
    {
      "id": "uuid",
      "label": "Note Title",
      "category": "Resources",
      "tags": ["python"],
      "summary": "...",
      "content_preview": "first 200 chars",
      "path": "wiki/Resources/note-slug.md"
    }
  ],
  "edges": [
    {
      "source": "uuid-a",
      "target": "uuid-b",
      "type": "wikilink",
      "weight": 1.0
    }
  ],
  "metadata": {
    "generated_at": "ISO8601",
    "node_count": 15,
    "edge_count": 23
  }
}
```

### Functions to Implement

| Function | Purpose |
|----------|---------|
| `parse_wiki_note(path)` | Return Node dataclass |
| `extract_wikilinks(content)` | Regex parse `[[...]]` |
| `resolve_link(link_str, all_nodes)` | Map link → node ID |
| `build_graph(wiki_dir)` | Full graph in memory |
| `export_json(graph, output_path)` | Write graph.json |

### Commands

```bash
python build_graph.py
python build_graph.py --output graph.json
```

### Acceptance Criteria

- [ ] Script builds nodes + edges from notes and exports clean JSON
- [ ] Every wiki note appears as exactly one node
- [ ] Every wikilink appears as an edge (both directions optional)
- [ ] Orphan nodes (no edges) are still included
- [ ] `graph.json` is valid JSON, readable, committed to repo

### Exit Gate

`python -c "import json; g=json.load(open('graph.json')); print(g['metadata'])"` prints correct counts.

---

## Phase 5 — UI, Q&A, and Graph Visualization

**Goal:** Combine interactive graph + natural-language search in a Streamlit app.

**Maps to:** Week 3.2 + Week 4.1 + Week 4.2  
**Badge:** 🏅 The Cartographer (complete) + 🏅 The Oracle (partial)

### Tasks

#### 5A — Ask Module (`ask.py`)

- [ ] **5.1** Implement `retrieve(question, k)` — embedding search over wiki
- [ ] **5.2** Implement `synthesize(question, context)` — Groq RAG prompt
- [ ] **5.3** Implement `ask(question)` — full pipeline returning `Answer` dataclass
- [ ] **5.4** Include source citations in every answer
- [ ] **5.5** Handle "insufficient context" gracefully
- [ ] **5.6** Add CLI: `python ask.py "What projects am I working on?"`

#### 5B — Graph Visualization (embedded in `app.py`)

- [ ] **5.7** Create HTML template with vis-network CDN
- [ ] **5.8** Map PARA categories to node colors
- [ ] **5.9** Size nodes by degree (link count)
- [ ] **5.10** Implement hover tooltips (title, summary, tags, preview)
- [ ] **5.11** Enable drag, zoom, pan interactions
- [ ] **5.12** Embed via `streamlit.components.v1.html()`

#### 5C — Streamlit App (`app.py`)

- [ ] **5.13** Page layout: header, ask bar, answer panel, graph
- [ ] **5.14** Sidebar: note count, category breakdown, refresh button
- [ ] **5.15** Wire ask bar → `ask()` with loading spinner
- [ ] **5.16** Display answer + expandable source list
- [ ] **5.17** Load and render `graph.json` on startup

#### 5D — Pipeline Orchestrator (optional)

- [ ] **5.18** Create `pipeline.py` to run classify → link → build_graph in one command

### Files to Create

```
ask.py
app.py
pipeline.py          # optional
templates/
└── graph.html       # optional; can be inline in app.py
```

### `ask.py` — RAG Flow

```python
def ask(question: str) -> Answer:
    chunks = retrieve(question, k=RETRIEVAL_TOP_K)
    if not chunks:
        return Answer(text="No relevant notes found.", sources=[], confidence="insufficient")
    return synthesize(question, chunks)
```

### `app.py` — Page Structure

```python
st.set_page_config(page_title="SecondSelf", layout="wide")
st.title("🧠 SecondSelf — Your Personal AI Second Brain")

# Ask section
question = st.text_input("Ask anything about your knowledge...")
if st.button("Ask") and question:
    with st.spinner("Thinking..."):
        answer = ask(question)
    st.write(answer.text)
    with st.expander("Sources"):
        for src in answer.sources:
            st.markdown(f"- **{src.title}** ({src.path}) — score: {src.score:.2f}")

# Graph section
graph_data = json.load(open(GRAPH_PATH))
render_graph(graph_data)
```

### Commands

```bash
python ask.py "What resources do I have about Python?"
streamlit run app.py
python pipeline.py    # optional: classify → link → graph
```

### Acceptance Criteria

- [ ] `ask()` returns answers synthesized from your own notes (retrieval + LLM)
- [ ] Answers cite source notes
- [ ] Interactive force-directed graph renders from `graph.json`
- [ ] Hover reveals note content
- [ ] Drag + zoom work
- [ ] One Streamlit app contains both graph and search bar
- [ ] Built from your real notes, not dummy data

### Exit Gate

Run `streamlit run app.py` locally — ask 3 real questions and explore the graph interactively.

---

## Phase 6 — Local Testing (Module Level)

**Goal:** Verify each module works in isolation before end-to-end integration.

### Tasks

- [ ] **6.1** Test `capture.py` — all three input types produce valid files
- [ ] **6.2** Test `classify.py` — single file + batch mode
- [ ] **6.3** Test `link.py` — embeddings load, links inserted, idempotent re-run
- [ ] **6.4** Test `build_graph.py` — JSON valid, node/edge counts match wiki
- [ ] **6.5** Test `ask.py` — 5 real questions with expected source retrieval
- [ ] **6.6** Test `app.py` — loads without error, graph renders, ask works

### Test Matrix

| Module | Test | Expected Result |
|--------|------|-----------------|
| capture | `--note "test"` | New file in raw/ with UUID |
| capture | `--url https://example.com` | File with URL content |
| capture | `--file doc.pdf` | File copied to raw/ |
| classify | `--all` | Wiki notes created for unclassified raw |
| classify | Re-run `--all` | Skips already classified |
| link | `--all` | Related sections populated |
| link | Re-run `--all` | No duplicate links |
| build_graph | default run | graph.json with correct metadata |
| ask | "What are my projects?" | Answer + project sources |
| app | streamlit run | Graph + ask bar visible |

### Optional: Smoke Test Script

Create `tests/smoke_test.py`:

```python
import json
from pathlib import Path
from ask import ask
from config import RAW_DIR, WIKI_DIR, GRAPH_PATH

assert len(list(RAW_DIR.glob("*"))) >= 10, "Need 10+ raw captures"
assert len(list(WIKI_DIR.rglob("*.md"))) >= 15, "Need 15+ wiki notes"
graph = json.loads(GRAPH_PATH.read_text())
assert graph["metadata"]["node_count"] >= 15
answer = ask("What notes do I have?")
assert answer.text
print("All smoke tests passed.")
```

### Acceptance Criteria

- [ ] All module tests in matrix pass
- [ ] No unhandled exceptions in happy path
- [ ] Smoke test script passes (if created)

### Exit Gate

`python tests/smoke_test.py` exits 0 (or manual matrix all green).

---

## Phase 7 — Local Testing (End-to-End)

**Goal:** Verify the full pipeline works as a cohesive system on real data.

### Tasks

- [ ] **7.1** Run full pipeline from scratch on a fresh capture
- [ ] **7.2** Verify capture → classify → link → graph → ask chain
- [ ] **7.3** Test with edge inputs (empty note, very long note, duplicate URL)
- [ ] **7.4** Confirm graph updates after new capture + pipeline run
- [ ] **7.5** Performance check: pipeline completes in reasonable time (< 2 min for 20 notes)

### E2E Test Script

```bash
# Full pipeline test
python capture.py --note "E2E test note about machine learning basics"
python classify.py --all
python link.py --all
python build_graph.py
python ask.py "What do I know about machine learning?"
streamlit run app.py
```

### E2E Checklist

- [ ] New capture appears in `raw/`
- [ ] Classify creates wiki note in correct PARA folder
- [ ] Link adds related notes (if similar content exists)
- [ ] Graph JSON includes new node
- [ ] Ask returns answer referencing new note
- [ ] Streamlit graph shows new node after refresh

### Acceptance Criteria

- [ ] Full pipeline works end to end locally
- [ ] All 4 weekly milestone criteria met (see PROBLEM_STATEMENT.md)
- [ ] 15+ wiki notes, 10+ raw captures, working graph + ask

### Exit Gate

Complete E2E checklist without manual file edits.

---

## Phase 8 — Deploy

**Goal:** Ship SecondSelf to a public URL on Streamlit Cloud (or HF Spaces).

### Tasks

- [ ] **8.1** Initialize Git repo and push to GitHub
- [ ] **8.2** Commit `wiki/`, `graph.json`, and all source code
- [ ] **8.3** Ensure `.env` is gitignored; secrets not in repo
- [ ] **8.4** Create Streamlit Cloud account and connect GitHub repo
- [ ] **8.5** Set `GROQ_API_KEY` in Streamlit Secrets
- [ ] **8.6** Configure app entry point: `app.py`
- [ ] **8.7** Deploy and verify build succeeds
- [ ] **8.8** Note public URL

### Pre-Deploy Checklist

- [ ] `requirements.txt` is complete and pinned loosely (>=)
- [ ] `graph.json` committed (cloud app is read-only for MVP)
- [ ] `wiki/` committed with your processed notes
- [ ] No hardcoded API keys in source
- [ ] App handles missing `graph.json` gracefully (error message, not crash)

### Streamlit Secrets Format

```toml
# .streamlit/secrets.toml (local) or Streamlit Cloud dashboard
GROQ_API_KEY = "gsk_..."
```

### Deploy Steps

1. Push repo to GitHub (public or private)
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. New app → select repo → main branch → `app.py`
4. Advanced settings → add `GROQ_API_KEY` secret
5. Deploy → wait for build → open URL

### Acceptance Criteria

- [ ] GitHub repo is public with clean structure
- [ ] Deployed live with a public URL
- [ ] Build completes without dependency errors
- [ ] App loads at public URL

### Exit Gate

Public URL loads in an incognito browser window.

---

## Phase 9 — Final Verification & Documentation

**Goal:** Confirm the deployed app works end-to-end and document setup for others.

**Badge:** 🏅 The Oracle (complete)

### Tasks

- [ ] **9.1** Test deployed app: graph renders correctly
- [ ] **9.2** Test deployed app: ask bar returns grounded answers
- [ ] **9.3** Test deployed app: source citations display
- [ ] **9.4** Write complete `README.md` with setup, usage, and deploy instructions
- [ ] **9.5** Verify all Final Deliverables from PROBLEM_STATEMENT.md
- [ ] **9.6** Record demo URL in README

### README Sections to Include

1. Project description + screenshot
2. Architecture overview (link to architecture.md)
3. Prerequisites (Python 3.10+, Groq API key)
4. Installation steps
5. Usage — capture, classify, link, graph, ask commands
6. Deployment guide
7. Live demo URL
8. Project structure
9. Badges earned (optional fun section)

### Final Deliverables Checklist

From PROBLEM_STATEMENT.md:

- [ ] Public GitHub repo with clean README + setup instructions
- [ ] Live deployed URL — interactive graph + ask-your-brain search, both working
- [ ] End-to-end flow verified: capture → classify → link → graph → ask
- [ ] All 4 weekly milestones complete:
  - [ ] 🏅 The Archivist — Capture Pipeline
  - [ ] 🏅 The Librarian — Self-Organizing Wiki
  - [ ] 🏅 The Cartographer — Living Brain
  - [ ] 🏅 The Oracle — SecondSelf deployment

### Deployed App Test Script

Open public URL and verify:

| Test | Pass? |
|------|-------|
| Page loads without error | |
| Graph displays with 15+ nodes | |
| Hover shows note preview | |
| Drag and zoom work | |
| Ask "What projects am I working on?" returns answer | |
| Sources listed below answer | |
| Sidebar stats show correct counts | |

### Acceptance Criteria

- [ ] All deployed app tests pass
- [ ] README is complete and accurate
- [ ] Full project shipped — all badges earned

### Exit Gate

Project is done. Share the live URL.

---

## Phase Dependency Graph

```
Phase 0 (Setup)
    │
    ▼
Phase 1 (Capture)
    │
    ▼
Phase 2 (Classify) ──► Phase 3 (Link)
                            │
                            ▼
                       Phase 4 (Graph)
                            │
                            ▼
                       Phase 5 (UI + Ask)
                            │
              ┌─────────────┴─────────────┐
              ▼                           ▼
         Phase 6 (Module Tests)    Phase 7 (E2E Tests)
              │                           │
              └─────────────┬─────────────┘
                            ▼
                       Phase 8 (Deploy)
                            │
                            ▼
                       Phase 9 (Final Verify)
```

---

## Quick Reference — Command Cheatsheet

```bash
# Phase 0
pip install -r requirements.txt

# Phase 1
python capture.py --note "your note"
python capture.py --url "https://..."
python capture.py --file "path/to/file.pdf"

# Phase 2
python classify.py --all

# Phase 3
python link.py --all

# Phase 4
python build_graph.py

# Phase 5
python ask.py "your question here"
streamlit run app.py

# Full pipeline (after Phase 5)
python pipeline.py

# Testing
python tests/smoke_test.py
```

---

## Risk Register (Per Phase)

| Phase | Risk | Mitigation |
|-------|------|------------|
| 0 | Groq API key invalid | Test with minimal API call in 0.8 |
| 1 | PDF files unreadable | Optional PyPDF2 extraction; store raw file anyway |
| 2 | LLM returns bad JSON | Retry with stricter prompt; fallback category "Resources" |
| 3 | Embedding model slow on first run | Pre-download model; cache in `.cache/` |
| 3 | Too many/few links | Tune `SIMILARITY_THRESHOLD` in config |
| 4 | Broken wikilink paths | Fuzzy match or log unresolved links |
| 5 | vis-network not rendering in Streamlit | Test HTML in isolation; check CDN availability |
| 5 | RAG hallucination | Strict system prompt; show sources; say "insufficient" when empty |
| 8 | Streamlit Cloud build fails | Pin deps; commit graph.json; test requirements in fresh venv |
| 8 | Cold start slow | Pre-commit embeddings cache or accept first-query delay |

---

*Document version: 1.0 — aligned with architecture.md and PROBLEM_STATEMENT.md*
