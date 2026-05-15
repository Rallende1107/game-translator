"""
Decompiles .rpyc files to .rpy using rpycdec (subprocess) or fallback binary extraction.
Output goes to __TranslatorTemp__/temp_rpyc_descompile/ — originals untouched.
"""
import pickle
import zlib
import subprocess
import shutil
import sys
import re
from pathlib import Path
from core.logger import logger
from core.temp_manager import temp_manager


def decompile_rpyc(rpyc_path: Path) -> Path | None:
    out_path = temp_manager.decompiled / (rpyc_path.stem + ".rpy")
    if out_path.exists() and out_path.stat().st_size > 0:
        logger.debug(f"Ya descompilado: {out_path.name}")
        return out_path

    logger.info(f"Descompilando {rpyc_path.name}...")

    # Primary: rpycdec via subprocess (same as: rpycdec decompile <file>)
    if _try_rpycdec_subprocess(rpyc_path, out_path):
        return out_path

    # Fallback: binary string extraction (works on RPYC2/3 and Ren'Py 8.x)
    try:
        strings = _extract_strings_from_rpyc(rpyc_path)
        if strings:
            _write_basic_rpy(out_path, strings, rpyc_path.name)
            logger.success(f"  Extractor básico: {len(strings)} strings de {rpyc_path.name}")
            return out_path
        logger.warning(f"  No se encontraron strings en {rpyc_path.name}")
        return None
    except Exception as e:
        logger.error(f"  No se pudo procesar {rpyc_path.name}: {e}")
        return None


def _try_rpycdec_subprocess(rpyc_path: Path, out_path: Path) -> bool:
    """
    Call rpycdec exactly as the CLI: rpycdec decompile <file.rpyc>
    Handles two output modes:
      - stdout: some versions print the .rpy content
      - file:   some versions write <file>.rpy beside the input
    """
    # rpycdec may create a .rpy file next to the .rpyc
    sibling_rpy = rpyc_path.with_suffix(".rpy")
    sibling_existed_before = sibling_rpy.exists()

    # Try python -m rpycdec first (uses the exact current Python env),
    # then bare 'rpycdec' command (system PATH).
    candidates = [
        [sys.executable, "-m", "rpycdec", "decompile", str(rpyc_path)],
        ["rpycdec", "decompile", str(rpyc_path)],
    ]

    for cmd in candidates:
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
            )
        except FileNotFoundError:
            continue  # command not found, try next
        except subprocess.TimeoutExpired:
            logger.warning("  rpycdec: timeout (>120 s) en {rpyc_path.name}")
            return False
        except Exception as e:
            logger.warning(f"  rpycdec error: {e}")
            continue

        if result.returncode != 0:
            if result.stderr:
                logger.warning(f"  rpycdec stderr: {result.stderr[:300]}")
            continue

        # Mode A: content written to stdout
        if result.stdout.strip():
            out_path.write_text(result.stdout, encoding="utf-8")
            logger.success(f"  rpycdec OK (stdout): {rpyc_path.name}")
            return True

        # Mode B: rpycdec wrote a .rpy file beside the .rpyc
        if sibling_rpy.exists() and not sibling_existed_before:
            shutil.move(str(sibling_rpy), str(out_path))
            logger.success(f"  rpycdec OK (file): {rpyc_path.name}")
            return True

        # Mode B fallback: file existed before but was updated
        if sibling_rpy.exists():
            shutil.copy2(str(sibling_rpy), str(out_path))
            logger.success(f"  rpycdec OK (file, pre-existing): {rpyc_path.name}")
            return True

    logger.warning("  rpycdec no disponible — usando extractor básico")
    return False


# ---------------------------------------------------------------------------
# Binary fallback extractor
# ---------------------------------------------------------------------------

def _extract_strings_from_rpyc(rpyc_path: Path) -> list[str]:
    with open(rpyc_path, "rb") as f:
        data = f.read()

    if not data:
        raise ValueError("Archivo vacío")

    # Accept all known Ren'Py RPYC formats:
    #   "RPYC2" / "RPYC3"  → Ren'Py 6.x / 7.x
    #   "RENPY RP..."       → Ren'Py 8.x
    if not (data[:4] == b"RPYC" or data[:8] == b"RENPY RP"):
        raise ValueError(f"Magic incorrecto: {data[:8]!r}")

    strings: list[str] = []

    # Scan for zlib blocks. decompressobj stops cleanly at the stream boundary
    # without failing on trailing bytes — avoids the O(n²) brute-force approach.
    _ZLIB_SECOND = {0x9c, 0xda, 0x01, 0x5e}
    i = 0
    while i < len(data) - 1:
        if data[i] == 0x78 and data[i + 1] in _ZLIB_SECOND:
            try:
                chunk = zlib.decompressobj().decompress(data[i:])
                try:
                    _collect_strings(pickle.loads(chunk), strings)
                except Exception:
                    pass
            except Exception:
                pass
        i += 1

    return list(dict.fromkeys(s for s in strings if _is_dialogue(s)))


def _collect_strings(obj, out: list, depth: int = 0):
    if depth > 30:
        return
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            _collect_strings(item, out, depth + 1)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_strings(v, out, depth + 1)
    elif hasattr(obj, "__dict__"):
        _collect_strings(obj.__dict__, out, depth + 1)


def _is_dialogue(text: str) -> bool:
    s = text.strip()
    if not s or len(s) < 2:
        return False
    if s.startswith(("#", "//", "game/", "images/", "audio/", "music/", "sfx/")):
        return False
    if s.endswith((".png", ".jpg", ".ogg", ".mp3", ".wav", ".webm", ".rpy", ".rpyc")):
        return False
    if "_" in s and " " not in s and s.replace("_", "").isalnum():
        return False
    if not re.search(r"[A-Za-zÀ-ÿ]", s):
        return False
    return True


def _write_basic_rpy(out_path: Path, strings: list[str], source_name: str):
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"# Strings extraídos de {source_name}\n")
        f.write("# Generado por Game Translator (extractor básico)\n\n")
        f.write("label extracted_strings:\n")
        for s in strings:
            escaped = s.replace("\\", "\\\\").replace('"', '\\"')
            f.write(f'    "{escaped}"\n')


def find_rpyc_without_rpy(game_path: Path) -> list[Path]:
    return [
        rpyc for rpyc in game_path.rglob("*.rpyc")
        if not rpyc.with_suffix(".rpy").exists()
    ]
