from abc import ABC, abstractmethod
import time
from core.logger import logger


class BaseTranslator(ABC):
    NAME: str = "base"
    DISPLAY_NAME: str = "Base Translator"
    REQUIRES_API_KEY: bool = False
    BATCH_SIZE: int = 50

    def __init__(self, api_key: str = "", src: str = "auto", dst: str = "es"):
        self.api_key = api_key
        self.src = src
        self.dst = dst

    @abstractmethod
    def translate(self, text: str) -> str:
        """Translate a single string."""

    def translate_batch(
        self,
        texts: list[str],
        delay: float = 0.3,
        max_retries: int = 3,
        progress_callback=None,
    ) -> list[str]:
        results = []
        for i, text in enumerate(texts):
            for attempt in range(max_retries):
                try:
                    result = self.translate(text)
                    results.append(result)
                    break
                except Exception as e:
                    if attempt == max_retries - 1:
                        logger.error(f"Traducción fallida tras {max_retries} intentos: {e}")
                        results.append(text)
                    else:
                        logger.warning(f"Reintento {attempt + 1}/{max_retries}: {e}")
                        time.sleep(1.0)
            if delay > 0:
                time.sleep(delay)
            if progress_callback:
                progress_callback((i + 1) / len(texts))
        return results

    @abstractmethod
    def test_connection(self) -> tuple[bool, str]:
        """Returns (success, message)."""

    def __repr__(self):
        return f"{self.__class__.__name__}(src={self.src}, dst={self.dst})"
