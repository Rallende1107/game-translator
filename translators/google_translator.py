"""
Google Translate via deep-translator (API no oficial, sin key).

Velocidad: empaqueta múltiples strings en UNA petición usando ⟦S{i}⟧ como
separadores. Google los preserva sin modificar, lo que permite recuperar
cada string después de dividir por regex.

Para 31K strings: ~80 peticiones en vez de 31K → 30-40× más rápido.
"""
import time
from translators.base_translator import BaseTranslator
from translators._pack import split_into_groups, join_group, unpack
from core.logger import logger

_CHAR_LIMIT = 4000  # límite seguro para la API no oficial de Google


class GoogleTranslator(BaseTranslator):
    NAME = "google"
    DISPLAY_NAME = "Google Translate (Gratis)"
    REQUIRES_API_KEY = False
    BATCH_SIZE = 300

    def __init__(self, api_key: str = "", src: str = "auto", dst: str = "es"):
        super().__init__(api_key, src, dst)
        self._src = src if src != "auto" else "auto"

    def _make(self):
        from deep_translator import GoogleTranslator as _GT
        return _GT(source=self._src, target=self.dst)

    def translate(self, text: str) -> str:
        if not text.strip():
            return text
        try:
            result = self._make().translate(text)
            return result if result else text
        except Exception as e:
            logger.warning(f"Google Translate error: {e}")
            raise

    def translate_batch(
        self,
        texts: list[str],
        delay: float = 0.0,
        max_retries: int = 3,
        progress_callback=None,
    ) -> list[str]:
        if not texts:
            return []

        t = self._make()
        results: list[str] = []
        groups = split_into_groups(texts, _CHAR_LIMIT)
        total_groups = len(groups)

        for g_idx, group in enumerate(groups):
            packed = join_group(group)
            translated_raw = None

            for attempt in range(max_retries):
                try:
                    translated_raw = t.translate(packed)
                    break
                except Exception as e:
                    if attempt < max_retries - 1:
                        time.sleep(1.5 * (attempt + 1))
                    else:
                        logger.warning(f"Google error en grupo {g_idx + 1}: {e}")

            if translated_raw:
                parts = unpack(translated_raw, len(group))
                if parts is not None:
                    results.extend(parts)
                    if progress_callback:
                        progress_callback((g_idx + 1) / total_groups)
                    continue
                # Log a sample of what Google actually returned so we can diagnose
                sample = translated_raw[:120].replace("\n", "↵")
                logger.warning(
                    f"Google: separadores alterados en grupo {g_idx + 1} "
                    f"({len(group)} strings). Muestra: «{sample}»"
                )

            # Fallback individual para este grupo
            for text in group:
                try:
                    r = t.translate(text)
                    results.append(r if r else text)
                except Exception:
                    results.append(text)
            if progress_callback:
                progress_callback((g_idx + 1) / total_groups)

        if len(results) < len(texts):
            results.extend(texts[len(results):])
        return results[:len(texts)]

    def test_connection(self) -> tuple[bool, str]:
        try:
            result = self.translate("Hello")
            return True, f"OK — 'Hello' → '{result}'"
        except Exception as e:
            return False, f"Error: {e}"
