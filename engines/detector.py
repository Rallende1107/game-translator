from pathlib import Path
from core.models import EngineType, DetectionResult
from core.logger import logger


def _find_files(path: Path, extension: str, max_depth: int = 4) -> list[Path]:
    results = []
    try:
        for p in path.rglob(f"*{extension}"):
            if len(p.relative_to(path).parts) <= max_depth:
                results.append(p)
    except (PermissionError, OSError):
        pass
    return results


def detect_engine(path: Path) -> DetectionResult:
    if not path.exists():
        return DetectionResult(EngineType.UNKNOWN, 0.0, path, path.name)

    if path.is_file():
        path = path.parent

    logger.info(f"Detectando motor en: {path.name}")

    from engines.renpy.engine import RenpyEngine
    from engines.rpgmaker.engine import RPGMakerEngine
    from engines.unity.engine import UnityEngine
    from engines.web.engine import WebEngine

    engines = [RenpyEngine(), RPGMakerEngine(), UnityEngine(), WebEngine()]
    best: DetectionResult | None = None

    for engine in engines:
        try:
            result = engine.detect(path)
            if best is None or result.confidence > best.confidence:
                best = result
        except Exception as e:
            logger.debug(f"Error en detector {engine.ENGINE_NAME}: {e}")

    if best and best.confidence >= 0.3:
        logger.success(f"Motor detectado: {best.engine.value} ({best.confidence:.0%})")
        return best

    logger.warning("No se pudo detectar el motor. Motor desconocido.")
    return DetectionResult(EngineType.UNKNOWN, 0.0, path, path.name)
