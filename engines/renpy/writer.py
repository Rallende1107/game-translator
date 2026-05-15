"""
Ren'Py translation writer.

Two public entry points:

  write_originals(job)     — Etapa 2: genera los .rpy con el texto ORIGINAL
                             como placeholder (preview antes de traducir).

  write_translations(job)  — Etapa 4: sobreescribe los .rpy con las traducciones
                             ya aplicadas en job.strings.

Ambas generan los mismos tres tipos de archivo:
  tl/<lang>/<source>.rpy      — bloques translate con ID MD5
  tl/<lang>/game_strings.rpy  — translate strings: old/new (menus, screens, inputs)
  tl/<lang>/character_names.rpy — translate strings: old/new (nombres de personajes)
"""
from collections import defaultdict
from pathlib import Path
from core.models import TranslationJob
from core.logger import logger


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────

def _escape(text: str, q: str = '"') -> str:
    return text.replace("\\", "\\\\").replace(q, f"\\{q}")


def _tl_output_path(tl_dir: Path, src_file: str) -> Path:
    """Convert a source file path to its tl/<lang>/ counterpart, stripping 'game/'."""
    parts = Path(src_file.replace("\\", "/")).parts
    if parts and parts[0] == "game":
        parts = parts[1:]
    return tl_dir / Path(*parts) if parts else tl_dir / "script.rpy"


# ──────────────────────────────────────────────────────────────────────────────
# Dialogue blocks  (translate <lang> <id>:)
# ──────────────────────────────────────────────────────────────────────────────

def _write_dialogue_files(
    tl_dir: Path,
    lang: str,
    strings,
    translation_map: dict[str, str],
    single_file: bool,
    progress_callback=None,
) -> int:
    """
    Write named translate blocks for dialogue and narrator strings.
    single_file=True  → everything in tl/<lang>/dialogue.rpy
    single_file=False → one file per source (mirrors source tree)
    """
    _DIALOGUE_TYPES = {"dialogue", "narrator"}

    # Group by output file path
    by_path: dict[Path, list] = defaultdict(list)
    for s in strings:
        if s.metadata.get("type") not in _DIALOGUE_TYPES:
            continue
        if not s.is_translated():
            continue
        dest = tl_dir / "dialogue.rpy" if single_file else _tl_output_path(tl_dir, s.file)
        by_path[dest].append(s)

    total = 0
    items = sorted(by_path.items(), key=lambda x: x[0])

    for idx, (out_path, file_strings) in enumerate(items):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        blocks: list[str] = []

        for s in file_strings:
            translation = translation_map.get(s.original, "")
            if not translation:
                continue
            char = (s.character or "").strip()
            q    = s.metadata.get("raw_quote", '"')
            orig_esc  = _escape(s.original, q)
            trans_esc = _escape(translation, q)

            if char:
                comment  = f"    # {char} {q}{orig_esc}{q}"
                tl_line  = f"    {char} {q}{trans_esc}{q}"
            else:
                comment  = f"    # {q}{orig_esc}{q}"
                tl_line  = f"    {q}{trans_esc}{q}"

            blocks.append(
                f"translate {lang} {s.string_id}:\n\n"
                f"{comment}\n"
                f"{tl_line}\n"
            )
            total += 1

        if blocks:
            try:
                out_path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
                logger.info(f"  {out_path.name}: {len(blocks)} diálogos")
            except OSError as e:
                logger.error(f"Error escribiendo {out_path.name}: {e}")

        if progress_callback:
            progress_callback((idx + 1) / max(len(items), 1), out_path.name)

    mode = "dialogue.rpy" if single_file else f"{len(items)} archivos"
    logger.success(f"Diálogos: {total} bloques escritos → {mode}")
    return total


# ──────────────────────────────────────────────────────────────────────────────
# Strings files  (translate <lang> strings:  old/new)
# ──────────────────────────────────────────────────────────────────────────────

def _strings_block(lang: str, pairs: list[tuple[str, str]], header: str) -> str:
    """Build one labeled translate strings: block."""
    if not pairs:
        return ""
    sep = "═" * 56
    lines = [
        f"# {sep}",
        f"# {header}",
        f"# {sep}",
        f"translate {lang} strings:",
        "",
    ]
    for orig, trans in sorted(pairs, key=lambda p: p[0].lower()):
        lines.append(f'    old "{_escape(orig)}"')
        lines.append(f'    new "{_escape(trans)}"')
        lines.append("")
    return "\n".join(lines)


def _collect(strings, types: set[str]) -> list[tuple[str, str]]:
    seen: set[str] = set()
    pairs: list[tuple[str, str]] = []
    for s in strings:
        if s.metadata.get("type") in types and s.is_translated() and s.original not in seen:
            pairs.append((s.original, s.translation))
            seen.add(s.original)
    return pairs


def _write_game_strings(tl_dir: Path, lang: str, strings) -> int:
    """
    game_strings.rpy — two ordered sections:
      1. Opciones de menú  (menu_option)
      2. Textos de interfaz / pantallas  (screen, input)
    """
    menus   = _collect(strings, {"menu_option"})
    screens = _collect(strings, {"screen", "input"})

    blocks: list[str] = []
    if menus:
        blocks.append(_strings_block(lang, menus, "OPCIONES DE MENÚ"))
    if screens:
        blocks.append(_strings_block(lang, screens, "TEXTOS DE INTERFAZ Y PANTALLAS"))

    if not blocks:
        return 0

    out_path = tl_dir / "game_strings.rpy"
    try:
        out_path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
        logger.success(f"game_strings.rpy: {len(menus)} opciones + {len(screens)} UI strings")
    except OSError as e:
        logger.error(f"Error escribiendo game_strings.rpy: {e}")
        return 0
    return len(menus) + len(screens)


def _write_character_names(tl_dir: Path, lang: str, strings) -> int:
    """character_names.rpy — display names from Character('Name', ...) definitions."""
    pairs = _collect(strings, {"character_name"})
    if not pairs:
        return 0

    block = _strings_block(lang, pairs, "NOMBRES DE PERSONAJES")
    out_path = tl_dir / "character_names.rpy"
    try:
        out_path.write_text(block + "\n", encoding="utf-8")
        logger.success(f"character_names.rpy: {len(pairs)} nombres")
    except OSError as e:
        logger.error(f"Error escribiendo character_names.rpy: {e}")
        return 0
    return len(pairs)


# ──────────────────────────────────────────────────────────────────────────────
# Etapa 2 — Preview con originales
# ──────────────────────────────────────────────────────────────────────────────

def write_originals(job: TranslationJob, progress_callback=None) -> bool:
    """
    Genera los .rpy con el texto original como placeholder.
    Sirve de preview para que el usuario vea qué se extrajo antes de traducir.
    Etapa 4 sobreescribirá estos archivos con las traducciones reales.
    """
    game_path = job.project_path
    game_dir  = game_path / "game" if (game_path / "game").is_dir() else game_path
    lang      = job.target_lang

    # Usa el original como traducción de placeholder
    translation_map = {s.original: s.original for s in job.strings}

    tl_dir = game_dir / "tl" / lang
    tl_dir.mkdir(parents=True, exist_ok=True)

    _write_dialogue_files(
        tl_dir, lang, job.strings, translation_map,
        single_file=job.single_dialogue_file,
        progress_callback=progress_callback,
    )
    _write_game_strings(tl_dir, lang, job.strings)
    _write_character_names(tl_dir, lang, job.strings)

    logger.success("Preview generado: .rpy con textos originales")
    return True


# ──────────────────────────────────────────────────────────────────────────────
# Etapa 4 — Aplicando traducciones
# ──────────────────────────────────────────────────────────────────────────────

def write_translations(job: TranslationJob, progress_callback=None) -> bool:
    """
    Sobreescribe los .rpy del preview con las traducciones ya aplicadas
    en job.strings. Strings sin traducción usan el original como fallback.
    """
    game_path = job.project_path
    game_dir  = game_path / "game" if (game_path / "game").is_dir() else game_path
    lang      = job.target_lang

    translation_map = {
        s.original: s.translation if s.is_translated() else s.original
        for s in job.strings
    }

    tl_dir = game_dir / "tl" / lang
    tl_dir.mkdir(parents=True, exist_ok=True)

    _write_dialogue_files(
        tl_dir, lang, job.strings, translation_map,
        single_file=job.single_dialogue_file,
        progress_callback=progress_callback,
    )
    _write_game_strings(tl_dir, lang, job.strings)
    _write_character_names(tl_dir, lang, job.strings)

    translated = sum(1 for s in job.strings if s.is_translated())
    logger.success(f"Traducción aplicada: {translated}/{len(job.strings)} strings")
    return True
