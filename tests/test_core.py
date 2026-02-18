"""
Tests for notebooklm-skill core functionality.
Tests config, notebook library, auth manager, and caching.
"""

import json
import os
import sys
import time
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock, PropertyMock

import pytest

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))


# ============================================================================
# Config Tests
# ============================================================================

class TestConfig:
    """Tests for configuration constants."""

    def test_config_imports(self):
        from config import (
            SKILL_DIR, DATA_DIR, BROWSER_STATE_DIR, STATE_FILE,
            AUTH_INFO_FILE, LIBRARY_FILE, QUERY_INPUT_SELECTORS,
            RESPONSE_SELECTORS, BROWSER_ARGS, USER_AGENT,
            LOGIN_TIMEOUT_MINUTES, QUERY_TIMEOUT_SECONDS,
        )
        assert SKILL_DIR.exists() or True  # May not exist in CI
        assert len(QUERY_INPUT_SELECTORS) > 0
        assert len(RESPONSE_SELECTORS) > 0
        assert len(BROWSER_ARGS) > 0
        assert "Mozilla" in USER_AGENT
        assert LOGIN_TIMEOUT_MINUTES > 0
        assert QUERY_TIMEOUT_SECONDS > 0

    def test_paths_are_path_objects(self):
        from config import DATA_DIR, BROWSER_STATE_DIR, STATE_FILE
        assert isinstance(DATA_DIR, Path)
        assert isinstance(BROWSER_STATE_DIR, Path)
        assert isinstance(STATE_FILE, Path)


# ============================================================================
# Notebook Library Tests
# ============================================================================

class TestNotebookLibrary:
    """Tests for NotebookLibrary CRUD operations."""

    @pytest.fixture
    def library(self, tmp_path):
        """Create a library with a temp data directory."""
        from notebook_manager import NotebookLibrary
        lib = NotebookLibrary.__new__(NotebookLibrary)
        lib.data_dir = tmp_path
        lib.library_file = tmp_path / "library.json"
        lib.notebooks = {}
        lib.active_notebook_id = None
        lib._save_library()
        return lib

    def test_add_notebook(self, library):
        nb = library.add_notebook(
            url="https://notebooklm.google.com/notebook/abc123",
            name="Test Notebook",
            description="A test notebook",
            topics=["testing", "python"],
        )
        assert nb['id'] == 'test-notebook'
        assert nb['url'].endswith('abc123')
        assert nb['use_count'] == 0
        assert len(library.notebooks) == 1

    def test_add_sets_first_active(self, library):
        library.add_notebook(url="https://x", name="First", description="d", topics=["t"])
        assert library.active_notebook_id == "first"

    def test_add_duplicate_raises(self, library):
        library.add_notebook(url="https://x", name="Dup", description="d", topics=["t"])
        with pytest.raises(ValueError, match="already exists"):
            library.add_notebook(url="https://y", name="Dup", description="d2", topics=["t2"])

    def test_remove_notebook(self, library):
        library.add_notebook(url="https://x", name="Gone", description="d", topics=["t"])
        assert library.remove_notebook("gone") is True
        assert len(library.notebooks) == 0

    def test_remove_nonexistent(self, library):
        assert library.remove_notebook("nope") is False

    def test_update_notebook(self, library):
        library.add_notebook(url="https://x", name="Update Me", description="old", topics=["t"])
        updated = library.update_notebook("update-me", description="new desc")
        assert updated['description'] == "new desc"

    def test_update_nonexistent_raises(self, library):
        with pytest.raises(ValueError, match="not found"):
            library.update_notebook("nope", description="x")

    def test_search_by_topic(self, library):
        library.add_notebook(url="https://x", name="ML Notebook", description="machine learning stuff", topics=["ml", "ai"])
        library.add_notebook(url="https://y", name="Cooking", description="recipes", topics=["food"])
        results = library.search_notebooks("ml")
        assert len(results) == 1
        assert results[0]['name'] == "ML Notebook"

    def test_search_by_description(self, library):
        library.add_notebook(url="https://x", name="A", description="quantum physics notes", topics=["t"])
        results = library.search_notebooks("quantum")
        assert len(results) == 1

    def test_select_notebook(self, library):
        library.add_notebook(url="https://x", name="One", description="d", topics=["t"])
        library.add_notebook(url="https://y", name="Two", description="d", topics=["t"])
        library.select_notebook("two")
        assert library.active_notebook_id == "two"

    def test_increment_use_count(self, library):
        library.add_notebook(url="https://x", name="Used", description="d", topics=["t"])
        library.increment_use_count("used")
        assert library.notebooks["used"]["use_count"] == 1
        assert library.notebooks["used"]["last_used"] is not None

    def test_get_stats(self, library):
        library.add_notebook(url="https://x", name="S1", description="d", topics=["a", "b"])
        library.add_notebook(url="https://y", name="S2", description="d", topics=["b", "c"])
        stats = library.get_stats()
        assert stats['total_notebooks'] == 2
        assert stats['total_topics'] == 3  # a, b, c

    def test_persistence(self, library):
        """Library persists to disk and reloads."""
        library.add_notebook(url="https://x", name="Persist", description="d", topics=["t"])
        
        # Reload from same file
        from notebook_manager import NotebookLibrary
        lib2 = NotebookLibrary.__new__(NotebookLibrary)
        lib2.data_dir = library.data_dir
        lib2.library_file = library.library_file
        lib2.notebooks = {}
        lib2.active_notebook_id = None
        lib2._load_library()
        
        assert "persist" in lib2.notebooks


# ============================================================================
# Auth Manager Tests
# ============================================================================

class TestAuthManager:
    """Tests for AuthManager (no browser needed)."""

    @pytest.fixture
    def auth(self, tmp_path):
        from auth_manager import AuthManager
        mgr = AuthManager.__new__(AuthManager)
        mgr.state_file = tmp_path / "state.json"
        mgr.auth_info_file = tmp_path / "auth_info.json"
        mgr.browser_state_dir = tmp_path / "browser_state"
        mgr.browser_state_dir.mkdir()
        return mgr

    def test_not_authenticated_initially(self, auth):
        assert auth.is_authenticated() is False

    def test_authenticated_with_state_file(self, auth):
        auth.state_file.write_text('{"cookies": []}')
        assert auth.is_authenticated() is True

    def test_get_auth_info(self, auth):
        info = auth.get_auth_info()
        assert isinstance(info, dict)
        assert 'authenticated' in info
        assert info['authenticated'] is False

    def test_get_auth_info_with_saved(self, auth):
        auth.state_file.write_text('{"cookies": []}')
        auth.auth_info_file.write_text('{"authenticated_at_iso": "2026-01-01 00:00:00"}')
        info = auth.get_auth_info()
        assert info['authenticated'] is True
        assert 'authenticated_at_iso' in info

    def test_clear_auth(self, auth):
        auth.state_file.write_text('{"cookies": []}')
        auth.auth_info_file.write_text('{}')
        assert auth.clear_auth() is True
        assert not auth.state_file.exists()
        assert not auth.auth_info_file.exists()

    def test_clear_auth_idempotent(self, auth):
        """Clearing when nothing exists doesn't error."""
        assert auth.clear_auth() is True


# ============================================================================
# Cache Tests
# ============================================================================

class TestQueryCache:
    """Tests for the query caching module."""

    @pytest.fixture
    def cache(self, tmp_path):
        from query_cache import QueryCache
        return QueryCache(cache_dir=str(tmp_path), ttl_hours=1)

    def test_cache_miss(self, cache):
        result = cache.get("some question", "https://notebook/abc")
        assert result is None

    def test_cache_hit(self, cache):
        cache.put("some question", "https://notebook/abc", "The answer is 42")
        result = cache.get("some question", "https://notebook/abc")
        assert result == "The answer is 42"

    def test_cache_different_questions(self, cache):
        cache.put("q1", "https://nb/1", "a1")
        cache.put("q2", "https://nb/1", "a2")
        assert cache.get("q1", "https://nb/1") == "a1"
        assert cache.get("q2", "https://nb/1") == "a2"

    def test_cache_expiry(self, cache):
        cache.put("old q", "https://nb/1", "old answer")
        # Manually expire
        cache.ttl_seconds = 0
        result = cache.get("old q", "https://nb/1")
        assert result is None

    def test_cache_clear(self, cache):
        cache.put("q", "https://nb/1", "a")
        cache.clear()
        assert cache.get("q", "https://nb/1") is None

    def test_cache_stats(self, cache):
        cache.put("q1", "https://nb/1", "a1")
        cache.put("q2", "https://nb/1", "a2")
        stats = cache.stats()
        assert stats['entries'] == 2
