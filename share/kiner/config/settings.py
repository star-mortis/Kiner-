import os
import sys
from pathlib import Path
from dotenv import load_dotenv


def _load_environment() -> None:
    """Load project settings from the current directory or user config."""
    candidates = [
        Path.cwd() / ".env",
        Path.home() / "Library" / "Application Support" / "Kiner" / ".env",
    ]
    if getattr(sys, "frozen", False):
        candidates.insert(1, Path(sys.executable).resolve().parent / ".env")
        candidates.insert(2, Path(sys._MEIPASS) / ".env")

    for path in candidates:
        if path.is_file():
            load_dotenv(path, override=False)


_load_environment()

GEMINI_API_KEY: str | None = os.getenv("GEMINI_API_KEY")
DEEPSEEK_API_KEY: str | None = os.getenv("DEEPSEEK_API_KEY")
