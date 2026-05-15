from translators.base_translator import BaseTranslator
from core.models import LANGUAGES
from core.logger import logger

_SYSTEM_PROMPT = """\
You are a professional video game localization expert specializing in visual novels.
Your task is to translate game dialogue and narration accurately while:
- Preserving all placeholders like [variable_name] exactly as-is
- Preserving all Ren'Py text tags like {b}, {/b}, {color=#fff}, {/color} exactly as-is
- Preserving internal tokens like ⟦T0⟧, ⟦T1⟧, etc. exactly as-is (do not translate them)
- Maintaining the tone, style, and character voice of the original
- Never translating proper nouns (character names, place names) unless they appear in the glossary
- Keeping the same punctuation style and line structure
- Returning ONLY the translated text, no explanations

Target language: {target_lang}
"""


class OpenAITranslator(BaseTranslator):
    NAME = "openai"
    DISPLAY_NAME = "OpenAI GPT-4o"
    REQUIRES_API_KEY = True
    BATCH_SIZE = 40

    def __init__(self, api_key: str = "", src: str = "auto", dst: str = "es", model: str = "gpt-4o-mini"):
        super().__init__(api_key, src, dst)
        self.model = model
        self._client = None
        if api_key:
            self._init_client()

    def _init_client(self):
        try:
            import openai
            self._client = openai.OpenAI(api_key=self.api_key)
        except ImportError:
            logger.error("openai no instalado. Ejecuta: pip install openai")
        except Exception as e:
            logger.error(f"OpenAI init error: {e}")

    def _target_name(self) -> str:
        return LANGUAGES.get(self.dst, self.dst)

    def translate(self, text: str) -> str:
        if not text.strip():
            return text
        if self._client is None:
            raise RuntimeError("OpenAI no inicializado. Verifica tu API key.")
        try:
            system = _SYSTEM_PROMPT.format(target_lang=self._target_name())
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": text},
                ],
                temperature=0.3,
                max_tokens=2048,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning(f"OpenAI error: {e}")
            raise

    def translate_batch(self, texts, delay=0.0, max_retries=3, progress_callback=None):
        if not texts:
            return []
        if self._client is None:
            return texts
        import json as _json
        import re as _re

        BATCH_SIZE = 40
        results = []
        system = _SYSTEM_PROMPT.format(target_lang=self._target_name())
        batch_instruction = (
            "\n\nInput: a JSON array of strings to translate.\n"
            'Output: a JSON object {"t": [...]} with exactly the same number of '
            "translated strings in the same order.\n"
            "Preserve all placeholders and tags. No extra text outside the JSON."
        )

        for chunk_start in range(0, len(texts), BATCH_SIZE):
            batch = texts[chunk_start:chunk_start + BATCH_SIZE]
            translated_batch = None

            for attempt in range(max_retries):
                try:
                    payload = _json.dumps(batch, ensure_ascii=False)
                    response = self._client.chat.completions.create(
                        model=self.model,
                        messages=[
                            {"role": "system", "content": system + batch_instruction},
                            {"role": "user", "content": payload},
                        ],
                        temperature=0.2,
                        max_tokens=4096,
                    )
                    raw = response.choices[0].message.content.strip()
                    # Strip markdown fences if present
                    raw = _re.sub(r"^```[a-zA-Z]*\n?", "", raw)
                    raw = _re.sub(r"\n?```$", "", raw.strip())
                    obj = _json.loads(raw)
                    if isinstance(obj, dict) and "t" in obj:
                        translated_batch = obj["t"]
                    elif isinstance(obj, list):
                        translated_batch = obj
                    else:
                        raise ValueError(f"Formato inesperado: {raw[:80]}")
                    if len(translated_batch) != len(batch):
                        raise ValueError(
                            f"Cantidad incorrecta: {len(translated_batch)} vs {len(batch)}"
                        )
                    break
                except Exception as e:
                    if attempt == max_retries - 1:
                        logger.warning(f"Batch OpenAI fallido ({e}), traduciendo individual.")
                        translated_batch = []
                        for text in batch:
                            try:
                                translated_batch.append(self.translate(text))
                            except Exception:
                                translated_batch.append(text)
                    else:
                        logger.warning(f"Reintento {attempt + 1}/{max_retries}: {e}")

            results.extend(translated_batch or batch)
            if progress_callback:
                progress_callback(min((chunk_start + BATCH_SIZE) / len(texts), 1.0))

        return results

    def test_connection(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "API Key no configurada"
        try:
            if self._client is None:
                self._init_client()
            result = self.translate("Hello")
            return True, f"OK — Modelo: {self.model}"
        except Exception as e:
            return False, f"Error: {e}"
