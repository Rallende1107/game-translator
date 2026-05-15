"""
RPA archive handler.

Default (smart mode): reads the index, extracts only .rpy / .rpyc to game/.
Full mode (checkbox):  extracts everything with unrpa.
"""
import pickle
import struct
import zlib
from pathlib import Path
from core.logger import logger

_SCRIPT_EXTS = {".rpy", ".rpyc"}


# ──────────────────────────────────────────────────────────────────────────────
# Index reading  (zero extraction, always fast)
# ──────────────────────────────────────────────────────────────────────────────

def read_rpa_index(rpa_path: Path) -> dict[str, list]:
    """
    Parse the RPA header and return the full index dict
    {filename: [(offset, length, prefix), ...]} without decompressing any file.
    Returns empty dict on failure.
    """
    try:
        with open(rpa_path, "rb") as f:
            header = f.readline().decode("utf-8", errors="replace").strip()

            if header.startswith("RPA-3.0"):
                parts  = header.split()
                offset = int(parts[1], 16)
                key    = int(parts[2], 16)
                f.seek(offset)
                raw_index: dict = pickle.loads(zlib.decompress(f.read()))
                # XOR offsets/lengths with the key
                return {
                    name: [(o ^ key, l ^ key, p) for o, l, p in entries]
                    for name, entries in raw_index.items()
                }

            if header.startswith("RPA-2.0"):
                parts  = header.split()
                offset = int(parts[1], 16)
                f.seek(offset)
                return pickle.loads(zlib.decompress(f.read()))

        logger.warning(f"Formato RPA desconocido en {rpa_path.name}: {header[:30]}")
    except Exception as e:
        logger.warning(f"No se pudo leer índice de {rpa_path.name}: {e}")
    return {}


def index_has_scripts(index: dict[str, list]) -> bool:
    return any(Path(name).suffix in _SCRIPT_EXTS for name in index)


# ──────────────────────────────────────────────────────────────────────────────
# Selective extraction  (only .rpy / .rpyc, writes to game/)
# ──────────────────────────────────────────────────────────────────────────────

def extract_scripts(rpa_path: Path, index: dict[str, list]) -> list[Path]:
    """
    Extract only .rpy and .rpyc files from the archive directly into
    rpa_path.parent (game/).  Returns list of extracted paths.
    """
    dest_base = rpa_path.parent
    extracted: list[Path] = []

    try:
        with open(rpa_path, "rb") as f:
            for name, entries in index.items():
                if Path(name).suffix not in _SCRIPT_EXTS:
                    continue
                out = dest_base / name.replace("/", "\\").lstrip("\\/")
                out.parent.mkdir(parents=True, exist_ok=True)
                with open(out, "wb") as out_f:
                    for offset, length, prefix in entries:
                        f.seek(offset)
                        out_f.write(prefix + f.read(length - len(prefix)))
                extracted.append(out)

        if extracted:
            logger.success(
                f"Scripts extraídos de {rpa_path.name}: {len(extracted)} archivo(s)"
            )
    except Exception as e:
        logger.error(f"Error extrayendo scripts de {rpa_path.name}: {e}")

    return extracted


# ──────────────────────────────────────────────────────────────────────────────
# Full extraction  (unrpa — used when user checks "Descomprimir RPA completo")
# ──────────────────────────────────────────────────────────────────────────────

def extract_rpa_full(rpa_path: Path) -> bool:
    """Extract all contents of rpa_path into its parent directory using unrpa."""
    dest = rpa_path.parent
    logger.info(f"Extracción completa: {rpa_path.name} → {dest.name}/...")
    try:
        import unrpa
        unrpa.unrpa(str(rpa_path), str(dest))
        logger.success(f"RPA extraído completamente: {rpa_path.name}")
        return True
    except ImportError:
        logger.error("unrpa no instalado — ejecutá: pip install unrpa")
        return False
    except Exception as e:
        logger.error(f"Error en extracción completa de {rpa_path.name}: {e}")
        return False


# ──────────────────────────────────────────────────────────────────────────────
# Discovery
# ──────────────────────────────────────────────────────────────────────────────

def find_rpa_files(game_dir: Path) -> list[Path]:
    return sorted(game_dir.rglob("*.rpa"))
