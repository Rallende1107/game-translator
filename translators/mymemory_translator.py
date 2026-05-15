"""
MyMemory — servicio gratuito sin API key.
Límites: ~1000 palabras/día sin key, ~10K con key de registro gratuito.
Máximo 500 caracteres por petición → packing limitado a 450 chars.
"""
import time
from translators.base_translator import BaseTranslator
from translators._pack import split_into_groups, join_group, unpack
from core.logger import logger

_CHAR_LIMIT = 450
DAILY_LIMIT_NOTE = "~1000 palabras/día sin key · ~10K/día con key gratuita"


class MyMemoryTranslator(BaseTranslator):
    NAME = "mymemory"
    DISPLAY_NAME = "MyMemory (Gratis)"
    REQUIRES_API_KEY = False
    BATCH_SIZE = 30

    def __init__(self, api_key: str = "", src: str = "auto", dst: str = "es"):
        super().__init__(api_key, src, dst)
        self._src = src if src != "auto" else "en"

    def _make(self):
        from deep_translator import MyMemoryTranslator as _MMT
        kwargs = {"source": self._src, "target": self.dst}
        if self.api_key:
            kwargs["email"] = self.api_key
        return _MMT(**kwargs)

    def translate(self, text: str) -> str:
        if not text.strip():
            return text
        try:
            result = self._make().translate(text[:_CHAR_LIMIT])
            return result if result else text
        except Exception as e:
            logger.warning(f"MyMemory error: {e}")
            raise

    def translate_batch(
        self,
        texts: list[str],
        delay: float = 0.5,
        max_retries: int = 3,
        progress_callback=None,
    ) -> list[str]:
        if not texts:
            return []

        t = self._make()
        results: list[str] = []
        groups = split_into_groups(texts, _CHAR_LIMIT)

        for g_idx, group in enumerate(groups):
            packed = join_group(group)
            translated_raw = None

            for attempt in range(max_retries):
                try:
                    translated_raw = t.translate(packed)
                    break
                except Exception as e:
                    if attempt < max_retries - 1:
                        time.sleep(1.5)
                    else:
                        logger.warning(f"MyMemory error en grupo {g_idx + 1}: {e}")

            time.sleep(delay)

            if translated_raw:
                parts = unpack(translated_raw, len(group))
                if parts is not None:
                    results.extend(parts)
                    if progress_callback:
                        progress_callback((g_idx + 1) / len(groups))
                    continue

            for text in group:
                try:
                    results.append(self._make().translate(text[:_CHAR_LIMIT]) or text)
                    time.sleep(delay)
                except Exception:
                    results.append(text)
            if progress_callback:
                progress_callback((g_idx + 1) / len(groups))

        if len(results) < len(texts):
            results.extend(texts[len(results):])
        return results[:len(texts)]

    def test_connection(self) -> tuple[bool, str]:
        try:
            result = self.translate("Hello")
            return True, f"OK — {DAILY_LIMIT_NOTE}"
        except Exception as e:
            return False, f"Error: {e}"
