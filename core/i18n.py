"""
Internationalization — UI language support.

Usage:
    from core.i18n import t, load_locale
    load_locale("es")          # called once in main.py
    label = t("btn.translate") # anywhere in the GUI

Locale files: locales/<lang>.json at the project root.
Falls back to the key itself if a translation is missing,
so untranslated strings stay readable instead of crashing.
"""
import json
import sys
from pathlib import Path

_translations: dict[str, str] = {}
_current_lang: str = "es"


def _locales_dir() -> Path:
    # PyInstaller bundle: files are unpacked to sys._MEIPASS
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "locales"
    # Running from source: locales/ sits next to main.py (project root)
    return Path(__file__).parent.parent / "locales"


def load_locale(lang: str) -> None:
    """Load a locale file. Safe to call at startup before the GUI exists."""
    global _translations, _current_lang
    _current_lang = lang

    path = _locales_dir() / f"{lang}.json"
    if path.exists():
        try:
            _translations = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            _translations = {}
            print(f"[i18n] Error loading {path}: {e}")
    else:
        _translations = {}


def t(key: str, **kwargs) -> str:
    """
    Return the translated string for key.
    Supports format placeholders: t("stage.reading", n=3) → "Leyendo 3 archivos..."
    Falls back to key itself if not found.
    """
    text = _translations.get(key, key)
    return text.format(**kwargs) if kwargs else text


def available_locales() -> list[str]:
    """Return list of available locale codes (filenames without .json)."""
    try:
        return sorted(p.stem for p in _locales_dir().glob("*.json"))
    except Exception:
        return ["es"]


def current_lang() -> str:
    return _current_lang
