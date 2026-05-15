"""
LibreTranslate — motor MT open-source, autoalojable.
Sin key en instancias públicas. Para uso intensivo: auto-hospedar con Docker.
Instancia pública por defecto: translate.argosopentech.com

api_key puede ser:
  - Vacío          → instancia pública sin autenticación
  - Una URL        → instancia personalizada (http://localhost:5000)
  - Una clave      → clave API de una instancia privada
"""
import json
import time
import urllib.request
from translators.base_translator import BaseTranslator
from translators._pack import split_into_groups, join_group, unpack
from core.logger import logger

_DEFAULT_URL = "https://translate.argosopentech.com"
_CHAR_LIMIT = 5000


class LibreTranslateTranslator(BaseTranslator):
    NAME = "libretranslate"
    DISPLAY_NAME = "LibreTranslate (Gratis)"
    REQUIRES_API_KEY = False
    BATCH_SIZE = 100

    def __init__(self, api_key: str = "", src: str = "auto", dst: str = "es"):
        super().__init__(api_key, src, dst)
        if api_key.startswith("http"):
            self._url = api_key.rstrip("/")
            self._key = ""
        else:
            self._url = _DEFAULT_URL
            self._key = api_key

    def _post(self, text: str) -> str:
        payload: dict = {
            "q": text,
            "source": self.src if self.src != "auto" else "auto",
            "target": self.dst,
            "format": "text",
        }
        if self._key:
            payload["api_key"] = self._key
        data = json.dumps(payload).encode()
        req = urllib.request.Request(
            f"{self._url}/translate",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())["translatedText"]

    def translate(self, text: str) -> str:
        if not text.strip():
            return text
        try:
            return self._post(text)
        except Exception as e:
            logger.warning(f"LibreTranslate error: {e}")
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

        results: list[str] = []
        groups = split_into_groups(texts, _CHAR_LIMIT)

        for g_idx, group in enumerate(groups):
            packed = join_group(group)
            translated_raw = None

            for attempt in range(max_retries):
                try:
                    translated_raw = self._post(packed)
                    break
                except Exception as e:
                    if attempt < max_retries - 1:
                        time.sleep(1.5 * (attempt + 1))
                    else:
                        logger.warning(f"LibreTranslate error en grupo {g_idx + 1}: {e}")

            if translated_raw:
                parts = unpack(translated_raw, len(group))
                if parts is not None:
                    results.extend(parts)
                    if progress_callback:
                        progress_callback((g_idx + 1) / len(groups))
                    continue

            for text in group:
                try:
                    results.append(self._post(text) or text)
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
            return True, f"OK — {self._url}"
        except Exception as e:
            return False, f"Error conectando a {self._url}: {e}"
