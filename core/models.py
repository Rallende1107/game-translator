from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class EngineType(Enum):
    RENPY = "renpy"
    RPGMAKER = "rpgmaker"
    UNITY = "unity"
    WEB = "web"
    UNKNOWN = "unknown"


class TranslationStatus(Enum):
    PENDING = "pending"
    TRANSLATED = "translated"
    REVIEWED = "reviewed"
    SKIPPED = "skipped"
    ERROR = "error"


@dataclass
class TranslatableString:
    string_id: str
    original: str
    translation: str = ""
    file: str = ""
    line: int = 0
    context: str = ""
    character: str = ""
    status: TranslationStatus = TranslationStatus.PENDING
    metadata: dict = field(default_factory=dict)

    def is_translated(self) -> bool:
        return bool(self.translation.strip())


@dataclass
class DetectionResult:
    engine: EngineType
    confidence: float
    game_path: Path
    game_name: str
    version: str = ""
    notes: list = field(default_factory=list)


@dataclass
class ExtractionResult:
    strings: list
    total: int
    files_scanned: int
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)


@dataclass
class TranslationJob:
    project_path: Path
    engine: EngineType
    source_lang: str
    target_lang: str
    translator_name: str
    strings: list = field(default_factory=list)
    glossary: dict = field(default_factory=dict)
    single_dialogue_file: bool = False


LANGUAGES = {
    "auto": "Auto-detectar",
    "en": "English",
    "es": "Español",
    "fr": "Français",
    "de": "Deutsch",
    "it": "Italiano",
    "pt": "Português",
    "ru": "Русский",
    "ja": "日本語",
    "ko": "한국어",
    "zh-CN": "中文(简体)",
    "zh-TW": "中文(繁體)",
    "ar": "العربية",
    "nl": "Nederlands",
    "pl": "Polski",
    "tr": "Türkçe",
    "vi": "Tiếng Việt",
    "th": "ภาษาไทย",
    "id": "Bahasa Indonesia",
    "cs": "Čeština",
    "hu": "Magyar",
    "ro": "Română",
    "sv": "Svenska",
    "da": "Dansk",
    "fi": "Suomi",
    "uk": "Українська",
}

DEEPL_LANG_MAP = {
    "en": "EN-US",
    "es": "ES",
    "fr": "FR",
    "de": "DE",
    "it": "IT",
    "pt": "PT-BR",
    "ru": "RU",
    "ja": "JA",
    "ko": "KO",
    "zh-CN": "ZH",
    "zh-TW": "ZH",
    "nl": "NL",
    "pl": "PL",
    "tr": "TR",
    "cs": "CS",
    "hu": "HU",
    "ro": "RO",
    "sv": "SV",
    "da": "DA",
    "fi": "FI",
    "uk": "UK",
}
