from pathlib import Path
from engines.base_engine import BaseEngine
from core.models import DetectionResult, ExtractionResult, TranslationJob, EngineType
from core.logger import logger


class UnityEngine(BaseEngine):
    ENGINE_NAME = "unity"
    ENGINE_DISPLAY = "Unity"

    def detect(self, path: Path) -> DetectionResult:
        score = 0.0
        notes = []

        if (path / "Data").is_dir() and list((path / "Data").glob("*.assets")):
            score += 0.6
            notes.append("Data/*.assets encontrado")
        if list(path.glob("*_Data")):
            score += 0.3
            notes.append("Directorio _Data encontrado")
        if list(path.glob("UnityPlayer.dll")):
            score += 0.4
            notes.append("UnityPlayer.dll encontrado")

        return DetectionResult(
            engine=EngineType.UNITY,
            confidence=min(score, 1.0),
            game_path=path,
            game_name=path.name,
            notes=notes,
        )

    def extract(self, path: Path, progress_callback=None) -> ExtractionResult:
        logger.warning("Unity: módulo en desarrollo. Fase 2.")
        return ExtractionResult([], 0, 0, ["Módulo Unity en desarrollo (Fase 2)"], [])

    def write(self, job: TranslationJob, progress_callback=None) -> bool:
        return False

    def get_structure(self, path: Path) -> dict:
        return {"name": path.name, "type": "folder", "children": []}
