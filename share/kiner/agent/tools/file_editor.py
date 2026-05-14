from __future__ import annotations

import os
import tempfile
from pathlib import Path

_IGNORED_DIRS = {".git", "__pycache__", "venv", ".venv", "node_modules", ".idea", ".vscode"}


class FileEditor:
    """Safe file I/O helpers for the agent tool layer — no UI dependency."""

    # ── public API ──────────────────────────────────────────────────

    @staticmethod
    def read_file(path: str | Path) -> str:
        """Return the contents of *path*, trying utf-8 first then gbk."""
        full = FileEditor._resolve(path)
        for encoding in ("utf-8", "gbk", "latin-1"):
            try:
                return full.read_text(encoding=encoding)
            except UnicodeDecodeError:
                continue
        return full.read_text(encoding="utf-8", errors="replace")

    @staticmethod
    def write_file(path: str | Path, content: str) -> Path:
        """Atomically write *content* to *path*.

        Parent directories are created if needed.  A ``Path`` pointing to
        the written file is returned.
        """
        full = FileEditor._resolve(path)
        full.parent.mkdir(parents=True, exist_ok=True)

        fd, tmp = tempfile.mkstemp(dir=str(full.parent), prefix=f".{full.name}.", text=True)
        try:
            os.write(fd, content.encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, full)
        return full

    @staticmethod
    def list_project_files(root_dir: str | Path = ".") -> list[str]:
        """Recursively list project files, skipping noisy directories.

        Returned paths are relative to *root_dir* and use forward slashes.
        """
        root = Path(root_dir).resolve()
        entries: list[str] = []

        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in _IGNORED_DIRS and not d.startswith("."))
            rel = Path(dirpath).relative_to(root)
            for name in sorted(filenames):
                p = rel / name if rel != Path(".") else Path(name)
                entries.append(p.as_posix())

        return entries

    # ── internals ───────────────────────────────────────────────────

    @staticmethod
    def _resolve(path: str | Path) -> Path:
        p = Path(os.path.abspath(path))
        # Prevent path-traversal via raw ".." segments before normpath strips them.
        if os.path.pardir in Path(path).parts:
            raise ValueError(f"路径穿越攻击被拦截: {path}")
        return p
