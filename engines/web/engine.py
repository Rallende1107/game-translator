from pathlib import Path
from engines.base_engine import BaseEngine
from core.models import DetectionResult, ExtractionResult, TranslationJob, EngineType
from core.logger import logger


class WebEngine(BaseEngine):
    ENGINE_NAME = "web"
    ENGINE_DISPLAY = "HTML/Web"

    def detect(self, path: Path) -> DetectionResult:
        score = 0.0
        notes = []

        html_files = list(path.rglob("*.html"))
        if html_files:
            score += 0.4
            notes.append(f"{len(html_files)} archivos HTML encontrados")
        if list(path.rglob("*.twee")):
            score += 0.3
            notes.append("Archivos Twine (.twee) encontrados")
        if (path / "index.html").exists():
            score += 0.2
            notes.append("index.html encontrado")

        return DetectionResult(
            engine=EngineType.WEB,
            confidence=min(score, 1.0),
            game_path=path,
            game_name=path.name,
            notes=notes,
        )

    def extract(self, path: Path, progress_callback=None) -> ExtractionResult:
        logger.warning("HTML/Web: módulo en desarrollo. Fase 2.")
        return ExtractionResult([], 0, 0, ["Módulo HTML/Web en desarrollo (Fase 2)"], [])

    def write(self, job: TranslationJob, progress_callback=None) -> bool:
        return False

    def get_structure(self, path: Path) -> dict:
        return {"name": path.name, "type": "folder", "children": []}
