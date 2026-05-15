from abc import ABC, abstractmethod
from pathlib import Path
from core.models import DetectionResult, ExtractionResult, TranslationJob


class BaseEngine(ABC):
    ENGINE_NAME: str = "base"
    ENGINE_DISPLAY: str = "Base Engine"

    @abstractmethod
    def detect(self, path: Path) -> DetectionResult:
        """Return detection result with confidence 0-1."""

    @abstractmethod
    def extract(self, path: Path, progress_callback=None, lang: str | None = None) -> ExtractionResult:
        """Extract all translatable strings from the game.
        lang: target language code — when provided, templates are generated
              directly in tl/<lang>/ and only need to be filled in later."""

    @abstractmethod
    def write(self, job: TranslationJob, progress_callback=None) -> bool:
        """Write translated strings back into the game's format."""

    @abstractmethod
    def get_structure(self, path: Path) -> dict:
        """Return a dict representing the game's file tree."""

    def validate(self, path: Path) -> tuple[bool, str]:
        """Returns (is_valid, message)."""
        result = self.detect(path)
        if result.confidence >= 0.5:
            return True, f"Motor {self.ENGINE_DISPLAY} detectado (confianza: {result.confidence:.0%})"
        return False, f"Ruta no reconocida como juego {self.ENGINE_DISPLAY}"
