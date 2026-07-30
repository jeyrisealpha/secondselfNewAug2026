# SecondSelf — Your Personal AI Second Brain

Capture anything → AI organizes it (PARA) → auto-links related notes → interactive knowledge graph → ask questions in plain English.

> **Status:** Phase 2 complete — auto-classification ready. See [implementation-plan.md](./implementation-plan.md) for build phases.

## Quick Start

```bash
# 1. Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure API key
copy .env.example .env       # Windows
# cp .env.example .env       # macOS/Linux
# Edit .env and set GROQ_API_KEY

# 4. Verify setup
python -c "import config; print('Config OK')"
```

## Project Structure

```
raw/          # Raw captures (timestamp + UUID)
wiki/         # Organized notes (PARA categories)
capture.py    # Phase 1 — one-command capture
classify.py   # Phase 2 — PARA auto-classification
link.py       # Phase 3 — coming soon
build_graph.py
ask.py
app.py
```

## Capture (Phase 1)

```bash
python capture.py --note "Your idea here"
python capture.py --url "https://docs.groq.com"
python capture.py --file "path\\to\\document.pdf"
```

## Classify (Phase 2)

```bash
python classify.py --all
python classify.py --file raw/20260724_152006_6c23b99e-1072-4e9f-8805-dc44ef1f3aba.md
```

Requires `GROQ_API_KEY` in `.env`.

## Documentation

- [PROBLEM_STATEMENT.md](./PROBLEM_STATEMENT.md) — What we're building
- [architecture.md](./architecture.md) — System design
- [implementation-plan.md](./implementation-plan.md) — Phase-wise build guide
- [edge-case.md](./edge-case.md) — Edge cases and mitigations

## License

Personal learning project.
