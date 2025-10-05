# bot/history_manager.py
"""
HistoryManager: load / save chat history to JSON safely.

Features:
- load(): read history.json and return a Python list of messages
- save(history): write list of messages atomically (safe replace)
- append(msg): append a single message to current history and persist
- Uses utils.safe_truncate to avoid saving enormous message bodies

Message format (serializable):
[
    {"role": "user", "parts": ["hi"]},
    {"role": "bot",  "parts": ["hello!"]},
    ...
]
"""

from typing import Any, Dict, List
import json
import os
import tempfile
from pathlib import Path

from . import utils

class HistoryManager:
    """
    Manage chat history persistence.
    Now saves to project-root/history.json by default and shows errors if anything fails.
    """

    def __init__(self, filepath: str = None, max_part_length: int = 2000):
        # Default: project root (one level above bot/)
        if filepath is None:
            project_root = Path(__file__).resolve().parent.parent
            filepath = str(project_root / "history.json")

        self.filepath = filepath
        self.max_part_length = max_part_length

        # Ensure parent directory exists
        parent = os.path.dirname(os.path.abspath(self.filepath)) or "."
        os.makedirs(parent, exist_ok=True)

    def load(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.filepath):
            return []

        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    cleaned = []
                    for item in data:
                        if not isinstance(item, dict):
                            continue
                        role = item.get("role", "unknown")
                        parts = item.get("parts", [])
                        if not isinstance(parts, list):
                            parts = [str(parts)]
                        parts = [str(p) for p in parts]
                        cleaned.append({"role": role, "parts": parts})
                    return cleaned
                return []
        except Exception as e:
            # Surface the error so you can debug
            print(utils.color_text(f"Error loading history ({self.filepath}): {e}", utils.RED))
            return []

    def save(self, history: List[Any]) -> None:
        # Convert to serializable
        serializable: List[Dict[str, Any]] = []
        for msg in history:
            role = getattr(msg, "role", None) or (msg.get("role") if isinstance(msg, dict) else "unknown")
            parts = getattr(msg, "parts", None) or (msg.get("parts") if isinstance(msg, dict) else [])
            if parts is None:
                parts_list = []
            elif isinstance(parts, list):
                parts_list = [utils.safe_truncate(str(p), self.max_part_length) for p in parts]
            else:
                parts_list = [utils.safe_truncate(str(parts), self.max_part_length)]
            serializable.append({"role": role, "parts": parts_list})

        # Atomic write (but surface exceptions)
        try:
            dirpath = os.path.dirname(os.path.abspath(self.filepath)) or "."
            with tempfile.NamedTemporaryFile("w", delete=False, dir=dirpath, encoding="utf-8") as tmp:
                json.dump(serializable, tmp, indent=4, ensure_ascii=False)
                tempname = tmp.name
            os.replace(tempname, self.filepath)
        except Exception as e:
            # Print error — don't swallow silently
            print(utils.color_text(f"Error saving history to {self.filepath}: {e}", utils.RED))
            try:
                # Best-effort fallback
                with open(self.filepath, "w", encoding="utf-8") as f:
                    json.dump(serializable, f, indent=4, ensure_ascii=False)
            except Exception as e2:
                print(utils.color_text(f"Fallback save failed: {e2}", utils.RED))

    def append(self, message: Any) -> None:
        """
        Append a message and persist immediately (useful for immediate flush).
        """
        history = self.load()
        history.append(message)
        self.save(history)

# If executed directly (for quick manual test), do a tiny smoke test
if __name__ == "__main__":
    hm = HistoryManager("test_history.json", max_part_length=100)
    hm.save([{"role": "user", "parts": ["hello" * 50]}, {"role": "bot", "parts": ["hi!"]}] )
    print("Saved sample history -> test_history.json")
    print(hm.load())
