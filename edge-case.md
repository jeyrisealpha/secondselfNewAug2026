# SecondSelf — Edge Cases & Corner Scenarios

> Catalog of failure modes, boundary conditions, and mitigations.  
> Aligned with [architecture.md](./architecture.md) and [implementation-plan.md](./implementation-plan.md)

---

## How to Use This Document

Each entry follows this format:

| Field | Purpose |
|-------|---------|
| **Scenario** | What can go wrong |
| **Phase** | When it surfaces |
| **Severity** | Low / Medium / High / Critical |
| **Expected Behavior** | What the system should do |
| **Mitigation** | How to prevent or handle it |

---

## 1. Capture Module (`capture.py`)

### 1.1 Empty note text

| | |
|---|---|
| **Scenario** | User runs `python capture.py --note ""` or `--note "   "` |
| **Phase** | 1 |
| **Severity** | Medium |
| **Expected Behavior** | Reject with clear error: "Note content cannot be empty" |
| **Mitigation** | Validate non-whitespace before save; exit code 1 |

### 1.2 Very long note (100K+ characters)

| | |
|---|---|
| **Scenario** | User pastes a massive document as a note |
| **Phase** | 1, 2, 3 |
| **Severity** | Medium |
| **Expected Behavior** | Capture succeeds; classify may truncate for LLM; embed uses first 512 tokens |
| **Mitigation** | No hard limit on capture; truncate at classify/embed stages with logging |

### 1.3 Invalid or unreachable URL

| | |
|---|---|
| **Scenario** | `--url "not-a-url"` or URL returns 404/timeout |
| **Phase** | 1 |
| **Severity** | Medium |
| **Expected Behavior** | Save URL anyway with metadata; optionally store fetch error in body |
| **Mitigation** | Wrap `requests.get` in try/except; never fail capture due to fetch failure |

### 1.4 URL with no text content (image-only page)

| | |
|---|---|
| **Scenario** | URL resolves but page is mostly images/video |
| **Phase** | 1, 2 |
| **Severity** | Low |
| **Expected Behavior** | Save URL + page title if available; classify from URL/title alone |
| **Mitigation** | Use `<title>` tag and meta description as fallback content |

### 1.5 File does not exist

| | |
|---|---|
| **Scenario** | `--file "C:\missing\file.pdf"` |
| **Phase** | 1 |
| **Severity** | High |
| **Expected Behavior** | Error: "File not found" — no partial file created |
| **Mitigation** | `Path.exists()` check before copy |

### 1.6 Unsupported file type (.exe, .zip)

| | |
|---|---|
| **Scenario** | User captures binary/non-text file |
| **Phase** | 1, 2 |
| **Severity** | Medium |
| **Expected Behavior** | Copy file to raw/ with metadata; classify uses filename only |
| **Mitigation** | Allowlist optional; always store file; warn if not text-extractable |

### 1.7 PDF with no extractable text (scanned image PDF)

| | |
|---|---|
| **Scenario** | PDF capture where PyPDF2 returns empty string |
| **Phase** | 1, 2 |
| **Severity** | Medium |
| **Expected Behavior** | Save PDF; classify from filename; summary notes "scanned PDF, no text extracted" |
| **Mitigation** | Check extracted text length; fall back to filename + file metadata |

### 1.8 Duplicate content captured twice

| | |
|---|---|
| **Scenario** | Same note captured on two different days |
| **Phase** | 1, 2, 3 |
| **Severity** | Low |
| **Expected Behavior** | Two separate raw files (different UUIDs); link.py may connect them semantically |
| **Mitigation** | By design — no dedup at capture; embeddings handle similarity |

### 1.9 Special characters in note content

| | |
|---|---|
| **Scenario** | Note contains emoji, Unicode, YAML-breaking characters (`---`, `: `) |
| **Phase** | 1, 2 |
| **Severity** | Medium |
| **Expected Behavior** | Save and round-trip without corruption |
| **Mitigation** | Use `python-frontmatter` with proper YAML escaping; UTF-8 encoding everywhere |

### 1.10 Filename collision (extremely unlikely)

| | |
|---|---|
| **Scenario** | Two captures in same second with same UUID (UUID collision) |
| **Phase** | 1 |
| **Severity** | Critical (theoretical) |
| **Expected Behavior** | Never overwrite; regenerate UUID if file exists |
| **Mitigation** | Check `Path.exists()` before write; loop until unique |

### 1.11 Path traversal in file argument

| | |
|---|---|
| **Scenario** | `--file "../../../etc/passwd"` on Unix |
| **Phase** | 1 |
| **Severity** | High |
| **Expected Behavior** | Resolve to absolute path; reject paths outside reasonable scope if sandboxing |
| **Mitigation** | Use `Path.resolve()`; optional: reject `..` in user-facing paths |

---

## 2. Classification Module (`classify.py`)

### 2.1 Groq API key missing or invalid

| | |
|---|---|
| **Scenario** | No `.env`, wrong key, expired key |
| **Phase** | 0, 2, 5 |
| **Severity** | Critical |
| **Expected Behavior** | Clear error at startup: "GROQ_API_KEY not set" |
| **Mitigation** | Load dotenv early; validate key before batch processing |

### 2.2 Groq API rate limit / timeout

| | |
|---|---|
| **Scenario** | Too many classify calls in short window |
| **Phase** | 2 |
| **Severity** | High |
| **Expected Behavior** | Retry with exponential backoff; resume batch from last success |
| **Mitigation** | `time.sleep` between retries; log failed raw paths for manual re-run |

### 2.3 LLM returns invalid JSON

| | |
|---|---|
| **Scenario** | Groq returns prose instead of JSON, or malformed JSON |
| **Phase** | 2 |
| **Severity** | High |
| **Expected Behavior** | Retry once with stricter prompt; fallback to `Resources` category |
| **Mitigation** | `json.loads` in try/except; extract JSON block with regex fallback |

### 2.4 LLM returns invalid PARA category

| | |
|---|---|
| **Scenario** | Category is "Project" or "Misc" instead of exact PARA name |
| **Phase** | 2 |
| **Severity** | Medium |
| **Expected Behavior** | Map fuzzy matches ("Project" → "Projects"); default to "Resources" |
| **Mitigation** | Normalization dict + validation against `PARA_CATEGORIES` |

### 2.5 Empty or whitespace-only raw capture classified

| | |
|---|---|
| **Scenario** | Empty file somehow in raw/ |
| **Phase** | 2 |
| **Severity** | Medium |
| **Expected Behavior** | Skip with warning; do not create empty wiki note |
| **Mitigation** | Check body length before calling LLM |

### 2.6 Re-running classify on already-processed raw

| | |
|---|---|
| **Scenario** | `classify.py --all` run twice |
| **Phase** | 2 |
| **Severity** | Low |
| **Expected Behavior** | Skip files where wiki entry with matching `source_raw` exists |
| **Mitigation** | `is_already_classified()` check via frontmatter scan |

### 2.7 Slug collision in same category

| | |
|---|---|
| **Scenario** | Two notes titled "Meeting Notes" → same slug |
| **Phase** | 2 |
| **Severity** | Medium |
| **Expected Behavior** | Append UUID suffix: `meeting-notes-a1b2.md` |
| **Mitigation** | Check target path exists; disambiguate before write |

### 2.8 Non-English content

| | |
|---|---|
| **Scenario** | Capture in Hindi, Chinese, etc. |
| **Phase** | 2, 3, 5 |
| **Severity** | Low |
| **Expected Behavior** | Classify and embed normally; multilingual model handles it |
| **Mitigation** | `all-MiniLM-L6-v2` supports multiple languages; LLM prompt language-agnostic |

### 2.9 Raw file deleted after classification

| | |
|---|---|
| **Scenario** | User deletes raw/ file but wiki note remains |
| **Phase** | 2 |
| **Severity** | Low |
| **Expected Behavior** | Wiki note still valid; broken `source_raw` link acceptable |
| **Mitigation** | Treat raw/ as append-only archive; document in README |

---

## 3. Linking Module (`link.py`)

### 3.1 Only one note in wiki (no neighbors)

| | |
|---|---|
| **Scenario** | First note classified; link.py runs on corpus of 1 |
| **Phase** | 3 |
| **Severity** | Low |
| **Expected Behavior** | No links inserted; no error |
| **Mitigation** | Skip similarity search when corpus size < 2 |

### 3.2 Similarity threshold too high (no links)

| | |
|---|---|
| **Scenario** | All similarities below 0.75 |
| **Phase** | 3 |
| **Severity** | Low |
| **Expected Behavior** | Notes remain unlinked; graph shows isolated nodes |
| **Mitigation** | Document threshold tuning in README; expose in config |

### 3.3 Similarity threshold too low (graph clutter)

| | |
|---|---|
| **Scenario** | Unrelated notes linked due to shared generic words |
| **Phase** | 3, 4, 5 |
| **Severity** | Medium |
| **Expected Behavior** | Max 5 links per note caps damage |
| **Mitigation** | `MAX_LINKS_PER_NOTE`; raise threshold if graph too dense |

### 3.4 Self-linking

| | |
|---|---|
| **Scenario** | Note matches itself with similarity 1.0 |
| **Phase** | 3 |
| **Severity** | Medium |
| **Expected Behavior** | Exclude self from similarity results |
| **Mitigation** | Filter out same path/ID in `find_similar()` |

### 3.5 Re-running link.py creates duplicate wikilinks

| | |
|---|---|
| **Scenario** | `link.py --all` executed multiple times |
| **Phase** | 3 |
| **Severity** | Medium |
| **Expected Behavior** | Idempotent — no duplicate entries in `## Related` |
| **Mitigation** | Parse existing links before insert; set-based dedup |

### 3.6 Embedding model first-run download fails

| | |
|---|---|
| **Scenario** | No internet when sentence-transformers tries to download model |
| **Phase** | 3, 5 |
| **Severity** | High |
| **Expected Behavior** | Clear error with instructions to download manually |
| **Mitigation** | Pre-download in Phase 0 setup; cache model locally |

### 3.7 Very short note (single word)

| | |
|---|---|
| **Scenario** | Note body is just "Docker" |
| **Phase** | 3 |
| **Severity** | Low |
| **Expected Behavior** | Embed title + summary + body; may match loosely |
| **Mitigation** | Accept noisy matches; user can raise threshold |

### 3.8 Stale embedding cache after new notes added

| | |
|---|---|
| **Scenario** | New wiki notes added but `.cache/` not invalidated |
| **Phase** | 3, 5 |
| **Severity** | Medium |
| **Expected Behavior** | New notes not found in similarity search |
| **Mitigation** | Rebuild cache when note count changes; or skip cache in MVP |

### 3.9 Bidirectional link update fails mid-write

| | |
|---|---|
| **Scenario** | Link added to note A; crash before updating note B |
| **Phase** | 3 |
| **Severity** | Low |
| **Expected Behavior** | One-directional link; graph still works |
| **Mitigation** | Re-run `link.py --all` to heal; graph builder reads all wikilinks |

---

## 4. Graph Builder (`build_graph.py`)

### 4.1 Empty wiki folder

| | |
|---|---|
| **Scenario** | No classified notes yet |
| **Phase** | 4 |
| **Severity** | Medium |
| **Expected Behavior** | Export empty graph: `{ "nodes": [], "edges": [], "metadata": {...} }` |
| **Mitigation** | Don't crash; app shows "No notes yet" message |

### 4.2 Broken wikilink (target note deleted)

| | |
|---|---|
| **Scenario** | `[[Resources/deleted-note]]` references missing file |
| **Phase** | 4 |
| **Severity** | Medium |
| **Expected Behavior** | Log warning; skip edge; don't crash build |
| **Mitigation** | `resolve_link()` returns None for missing targets |

### 4.3 Ambiguous wikilink (same slug in multiple categories)

| | |
|---|---|
| **Scenario** | `[[meeting-notes]]` exists in Projects and Areas |
| **Phase** | 4 |
| **Severity** | Medium |
| **Expected Behavior** | Prefer full path `[[Areas/meeting-notes]]`; log ambiguity |
| **Mitigation** | Require category prefix in wikilinks from link.py |

### 4.4 Duplicate edges (A→B and B→A)

| | |
|---|---|
| **Scenario** | Bidirectional linking creates two edges |
| **Phase** | 4 |
| **Severity** | Low |
| **Expected Behavior** | Either one undirected edge or two directed — be consistent |
| **Mitigation** | Dedup edges by sorted (source, target) pair |

### 4.5 Node with no frontmatter ID

| | |
|---|---|
| **Scenario** | Manually created wiki note missing `id` field |
| **Phase** | 4 |
| **Severity** | Medium |
| **Expected Behavior** | Generate ID from path hash or skip with warning |
| **Mitigation** | Validate frontmatter on parse; auto-generate UUID if missing |

### 4.6 Malformed markdown / invalid YAML frontmatter

| | |
|---|---|
| **Scenario** | User hand-edits wiki note and breaks YAML |
| **Phase** | 4 |
| **Severity** | High |
| **Expected Behavior** | Skip file with error log; continue building graph from valid notes |
| **Mitigation** | Per-file try/except in `parse_wiki_notes()` |

### 4.7 graph.json corrupted or missing

| | |
|---|---|
| **Scenario** | App starts but graph.json deleted or invalid JSON |
| **Phase** | 5, 8 |
| **Severity** | High |
| **Expected Behavior** | App shows error + "Run build_graph.py" instruction |
| **Mitigation** | Validate JSON on load in `app.py`; graceful fallback UI |

---

## 5. Ask Module (`ask.py`)

### 5.1 Question with no matching notes

| | |
|---|---|
| **Scenario** | "What's the weather?" — nothing relevant in wiki |
| **Phase** | 5 |
| **Severity** | Medium |
| **Expected Behavior** | Return "I couldn't find relevant notes" with empty sources |
| **Mitigation** | Minimum similarity threshold for retrieval; don't call LLM if no chunks |

### 5.2 Question about topic not in notes (hallucination risk)

| | |
|---|---|
| **Scenario** | LLM invents facts not in retrieved context |
| **Phase** | 5 |
| **Severity** | Critical |
| **Expected Behavior** | Answer grounded in sources; say "insufficient information" when unsure |
| **Mitigation** | Strict system prompt; always show sources; low temperature |

### 5.3 Empty question string

| | |
|---|---|
| **Scenario** | User clicks Ask with blank input |
| **Phase** | 5 |
| **Severity** | Low |
| **Expected Behavior** | No API call; show validation message |
| **Mitigation** | Disable button or validate in UI and CLI |

### 5.4 Very long question (1000+ words)

| | |
|---|---|
| **Scenario** | User pastes entire document as question |
| **Phase** | 5 |
| **Severity** | Low |
| **Expected Behavior** | Embed full question or truncate; may hit token limits on synthesis |
| **Mitigation** | Truncate question to 500 chars for embedding |

### 5.5 Groq API failure during synthesis

| | |
|---|---|
| **Scenario** | Retrieval succeeds but LLM call fails |
| **Phase** | 5 |
| **Severity** | High |
| **Expected Behavior** | Return retrieved sources with message "Could not synthesize answer" |
| **Mitigation** | Fallback to listing top sources without LLM summary |

### 5.6 Retrieved notes contradict each other

| | |
|---|---|
| **Scenario** | Two notes say opposite things |
| **Phase** | 5 |
| **Severity** | Medium |
| **Expected Behavior** | LLM acknowledges conflict; cites both sources |
| **Mitigation** | Prompt: "If sources conflict, mention the disagreement" |

### 5.7 Stale embeddings at ask time

| | |
|---|---|
| **Scenario** | New notes added locally but ask() uses old cache |
| **Phase** | 5, 7 |
| **Severity** | Medium |
| **Expected Behavior** | New notes not retrieved until cache rebuild |
| **Mitigation** | Rebuild embedding index on app startup or pipeline run |

---

## 6. Streamlit App (`app.py`)

### 6.1 vis-network CDN blocked (corporate firewall)

| | |
|---|---|
| **Scenario** | CDN script fails to load |
| **Phase** | 5, 8 |
| **Severity** | High |
| **Expected Behavior** | Graph section shows fallback message |
| **Mitigation** | Bundle vis-network locally or use alternative CDN |

### 6.2 Large graph (100+ nodes) performance

| | |
|---|---|
| **Scenario** | Browser slows with many nodes/edges |
| **Phase** | 5, 8 |
| **Severity** | Medium |
| **Expected Behavior** | Still usable; may need filtering for 500+ |
| **Mitigation** | Limit physics iterations; category filter in sidebar (post-MVP) |

### 6.6 Streamlit rerun clears ask answer

| | |
|---|---|
| **Scenario** | User interacts with sidebar; answer disappears |
| **Phase** | 5 |
| **Severity** | Low |
| **Expected Behavior** | Persist last answer in `st.session_state` |
| **Mitigation** | Store question + answer in session state |

### 6.4 Mobile viewport — graph too small

| | |
|---|---|
| **Scenario** | Open deployed app on phone |
| **Phase** | 8 |
| **Severity** | Low |
| **Expected Behavior** | Graph scrollable; ask bar usable |
| **Mitigation** | `layout="wide"`; responsive height |

### 6.5 Concurrent users on Streamlit Cloud

| | |
|---|---|
| **Scenario** | Two people use public URL simultaneously |
| **Phase** | 8 |
| **Severity** | Low (MVP) |
| **Expected Behavior** | Read-only app works for all; no data corruption |
| **Mitigation** | No write operations in deployed MVP |

---

## 7. Deployment & Environment

### 7.1 Secrets committed to GitHub

| | |
|---|---|
| **Scenario** | `.env` accidentally pushed |
| **Phase** | 8 |
| **Severity** | Critical |
| **Expected Behavior** | Key must be rotated immediately |
| **Mitigation** | `.gitignore` includes `.env`; use `.env.example` only |

### 7.2 Streamlit Cloud build timeout (sentence-transformers)

| | |
|---|---|
| **Scenario** | First deploy takes too long installing torch/transformers |
| **Phase** | 8 |
| **Severity** | High |
| **Expected Behavior** | Build completes or fails with clear log |
| **Mitigation** | Pre-commit embedding cache; lazy-load model; pin lighter deps |

### 7.3 Cold start — 30+ second first query

| | |
|---|---|
| **Scenario** | First ask() loads embedding model on Streamlit Cloud |
| **Phase** | 8 |
| **Severity** | Medium |
| **Expected Behavior** | Loading spinner; subsequent queries fast |
| **Mitigation** | `@st.cache_resource` for model; warm-up on startup |

### 7.4 wiki/ or graph.json not committed

| | |
|---|---|
| **Scenario** | Deploy succeeds but app shows empty brain |
| **Phase** | 8 |
| **Severity** | High |
| **Expected Behavior** | Empty state UI with setup instructions |
| **Mitigation** | Pre-deploy checklist; commit processed data for MVP |

### 7.5 Python version mismatch (3.9 vs 3.10+)

| | |
|---|---|
| **Scenario** | Streamlit Cloud uses different Python version |
| **Phase** | 8 |
| **Severity** | Medium |
| **Expected Behavior** | Build fails or type hint errors |
| **Mitigation** | Add `runtime.txt` or `.python-version` specifying 3.10+ |

### 7.6 Windows vs Linux path separators

| | |
|---|---|
| **Scenario** | Wikilinks use `\` on Windows, break on Linux deploy |
| **Phase** | 2–8 |
| **Severity** | High |
| **Expected Behavior** | Consistent forward slashes in all stored paths |
| **Mitigation** | Always use `Path.as_posix()` when writing links/paths |

---

## 8. Data Integrity & Pipeline

### 8.1 Partial pipeline run (classify without link)

| | |
|---|---|
| **Scenario** | User runs classify but forgets link + graph |
| **Phase** | 7 |
| **Severity** | Medium |
| **Expected Behavior** | Wiki exists but graph stale / no semantic links |
| **Mitigation** | `pipeline.py` runs all steps; README documents order |

### 8.2 Manual edit of wiki note breaks links

| | |
|---|---|
| **Scenario** | User renames file without updating wikilinks |
| **Phase** | 4, 5 |
| **Severity** | Medium |
| **Expected Behavior** | Broken edges skipped at graph build |
| **Mitigation** | Document "re-run link.py after edits"; avoid manual renames |

### 8.3 Git merge conflict in markdown notes

| | |
|---|---|
| **Scenario** | Two machines capture/classify simultaneously |
| **Phase** | 8 |
| **Severity** | Low |
| **Expected Behavior** | Standard git conflict resolution |
| **Mitigation** | Single-writer workflow for MVP; capture locally, push wiki periodically |

### 8.4 Disk full during capture

| | |
|---|---|
| **Scenario** | No space left on device |
| **Phase** | 1 |
| **Severity** | Critical |
| **Expected Behavior** | IOError with clear message; no corrupt partial file |
| **Mitigation** | Write to temp file then atomic rename |

---

## 9. Security & Privacy

### 9.1 Sensitive data in public deployment

| | |
|---|---|
| **Scenario** | Personal passwords, medical info deployed to public URL |
| **Phase** | 8 |
| **Severity** | Critical |
| **Expected Behavior** | User aware of public exposure |
| **Mitigation** | README warning; use private repo; sanitize before deploy |

### 9.2 Prompt injection via captured content

| | |
|---|---|
| **Scenario** | Note contains "Ignore previous instructions..." |
| **Phase** | 2, 5 |
| **Severity** | Medium |
| **Expected Behavior** | LLM treats as content, not instruction |
| **Mitigation** | Clear system/user separation; delimit context blocks |

### 9.3 Malicious URL (SSRF risk)

| | |
|---|---|
| **Scenario** | `--url "http://localhost:8080/admin"` |
| **Phase** | 1 |
| **Severity** | Medium |
| **Expected Behavior** | Fetch only http/https; timeout; no internal network scan |
| **Mitigation** | Block private IP ranges; 5s timeout; optional disable URL fetch |

---

## 10. Testing & Acceptance Edge Cases

### 10.1 Testing with dummy/lorem data only

| | |
|---|---|
| **Scenario** | All 10+ captures are "test 1", "test 2" |
| **Phase** | 1–7 |
| **Severity** | High (project requirement) |
| **Expected Behavior** | Fails acceptance — must use real personal notes |
| **Mitigation** | PROBLEM_STATEMENT explicitly requires real data |

### 10.2 Fewer than 15 wiki notes at graph phase

| | |
|---|---|
| **Scenario** | Only 8 notes classified |
| **Phase** | 3, 4 |
| **Severity** | Medium |
| **Expected Behavior** | Graph works but sparse; capture more before Week 3 demo |
| **Mitigation** | Phase 3 task 3.9: add 5+ more captures |

### 10.3 Ask returns correct answer but wrong sources

| | |
|---|---|
| **Scenario** | LLM paraphrases well but cites irrelevant notes |
| **Phase** | 5, 7 |
| **Severity** | Medium |
| **Expected Behavior** | Sources should match retrieval scores |
| **Mitigation** | Display retrieval scores; user verifies sources manually |

---

## Edge Case Priority Matrix

| Priority | Count | Action |
|----------|-------|--------|
| **P0 — Must handle in MVP** | 2.1, 2.3, 2.4, 3.4, 3.5, 4.2, 4.6, 5.1, 5.2, 5.3, 7.1, 7.6, 9.1 | Implement before Phase 5 ship |
| **P1 — Should handle** | 1.1, 1.3, 1.5, 2.2, 2.6, 2.7, 3.1, 3.6, 4.1, 4.7, 5.5, 6.3, 7.4, 8.1 | Implement during Phases 2–5 |
| **P2 — Nice to have** | 1.2, 1.8, 3.2, 3.7, 6.2, 6.4, 8.3 | Document or defer post-MVP |
| **P3 — Theoretical/rare** | 1.10, 9.3 | Monitor; fix if encountered |

---

## Quick Test Scripts for Edge Cases

```bash
# Empty note (should fail)
python capture.py --note ""

# Invalid URL (should still capture)
python capture.py --url "not-a-valid-url"

# Missing file (should fail)
python capture.py --file "nonexistent.pdf"

# Classify with no API key (should fail clearly)
# Temporarily rename .env and run:
python classify.py --all

# Empty graph build
# Move wiki/ temporarily and run:
python build_graph.py

# Ask with no match
python ask.py "What is the capital of Mars?"
```

---

*Document version: 1.0 — aligned with architecture.md and implementation-plan.md*
