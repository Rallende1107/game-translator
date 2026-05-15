from translators.base_translator import BaseTranslator
from core.models import DEEPL_LANG_MAP
from core.logger import logger


class DeepLTranslator(BaseTranslator):
    NAME = "deepl"
    DISPLAY_NAME = "DeepL"
    REQUIRES_API_KEY = True

    def __init__(self, api_key: str = "", src: str = "auto", dst: str = "es"):
        super().__init__(api_key, src, dst)
        self._translator = None
        if api_key:
            self._init_translator()

    def _init_translator(self):
        try:
            import deepl
            self._translator = deepl.Translator(self.api_key)
        except ImportError:
            logger.error("deepl no instalado. Ejecuta: pip install deepl")
        except Exception as e:
            logger.error(f"DeepL init error: {e}")

    def _map_lang(self, lang: str, is_target: bool = False) -> str:
        if lang == "auto":
            return None
        mapped = DEEPL_LANG_MAP.get(lang, lang.upper())
        return mapped

    def translate(self, text: str) -> str:
        if not text.strip():
            return text
        if self._translator is None:
            raise RuntimeError("DeepL no inicializado. Verifica tu API key.")
        try:
            target = self._map_lang(self.dst, is_target=True)
            source = self._map_lang(self.src) if self.src != "auto" else None
            result = self._translator.translate_text(text, source_lang=source, target_lang=target)
            return result.text
        except Exception as e:
            logger.warning(f"DeepL error: {e}")
            raise

    def translate_batch(self, texts, delay=0.1, max_retries=3, progress_callback=None):
        if self._translator is None:
            return texts
        try:
            target = self._map_lang(self.dst, is_target=True)
            source = self._map_lang(self.src) if self.src != "auto" else None
            results = self._translator.translate_text(texts, source_lang=source, target_lang=target)
            translated = [r.text for r in results]
            if progress_callback:
                progress_callback(1.0)
            return translated
        except Exception as e:
            logger.warning(f"DeepL batch falló ({e}), usando individual.")
            return super().translate_batch(texts, delay, max_retries, progress_callback)

    def test_connection(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "API Key no configurada"
        try:
            if self._translator is None:
                self._init_translator()
            result = self.translate("Hello")
            usage = self._translator.get_usage()
            chars = usage.character.count if usage.character else "?"
            limit = usage.character.limit if usage.character else "?"
            return True, f"OK — Uso: {chars}/{limit} caracteres"
        except Exception as e:
            return False, f"Error: {e}"
