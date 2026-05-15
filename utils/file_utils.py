import os
import shutil
from pathlib import Path
from core.logger import logger


def safe_write(path: Path, content: str, encoding: str = "utf-8"):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        tmp.write_text(content, encoding=encoding)
        if path.exists():
            path.unlink()
        tmp.rename(path)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise e


def count_files(path: Path, extension: str) -> int:
    return sum(1 for _ in path.rglob(f"*{extension}"))


def format_size(size_bytes: int) -> str:
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes //= 1024
    return f"{size_bytes:.1f} TB"


def get_folder_size(path: Path) -> int:
    total = 0
    try:
        for p in path.rglob("*"):
            if p.is_file():
                total += p.stat().st_size
    except (PermissionError, OSError):
        pass
    return total
