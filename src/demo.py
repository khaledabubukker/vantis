"""
Demo mode for a public Vantis deployment. Enable with DEMO_MODE=true.

- Each visitor gets a private, temporary database + notes file with sample data.
- AI runs on the owner's key are capped per visitor and per day.
- Visitors can paste their own Groq key to bypass the cap.
"""
import os
import tempfile
import threading
import uuid
from datetime import date, timedelta
from pathlib import Path

from src.tools.database import setup_knowledge_db, save_transaction, DEFAULT_DB

SAMPLE = [
    (1, 64.20, "Food & Dining", "Weekly groceries"),
    (3, 38.00, "Transport", "Train tickets"),
    (5, 12.99, "Entertainment", "Streaming subscription"),
    (8, 57.85, "Food & Dining", "Weekly groceries"),
    (10, 92.40, "Bills & Utilities", "Electricity"),
    (14, 45.00, "Health", "Gym membership"),
    (17, 29.50, "Food & Dining", "Dinner out"),
    (21, 74.99, "Shopping", "Running shoes"),
]


def is_demo() -> bool:
    return os.getenv("DEMO_MODE", "").strip().lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def session_paths(state) -> tuple[str, str]:
    """Return (db_path, notes_path) for this visitor."""
    if not is_demo():
        return DEFAULT_DB, "context_notes.txt"
    if "demo_dir" not in state or not Path(state["demo_dir"]).exists():
        d = Path(tempfile.gettempdir()) / "vantis-demo" / uuid.uuid4().hex
        d.mkdir(parents=True)
        db = str(d / "memory.db")
        setup_knowledge_db(db)
        for days_ago, amount, category, desc in SAMPLE:
            save_transaction(str(date.today() - timedelta(days=days_ago)), amount, category, desc, db)
        state["demo_dir"] = str(d)
    d = Path(state["demo_dir"])
    return str(d / "memory.db"), str(d / "context_notes.txt")


class Quota:
    """Process-wide daily counter plus a per-session counter."""

    def __init__(self):
        self._lock = threading.Lock()
        self._day = date.today()
        self._used = 0

    def take(self, state) -> str | None:
        """Reserve one run. Returns None if allowed, otherwise the reason it is not."""
        per_session = _int_env("DEMO_RUNS_PER_SESSION", 3)
        per_day = _int_env("DEMO_RUNS_PER_DAY", 30)
        with self._lock:
            if date.today() != self._day:
                self._day, self._used = date.today(), 0
            if state.get("demo_runs", 0) >= per_session:
                return f"You've used your {per_session} free demo analyses. Add your own free Gemini or Groq key above to keep going."
            if self._used >= per_day:
                return "Today's free demo analyses are used up. Add your own free Gemini or Groq key above, or come back tomorrow."
            self._used += 1
            state["demo_runs"] = state.get("demo_runs", 0) + 1
        return None
