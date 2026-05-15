"""
Translation store for RPG Maker games.

Single JSON file: www/translations_<lang>.json
Format: {"original text": "translated text"} — empty string means pending.
"""
import json
from pathlib import Path
from core.models import TranslatableString
from core.logger import logger


class RPGMakerStore:
    def __init__(self, game_path: Path, lang: str):
        www = game_path / "www" if (game_path / "www").is_dir() else game_path
        self._path = www / f"translations_{lang}.json"
        self._data: dict[str, str] = {}
        if self._path.exists():
            self._load()

    def _load(self):
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            self._data = raw if isinstance(raw, dict) else {}
        except Exception as e:
            logger.warning(f"No se pudo cargar el store RPGM: {e}")
            self._data = {}

    def populate(self, strings: list[TranslatableString]):
        """Add new originals with empty translation; preserve already-translated ones."""
        added = 0
        for s in strings:
            if s.original not in self._data:
                self._data[s.original] = ""
                added += 1
        return added

    def pending(self) -> list[str]:
        return [k for k, v in self._data.items() if not v.strip()]

    def set(self, original: str, translation: str):
        self._data[original] = translation

    def get(self, original: str) -> str:
        return self._data.get(original, "")

    def apply_to_strings(self, strings: list[TranslatableString]):
        for s in strings:
            tr = self._data.get(s.original, "")
            if tr.strip():
                s.translation = tr

    def save(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @property
    def path(self) -> Path:
        return self._path

    def __len__(self):
        return len(self._data)
