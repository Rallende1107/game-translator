from pathlib import Path
from engines.base_engine import BaseEngine
from engines.rpgmaker.extractor import extract_from_file, find_data_dir, list_json_files
from engines.rpgmaker.writer import write_translations
from core.models import DetectionResult, ExtractionResult, TranslationJob, EngineType
from core.logger import logger


class RPGMakerEngine(BaseEngine):
    ENGINE_NAME = "rpgmaker"
    ENGINE_DISPLAY = "RPG Maker"

    def detect(self, path: Path) -> DetectionResult:
        score = 0.0
        notes = []

        data_dir = path / "www" / "data" if (path / "www").is_dir() else path / "data"
        if data_dir.is_dir():
            json_files = list(data_dir.glob("*.json"))
            if json_files:
                score += 0.6
                notes.append(f"data/ con {len(json_files)} JSON encontrados")
        if (path / "www").is_dir():
            score += 0.2
            notes.append("Directorio www/ (RPG Maker MV/MZ)")
        if list(path.glob("Game.exe")) or list(path.glob("nw.exe")):
            score += 0.2
            notes.append("Ejecutable RPG Maker encontrado")

        return DetectionResult(
            engine=EngineType.RPGMAKER,
            confidence=min(score, 1.0),
            game_path=path,
            game_name=path.name,
            notes=notes,
        )

    # ── Etapa 1 ───────────────────────────────────────────────────────────────

    def extract(self, path: Path, progress_callback=None) -> ExtractionResult:
        data_dir = find_data_dir(path)
        if not data_dir:
            return ExtractionResult([], 0, 0, [], ["No se encontró carpeta data/ con JSONs"])

        json_files = list_json_files(data_dir)
        if not json_files:
            return ExtractionResult([], 0, 0, [], ["No hay JSONs traducibles en data/"])

        logger.info(f"Escaneando {len(json_files)} archivos JSON en {data_dir.name}/...")

        all_strings = []
        seen: set[str] = set()
        total = len(json_files)

        for i, jf in enumerate(json_files):
            for s in extract_from_file(jf):
                if s.string_id not in seen:
                    all_strings.append(s)
                    seen.add(s.string_id)
            if progress_callback:
                progress_callback((i + 1) / total, jf.name)

        logger.success(f"Lectura completa: {len(all_strings)} strings de {total} archivos")
        return ExtractionResult(all_strings, len(all_strings), total)

    # ── Etapa 4 ───────────────────────────────────────────────────────────────

    def apply_translations(
        self, job: TranslationJob, progress_callback=None
    ) -> bool:
        data_dir = find_data_dir(job.project_path)
        if not data_dir:
            logger.error("No se encontró data/ para aplicar traducciones.")
            return False
        return write_translations(
            job.project_path, data_dir, job.strings, job.target_lang, progress_callback
        )

    def write(self, job: TranslationJob, progress_callback=None) -> bool:
        return self.apply_translations(job, progress_callback)

    def get_structure(self, path: Path) -> dict:
        return {"name": path.name, "type": "folder", "children": []}
