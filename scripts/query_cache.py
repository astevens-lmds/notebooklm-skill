"""
Query Cache for NotebookLM Skill.

Caches question→answer pairs per notebook to avoid redundant browser sessions.
Uses a simple file-based cache with TTL expiration.
"""

import hashlib
import json
import time
from pathlib import Path
from typing import Optional


class QueryCache:
    """File-based cache for NotebookLM query results."""

    def __init__(self, cache_dir: str = None, ttl_hours: float = 24):
        """
        Initialize the query cache.

        Args:
            cache_dir: Directory for cache files. Defaults to data/cache/ in skill dir.
            ttl_hours: Time-to-live in hours for cached entries.
        """
        if cache_dir:
            self.cache_dir = Path(cache_dir)
        else:
            self.cache_dir = Path(__file__).parent.parent / "data" / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl_seconds = ttl_hours * 3600

    def _cache_key(self, question: str, notebook_url: str) -> str:
        """Generate a cache key from question + notebook URL."""
        raw = f"{notebook_url}::{question.strip().lower()}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    def _cache_file(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get(self, question: str, notebook_url: str) -> Optional[str]:
        """
        Retrieve a cached answer.

        Args:
            question: The question that was asked.
            notebook_url: The notebook URL.

        Returns:
            Cached answer string, or None if miss/expired.
        """
        key = self._cache_key(question, notebook_url)
        cache_file = self._cache_file(key)

        if not cache_file.exists():
            return None

        try:
            with open(cache_file, 'r') as f:
                entry = json.load(f)

            # Check expiry
            if time.time() - entry.get('timestamp', 0) > self.ttl_seconds:
                cache_file.unlink(missing_ok=True)
                return None

            return entry.get('answer')
        except (json.JSONDecodeError, KeyError, OSError):
            cache_file.unlink(missing_ok=True)
            return None

    def put(self, question: str, notebook_url: str, answer: str):
        """
        Store an answer in the cache.

        Args:
            question: The question asked.
            notebook_url: The notebook URL.
            answer: The answer to cache.
        """
        key = self._cache_key(question, notebook_url)
        entry = {
            'question': question,
            'notebook_url': notebook_url,
            'answer': answer,
            'timestamp': time.time(),
        }
        try:
            with open(self._cache_file(key), 'w') as f:
                json.dump(entry, f)
        except OSError as e:
            print(f"[CACHE] Warning: could not write cache: {e}")

    def clear(self):
        """Remove all cached entries."""
        for f in self.cache_dir.glob("*.json"):
            f.unlink(missing_ok=True)

    def stats(self) -> dict:
        """Return cache statistics."""
        files = list(self.cache_dir.glob("*.json"))
        valid = 0
        expired = 0
        now = time.time()

        for f in files:
            try:
                with open(f) as fh:
                    entry = json.load(fh)
                if now - entry.get('timestamp', 0) <= self.ttl_seconds:
                    valid += 1
                else:
                    expired += 1
            except Exception:
                expired += 1

        return {
            'entries': len(files),
            'valid': valid,
            'expired': expired,
            'cache_dir': str(self.cache_dir),
        }
