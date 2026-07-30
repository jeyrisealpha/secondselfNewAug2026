"""Classify raw captures into PARA-organized wiki notes via Groq LLM."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import frontmatter
from dotenv import load_dotenv
from groq import Groq

from config import GROQ_MODEL, PARA_CATEGORIES, RAW_DIR, WIKI_DIR

MAX_CLASSIFY_CHARS = 6000
GROQ_RETRY_DELAY = 2


@dataclass
class ClassificationResult:
    category: str
    tags: list[str]
    summary: str
    title: str


@dataclass
class RawCapture:
    path: Path
    metadata: dict[str, Any]
    body: str


def utc_timestamp() -> datetime:
    return datetime.now(UTC)


def format_timestamp(dt: datetime | None = None) -> str:
    value = dt or utc_timestamp()
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def get_groq_client() -> Groq:
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "gsk_your_key_here":
        raise ValueError("GROQ_API_KEY not set in .env")
    return Groq(api_key=api_key)


def load_raw(raw_path: Path) -> RawCapture:
    post = frontmatter.load(raw_path)
    return RawCapture(path=raw_path, metadata=dict(post.metadata), body=post.content or "")


def normalize_category(category: str) -> str:
    cleaned = category.strip()
    aliases = {
        "project": "Projects",
        "projects": "Projects",
        "area": "Areas",
        "areas": "Areas",
        "resource": "Resources",
        "resources": "Resources",
        "archive": "Archives",
        "archives": "Archives",
    }
    normalized = aliases.get(cleaned.lower(), cleaned)
    if normalized not in PARA_CATEGORIES:
        return "Resources"
    return normalized


def slugify(title: str) -> str:
    slug = title.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_-]+", "-", slug).strip("-")
    if not slug:
        slug = "untitled"
    return slug[:80]


def extract_json_block(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def build_classification_prompt(body: str, metadata: dict[str, Any]) -> str:
    context_parts = []
    if metadata.get("label"):
        context_parts.append(f"Label: {metadata['label']}")
    if metadata.get("url"):
        context_parts.append(f"URL: {metadata['url']}")
    if metadata.get("source_type"):
        context_parts.append(f"Source type: {metadata['source_type']}")
    if metadata.get("original_filename"):
        context_parts.append(f"Original filename: {metadata['original_filename']}")

    context = "\n".join(context_parts)
    content = body.strip()
    if len(content) > MAX_CLASSIFY_CHARS:
        content = content[:MAX_CLASSIFY_CHARS] + "\n\n[Content truncated for classification]"

    return f"{context}\n\nCapture content:\n{content}".strip()


def fallback_classification(raw: RawCapture) -> ClassificationResult:
    title = (
        raw.metadata.get("label")
        or raw.metadata.get("page_title")
        or raw.metadata.get("original_filename")
        or raw.path.stem
    )
    source_type = raw.metadata.get("source_type", "note")
    category = "Projects" if source_type == "note" and "secondself" in raw.body.lower() else "Resources"
    return ClassificationResult(
        category=category,
        tags=[source_type, "uncategorized"],
        summary=f"Captured {source_type} content (fallback classification).",
        title=str(title)[:80],
    )


def parse_classification_response(text: str) -> ClassificationResult:
    data = extract_json_block(text)
    category = normalize_category(str(data.get("category", "Resources")))
    tags = data.get("tags") or []
    if not isinstance(tags, list):
        tags = [str(tags)]
    tags = [str(tag).strip().lower().replace(" ", "-") for tag in tags if str(tag).strip()][:8]

    summary = str(data.get("summary", "")).strip() or "No summary provided."
    title = str(data.get("title", "")).strip() or summary[:80]

    return ClassificationResult(
        category=category,
        tags=tags,
        summary=summary[:240],
        title=title[:80],
    )


def call_groq(prompt: str, client: Groq | None = None) -> ClassificationResult:
    client = client or get_groq_client()
    system_prompt = (
        "You are a knowledge organizer. Classify the following capture using the PARA method.\n"
        "Categories: Projects (active work with deadlines), Areas (ongoing responsibilities), "
        "Resources (reference material), Archives (inactive/completed items).\n"
        "Return ONLY valid JSON:\n"
        '{"category": "Projects|Areas|Resources|Archives", "tags": ["tag1","tag2"], '
        '"summary": "one line", "title": "short title"}'
    )

    last_error: Exception | None = None
    for attempt in range(2):
        try:
            response = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=400,
            )
            text = response.choices[0].message.content or ""
            return parse_classification_response(text)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            last_error = exc
            time.sleep(GROQ_RETRY_DELAY)
        except Exception as exc:
            raise exc

    raise ValueError(f"Failed to parse Groq classification response: {last_error}")


def classify_raw(raw_path: Path, client: Groq | None = None) -> ClassificationResult:
    raw = load_raw(raw_path)
    if not raw.body.strip() and not raw.metadata.get("url") and not raw.metadata.get("label"):
        raise ValueError(f"Raw capture is empty: {raw_path}")

    prompt = build_classification_prompt(raw.body, raw.metadata)
    try:
        return call_groq(prompt, client=client)
    except ValueError:
        return fallback_classification(raw)


def source_raw_key(raw_path: Path) -> str:
    return raw_path.as_posix()


def is_already_classified(raw_path: Path) -> bool:
    key = source_raw_key(raw_path)
    for wiki_file in WIKI_DIR.rglob("*.md"):
        post = frontmatter.load(wiki_file)
        if post.get("source_raw") == key:
            return True
    return False


def unique_wiki_path(category: str, slug: str) -> Path:
    base = WIKI_DIR / category / f"{slug}.md"
    if not base.exists():
        return base
    return WIKI_DIR / category / f"{slug}-{uuid.uuid4().hex[:8]}.md"


def move_to_wiki(raw_path: Path, result: ClassificationResult) -> Path:
    raw = load_raw(raw_path)
    wiki_path = unique_wiki_path(result.category, slugify(result.title))
    wiki_path.parent.mkdir(parents=True, exist_ok=True)

    metadata = {
        "id": raw.metadata.get("id") or str(uuid.uuid4()),
        "category": result.category,
        "tags": result.tags,
        "summary": result.summary,
        "links": [],
        "source_raw": source_raw_key(raw_path),
        "created_at": format_timestamp(),
    }

    body = raw.body.strip()
    if not body.startswith("#"):
        body = f"# {result.title}\n\n{body}"

    post = frontmatter.Post(body + "\n", **metadata)
    wiki_path.write_text(frontmatter.dumps(post), encoding="utf-8")
    return wiki_path


def process_all_unclassified(client: Groq | None = None) -> list[Path]:
    client = client or get_groq_client()
    created: list[Path] = []

    raw_files = sorted(RAW_DIR.glob("*.md"))
    for raw_path in raw_files:
        if is_already_classified(raw_path):
            print(f"Skip (already classified): {raw_path.name}")
            continue

        print(f"Classifying: {raw_path.name}")
        result = classify_raw(raw_path, client=client)
        wiki_path = move_to_wiki(raw_path, result)
        created.append(wiki_path)
        print(f"  -> {wiki_path.as_posix()} [{result.category}] {result.title}")

        time.sleep(0.5)

    return created


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Classify raw captures into PARA wiki notes")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="Classify all unprocessed raw captures")
    group.add_argument("--file", type=str, help="Classify a single raw capture file")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        if args.all:
            created = process_all_unclassified()
            print(f"\nClassified {len(created)} capture(s).")
        else:
            raw_path = Path(args.file)
            if not raw_path.exists():
                raise FileNotFoundError(f"Raw file not found: {raw_path}")
            if is_already_classified(raw_path):
                print(f"Already classified: {raw_path.as_posix()}")
                return 0
            result = classify_raw(raw_path)
            wiki_path = move_to_wiki(raw_path, result)
            print(f"Classified -> {wiki_path.as_posix()} [{result.category}]")
    except (ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
