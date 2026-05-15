"""
Ren'Py string extractor.

Parses .rpy source files using a line-by-line state machine that tracks
indentation and block context to correctly identify translatable strings.
"""
import re
import hashlib
from pathlib import Path
from core.models import TranslatableString, TranslationStatus
from core.logger import logger

# --- Regex patterns ---
_RE_LABEL = re.compile(r'^(\s*)label\s+(\w[\w.]*)\s*(\(.*\))?\s*:')
_RE_NARRATOR = re.compile(r'^(\s+)("""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\s*$')
_RE_CHARACTER = re.compile(r'^(\s+)([\w][\w.]*(?:\s+[\w][\w.]*)*)\s+("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\s*$')
_RE_MENU_OPTION = re.compile(r'^(\s+)("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')(?:\s+if\s+[^:]+)?\s*:\s*$')
_RE_MENU_KW = re.compile(r'^(\s+)menu\s*(\w+\s*)?:')
_RE_PYTHON_KW = re.compile(r'^(\s*)(init\s+(?:-?\d+\s+)?)?python\s*:?\s*$')
_RE_INIT_KW = re.compile(r'^(\s*)init\s+')
_RE_SCREEN_KW = re.compile(r'^(\s*)screen\s+(\w+)')
_RE_TEXTBUTTON   = re.compile(r'^(\s*)textbutton\s+(?:_\()?("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')(?:\))?')
_RE_TEXT_WIDGET  = re.compile(r'^(\s*)text\s+(?:_\()?("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')(?:\))?')
_RE_SCREEN_LABEL = re.compile(r'^(\s*)label\s+(?:_\()?("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')(?:\))?')
_RE_PLACEHOLDER  = re.compile(r'^(\s*)placeholder\s+(?:_\()?("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')(?:\))?')

# _("text") translate call — matches anywhere in a line
_RE_TRANSLATE_FN = re.compile(r'\b_\(("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\)')
# renpy.input("text") without _() wrapper
_RE_RENPY_INPUT  = re.compile(r'renpy\.input\(\s*(?!_\()("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\s*[,)]')
_RE_COMMENT = re.compile(r'^\s*#')
_RE_DEFINE = re.compile(r'^\s*(define|default|transform|image|style)\s+')
_RE_TRANSLATE = re.compile(r'^\s*translate\s+')
# Character("DisplayName", ...) — skips DynamicCharacter (first arg is a variable name)
_RE_CHAR_DEFINE = re.compile(
    r'^\s*define\s+\w+\s*=\s*(?:ADVCharacter|NVLCharacter|Character)\s*\(\s*'
    r'("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')'
)

# Ren'Py command keywords that can appear as the first word of an indented line
# but are NEVER character names. Short shorthands like mc/n/e ARE valid characters.
_SKIP_CHARS = {
    'show', 'hide', 'play', 'stop', 'pause', 'queue', 'scene', 'with', 'window',
    'jump', 'call', 'return', 'pass', 'menu', 'if', 'elif', 'else',
    'for', 'while', 'python', 'init', 'label', 'screen', 'transform',
    'define', 'default', 'image', 'style', 'translate',
}

_KNOWN_KEYWORDS = _SKIP_CHARS | {
    'True', 'False', 'None', 'not', 'and', 'or', 'in', 'is',
}


def _strip_quotes(s: str) -> str:
    s = s.strip()
    for q in ('"""', "'''", '"', "'"):
        if s.startswith(q) and s.endswith(q) and len(s) >= len(q) * 2:
            return s[len(q):-len(q)]
    return s


def _make_id(label: str, raw_str: str, char_name: str = "") -> str:
    """Genera un ID compatible con Restructurer.create_translate de Ren'Py.

    El hash es MD5 del código canónico del Say statement con CRLF:
      - Con personaje:  MD5('char "text"\r\n')[:8]
      - Narrador:       MD5('"text"\r\n')[:8]
    El label usa solo .replace('.', '_'), igual que unique_identifier().
    """
    say_code = f"{char_name} {raw_str}" if char_name else raw_str
    h = hashlib.md5(say_code.encode("utf-8") + b"\r\n").hexdigest()[:8]
    safe_label = label.replace(".", "_")
    return f"{safe_label}_{h}"


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def extract_from_file(rpy_path: Path, base_path: Path) -> list[TranslatableString]:
    rel = str(rpy_path.relative_to(base_path)).replace("\\", "/")
    results: list[TranslatableString] = []

    try:
        content = rpy_path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        logger.error(f"No se pudo leer {rpy_path.name}: {e}")
        return results

    lines = content.splitlines()
    current_label = "start"
    python_block_indent: int | None = None
    screen_block_indent: int | None = None
    init_block_indent: int | None = None

    for lineno, raw_line in enumerate(lines, start=1):
        line = raw_line

        # Skip blank lines and comments
        if not line.strip() or _RE_COMMENT.match(line):
            continue

        indent = _indent(line)

        # Exit python/init blocks when indentation drops
        if python_block_indent is not None and indent <= python_block_indent and line.strip():
            python_block_indent = None
        if init_block_indent is not None and indent <= init_block_indent and line.strip():
            init_block_indent = None
        if screen_block_indent is not None and indent <= screen_block_indent and line.strip():
            screen_block_indent = None

        # Skip existing translate blocks (those are already tl files)
        if _RE_TRANSLATE.match(line):
            continue

        # Detect label
        m = _RE_LABEL.match(line)
        if m:
            current_label = m.group(2)
            continue

        # Detect python block entry
        if _RE_PYTHON_KW.match(line):
            python_block_indent = indent
            continue

        # Detect init block (init -1: etc without python keyword)
        if _RE_INIT_KW.match(line) and 'python' not in line:
            init_block_indent = indent
            continue

        # Detect screen block
        m_screen = _RE_SCREEN_KW.match(line)
        if m_screen:
            screen_block_indent = indent
            # continue processing screen content below (don't skip)

        # Skip lines inside python/init blocks
        if python_block_indent is not None and indent > python_block_indent:
            continue
        if init_block_indent is not None and indent > init_block_indent:
            continue

        # Character name from: define x = Character("Name", ...)
        m_cdef = _RE_CHAR_DEFINE.match(line)
        if m_cdef:
            raw_str = m_cdef.group(1)
            text = _strip_quotes(raw_str)
            if _is_translatable(text):
                sid = _make_id("character_names", raw_str)
                results.append(TranslatableString(
                    string_id=sid,
                    original=text,
                    file=rel,
                    line=lineno,
                    context="character_names",
                    metadata={"raw_quote": raw_str[0], "type": "character_name"},
                ))
            continue

        # Skip other define/style/transform/image lines
        if _RE_DEFINE.match(line):
            continue

        # --- SCREEN CONTEXT ---
        if screen_block_indent is not None and indent > screen_block_indent:
            matched = False
            for pattern in [_RE_TEXTBUTTON, _RE_TEXT_WIDGET, _RE_SCREEN_LABEL, _RE_PLACEHOLDER]:
                m2 = pattern.match(line)
                if m2:
                    raw_str = m2.group(2)
                    text = _strip_quotes(raw_str)
                    if _is_translatable(text):
                        sid = _make_id(current_label, raw_str)
                        results.append(TranslatableString(
                            string_id=sid,
                            original=text,
                            file=rel,
                            line=lineno,
                            context=f"screen/{current_label}",
                            metadata={"raw_quote": raw_str[0], "type": "screen"},
                        ))
                    matched = True
                    break
            if not matched:
                # General _("text") scan: tooltip, bar value, etc.
                for m_t in _RE_TRANSLATE_FN.finditer(line):
                    raw_str = m_t.group(1)
                    text = _strip_quotes(raw_str)
                    if _is_translatable(text):
                        sid = _make_id(current_label, raw_str)
                        results.append(TranslatableString(
                            string_id=sid,
                            original=text,
                            file=rel,
                            line=lineno,
                            context=f"screen/{current_label}",
                            metadata={"raw_quote": raw_str[0], "type": "screen"},
                        ))
            continue

        # --- SCRIPT CONTEXT ---

        # $ inline Python — renpy.input("text") and _("text") calls
        if line.lstrip().startswith('$'):
            for m_t in _RE_TRANSLATE_FN.finditer(line):
                raw_str = m_t.group(1)
                text = _strip_quotes(raw_str)
                if _is_translatable(text):
                    sid = _make_id(current_label, raw_str)
                    results.append(TranslatableString(
                        string_id=sid,
                        original=text,
                        file=rel,
                        line=lineno,
                        context=current_label,
                        metadata={"raw_quote": raw_str[0], "type": "screen"},
                    ))
            m_inp = _RE_RENPY_INPUT.search(line)
            if m_inp:
                raw_str = m_inp.group(1)
                text = _strip_quotes(raw_str)
                if _is_translatable(text):
                    sid = _make_id(current_label, raw_str)
                    results.append(TranslatableString(
                        string_id=sid,
                        original=text,
                        file=rel,
                        line=lineno,
                        context=current_label,
                        metadata={"raw_quote": raw_str[0], "type": "input"},
                    ))
            continue

        # menu: option
        m_opt = _RE_MENU_OPTION.match(line)
        if m_opt:
            raw_str = m_opt.group(2)
            text = _strip_quotes(raw_str)
            if _is_translatable(text):
                sid = _make_id(current_label, raw_str)
                results.append(TranslatableString(
                    string_id=sid,
                    original=text,
                    file=rel,
                    line=lineno,
                    context=f"menu/{current_label}",
                    metadata={"raw_quote": raw_str[0], "type": "menu_option"},
                ))
            continue

        # Character dialogue: name "text"
        m_char = _RE_CHARACTER.match(line)
        if m_char:
            char_name = m_char.group(2).strip()
            raw_str = m_char.group(3)
            # Validate: char_name must look like a variable (not a keyword)
            if char_name.lower() not in _KNOWN_KEYWORDS and not char_name[0].isupper():
                text = _strip_quotes(raw_str)
                if _is_translatable(text):
                    sid = _make_id(current_label, raw_str, char_name)
                    results.append(TranslatableString(
                        string_id=sid,
                        original=text,
                        file=rel,
                        line=lineno,
                        context=current_label,
                        character=char_name,
                        metadata={"raw_quote": raw_str[0], "type": "dialogue", "char": char_name},
                    ))
                continue

        # Narrator: "text" (indented line, just a string)
        m_narr = _RE_NARRATOR.match(line)
        if m_narr and indent > 0:
            raw_str = m_narr.group(2)
            text = _strip_quotes(raw_str)
            if _is_translatable(text):
                sid = _make_id(current_label, raw_str)
                results.append(TranslatableString(
                    string_id=sid,
                    original=text,
                    file=rel,
                    line=lineno,
                    context=current_label,
                    metadata={"raw_quote": raw_str[0], "type": "narrator"},
                ))

    return results


def _is_translatable(text: str) -> bool:
    if not text or not text.strip():
        return False
    stripped = text.strip()
    if len(stripped) < 2:
        return False
    # Skip pure variable names / identifiers
    if re.match(r'^[\w_]+$', stripped) and stripped.lower() in _KNOWN_KEYWORDS:
        return False
    # Skip pure numbers
    if re.match(r'^[\d\s.,]+$', stripped):
        return False
    # Skip lines that are just tags
    if re.match(r'^\{[^}]+\}$', stripped):
        return False
    return True


# --- rpycdec template parsing patterns ---
_RE_TPL_FILELINE  = re.compile(r'^#\s+(\S+\.rpym?):(\d+)\s*$')
_RE_TPL_BLOCK     = re.compile(r'^translate\s+\S+\s+(\S+):\s*$')
_RE_TPL_STRINGS   = re.compile(r'^translate\s+\S+\s+strings:\s*$')
_RE_TPL_CMT_SAY   = re.compile(r'^\s+#\s+(?:(\w[\w.]*)\s+)?("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\s*$')
_RE_TPL_OLD       = re.compile(r'^\s+old\s+("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\s*$')


def _parse_rpycdec_template(rpy_file: Path) -> list[TranslatableString]:
    try:
        content = rpy_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    results: list[TranslatableString] = []
    lines = content.splitlines()
    n = len(lines)
    src_file = rpy_file.stem + ".rpy"
    src_line = 0
    in_strings = False

    i = 0
    while i < n:
        raw = lines[i]

        # Non-indented file:line comment before each block
        m = _RE_TPL_FILELINE.match(raw)
        if m:
            src_file = m.group(1)
            src_line = int(m.group(2))
            i += 1
            continue

        # strings block
        if _RE_TPL_STRINGS.match(raw):
            in_strings = True
            i += 1
            continue

        # named translate block
        m = _RE_TPL_BLOCK.match(raw)
        if m:
            in_strings = False
            identifier = m.group(1)
            # Look ahead for the indented comment with original text
            j = i + 1
            while j < n:
                mc = _RE_TPL_CMT_SAY.match(lines[j])
                if mc:
                    char_name = mc.group(1) or ""
                    raw_str   = mc.group(2)
                    text      = _strip_quotes(raw_str)
                    if _is_translatable(text):
                        results.append(TranslatableString(
                            string_id=identifier,
                            original=text,
                            file=src_file,
                            line=src_line,
                            context=identifier.rsplit("_", 1)[0],
                            character=char_name or None,
                            metadata={
                                "raw_quote": raw_str[0],
                                "type": "dialogue" if char_name else "narrator",
                                "char": char_name,
                            },
                        ))
                    break
                stripped = lines[j].strip()
                if stripped and not stripped.startswith("#"):
                    break
                j += 1
            i += 1
            continue

        # Inside strings block: old "text"
        if in_strings:
            m = _RE_TPL_OLD.match(raw)
            if m:
                raw_str = m.group(1)
                text    = _strip_quotes(raw_str)
                if _is_translatable(text):
                    sid = f"_str_{hashlib.md5(text.encode('utf-8')).hexdigest()[:8]}"
                    results.append(TranslatableString(
                        string_id=sid,
                        original=text,
                        file=src_file,
                        line=src_line,
                        context="strings",
                        metadata={"raw_quote": raw_str[0], "type": "screen"},
                    ))

        i += 1

    return results


def extract_from_rpyc_folder(game_path: Path, progress_callback=None) -> list[TranslatableString]:
    """
    Extracción primaria usando rpycdec.extract_translations.
    Lee los .rpyc compilados para obtener identificadores nativos exactos.
    Fallback: extract_from_folder() sobre los .rpy fuente.
    """
    import shutil
    import tempfile

    try:
        import rpycdec
    except ImportError:
        logger.warning("rpycdec no disponible — usando extractor .rpy")
        return extract_from_folder(game_path, progress_callback)

    temp_dir = Path(tempfile.mkdtemp(prefix="gt_rpycdec_"))
    _LANG = "_gt_tpl"

    try:
        logger.info("Extrayendo strings desde .rpyc (rpycdec)...")
        stats = rpycdec.extract_translations(
            game_dir=str(game_path),
            output_dir=str(temp_dir),
            language=_LANG,
            include_dialogues=True,
            include_strings=True,
            empty_translation=True,
        )

        template_dir = temp_dir / "tl" / _LANG
        rpy_files = sorted(template_dir.rglob("*.rpy"))
        all_strings: list[TranslatableString] = []

        for idx, rpy_file in enumerate(rpy_files):
            strings = _parse_rpycdec_template(rpy_file)
            all_strings.extend(strings)
            logger.info(f"  {rpy_file.name}: {len(strings)} strings")
            if progress_callback:
                progress_callback((idx + 1) / max(len(rpy_files), 1), rpy_file.name)

        total_d = stats.get("dialogues_found", 0)
        total_s = stats.get("strings_found", 0)
        logger.success(f"rpycdec: {total_d} diálogos + {total_s} strings → {len(all_strings)} total")
        return all_strings

    except Exception as e:
        logger.error(f"rpycdec.extract_translations falló: {e}")
        logger.info("Fallback: extractor .rpy")
        return extract_from_folder(game_path, progress_callback)

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def extract_from_folder(folder: Path, progress_callback=None) -> list[TranslatableString]:
    _SKIP_DIRS = {"__TranslatorTemp__", "tl", "renpy", "lib"}
    rpy_files = [
        p for p in folder.rglob("*.rpy")
        if not any(part in _SKIP_DIRS for part in p.parts)
    ]

    if not rpy_files:
        logger.warning(f"No se encontraron archivos .rpy en: {folder}")
        return []

    logger.info(f"Procesando {len(rpy_files)} archivos .rpy...")
    all_strings: list[TranslatableString] = []

    for i, rpy_file in enumerate(rpy_files):
        strings = extract_from_file(rpy_file, folder)
        all_strings.extend(strings)
        logger.info(f"  {rpy_file.name}: {len(strings)} strings")
        if progress_callback:
            progress_callback((i + 1) / len(rpy_files), rpy_file.name)

    logger.success(f"Total extraído: {len(all_strings)} strings de {len(rpy_files)} archivos")
    return all_strings
