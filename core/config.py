import json
import threading
from pathlib import Path
from typing import Any

CONFIG_DIR = Path.home() / ".game_translator"
CONFIG_FILE = CONFIG_DIR / "config.json"

_DEFAULTS: dict = {
    "theme": "dark",
    "ui_language": "es",
    "last_project_path": "",
    "source_language": "auto",
    "target_language": "es",
    "translator": "google",
    "api_keys": {
        "deepl": "",
        "openai": "",
        "libre_translate_url": "https://libretranslate.com",
        "libre_translate_key": "",
    },
    "translation": {
        "batch_size": 30,
        "delay_between_requests": 0.3,
        "max_retries": 3,
        "preserve_formatting": True,
        "skip_already_translated": True,
    },
    "backup": {
        "enabled": True,
        "max_backups": 5,
    },
    "temp": {
        "auto_clean": True,
        "keep_decompiled": False,
    },
    "glossary": {},
    "excluded_names": [],
}


def _deep_merge(base: dict, override: dict) -> dict:
    result = base.copy()
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


class Config:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._data: dict = {}
                cls._instance._load()
        return cls._instance

    def _load(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                self._data = _deep_merge(_DEFAULTS, loaded)
            except (json.JSONDecodeError, IOError):
                self._data = _DEFAULTS.copy()
        else:
            self._data = _DEFAULTS.copy()
            self.save()

    def get(self, key: str, default: Any = None) -> Any:
        parts = key.split(".")
        node = self._data
        for p in parts:
            if isinstance(node, dict) and p in node:
                node = node[p]
            else:
                return default
        return node

    def set(self, key: str, value: Any):
        parts = key.split(".")
        node = self._data
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = value
        self.save()

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def all(self) -> dict:
        return self._data


config = Config()
