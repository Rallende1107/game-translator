import shutil
import threading
from pathlib import Path
from core.logger import logger

TEMP_FOLDER = "__TranslatorTemp__"
DECOMPILED_SUBFOLDER = "temp_rpyc_descompile"
EXTRACTED_SUBFOLDER = "extracted_rpa"


class TempManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._temp_root: Path | None = None
        return cls._instance

    def init(self, project_path: Path) -> Path:
        self._temp_root = project_path / TEMP_FOLDER
        self._temp_root.mkdir(parents=True, exist_ok=True)
        (self._temp_root / DECOMPILED_SUBFOLDER).mkdir(exist_ok=True)
        (self._temp_root / EXTRACTED_SUBFOLDER).mkdir(exist_ok=True)
        logger.debug(f"TempManager inicializado en: {self._temp_root}")
        return self._temp_root

    @property
    def root(self) -> Path:
        if self._temp_root is None:
            raise RuntimeError("TempManager no inicializado. Llama a init() primero.")
        return self._temp_root

    @property
    def decompiled(self) -> Path:
        return self.root / DECOMPILED_SUBFOLDER

    @property
    def extracted(self) -> Path:
        return self.root / EXTRACTED_SUBFOLDER

    def cleanup(self, keep_decompiled: bool = False):
        if self._temp_root is None or not self._temp_root.exists():
            return
        try:
            if keep_decompiled:
                for child in self._temp_root.iterdir():
                    if child.name != DECOMPILED_SUBFOLDER:
                        if child.is_dir():
                            shutil.rmtree(child)
                        else:
                            child.unlink()
            else:
                shutil.rmtree(self._temp_root)
            logger.info("Archivos temporales eliminados.")
        except OSError as e:
            logger.warning(f"No se pudieron eliminar temporales: {e}")
        finally:
            self._temp_root = None

    def is_initialized(self) -> bool:
        return self._temp_root is not None and self._temp_root.exists()


temp_manager = TempManager()
