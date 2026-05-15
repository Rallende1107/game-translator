import hashlib
import json
import threading
from pathlib import Path
from core.logger import logger

CACHE_DIR = Path.home() / ".game_translator" / "cache"


class TranslationCache:
    def __init__(self, translator: str, src: str, dst: str):
        self._key = f"{translator}_{src}_{dst}"
        self._file = CACHE_DIR / f"{self._key}.json"
        self._data: dict[str, str] = {}
        self._lock = threading.Lock()
        self._dirty = False
        self._load()

    def _load(self):
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        if self._file.exists():
            try:
                with open(self._file, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
                logger.debug(f"Cache cargado: {len(self._data)} entradas ({self._key})")
            except (json.JSONDecodeError, IOError):
                self._data = {}

    def _hash(self, text: str) -> str:
        return hashlib.md5(text.encode("utf-8")).hexdigest()

    def get(self, text: str) -> str | None:
        with self._lock:
            return self._data.get(self._hash(text))

    def set(self, text: str, translation: str):
        with self._lock:
            self._data[self._hash(text)] = translation
            self._dirty = True

    def save(self):
        if not self._dirty:
            return
        with self._lock:
            try:
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                with open(self._file, "w", encoding="utf-8") as f:
                    json.dump(self._data, f, ensure_ascii=False, indent=2)
                self._dirty = False
                logger.debug(f"Cache guardado: {len(self._data)} entradas ({self._key})")
            except IOError as e:
                logger.warning(f"No se pudo guardar cache: {e}")

    def size(self) -> int:
        return len(self._data)

    def clear(self):
        with self._lock:
            self._data.clear()
            self._dirty = True
        self.save()
