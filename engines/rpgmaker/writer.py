"""
RPG Maker MV/MZ translation writer.

1. Copies ALL files from www/data/ to www/data_{lang}/  (complete, game-ready)
2. Applies translations only to Map*.json / MapInfos.json in the copy
3. Swaps folders: data/ → data_original/  and  data_{lang}/ → data/
"""
import json
import shutil
from pathlib import Path
from core.models import TranslatableString
from core.logger import logger
from engines.rpgmaker.extractor import list_json_files


def _navigate(obj, path: list):
    for key in path[:-1]:
        if isinstance(obj, list):
            obj = obj[int(key)]
        else:
            obj = obj[key]
    return obj, path[-1]


def _apply(obj, path: list, value: str):
    parent, last = _navigate(obj, path)
    if isinstance(parent, list):
        parent[int(last)] = value
    else:
        parent[last] = value


def write_translations(
    game_path: Path,
    data_dir: Path,
    strings: list[TranslatableString],
    lang: str,
    progress_callback=None,
) -> bool:
    www_dir = data_dir.parent          # …/www/
    out_dir = www_dir / f"data_{lang}"

    # ── Paso A: copia completa de data/ → data_{lang}/ ──────────────────────
    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(data_dir, out_dir)
    logger.info(f"Copia completa: {out_dir.name}/ ({sum(1 for _ in out_dir.glob('*.json'))} archivos)")

    # ── Paso B: aplica traducciones solo a los archivos Map ──────────────────
    by_file: dict[str, list[TranslatableString]] = {}
    for s in strings:
        fn = s.metadata.get("file", s.file)
        by_file.setdefault(fn, []).append(s)

    translatable = list_json_files(out_dir)   # Map*.json + MapInfos.json en la copia
    total = len(translatable)
    done  = 0
    total_applied = 0

    for json_path in translatable:
        try:
            data = json.loads(json_path.read_text(encoding="utf-8-sig"))
        except Exception as e:
            logger.warning(f"No se pudo leer {json_path.name}: {e}")
            done += 1
            continue

        file_strings = by_file.get(json_path.name, [])
        applied = 0
        for s in file_strings:
            if s.is_translated():
                try:
                    _apply(data, s.metadata["path"], s.translation)
                    applied += 1
                except Exception as e:
                    logger.warning(f"  {json_path.name}: {e}")

        json_path.write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        total_applied += applied
        done += 1
        if progress_callback:
            progress_callback(done / max(total, 1), json_path.name)

    logger.info(f"{total_applied} strings aplicados en {done} archivos Map")

    # ── Paso C: swap de carpetas ─────────────────────────────────────────────
    original_backup = www_dir / "data_original"
    try:
        # Si ya existe data_original de una corrida anterior, la borramos
        if original_backup.exists():
            shutil.rmtree(original_backup)
            logger.info("data_original/ anterior eliminada.")

        data_dir.rename(original_backup)
        logger.info(f"data/ → data_original/")

        out_dir.rename(data_dir)
        logger.info(f"data_{lang}/ → data/")

        logger.success("¡Traducción activa! La carpeta data/ ya contiene el juego traducido.")
    except Exception as e:
        logger.error(f"Error al renombrar carpetas: {e}")
        logger.warning(
            f"Renombra manualmente: 'data_original/' ← 'data/'  y  'data_{lang}/' → 'data/'"
        )
        return False

    return True
