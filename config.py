"""Shared configuration for SecondSelf."""

from pathlib import Path

RAW_DIR = Path("raw")
WIKI_DIR = Path("wiki")
GRAPH_PATH = Path("graph.json")
CACHE_DIR = Path(".cache")

SIMILARITY_THRESHOLD = 0.75
MAX_LINKS_PER_NOTE = 5
RETRIEVAL_TOP_K = 7

GROQ_MODEL = "llama-3.1-8b-instant"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

PARA_CATEGORIES = ["Projects", "Areas", "Resources", "Archives"]
