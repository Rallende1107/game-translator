"""
RPG Maker MV/MZ text extractor.

Walks www/data/*.json and extracts translatable strings with their exact
JSON path so the writer can put translations back without guessing.
"""
import json
import hashlib
from pathlib import Path
from core.models import TranslatableString
from core.logger import logger

# Object fields that always contain displayable text
_SIMPLE_FIELDS = {
    "name", "description", "profile",
    "message1", "message2", "nickname",
    "gameTitle",
}

# RPG Maker event command codes
_CODE_DIALOGUE  = 401   # Show Text (continuation line)
_CODE_SCROLL    = 405   # Show Scrolling Text (continuation)
_CODE_CHOICES   = 102   # Show Choices
_CODE_MSG_SETUP = 101   # Show Text setup (MZ: parameters[4] = speaker name)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _ok(s: str) -> bool:
    if not isinstance(s, str):
        return False
    s = s.strip()
    return bool(s) and not s.isdigit() and len(s) >= 2


def _make_id(filename: str, path: list) -> str:
    raw = f"{filename}:{'|'.join(str(p) for p in path)}"
    md5 = hashlib.md5(raw.encode()).hexdigest()[:8]
    stem = Path(filename).stem.replace(" ", "_")
    return f"{stem}_{md5}"


def _make(original: str, path: list, filename: str, context: str) -> TranslatableString:
    return TranslatableString(
        string_id=_make_id(filename, path),
        original=original,
        file=filename,
        context=context,
        metadata={"path": list(path), "file": filename},
    )


# ─────────────────────────────────────────────────────────────────────────────
# Event command extraction
# ─────────────────────────────────────────────────────────────────────────────

def _extract_commands(cmd_list: list, base_path: list, filename: str) -> list:
    results = []
    for i, cmd in enumerate(cmd_list):
        if not isinstance(cmd, dict):
            continue
        code   = cmd.get("code", 0)
        params = cmd.get("parameters", [])
        p      = base_path + [str(i)]

        if code in (_CODE_DIALOGUE, _CODE_SCROLL):
            if params and _ok(params[0]):
                results.append(_make(params[0], p + ["parameters", "0"], filename, "dialogue"))

        elif code == _CODE_CHOICES:
            # parameters[0] is the list of choice strings
            if params and isinstance(params[0], list):
                for j, choice in enumerate(params[0]):
                    if _ok(choice):
                        results.append(_make(
                            choice, p + ["parameters", "0", str(j)],
                            filename, "menu_option",
                        ))

        elif code == _CODE_MSG_SETUP:
            # MZ only: parameters[4] = speaker name
            if len(params) > 4 and _ok(params[4]):
                results.append(_make(params[4], p + ["parameters", "4"], filename, "character_name"))

    return results


# ─────────────────────────────────────────────────────────────────────────────
# Generic recursive walk
# ─────────────────────────────────────────────────────────────────────────────

def _is_cmd_list(lst: list) -> bool:
    for item in lst:
        if item is not None:
            return isinstance(item, dict) and "code" in item and "parameters" in item
    return False


def _walk(obj, path: list, filename: str, results: list):
    if isinstance(obj, dict):
        for key, val in obj.items():
            cur = path + [key]
            if key in _SIMPLE_FIELDS and _ok(val):
                results.append(_make(val, cur, filename, "screen"))
            elif isinstance(val, list):
                if _is_cmd_list(val):
                    results.extend(_extract_commands(val, cur, filename))
                else:
                    _walk(val, cur, filename, results)
            elif isinstance(val, dict):
                _walk(val, cur, filename, results)

    elif isinstance(obj, list):
        if _is_cmd_list(obj):
            results.extend(_extract_commands(obj, path, filename))
        else:
            for i, item in enumerate(obj):
                if item is not None:
                    _walk(item, path + [str(i)], filename, results)


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def extract_from_file(json_path: Path) -> list[TranslatableString]:
    filename = json_path.name
    try:
        data = json.loads(json_path.read_text(encoding="utf-8-sig"))
    except Exception as e:
        logger.warning(f"No se pudo leer {filename}: {e}")
        return []

    results: list[TranslatableString] = []
    _walk(data, [], filename, results)
    return results


def find_data_dir(game_path: Path) -> Path | None:
    """Return www/data or data if it contains JSON files, else None."""
    for candidate in [game_path / "www" / "data", game_path / "data"]:
        if candidate.is_dir() and any(candidate.glob("*.json")):
            return candidate
    return None


def list_json_files(data_dir: Path) -> list[Path]:
    """
    Return only Map*.json and MapInfos.json — files that contain story dialogue.
    Database files (System, Classes, Items, Skills, etc.) are intentionally
    excluded because they mix game-mechanic strings with audio/image filenames
    that must not be translated.
    """
    result = []
    for f in data_dir.glob("*.json"):
        stem = f.stem
        if stem == "MapInfos":
            result.append(f)
        elif stem.startswith("Map") and stem[3:].isdigit():
            result.append(f)
    return sorted(result)
