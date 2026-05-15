import shutil
import threading
from datetime import datetime
from pathlib import Path
from core.logger import logger


class BackupManager:
    def __init__(self, max_backups: int = 5):
        self.max_backups = max_backups
        self._lock = threading.Lock()

    def create_backup(self, source: Path, tag: str = "") -> Path | None:
        if not source.exists():
            return None
        with self._lock:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            suffix = f"_{tag}" if tag else ""
            backup_dir = source.parent / "__Backups__"
            backup_dir.mkdir(exist_ok=True)

            if source.is_dir():
                dest = backup_dir / f"{source.name}{suffix}_{ts}"
                shutil.copytree(source, dest)
            else:
                dest = backup_dir / f"{source.stem}{suffix}_{ts}{source.suffix}"
                shutil.copy2(source, dest)

            logger.info(f"Backup creado: {dest.name}")
            self._rotate(backup_dir, source.stem)
            return dest

    def _rotate(self, backup_dir: Path, stem: str):
        existing = sorted(
            [p for p in backup_dir.iterdir() if p.name.startswith(stem)],
            key=lambda p: p.stat().st_mtime,
        )
        while len(existing) > self.max_backups:
            oldest = existing.pop(0)
            try:
                if oldest.is_dir():
                    shutil.rmtree(oldest)
                else:
                    oldest.unlink()
                logger.debug(f"Backup rotado (eliminado): {oldest.name}")
            except OSError as e:
                logger.warning(f"No se pudo rotar backup: {e}")

    def backup_translation_output(self, project_path: Path, lang: str) -> Path | None:
        tl_path = project_path / "game" / "tl" / lang
        if tl_path.exists():
            return self.create_backup(tl_path, tag=f"tl_{lang}")
        return None
