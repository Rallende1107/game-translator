"""
Shared packing utility for bulk translation.

Packs N strings into ONE API call using |||N||| as separators.
Pipe characters are treated as punctuation by all translation engines
and are never altered, unlike Unicode math brackets (⟦⟧) which Google
converts to ASCII square brackets, breaking the split.

The unpack regex is intentionally flexible to handle edge cases where
the engine adds spaces or reduces pipe count.
"""
import re

# Separator: |||0|||, |||1|||, |||2|||, ...
_SEP = "|||{}|||"

# Strict match: exactly |||N|||
_RE_STRICT = re.compile(r"\|{3}\d+\|{3}")
# Flexible match: 1+ pipes, optional spaces, digits, 1+ pipes
_RE_FLEX   = re.compile(r"\|+\s*\d+\s*\|+")


def split_into_groups(texts: list[str], char_limit: int) -> list[list[str]]:
    """Partition texts into groups where each packed group fits under char_limit."""
    groups: list[list[str]] = []
    current: list[str] = []
    current_len = 0

    for text in texts:
        sep_cost = len(_SEP.format(len(current))) if current else 0
        needed = len(text) + sep_cost
        if current and current_len + needed > char_limit:
            groups.append(current)
            current = []
            current_len = 0
        current.append(text)
        current_len += needed

    if current:
        groups.append(current)
    return groups


def join_group(group: list[str]) -> str:
    """Join strings with |||0|||, |||1|||, ... separators."""
    parts = []
    for i, text in enumerate(group):
        if i > 0:
            parts.append(_SEP.format(i))
        parts.append(text)
    return "".join(parts)


def unpack(translated: str, expected: int) -> list[str] | None:
    """
    Split by separators. Tries strict pattern first, then flexible.
    Returns None if neither produces the expected count.
    """
    for pattern in (_RE_STRICT, _RE_FLEX):
        parts = pattern.split(translated)
        if len(parts) == expected:
            return parts
    return None
