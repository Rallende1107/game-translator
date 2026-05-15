"""
Placeholder system: replaces Ren'Py/RPGMaker special syntax before translation
and restores it afterward so the translator never corrupts game markup.
"""
import re
from typing import Optional

# Ren'Py tokens to protect (order matters — most specific first)
_RENPY_PATTERNS = [
    re.compile(r'\{[a-zA-Z_=/#][^{}]*\}'),          # {tag} {/tag} {color=#fff}
    re.compile(r'\[[^\[\]]+\]'),                      # [variable] [expression]
    re.compile(r'%\([^)]+\)[sdif%]'),                 # %(name)s
    re.compile(r'%[sdif%]'),                           # %s %d
    re.compile(r'\\n'),                                # \n literal
    re.compile(r'\{image=[^}]+\}'),                   # {image=name}
]

# RPG Maker tokens
_RPGMAKER_PATTERNS = [
    re.compile(r'\\[VNPGCISDEv]\[\d+\]', re.IGNORECASE),   # \V[n] \N[n]
    re.compile(r'\\[.!|><^${}\\]'),                           # control codes
    re.compile(r'\\[a-zA-Z]+\b'),                             # \w \n etc
]

# HTML tokens
_HTML_PATTERNS = [
    re.compile(r'<[^>]+>'),                            # <tag>
    re.compile(r'&(?:[a-zA-Z]+|\#\d+);'),             # &amp; &#160;
]

_PLACEHOLDER = "⟦T{}⟧"


def _tokenize(text: str, patterns: list[re.Pattern]) -> tuple[str, dict]:
    tokens: dict[str, str] = {}
    counter = [0]

    def replace(m: re.Match) -> str:
        key = _PLACEHOLDER.format(counter[0])
        tokens[key] = m.group(0)
        counter[0] += 1
        return key

    result = text
    for pattern in patterns:
        result = pattern.sub(replace, result)
    return result, tokens


def _restore(text: str, tokens: dict) -> str:
    for key, value in tokens.items():
        text = text.replace(key, value)
    return text


def prepare_renpy(text: str) -> tuple[str, dict]:
    return _tokenize(text, _RENPY_PATTERNS)


def restore_renpy(text: str, tokens: dict) -> str:
    return _restore(text, tokens)


def prepare_rpgmaker(text: str) -> tuple[str, dict]:
    return _tokenize(text, _RPGMAKER_PATTERNS)


def restore_rpgmaker(text: str, tokens: dict) -> str:
    return _restore(text, tokens)


def prepare_html(text: str) -> tuple[str, dict]:
    return _tokenize(text, _HTML_PATTERNS)


def restore_html(text: str, tokens: dict) -> str:
    return _restore(text, tokens)


def apply_glossary(text: str, glossary: dict, case_sensitive: bool = False) -> str:
    for term, replacement in glossary.items():
        if case_sensitive:
            text = text.replace(term, replacement)
        else:
            pattern = re.compile(re.escape(term), re.IGNORECASE)
            text = pattern.sub(replacement, text)
    return text


def should_skip(text: str, excluded_names: list[str]) -> bool:
    stripped = text.strip()
    if not stripped or len(stripped) < 2:
        return True
    if stripped in excluded_names:
        return True
    if stripped.replace(" ", "").replace("_", "").replace("-", "").isidentifier():
        pass
    return False


def clean_quotes(text: str) -> str:
    text = text.strip()
    if (text.startswith('"') and text.endswith('"')) or \
       (text.startswith("'") and text.endswith("'")):
        return text[1:-1]
    return text
