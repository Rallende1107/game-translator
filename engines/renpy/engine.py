from pathlib import Path
from engines.base_engine import BaseEngine
from engines.renpy.extractor import extract_from_file
from engines.renpy.writer import write_originals, write_translations
from engines.renpy.rpa_handler import (
    find_rpa_files, read_rpa_index, index_has_scripts,
    extract_scripts, extract_rpa_full,
)
from engines.renpy.rpyc_handler import decompile_rpyc
from core.models import (
    DetectionResult, ExtractionResult, TranslationJob, EngineType
)
from core.temp_manager import temp_manager
from core.logger import logger

_SKIP_DIRS = {"__TranslatorTemp__", "tl", "renpy", "lib"}


class RenpyEngine(BaseEngine):
    ENGINE_NAME = "renpy"
    ENGINE_DISPLAY = "Ren'Py"

    # ──────────────────────────────────────────────────────────────────────
    # Detection
    # ──────────────────────────────────────────────────────────────────────

    def detect(self, path: Path) -> DetectionResult:
        score = 0.0
        notes = []

        if (path / "renpy").is_dir():
            score += 0.5
            notes.append("Directorio renpy/ encontrado")
        if any(path.rglob("*.rpy")):
            score += 0.3
            notes.append("Archivos .rpy encontrados")
        if any(path.rglob("*.rpyc")):
            score += 0.1
            notes.append("Archivos .rpyc encontrados")
        if any(path.rglob("*.rpa")):
            score += 0.1
            notes.append("Archivos .rpa encontrados")
        if (path / "game").is_dir():
            score += 0.1
            notes.append("Directorio game/ encontrado")
        if list(path.glob("*.exe")):
            score += 0.05
            notes.append("Ejecutable encontrado")

        return DetectionResult(
            engine=EngineType.RENPY,
            confidence=min(score, 1.0),
            game_path=path,
            game_name=path.name,
            version=self._detect_version(path),
            notes=notes,
        )

    def _detect_version(self, path: Path) -> str:
        try:
            renpy_dir = path / "renpy"
            if not renpy_dir.exists():
                return ""
            if (renpy_dir / "compat" / "renpy7to8.py").exists():
                return "8.x"
            version_file = renpy_dir / "version.py"
            if version_file.exists():
                import re
                content = version_file.read_text(encoding="utf-8", errors="replace")
                m = re.search(r'version_tuple\s*=\s*\((\d+),\s*(\d+)', content)
                if m:
                    return f"{m.group(1)}.{m.group(2)}"
        except Exception:
            pass
        return ""

    # ──────────────────────────────────────────────────────────────────────
    # Etapa 1 — Lectura de archivos
    # ──────────────────────────────────────────────────────────────────────

    def extract(
        self,
        path: Path,
        progress_callback=None,
        full_rpa: bool = False,
    ) -> ExtractionResult:
        """
        Etapa 1 — Lectura de archivos.

        RPA:
          - Lee el índice de cada .rpa (sin extraer nada).
          - Si contiene scripts (.rpy/.rpyc):
              full_rpa=False → extrae solo scripts a game/  (rápido)
              full_rpa=True  → extrae todo con unrpa
          - Si solo tiene imágenes/audio → lo ignora.

        Inventario:
          - Escanea game/ → rpy_map y rpyc_map.
          - Stems que tienen .rpy → se leen directo.
          - Stems que solo tienen .rpyc → se descompilan a temp.

        Parseo:
          - Un solo pase por cada .rpy (original o descompilado).
          - Extrae diálogos (con ID MD5) + strings sueltos.
        """
        temp_manager.init(path)
        warnings: list[str] = []
        errors:   list[str] = []

        base     = path if path.is_dir() else path.parent
        game_dir = base / "game" if (base / "game").is_dir() else base

        # ── RPA ───────────────────────────────────────────────────────────
        rpa_files = find_rpa_files(game_dir)
        if rpa_files:
            logger.info(f"Leyendo índices de {len(rpa_files)} .rpa...")
            for i, rpa in enumerate(rpa_files):
                index = read_rpa_index(rpa)
                if not index:
                    warnings.append(f"No se pudo leer {rpa.name}")
                elif index_has_scripts(index):
                    if full_rpa:
                        ok = extract_rpa_full(rpa)
                        if not ok:
                            warnings.append(f"Fallo extracción completa: {rpa.name}")
                    else:
                        extracted = extract_scripts(rpa, index)
                        if not extracted:
                            warnings.append(f"Sin scripts extraídos de {rpa.name}")
                        else:
                            logger.info(
                                f"{rpa.name}: {len(extracted)} script(s) extraídos"
                            )
                else:
                    logger.info(f"{rpa.name}: sin scripts — ignorado")

                if progress_callback:
                    progress_callback((i + 1) / len(rpa_files), f"RPA: {rpa.name}")

        # ── Inventario ────────────────────────────────────────────────────
        def _collect(ext: str) -> dict[str, Path]:
            result: dict[str, Path] = {}
            for p in sorted(game_dir.rglob(f"*{ext}")):
                if not any(part in _SKIP_DIRS for part in p.parts):
                    stem = str(p.relative_to(game_dir).with_suffix(""))
                    result[stem] = p
            return result

        rpy_map   = _collect(".rpy")
        rpyc_map  = _collect(".rpyc")
        only_rpyc = set(rpyc_map) - set(rpy_map)

        logger.info(
            f"Inventario: {len(rpy_map)} .rpy · {len(rpyc_map)} .rpyc | "
            f"sin contraparte .rpy: {len(only_rpyc)}"
        )

        if not rpy_map and not rpyc_map:
            errors.append("No se encontraron archivos .rpy ni .rpyc")
            return ExtractionResult([], 0, 0, warnings, errors)

        # ── Descompilar .rpyc huérfanos ───────────────────────────────────
        decompiled: list[Path] = []
        if only_rpyc:
            logger.info(f"Descompilando {len(only_rpyc)} .rpyc sin contraparte .rpy...")
            orphans = sorted(only_rpyc)
            for i, stem in enumerate(orphans):
                dec = decompile_rpyc(rpyc_map[stem])
                if dec:
                    decompiled.append(dec)
                else:
                    warnings.append(f"No se pudo descompilar {rpyc_map[stem].name}")
                if progress_callback:
                    progress_callback(
                        (i + 1) / len(orphans),
                        f"Descompilando: {rpyc_map[stem].name}",
                    )

        # ── Parseo ────────────────────────────────────────────────────────
        all_strings: list = []
        seen: set[str] = set()

        def _add(strings):
            for s in strings:
                if s.original not in seen:
                    all_strings.append(s)
                    seen.add(s.original)

        total = len(rpy_map) + len(decompiled)
        done  = 0

        for rpy_path in rpy_map.values():
            _add(extract_from_file(rpy_path, game_dir))
            done += 1
            if progress_callback:
                progress_callback(done / max(total, 1), rpy_path.name)

        for dec_path in decompiled:
            _add(extract_from_file(dec_path, temp_manager.decompiled))
            done += 1
            if progress_callback:
                progress_callback(done / max(total, 1), dec_path.name)

        if not all_strings:
            errors.append("No se encontraron strings traducibles")
            return ExtractionResult([], 0, 0, warnings, errors)

        logger.success(f"Lectura completa: {len(all_strings)} strings de {done} archivos")
        return ExtractionResult(all_strings, len(all_strings), done, warnings, errors)

    # ──────────────────────────────────────────────────────────────────────
    # Etapa 2 — Generación de Textos (preview .rpy + JSON)
    # ──────────────────────────────────────────────────────────────────────

    def generate_texts(self, job: TranslationJob, progress_callback=None) -> bool:
        """Genera los .rpy con originales como preview. El JSON lo maneja el store."""
        return write_originals(job, progress_callback)

    # ──────────────────────────────────────────────────────────────────────
    # Etapa 4 — Aplicando Traducción
    # ──────────────────────────────────────────────────────────────────────

    def apply_translations(self, job: TranslationJob, progress_callback=None) -> bool:
        """Sobreescribe los .rpy del preview con las traducciones del store."""
        return write_translations(job, progress_callback)

    # ──────────────────────────────────────────────────────────────────────
    # Estructura (panel lateral)
    # ──────────────────────────────────────────────────────────────────────

    def get_structure(self, path: Path) -> dict:
        tree = {"name": path.name, "type": "folder", "children": []}

        def build(folder: Path, node: dict, depth: int = 0):
            if depth > 4:
                return
            try:
                entries = sorted(folder.iterdir(), key=lambda p: (p.is_file(), p.name))
            except PermissionError:
                return
            for entry in entries:
                if entry.name.startswith(".") or entry.name == "__TranslatorTemp__":
                    continue
                child = {
                    "name": entry.name,
                    "type": "folder" if entry.is_dir() else "file",
                    "children": [],
                }
                node["children"].append(child)
                if entry.is_dir():
                    build(entry, child, depth + 1)

        build(path, tree)
        return tree

    # Backward-compat alias usado por otros módulos
    def write(self, job: TranslationJob, progress_callback=None) -> bool:
        return self.apply_translations(job, progress_callback)
