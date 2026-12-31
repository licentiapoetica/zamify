"""Identified songs, newest first, kept in a JSON file."""

import json
import os
from datetime import datetime
from pathlib import Path

LIMIT = 500


class History:
    def __init__(self, path: Path):
        self._path = path
        self.entries: list[dict] = []
        try:
            entries = json.loads(path.read_text("utf-8"))
            if not isinstance(entries, list):
                raise ValueError("not a list")
            self.entries = [e for e in entries if isinstance(e, dict) and "key" in e]
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            # Keep an unreadable file around instead of overwriting it.
            try:
                path.replace(path.with_suffix(".json.broken"))
            except OSError:
                pass

    def add(self, track: dict):
        entry = {**track, "time": datetime.now().isoformat(timespec="seconds")}
        if self.entries and self.entries[0]["key"] == track["key"]:
            self.entries.pop(0)
        self.entries = [entry, *self.entries][:LIMIT]
        self._save()

    def remove(self, index: int):
        if 0 <= index < len(self.entries):
            self.entries.pop(index)
            self._save()

    def clear(self):
        self.entries = []
        self._save()

    def _save(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".json.new")
        temporary.write_text(json.dumps(self.entries, ensure_ascii=False, indent=1), "utf-8")
        os.replace(temporary, self._path)
