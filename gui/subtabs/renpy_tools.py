"""
Ren'Py tools subtab.

Sections:
  - Archivos temporales  : clean / keep decompiled
  - Archivos RPA         : extract, list
  - Compilar traducción  : detect tl/<lang>/ and pack into .rpa
"""
import pickle
import zlib
import threading
from pathlib import Path
import tkinter as tk
import customtkinter as ctk

from gui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_TERTIARY, ACCENT, ACCENT_SUCCESS,
    ACCENT_WARNING, TEXT_PRIMARY, TEXT_SECONDARY,
    BORDER, FONT_UI_SMALL, FONT_UI_BOLD, PAD_M, PAD_S, PAD_L,
)
from core.logger import logger
from core.temp_manager import temp_manager


# ─────────────────────────────────────────────────────────────────────────────
# RPA-3.0 packer
# ─────────────────────────────────────────────────────────────────────────────

_RPA_KEY = 0xDEADBEEF
_HEADER_SIZE = 34  # len("RPA-3.0 0000000000000000 00000000\n")


def _pack_rpa(files: dict[str, Path], output: Path) -> int:
    """
    Pack files into an RPA-3.0 archive.
    files  : {archive_path_str: local_file_Path}
    output : destination .rpa file
    Returns number of files packed.
    """
    chunks: list[bytes] = []
    index: dict[str, list] = {}
    offset = _HEADER_SIZE

    for arc_path, local in sorted(files.items()):
        data = local.read_bytes()
        chunks.append(data)
        index[arc_path] = [(_RPA_KEY ^ offset, _RPA_KEY ^ len(data), b"")]
        offset += len(data)

    pickled = zlib.compress(pickle.dumps(index, 2))
    header = f"RPA-3.0 {offset:016x} {_RPA_KEY:08x}\n".encode()
    assert len(header) == _HEADER_SIZE

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as f:
        f.write(header)
        for chunk in chunks:
            f.write(chunk)
        f.write(pickled)

    return len(files)


# ─────────────────────────────────────────────────────────────────────────────
# Tab
# ─────────────────────────────────────────────────────────────────────────────

class RenpyToolsTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", BG_PRIMARY)
        super().__init__(master, **kwargs)
        self._project_path: Path | None = None
        self._lang_var = tk.StringVar(value="")
        self._build_ui()

    def set_project(self, path: Path):
        self._project_path = path
        self._path_label.configure(text=str(path))
        self._refresh_lang_list()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text="HERRAMIENTAS REN'PY", font=FONT_UI_BOLD,
                     text_color=ACCENT).pack(anchor="w", padx=PAD_L, pady=PAD_M)
        self._path_label = ctk.CTkLabel(header, text="Ningún proyecto cargado",
                                         font=FONT_UI_SMALL, text_color=TEXT_SECONDARY)
        self._path_label.pack(anchor="w", padx=PAD_L, pady=(0, PAD_M))

        content = ctk.CTkScrollableFrame(self, fg_color=BG_PRIMARY)
        content.pack(fill="both", expand=True, padx=PAD_L, pady=PAD_L)

        # ── Temporales ────────────────────────────────────────────────────────
        self._add_section(content, "ARCHIVOS TEMPORALES", [
            ("Limpiar temporales",     self._clean_temp,      ACCENT_WARNING),
            ("Conservar descompilados", self._keep_decompiled, BG_TERTIARY),
        ])

        # ── RPA ───────────────────────────────────────────────────────────────
        self._add_section(content, "ARCHIVOS RPA", [
            ("Extraer RPA manualmente", self._extract_rpa, ACCENT),
            ("Listar archivos en RPA",  self._list_rpa,    BG_TERTIARY),
        ])

        # ── Compilar traducción en RPA ────────────────────────────────────────
        compile_frame = ctk.CTkFrame(content, fg_color=BG_SECONDARY, corner_radius=6)
        compile_frame.pack(fill="x", pady=(0, PAD_M))

        ctk.CTkLabel(compile_frame, text="COMPILAR TRADUCCIÓN EN RPA",
                     font=("Segoe UI", 9, "bold"),
                     text_color=TEXT_SECONDARY).pack(anchor="w", padx=PAD_M, pady=(PAD_M, PAD_S))

        lang_row = ctk.CTkFrame(compile_frame, fg_color="transparent")
        lang_row.pack(fill="x", padx=PAD_M, pady=(0, PAD_S))

        ctk.CTkLabel(lang_row, text="Idioma:", font=FONT_UI_SMALL,
                     text_color=TEXT_SECONDARY, width=60, anchor="w").pack(side="left")
        self._lang_combo = ctk.CTkComboBox(
            lang_row, variable=self._lang_var,
            values=[], width=180, height=28, font=FONT_UI_SMALL,
            fg_color=BG_TERTIARY, border_color=BORDER,
            button_color=BG_TERTIARY, dropdown_fg_color=BG_TERTIARY,
        )
        self._lang_combo.pack(side="left", padx=(0, PAD_S))
        ctk.CTkButton(lang_row, text="↻", width=32, height=28, font=FONT_UI_SMALL,
                      fg_color=BG_TERTIARY, command=self._refresh_lang_list).pack(side="left")

        btn_row = ctk.CTkFrame(compile_frame, fg_color="transparent")
        btn_row.pack(fill="x", padx=PAD_M, pady=(0, PAD_M))

        ctk.CTkButton(
            btn_row, text="Compilar tl/ → .rpa", height=32, font=FONT_UI_SMALL,
            fg_color=ACCENT_SUCCESS, text_color="#1E1E2E", hover_color="#7EC87A",
            command=self._compile_rpa,
        ).pack(side="left", padx=(0, PAD_S))

        ctk.CTkLabel(
            btn_row,
            text="Genera game/tl_<idioma>.rpa con todos los archivos de traducción.",
            font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, wraplength=380, anchor="w",
        ).pack(side="left")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _add_section(self, parent, title: str, buttons: list):
        frame = ctk.CTkFrame(parent, fg_color=BG_SECONDARY, corner_radius=6)
        frame.pack(fill="x", pady=(0, PAD_M))
        ctk.CTkLabel(frame, text=title, font=("Segoe UI", 9, "bold"),
                     text_color=TEXT_SECONDARY).pack(anchor="w", padx=PAD_M, pady=(PAD_M, PAD_S))
        btn_row = ctk.CTkFrame(frame, fg_color="transparent")
        btn_row.pack(fill="x", padx=PAD_M, pady=(0, PAD_M))
        for label, cmd, color in buttons:
            ctk.CTkButton(
                btn_row, text=label, command=cmd,
                height=32, font=FONT_UI_SMALL,
                fg_color=color, hover_color=BORDER,
                text_color=TEXT_PRIMARY if color == BG_TERTIARY else "#1E1E2E",
            ).pack(side="left", padx=(0, PAD_S))

    def _require_project(self) -> bool:
        if not self._project_path:
            logger.error("Selecciona un juego primero.")
            return False
        return True

    def _refresh_lang_list(self):
        langs: list[str] = []
        if self._project_path:
            tl_dir = self._project_path / "game" / "tl"
            if tl_dir.is_dir():
                langs = sorted(d.name for d in tl_dir.iterdir() if d.is_dir())
        self._lang_combo.configure(values=langs)
        if langs and not self._lang_var.get():
            self._lang_var.set(langs[0])
        elif not langs:
            self._lang_var.set("")

    # ── Temporales ────────────────────────────────────────────────────────────

    def _clean_temp(self):
        if not self._require_project():
            return
        if not temp_manager.is_initialized():
            logger.warning("No hay temporales activos.")
            return
        threading.Thread(
            target=lambda: temp_manager.cleanup(keep_decompiled=False), daemon=True
        ).start()

    def _keep_decompiled(self):
        if not self._require_project():
            return
        if not temp_manager.is_initialized():
            logger.warning("No hay temporales activos.")
            return
        threading.Thread(
            target=lambda: temp_manager.cleanup(keep_decompiled=True), daemon=True
        ).start()

    # ── RPA ───────────────────────────────────────────────────────────────────

    def _extract_rpa(self):
        if not self._require_project():
            return
        threading.Thread(target=self._do_extract_rpa, daemon=True).start()

    def _do_extract_rpa(self):
        from engines.renpy.rpa_handler import find_rpa_files, extract_rpa_full
        game_dir = (self._project_path / "game") if (self._project_path / "game").is_dir() else self._project_path
        rpa_files = find_rpa_files(game_dir)
        if not rpa_files:
            logger.warning("No se encontraron archivos .rpa")
            return
        logger.info(f"Extrayendo {len(rpa_files)} archivo(s) RPA...")
        for rpa in rpa_files:
            extract_rpa_full(rpa)
        logger.success("Extracción completa de RPA finalizada.")

    def _list_rpa(self):
        if not self._require_project():
            return
        from engines.renpy.rpa_handler import find_rpa_files, read_rpa_index
        game_dir = (self._project_path / "game") if (self._project_path / "game").is_dir() else self._project_path
        files = find_rpa_files(game_dir)
        if not files:
            logger.info("No se encontraron archivos .rpa")
            return
        logger.info(f"Archivos .rpa encontrados: {len(files)}")
        for f in files:
            index = read_rpa_index(f)
            logger.info(f"  {f.relative_to(self._project_path)}  ({len(index)} entradas)")

    # ── Compilar traducción en RPA ────────────────────────────────────────────

    def _compile_rpa(self):
        if not self._require_project():
            return
        lang = self._lang_var.get().strip()
        if not lang:
            logger.error("Selecciona un idioma de la lista.")
            return
        threading.Thread(target=self._do_compile_rpa, args=(lang,), daemon=True).start()

    def _do_compile_rpa(self, lang: str):
        game_dir = self._project_path / "game"
        tl_lang_dir = game_dir / "tl" / lang

        if not tl_lang_dir.is_dir():
            logger.error(f"No existe game/tl/{lang}/ — traduce el juego primero.")
            return

        # Collect all files inside tl/<lang>/
        files: dict[str, Path] = {}
        for f in sorted(tl_lang_dir.rglob("*")):
            if not f.is_file():
                continue
            # Archive path relative to game/ with forward slashes (Ren'Py convention)
            arc_path = f.relative_to(game_dir).as_posix()
            files[arc_path] = f

        if not files:
            logger.error(f"game/tl/{lang}/ está vacía — nada que empaquetar.")
            return

        output = game_dir / f"tl_{lang}.rpa"
        logger.info(f"Empaquetando {len(files)} archivos en {output.name}...")

        try:
            n = _pack_rpa(files, output)
            logger.success(
                f"Creado: game/{output.name}  ({n} archivos, {output.stat().st_size // 1024} KB)"
            )
            logger.info(
                "Para distribuir: copia game/tl_<idioma>.rpa y elimina game/tl/<idioma>/ del juego."
            )
        except Exception as e:
            logger.error(f"Error al empaquetar: {e}")
