"""Tests for public demo mode: isolation and AI run caps."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.demo import Quota, session_paths, SAMPLE
from src.tools.database import get_transactions, save_transaction


def test_visitors_do_not_share_data(monkeypatch, tmp_path):
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setattr("tempfile.gettempdir", lambda: str(tmp_path))
    a, _ = session_paths({})
    b, _ = session_paths({})
    save_transaction("2026-12-17", 9.99, "Other", "only visitor A", a)
    assert len(get_transactions(a)) == len(SAMPLE) + 1
    assert len(get_transactions(b)) == len(SAMPLE)


def test_normal_mode_uses_local_db(monkeypatch):
    monkeypatch.delenv("DEMO_MODE", raising=False)
    assert session_paths({}) == ("memory.db", "context_notes.txt")


def test_session_cap(monkeypatch):
    monkeypatch.setenv("DEMO_RUNS_PER_SESSION", "2")
    q, s = Quota(), {}
    assert q.take(s) is None and q.take(s) is None
    assert "free demo analyses" in q.take(s)


def test_daily_cap_survives_new_sessions(monkeypatch):
    monkeypatch.setenv("DEMO_RUNS_PER_DAY", "2")
    q = Quota()
    assert q.take({}) is None and q.take({}) is None
    assert "Today" in q.take({})


def test_llm_provider_selection(monkeypatch):
    import importlib
    monkeypatch.setenv("SERPER_API_KEY", "")
    from src import crew
    importlib.reload(crew)
    for k in ("CLAUDE_MODEL", "GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(k, raising=False)
    # visitor keys are routed by prefix
    assert "gemini" in crew._make_llm("AIzaFAKE").model
    assert crew._make_llm("gsk_FAKE").model.startswith("groq/")
    # server Gemini key overrides a leftover Groq CLAUDE_MODEL
    monkeypatch.setenv("CLAUDE_MODEL", "groq/openai/gpt-oss-120b")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaFAKE")
    assert "gemini" in crew._make_llm().model
    # but an explicit Claude model wins
    monkeypatch.setenv("CLAUDE_MODEL", "anthropic/claude-sonnet-4-6")
    assert "claude" in crew._make_llm().model
