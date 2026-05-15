import tkinter as tk
from pathlib import Path
import customtkinter as ctk

from gui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_TERTIARY, ACCENT, ACCENT_WARNING,
    TEXT_PRIMARY, TEXT_SECONDARY, BORDER,
    FONT_UI_SMALL, FONT_UI_BOLD, FONT_UI_LARGE,
    PAD_M, PAD_S, PAD_L,
)
from gui.components.log_panel import LogPanel
from core.models import LANGUAGES
from core.config import config
from core.logger import logger


class WebTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", BG_PRIMARY)
        super().__init__(master, **kwargs)
        self._project_path: Path | None = None
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self._build_game_card()
        self._build_settings_card()
        self._build_action_buttons()
        self._build_log()

    def _build_game_card(self):
        card = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=8)
        card.pack(fill="x", padx=PAD_L, pady=(PAD_L, PAD_S))

        ctk.CTkLabel(
            card, text="🌐  Juego HTML / Web",
            font=FONT_UI_BOLD, text_color=ACCENT,
        ).pack(anchor="w", padx=PAD_L, pady=(PAD_M, PAD_S))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=PAD_L, pady=(0, PAD_M))
        row.columnconfigure(0, weight=1)

        self._path_var = tk.StringVar(value="Ningún juego seleccionado...")
        ctk.CTkEntry(
            row, textvariable=self._path_var,
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            text_color=TEXT_SECONDARY, state="readonly", height=36,
        ).grid(row=0, column=0, sticky="ew", padx=(0, PAD_S))

        ctk.CTkButton(
            row, text="Seleccionar Juego", width=140, height=36,
            font=FONT_UI_SMALL, fg_color="#6C63FF", hover_color="#574FCC",
            text_color="#FFFFFF", command=self._browse_game,
        ).grid(row=0, column=1)

    def _build_settings_card(self):
        card = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=8)
        card.pack(fill="x", padx=PAD_L, pady=PAD_S)

        ctk.CTkLabel(
            card, text="Traducción:",
            font=FONT_UI_BOLD, text_color=ACCENT,
        ).pack(anchor="w", padx=PAD_L, pady=(PAD_M, PAD_S))

        lang_row = ctk.CTkFrame(card, fg_color="transparent")
        lang_row.pack(fill="x", padx=PAD_L, pady=(0, PAD_S))

        lang_options = list(LANGUAGES.values())

        ctk.CTkLabel(lang_row, text="Idioma Origen:", font=FONT_UI_SMALL,
                     text_color=TEXT_SECONDARY, width=100, anchor="w").pack(side="left")
        self._src_lang_var = tk.StringVar(
            value=LANGUAGES.get(config.get("source_language", "auto"), "Auto-detectar"))
        ctk.CTkComboBox(
            lang_row, variable=self._src_lang_var, values=lang_options,
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            button_color=BG_TERTIARY, dropdown_fg_color=BG_TERTIARY,
            width=180, height=32,
        ).pack(side="left", padx=(0, PAD_L))

        ctk.CTkLabel(lang_row, text="Traducción:", font=FONT_UI_SMALL,
                     text_color=TEXT_SECONDARY, width=80, anchor="w").pack(side="left")
        self._dst_lang_var = tk.StringVar(
            value=LANGUAGES.get(config.get("target_language", "es"), "Español"))
        ctk.CTkComboBox(
            lang_row, variable=self._dst_lang_var, values=lang_options,
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            button_color=BG_TERTIARY, dropdown_fg_color=BG_TERTIARY,
            width=180, height=32,
        ).pack(side="left")

        engine_row = ctk.CTkFrame(card, fg_color="transparent")
        engine_row.pack(fill="x", padx=PAD_L, pady=(0, PAD_M))

        ctk.CTkLabel(engine_row, text="Traductor:", font=FONT_UI_SMALL,
                     text_color=TEXT_SECONDARY, width=100, anchor="w").pack(side="left")

        self._translator_var = tk.StringVar(value=config.get("translator", "google"))
        _engine_options = {"google": "Google", "deepl": "DeepL", "openai": "OpenAI GPT-4o"}
        _engine_display = tk.StringVar(
            value=_engine_options.get(self._translator_var.get(), "Google"))

        def _on_engine(val):
            code = {v: k for k, v in _engine_options.items()}.get(val, "google")
            self._translator_var.set(code)
            config.set("translator", code)

        ctk.CTkComboBox(
            engine_row, variable=_engine_display,
            values=list(_engine_options.values()),
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            button_color=BG_TERTIARY, dropdown_fg_color=BG_TERTIARY,
            width=220, height=32, command=_on_engine,
        ).pack(side="left")

    def _build_action_buttons(self):
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=PAD_L, pady=PAD_S)
        btn_frame.columnconfigure(0, weight=1)

        self._btn_start = ctk.CTkButton(
            btn_frame, text="🚧  TRADUCIR  —  En desarrollo (Fase 2)", height=44,
            font=FONT_UI_LARGE,
            fg_color=ACCENT_WARNING, hover_color="#D4B060",
            text_color="#1E1E2E", command=self._run_start,
        )
        self._btn_start.grid(row=0, column=0, sticky="ew")

    def _build_log(self):
        self._log = LogPanel(self)
        self._log.pack(fill="both", expand=True, padx=PAD_L, pady=(PAD_S, PAD_L))

    def _browse_game(self):
        import tkinter.filedialog as fd
        folder = fd.askdirectory(title="Selecciona la carpeta del juego HTML/Web")
        if not folder:
            return
        self._project_path = Path(folder)
        self._path_var.set(str(self._project_path))
        logger.info(f"Proyecto web cargado: {self._project_path.name}")

    def set_project(self, path: Path):
        self._project_path = path
        self._path_var.set(str(path))

    def _run_start(self):
        logger.warning("HTML/Web — soporte en Fase 2.")
        logger.info("Compatible con Twine (Harlowe/SugarCube) y HTML genérico — próximamente.")