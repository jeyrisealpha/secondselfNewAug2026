"""Phase 0 verification: config import and optional Groq API check."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402


def check_directories() -> list[str]:
    errors: list[str] = []
    for d in [config.RAW_DIR, config.WIKI_DIR]:
        if not d.is_dir():
            errors.append(f"Missing directory: {d}")
    for cat in config.PARA_CATEGORIES:
        if not (config.WIKI_DIR / cat).is_dir():
            errors.append(f"Missing wiki category: {cat}")
    return errors


def check_groq() -> tuple[bool, str]:
    from dotenv import load_dotenv

    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "gsk_your_key_here":
        return False, "GROQ_API_KEY not set in .env (copy from .env.example)"

    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model=config.GROQ_MODEL,
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            max_tokens=10,
        )
        text = (response.choices[0].message.content or "").strip()
        return True, f"Groq API OK — model responded: {text!r}"
    except Exception as e:
        return False, f"Groq API check failed: {e}"


def main() -> int:
    print("SecondSelf Phase 0 — Setup Verification\n")

    errors = check_directories()
    if errors:
        for err in errors:
            print(f"  FAIL: {err}")
        return 1
    print("  OK: Directory structure")

    print(f"  OK: config.py (model={config.GROQ_MODEL})")

    ok, msg = check_groq()
    if ok:
        print(f"  OK: {msg}")
    else:
        print(f"  SKIP: {msg}")
        print("\n  Add your Groq API key to .env to complete Phase 0.8")

    print("\nPhase 0 scaffold verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
