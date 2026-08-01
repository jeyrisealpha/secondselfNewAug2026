"""Capture notes, URLs, and files into raw/ with timestamp + unique ID."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import frontmatter
import requests

from config import RAW_DIR

URL_FETCH_TIMEOUT = 5
TEXT_EXTENSIONS = {".txt", ".md", ".markdown", ".csv", ".json", ".log"}
MAX_URL_CONTENT_CHARS = 8000


@dataclass
class CaptureRecord:
    id: str
    captured_at: str
    source_type: str
    path: Path
    original_filename: str | None = None


def generate_id() -> str:
    return str(uuid.uuid4())


def utc_timestamp() -> datetime:
    return datetime.now(UTC)


def format_captured_at(dt: datetime | None = None) -> str:
    value = dt or utc_timestamp()
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def format_filename_timestamp(dt: datetime | None = None) -> str:
    value = dt or utc_timestamp()
    return value.strftime("%Y%m%d_%H%M%S")


def generate_filename(
    capture_id: str, extension: str, captured_at: datetime | None = None
) -> Path:
    ext = extension if extension.startswith(".") else f".{extension}"
    timestamp = format_filename_timestamp(captured_at)
    return RAW_DIR / f"{timestamp}_{capture_id}{ext}"


def ensure_raw_dir() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)


def unique_capture_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    for _ in range(5):
        path = path.with_name(f"{stem}_{uuid.uuid4().hex[:8]}{suffix}")
        if not path.exists():
            return path
    raise RuntimeError(f"Could not allocate unique capture path for {path.name}")


def build_metadata(
    capture_id: str,
    source_type: str,
    captured_at: datetime,
    original_filename: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "id": capture_id,
        "captured_at": format_captured_at(captured_at),
        "source_type": source_type,
        "original_filename": original_filename,
    }
    metadata.update(extra)
    return metadata


def save_capture(
    content: str, metadata: dict[str, Any], extension: str = ".md"
) -> CaptureRecord:
    ensure_raw_dir()
    capture_id = metadata.get("id") or generate_id()
    captured_at = datetime.strptime(metadata["captured_at"], "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=UTC
    )

    metadata = {**metadata, "id": capture_id}
    path = unique_capture_path(generate_filename(capture_id, extension, captured_at))

    post = frontmatter.Post(content, **metadata)
    path.write_text(frontmatter.dumps(post), encoding="utf-8")

    return CaptureRecord(
        id=capture_id,
        captured_at=metadata["captured_at"],
        source_type=metadata["source_type"],
        path=path,
        original_filename=metadata.get("original_filename"),
    )


def validate_note_text(text: str) -> str:
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Note content cannot be empty")
    return cleaned


def validate_url(url: str) -> str:
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if not parsed.scheme and parsed.path:
        cleaned = f"https://{cleaned.lstrip('/')}"
        parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Invalid URL: {url!r}. Use http:// or https://")
    return cleaned


def fetch_url_content(url: str) -> tuple[str, str | None]:
    try:
        response = requests.get(
            url,
            timeout=URL_FETCH_TIMEOUT,
            headers={"User-Agent": "SecondSelf/1.0 (+capture-bot)"},
        )
        response.raise_for_status()
        html = response.text
        title_match = re.search(
            r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL
        )
        title = title_match.group(1).strip() if title_match else None
        if title:
            title = re.sub(r"\s+", " ", title)

        text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", html)
        text = re.sub(r"(?s)<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) > MAX_URL_CONTENT_CHARS:
            text = text[:MAX_URL_CONTENT_CHARS] + "\n\n[Content truncated]"
        return text or url, title
    except requests.RequestException as exc:
        return url, f"Fetch failed: {exc}"


def extract_pdf_text(path: Path) -> str:
    try:
        from PyPDF2 import PdfReader

        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n\n".join(page.strip() for page in pages if page.strip())
        if text:
            return text
        return "[PDF captured but no extractable text was found — may be scanned/image-only]"
    except Exception as exc:
        return f"[PDF captured but text extraction failed: {exc}]"


def read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def build_file_body(source_path: Path, stored_path: Path | None = None) -> str:
    suffix = source_path.suffix.lower()
    lines = [f"# {source_path.name}", ""]

    if stored_path is not None:
        lines.extend([f"Stored copy: `{stored_path.as_posix()}`", ""])

    if suffix in TEXT_EXTENSIONS:
        lines.append(read_text_file(source_path))
    elif suffix == ".pdf":
        lines.append(extract_pdf_text(source_path))
    else:
        lines.append(f"[Binary file captured: {source_path.name}]")

    return "\n".join(lines).strip() + "\n"


def capture_note(text: str) -> CaptureRecord:
    cleaned = validate_note_text(text)
    captured_at = utc_timestamp()
    capture_id = generate_id()
    metadata = build_metadata(capture_id, "note", captured_at, original_filename=None)
    return save_capture(cleaned + "\n", metadata, extension=".md")


def capture_url(url: str, label: str | None = None) -> CaptureRecord:
    cleaned = validate_url(url)
    captured_at = utc_timestamp()
    capture_id = generate_id()
    fetched_text, title_or_error = fetch_url_content(cleaned)

    heading = label or (
        title_or_error
        if title_or_error and not str(title_or_error).startswith("Fetch failed")
        else cleaned
    )
    body_lines = [f"# {heading}", "", f"URL: {cleaned}", ""]
    if label:
        body_lines.insert(2, f"Label: {label}")
    if title_or_error and str(title_or_error).startswith("Fetch failed"):
        body_lines.extend([f"_{title_or_error}_", ""])
    body_lines.append(fetched_text)

    metadata = build_metadata(
        capture_id,
        "url",
        captured_at,
        original_filename=None,
        url=cleaned,
        label=label,
        page_title=(
            title_or_error
            if title_or_error and not str(title_or_error).startswith("Fetch failed")
            else None
        ),
    )
    return save_capture("\n".join(body_lines).strip() + "\n", metadata, extension=".md")


def capture_file(path: str | Path) -> CaptureRecord:
    source_path = Path(path).expanduser().resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"File not found: {source_path}")
    if not source_path.is_file():
        raise ValueError(f"Not a file: {source_path}")

    captured_at = utc_timestamp()
    capture_id = generate_id()
    ensure_raw_dir()

    suffix = source_path.suffix.lower() or ".bin"
    stored_path: Path | None = None

    if suffix not in TEXT_EXTENSIONS:
        stored_path = unique_capture_path(
            generate_filename(capture_id, suffix, captured_at)
        )
        shutil.copy2(source_path, stored_path)

    body = build_file_body(source_path, stored_path)
    metadata = build_metadata(
        capture_id,
        "file",
        captured_at,
        original_filename=source_path.name,
        stored_path=stored_path.as_posix() if stored_path else None,
    )
    return save_capture(body, metadata, extension=".md")


def capture(content_type: str, content: str | Path) -> CaptureRecord:
    if content_type == "note":
        if not isinstance(content, str):
            raise TypeError("Note capture requires string content")
        return capture_note(content)
    if content_type == "url":
        if not isinstance(content, str):
            raise TypeError("URL capture requires string content")
        return capture_url(content)
    if content_type == "file":
        return capture_file(content)
    raise ValueError(f"Unsupported content type: {content_type}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Capture a note, URL, or file into raw/"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--note", type=str, help="Capture a text note")
    group.add_argument("--url", type=str, help="Capture a URL")
    group.add_argument("--file", type=str, help="Capture a file path")
    parser.add_argument(
        "--label",
        type=str,
        help="Optional label or description (use with --url)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        if args.note is not None:
            record = capture_note(args.note)
        elif args.url is not None:
            record = capture_url(args.url, label=args.label)
        else:
            record = capture_file(args.file)
    except (ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Error saving capture: {exc}", file=sys.stderr)
        return 1

    print(f"Captured {record.source_type} -> {record.path.as_posix()}")
    print(f"ID: {record.id}")
    print(f"Timestamp: {record.captured_at}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
