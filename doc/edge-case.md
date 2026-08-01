# SecondSelf — Edge Cases & Corner Scenarios

> Catalog of failure modes, boundary conditions, and mitigations.  
> Aligned with [architecture.md](./architecture.md) and [implementation-plan.md](./implementation-plan.md)

---

## How to Use This Document

Each entry follows this format:

| Field | Purpose |
|-------|---------|
| **Scenario** | What can go wrong |
| **Phase** | When it surfaces (per implementation-plan.md) |
| **Severity** | Low / Medium / High / Critical |
| **Expected Behavior** | What the system should do |
| **Mitigation** | How to prevent or handle it |

---

## 1. Capture Module (`capture.py`) — Phase 1

### 1.1 Empty note text

| | |
|---|---|
| **Scenario** | `python capture.py --note ""` or `--note "   "` |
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
| **Expected Behavior** | Capture succeeds; classify truncates for LLM; embed uses first 512 tokens |
| **Mitigation** | No hard limit on capture; truncate at classify/embed stages with logging |

### 1.3 Invalid or unreachable URL

| | |
|---|---|
| **Scenario** | `--url "not-a-url"` or URL returns 404/timeout/429 |
| **Phase** | 1 |
| **Severity** | Medium |
| **Expected Behavior** | Save URL anyway with metadata; store fetch error in body |
| **Mitigation** | Wrap `requests.get` in try/except; never fail capture due to fetch failure |

### 1.4 URL without scheme (`www.example.com`)

| | |
|---|---|
| **Scenario** | User omits `https://` |
| **Phase** | 1 |
| **Severity** | Low |
| **Expected Behavior** | Auto-prepend `https://` and continue |
| **Mitigation** | Normalize in `validate_url()` before fetch |

### 1.5 URL with no extractable text (login wall / image page)

| | |
|---|---|
| **Scenario** | LinkedIn, Drive, or media pages block scraping |
| **Phase** | 1, 2 |
| **Severity** | Low |
| **Expected Behavior** | Save URL + optional `--label`; classify from URL/label alone |
| **Mitigation** | Use title/meta/label as fallback content |

### 1.6 File does not exist

| | |
|---|---|
| **Scenario** | `--file "C:\missing\file.pdf"` |
| **Phase** | 1 |
| **Severity** | High |
| **Expected Behavior** | Error: "File not found" — no partial file created |
| **Mitigation** | `Path.exists()` check before copy |

### 1.7 Unsupported / binary file type (.exe, .zip, images)

| | |
|---|---|
| **Scenario** | User captures binary or non-text file |
| **Phase** | 1, 2 |
| **Severity** | Medium |
| **Expected Behavior** | Copy file to `raw/`; classify using filename + metadata |
| **Mitigation** | Always store file; warn if not text-extractable |

### 1.8 PDF with no extractable text (scanned / image PDF)

| | |
|---|---|
| **Scenario** | PyPDF2 returns empty string |
| **Phase** | 1, 2 |
| **Severity** | Medium |
| **Expected Behavior** | Save PDF; classify from filename; note that text extraction failed |
| **Mitigation** | Check extracted text length; fall back to filename |

### 1.9 Duplicate content captured twice

| | |
|---|---|
| **Scenario** | Same note/URL captured on two runs |
| **Phase** | 1, 2, 3 |
| **Severity** | Low |
| **Expected Behavior** | Two separate raw files (different UUIDs); link.py may connect them |
| **Mitigation** | By design — no dedup at capture; embeddings handle similarity |

### 1.10 Special characters / YAML-breaking content

| | |
|---|---|
| **Scenario** | Note contains emoji, Unicode, or YAML markers (`---`, `: `) |
| **Phase** | 1, 2 |
| **Severity** | Medium |
| **Expected Behavior** | Save and round-trip without corruption |
| **Mitigation** | Use `python-frontmatter` with proper YAML escaping; UTF-8 everywhere |

### 1.11 Filename collision

| | |
|---|---|
| **Scenario** | Two captures collide on timestamp+UUID path |
| **Phase** | 1 |
| **Severity** | Critical (theoretical) |
| **Expected Behavior** | Never overwrite; regenerate unique path |
| **Mitigation** | Check `Path.exists()`; append short UUID suffix if needed |

### 1.12 Path traversal in file argument

| | |
|---|---|
| **Scenario** | `--file "../../../etc/passwd"` |
| **Phase** | 1 |
| **Severity** | High |
| **Expected Behavior** | Resolve to absolute path; reject unsafe paths if sandboxed |
| **Mitigation** | Use `Path.resolve()`; optional reject of `..` segments |

### 1.13 CLI invoked with no arguments

| | |
|---|---|
| **Scenario** | `python capture.py` with no flags |
| **Phase** | 1 |
| **Severity** | Low |
| **Expected Behavior** | Show argparse usage; exit non-zero |
| **Mitigation** | Mutually exclusive `--note` / `--url` / `--file` required |

---

## 2. Classification Module (`classify.py`) — Phase 2

### 2.1 Groq API key missing or invalid

| | |
|---|---|
| **Scenario** | No `.env`, placeholder key, or expired key |
| **Phase** | 0, 2, 5 |
| **Severity** | Critical |
| **Expected Behavior** | Clear error: "GROQ_API_KEY not set in .env" |
| **Mitigation** | Load dotenv early; validate before batch processing |

### 2.2 Groq API rate limit / timeout

| | |
|---|---|
| **Scenario** | Too many classify calls in a short window |
| **Phase** | 2 |
| **Severity** | High |
| **Expected Behavior** | Retry with backoff; resume batch from last success |
| **Mitigation** | Sleep between retries; log failed raw paths for re-run |

### 2.3 LLM returns invalid JSON

| | |
|---|---|
| **Scenario** | Groq returns prose, markdown fences, or malformed JSON |
| **Phase** | 2 |
| **Severity** | High |
| **Expected Behavior** | Retry once with stricter prompt; then fallback classification |
| **Mitigation** | `json.loads` in try/except; strip ``` fences; fallback to Resources |

### 2.4 LLM returns invalid PARA category

| | |
|---|---|
| **Scenario** | Category is "Project" or "Misc" instead of exact PARA name |
| **Phase** | 2 |
| **Severity** | Medium |
| **Expected Behavior** | Map fuzzy matches ("Project" → "Projects"); default to "Resources" |
| **Mitigation** | Normalization dict + validation against `PARA_CATEGORIES` |

### 2.5 Empty or whitespace-only raw capture

| | |
|---|---|
| **Scenario** | Empty body in `raw/` with no URL/label |
| **Phase** | 2 |
| **Severity** | Medium |
| **Expected Behavior** | Skip with warning; do not create empty wiki note |
| **Mitigation** | Check body + metadata before calling LLM |

### 2.6 Re-running classify on already-processed raw

| | |
|---|---|
| **Scenario** | `classify.py --all` run twice |
| **Phase** | 2 |
| **Severity** | Low |
| **Expected Behavior** | Skip files where wiki entry with matching `source_raw` exists |
| **Mitigation** | `is_already_classified()` via frontmatter scan |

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
| **Scenario** | Capture in Hindi, Tamil, Chinese, etc. |
| **Phase** | 2, 3, 5 |
| **Severity** | Low |
| **Expected Behavior** | Classify and embed normally |
| **Mitigation** | Language-agnostic prompt; MiniLM supports multilingual text |

### 2.9 Very large PDF body in raw (token overflow)

| | |
|---|---|
| **Scenario** | Extracted PDF text exceeds LLM context |
| **Phase** | 2 |
| **Severity** | Medium |
| **Expected Behavior** | Truncate to `MAX_CLASSIFY_CHARS` before Groq call |
| **Mitigation** | Truncate with logging; keep full content in wiki body |

### 2.10 Raw file deleted after classification

| | |
|---|---|
| **Scenario** | User deletes `raw/` file but wiki note remains |
| **Phase** | 2 |
| **Severity** | Low |
| **Expected Behavior** | Wiki note still valid; broken `source_raw` acceptable |
| **Mitigation** | Treat `raw/` as append-only archive; document in README |

---

## 3. Linking Module (`link.py`) — Phase 3

### 3.1 Only one note in wiki

| | |
|---|---|
| **Scenario** | First note classified; corpus size = 1 |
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
| **Mitigation** | Document threshold tuning; expose in `config.py` |

### 3.3 Similarity threshold too low (graph clutter)

| | |
|---|---|
| **Scenario** | Unrelated notes linked due to generic shared words |
| **Phase** | 3, 4, 5 |
| **Severity** | Medium |
| **Expected Behavior** | Cap at `MAX_LINKS_PER_NOTE` (5) |
| **Mitigation** | Raise `SIMILARITY_THRESHOLD` if graph too dense |

### 3.4 Self-linking

| | |
|---|---|
| **Scenario** | Note matches itself with similarity 1.0 |
| **Phase** | 3 |
| **Severity** | Medium |
| **Expected Behavior** | Exclude self from similarity results |
| **Mitigation** | Filter same path/ID in `find_similar()` |

### 3.5 Duplicate wikilinks on re-run

| | |
|---|---|
| **Scenario** | `link.py --all` executed multiple times |
| **Phase** | 3 |
| **Severity** | Medium |
| **Expected Behavior** | Idempotent — no duplicate `## Related` entries |
| **Mitigation** | Parse existing links before insert; set-based dedup |

### 3.6 Embedding model download fails (offline)

| | |
|---|---|
| **Scenario** | No internet when sentence-transformers downloads model |
| **Phase** | 3, 5 |
| **Severity** | High |
| **Expected Behavior** | Clear error with manual download instructions |
| **Mitigation** | Pre-download in Phase 0; cache model locally |

### 3.7 Very short note (single word)

| | |
|---|---|
| **Scenario** | Note body is just "Docker" |
| **Phase** | 3 |
| **Severity** | Low |
| **Expected Behavior** | Embed title + summary + body; may match loosely |
| **Mitigation** | Accept noisy matches; user can raise threshold |

### 3.8 Stale embedding cache after new notes

| | |
|---|---|
| **Scenario** | New wiki notes added but `.cache/` not invalidated |
| **Phase** | 3, 5 |
| **Severity** | Medium |
| **Expected Behavior** | New notes missing from similarity search until rebuild |
| **Mitigation** | Rebuild cache when note count changes; or skip cache in MVP |

### 3.9 Bidirectional link update fails mid-write

| | |
|---|---|
| **Scenario** | Link added to note A; crash before updating note B |
| **Phase** | 3 |
| **Severity** | Low |
| **Expected Behavior** | One-directional link; graph still works |
| **Mitigation** | Re-run `link.py --all` to heal |

### 3.10 Windows vs Linux path separators in wikilinks

| | |
|---|---|
| **Scenario** | Links stored with `\` break on Linux deploy |
| **Phase** | 2–8 |
| **Severity** | High |
| **Expected Behavior** | Consistent forward slashes in all stored paths |
| **Mitigation** | Always use `Path.as_posix()` when writing links |

---

## 4. Graph Builder (`build_graph.py`) — Phase 4

### 4.1 Empty wiki folder

| | |
|---|---|
| **Scenario** | No classified notes yet |
| **Phase** | 4 |
| **Severity** | Medium |
| **Expected Behavior** | Export empty graph JSON with zero counts |
| **Mitigation** | Don't crash; app shows "No notes yet" |

### 4.2 Broken wikilink (target deleted / renamed)

| | |
|---|---|
| **Scenario** | `[[Resources/deleted-note]]` references missing file |
| **Phase** | 4 |
| **Severity** | Medium |
| **Expected Behavior** | Log warning; skip edge; continue build |
| **Mitigation** | `resolve_link()` returns None for missing targets |

### 4.3 Ambiguous wikilink (same slug in multiple categories)

| | |
|---|---|
| **Scenario** | `[[meeting-notes]]` exists in Projects and Areas |
| **Phase** | 4 |
| **Severity** | Medium |
| **Expected Behavior** | Prefer full path `[[Areas/meeting-notes]]`; log ambiguity |
| **Mitigation** | Require category prefix in wikilinks from `link.py` |

### 4.4 Duplicate edges (A→B and B→A)

| | |
|---|---|
| **Scenario** | Bidirectional linking creates two edges |
| **Phase** | 4 |
| **Severity** | Low |
| **Expected Behavior** | Consistent undirected or directed representation |
| **Mitigation** | Dedup edges by sorted `(source, target)` pair |

### 4.5 Node with missing frontmatter `id`

| | |
|---|---|
| **Scenario** | Hand-edited wiki note missing `id` |
| **Phase** | 4 |
| **Severity** | Medium |
| **Expected Behavior** | Auto-generate ID from path hash or skip with warning |
| **Mitigation** | Validate frontmatter on parse |

### 4.6 Malformed markdown / invalid YAML frontmatter

| | |
|---|---|
| **Scenario** | User hand-edits wiki note and breaks YAML |
| **Phase** | 4 |
| **Severity** | High |
| **Expected Behavior** | Skip file with error log; continue with valid notes |
| **Mitigation** | Per-file try/except in `parse_wiki_notes()` |

### 4.7 Orphan nodes (no edges)

| | |
|---|---|
| **Scenario** | Note has no related links |
| **Phase** | 4 |
| **Severity** | Low |
| **Expected Behavior** | Still included as a node in `graph.json` |
| **Mitigation** | Acceptance criteria require orphan inclusion |

### 4.8 Missing or corrupted `graph.json` at app startup

| | |
|---|---|
| **Scenario** | File deleted or invalid JSON |
| **Phase** | 5, 8 |
| **Severity** | High |
| **Expected Behavior** | App shows error + "Run build_graph.py" instruction |
| **Mitigation** | Validate JSON on load; graceful fallback UI |

---

## 5. Ask Module (`ask.py`) — Phase 5

### 5.1 Question with no matching notes

| | |
|---|---|
| **Scenario** | "What's the weather?" — nothing relevant in wiki |
| **Phase** | 5 |
| **Severity** | Medium |
| **Expected Behavior** | Return "I couldn't find relevant notes" with empty sources |
| **Mitigation** | Minimum retrieval similarity; skip LLM if no chunks |

### 5.2 Hallucination risk (topic not in notes)

| | |
|---|---|
| **Scenario** | LLM invents facts not in retrieved context |
| **Phase** | 5 |
| **Severity** | Critical |
| **Expected Behavior** | Answer grounded in sources; say "insufficient" when unsure |
| **Mitigation** | Strict system prompt; always show sources; low temperature |

### 5.3 Empty question string

| | |
|---|---|
| **Scenario** | User clicks Ask with blank input |
| **Phase** | 5 |
| **Severity** | Low |
| **Expected Behavior** | No API call; show validation message |
| **Mitigation** | Validate in UI and CLI |

### 5.4 Very long question

| | |
|---|---|
| **Scenario** | User pastes entire document as question |
| **Phase** | 5 |
| **Severity** | Low |
| **Expected Behavior** | Truncate for embedding; may hit synthesis token limits |
| **Mitigation** | Truncate question (~500 chars) for embedding |

### 5.5 Groq failure during synthesis

| | |
|---|---|
| **Scenario** | Retrieval succeeds but LLM call fails |
| **Phase** | 5 |
| **Severity** | High |
| **Expected Behavior** | Return retrieved sources with "Could not synthesize answer" |
| **Mitigation** | Fallback to listing top sources without LLM summary |

### 5.6 Contradictory retrieved notes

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
| **Scenario** | New notes added but ask() uses old cache |
| **Phase** | 5, 7 |
| **Severity** | Medium |
| **Expected Behavior** | New notes not retrieved until cache rebuild |
| **Mitigation** | Rebuild index on app startup or pipeline run |

### 5.8 Correct answer but wrong sources

| | |
|---|---|
| **Scenario** | LLM paraphrases well but cites irrelevant notes |
| **Phase** | 5, 7 |
| **Severity** | Medium |
| **Expected Behavior** | Sources should match retrieval scores |
| **Mitigation** | Display retrieval scores; user verifies sources |

---

## 6. Streamlit App (`app.py`) — Phases 5, 8, 9

### 6.1 vis-network CDN blocked

| | |
|---|---|
| **Scenario** | Corporate firewall / offline CDN failure |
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
| **Expected Behavior** | Still usable for MVP scale |
| **Mitigation** | Limit physics iterations; category filters (post-MVP) |

### 6.3 Streamlit rerun clears ask answer

| | |
|---|---|
| **Scenario** | Sidebar interaction clears previous answer |
| **Phase** | 5 |
| **Severity** | Low |
| **Expected Behavior** | Persist last answer across reruns |
| **Mitigation** | Store question + answer in `st.session_state` |

### 6.4 Mobile viewport — graph too small

| | |
|---|---|
| **Scenario** | Open deployed app on phone |
| **Phase** | 8, 9 |
| **Severity** | Low |
| **Expected Behavior** | Graph scrollable; ask bar usable |
| **Mitigation** | `layout="wide"`; responsive height |

### 6.5 Concurrent users on Streamlit Cloud

| | |
|---|---|
| **Scenario** | Multiple people use public URL |
| **Phase** | 8 |
| **Severity** | Low (MVP) |
| **Expected Behavior** | Read-only app works for all |
| **Mitigation** | No write operations in deployed MVP |

### 6.6 Missing wiki / empty brain on deploy

| | |
|---|---|
| **Scenario** | `wiki/` or `graph.json` not committed |
| **Phase** | 8 |
| **Severity** | High |
| **Expected Behavior** | Empty-state UI with setup instructions |
| **Mitigation** | Pre-deploy checklist; commit processed data for MVP |

---

## 7. Deployment & Environment — Phases 0, 8

### 7.1 Secrets committed to GitHub

| | |
|---|---|
| **Scenario** | `.env` accidentally pushed |
| **Phase** | 8 |
| **Severity** | Critical |
| **Expected Behavior** | Key must be rotated immediately |
| **Mitigation** | `.gitignore` includes `.env`; commit only `.env.example` |

### 7.2 Streamlit Cloud build timeout (torch / transformers)

| | |
|---|---|
| **Scenario** | First deploy takes too long installing heavy deps |
| **Phase** | 8 |
| **Severity** | High |
| **Expected Behavior** | Build completes or fails with clear log |
| **Mitigation** | Pre-commit cache; lazy-load model; pin lighter deps if needed |

### 7.3 Cold start — slow first query

| | |
|---|---|
| **Scenario** | First ask() loads embedding model on Streamlit Cloud |
| **Phase** | 8 |
| **Severity** | Medium |
| **Expected Behavior** | Loading spinner; subsequent queries faster |
| **Mitigation** | `@st.cache_resource` for model; warm-up on startup |

### 7.4 Python version mismatch

| | |
|---|---|
| **Scenario** | Local Python 3.14 vs Cloud 3.10/3.11 |
| **Phase** | 8 |
| **Severity** | Medium |
| **Expected Behavior** | Build fails or type/runtime errors |
| **Mitigation** | Add `runtime.txt` / `.python-version` specifying supported version |

### 7.5 Dependency install failure in fresh venv

| | |
|---|---|
| **Scenario** | `pip install -r requirements.txt` fails on a machine |
| **Phase** | 0, 8 |
| **Severity** | High |
| **Expected Behavior** | Clear install error; document Python version |
| **Mitigation** | Test requirements in clean venv before deploy |

### 7.6 Read-only filesystem on cloud

| | |
|---|---|
| **Scenario** | Capture/classify try to write on Streamlit Cloud |
| **Phase** | 8 |
| **Severity** | High |
| **Expected Behavior** | Deployed app is read-only over committed wiki/graph |
| **Mitigation** | Capture locally; push wiki + graph.json to repo |

---

## 8. Pipeline & Data Integrity — Phases 6, 7

### 8.1 Partial pipeline run (classify without link/graph)

| | |
|---|---|
| **Scenario** | User runs classify but forgets link + graph |
| **Phase** | 7 |
| **Severity** | Medium |
| **Expected Behavior** | Wiki exists but graph stale / no semantic links |
| **Mitigation** | `pipeline.py` runs all steps; README documents order |

### 8.2 Manual wiki edit breaks links

| | |
|---|---|
| **Scenario** | User renames file without updating wikilinks |
| **Phase** | 4, 5 |
| **Severity** | Medium |
| **Expected Behavior** | Broken edges skipped at graph build |
| **Mitigation** | Re-run `link.py` after edits; avoid manual renames |

### 8.3 Git merge conflict in markdown notes

| | |
|---|---|
| **Scenario** | Two machines capture/classify simultaneously |
| **Phase** | 8 |
| **Severity** | Low |
| **Expected Behavior** | Standard git conflict resolution |
| **Mitigation** | Single-writer workflow for MVP |

### 8.4 Disk full during capture

| | |
|---|---|
| **Scenario** | No space left on device |
| **Phase** | 1 |
| **Severity** | Critical |
| **Expected Behavior** | IOError with clear message; no corrupt partial file |
| **Mitigation** | Write to temp file then atomic rename |

### 8.5 Testing with dummy/lorem data only

| | |
|---|---|
| **Scenario** | All captures are "test 1", "test 2" |
| **Phase** | 1–7 |
| **Severity** | High (project requirement) |
| **Expected Behavior** | Fails acceptance — must use real personal notes |
| **Mitigation** | PROBLEM_STATEMENT requires real data |

### 8.6 Fewer than 15 wiki notes at graph phase

| | |
|---|---|
| **Scenario** | Only 8 notes classified |
| **Phase** | 3, 4 |
| **Severity** | Medium |
| **Expected Behavior** | Graph works but sparse |
| **Mitigation** | Phase 3 task: capture 5+ more items before Week 3 demo |

---

## 9. Security & Privacy

### 9.1 Sensitive data in public deployment

| | |
|---|---|
| **Scenario** | Passwords, medical, or private notes deployed publicly |
| **Phase** | 8, 9 |
| **Severity** | Critical |
| **Expected Behavior** | User aware of public exposure |
| **Mitigation** | README warning; private repo; sanitize before deploy |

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
| **Expected Behavior** | Fetch only http/https with timeout; avoid private networks |
| **Mitigation** | Block private IP ranges; 5s timeout; optional disable URL fetch |

### 9.4 API key leaked in logs or errors

| | |
|---|---|
| **Scenario** | Exception dump includes env contents |
| **Phase** | 2, 5, 8 |
| **Severity** | High |
| **Expected Behavior** | Errors never print API key |
| **Mitigation** | Log only key presence/absence, never value |

---

## Edge Case Priority Matrix

| Priority | IDs | Action |
|----------|-----|--------|
| **P0 — Must handle in MVP** | 2.1, 2.3, 2.4, 3.4, 3.5, 3.10, 4.2, 4.6, 5.1, 5.2, 5.3, 7.1, 9.1 | Implement before Phase 5 ship |
| **P1 — Should handle** | 1.1, 1.3, 1.6, 2.2, 2.6, 2.7, 3.1, 3.6, 4.1, 4.8, 5.5, 6.3, 6.6, 8.1 | Implement during Phases 2–5 |
| **P2 — Nice to have** | 1.2, 1.9, 3.2, 3.7, 6.2, 6.4, 8.3 | Document or defer post-MVP |
| **P3 — Theoretical/rare** | 1.11, 9.3 | Monitor; fix if encountered |

---

## Phase → Edge Case Mapping

| Phase | Focus | Key edge cases |
|-------|-------|----------------|
| 0 | Setup | 2.1, 7.5 |
| 1 | Capture | 1.1–1.13, 8.4, 9.3 |
| 2 | Classify | 2.1–2.10, 9.2 |
| 3 | Link | 3.1–3.10 |
| 4 | Graph | 4.1–4.8 |
| 5 | UI + Ask | 5.1–5.8, 6.1–6.3 |
| 6–7 | Testing | 8.1–8.6 |
| 8–9 | Deploy | 6.4–6.6, 7.1–7.6, 9.1 |

---

## Quick Test Scripts

```bash
# Empty note (should fail)
python capture.py --note ""

# Invalid URL (should still capture if normalize fails gracefully, else clear error)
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

# Idempotent classify / link
python classify.py --all
python classify.py --all
python link.py --all
python link.py --all
```

---

## Risk Register Crosswalk

From [implementation-plan.md](./implementation-plan.md) risk register:

| Plan risk | Edge-case IDs |
|-----------|---------------|
| Groq API key invalid | 2.1 |
| PDF files unreadable | 1.7, 1.8 |
| LLM returns bad JSON | 2.3, 2.4 |
| Embedding model slow / offline | 3.6, 7.3 |
| Too many/few links | 3.2, 3.3 |
| Broken wikilink paths | 4.2, 4.3 |
| vis-network not rendering | 6.1 |
| RAG hallucination | 5.1, 5.2 |
| Streamlit Cloud build fails | 7.2, 7.5 |
| Cold start slow | 7.3 |

---

*Document version: 1.0 — aligned with doc/architecture.md and doc/implementation-plan.md*
