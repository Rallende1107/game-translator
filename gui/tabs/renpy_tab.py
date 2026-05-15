import tkinter as tk
import tkinter.filedialog as fd
from pathlib import Path
import customtkinter as ctk

from gui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_TERTIARY, ACCENT,
    ACCENT_SUCCESS, ACCENT_ERROR, TEXT_SECONDARY, BORDER,
    FONT_UI_SMALL, FONT_UI_BOLD, PAD_M, PAD_S, PAD_L,
)
from core.i18n import t
from core.logger import logger
from core.models import EngineType
from gui.subtabs.renpy_translation import RenpyTranslationTab
from gui.subtabs.renpy_tools import RenpyToolsTab
from gui.subtabs.renpy_saves import RenpySavesTab


class RenpyTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", BG_PRIMARY)
        super().__init__(master, **kwargs)
        self._project_path: Path | None = None
        self._build_ui()

    def _build_ui(self):
        # ── Game selector bar — visible from every sub-tab ────────────────────
        bar = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=8)
        bar.pack(fill="x", padx=PAD_L, pady=(PAD_L, PAD_S))

        top = ctk.CTkFrame(bar, fg_color="transparent")
        top.pack(fill="x", padx=PAD_L, pady=(PAD_M, PAD_S))
        top.columnconfigure(0, weight=1)

        self._path_var = tk.StringVar(value=t("label.no_game"))
        ctk.CTkEntry(
            top, textvariable=self._path_var,
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            text_color=TEXT_SECONDARY, state="readonly", height=34,
        ).grid(row=0, column=0, sticky="ew", padx=(0, PAD_S))

        ctk.CTkButton(
            top, text=t("btn.select_game"), width=140, height=34,
            font=FONT_UI_SMALL, fg_color="#6C63FF", hover_color="#574FCC",
            text_color="#FFFFFF", command=self._browse_game,
        ).grid(row=0, column=1)

        self._info_label = ctk.CTkLabel(
            bar, text="Selecciona un juego Ren'Py para comenzar.",
            font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w",
        )
        self._info_label.pack(anchor="w", padx=PAD_L, pady=(0, PAD_M))

        # ── Sub-tabs ──────────────────────────────────────────────────────────
        self._tabs = ctk.CTkTabview(
            self,
            fg_color=BG_PRIMARY,
            segmented_button_fg_color=BG_SECONDARY,
            segmented_button_selected_color=ACCENT,
            segmented_button_selected_hover_color="#6EA8F8",
            segmented_button_unselected_color=BG_SECONDARY,
            segmented_button_unselected_hover_color="#313244",
            text_color=TEXT_SECONDARY,
            text_color_disabled=TEXT_SECONDARY,
        )
        self._tabs.pack(fill="both", expand=True)

        for name in [t("tab.renpy.translation"), t("tab.renpy.tools"), t("tab.renpy.saves")]:
            self._tabs.add(name)

        self._translation_tab = RenpyTranslationTab(self._tabs.tab(t("tab.renpy.translation")))
        self._translation_tab.pack(fill="both", expand=True)

        self._tools_tab = RenpyToolsTab(self._tabs.tab(t("tab.renpy.tools")))
        self._tools_tab.pack(fill="both", expand=True)

        self._saves_tab = RenpySavesTab(self._tabs.tab(t("tab.renpy.saves")))
        self._saves_tab.pack(fill="both", expand=True)

    # ── Game selection ────────────────────────────────────────────────────────

    def _browse_game(self):
        exe = fd.askopenfilename(
            title="Selecciona el ejecutable del juego Ren'Py",
            filetypes=[
                ("Ejecutable", "*.exe *.sh *.app"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if not exe:
            return
        path = Path(exe).parent   # el exe vive en la raíz del juego
        from engines.detector import detect_engine
        detection = detect_engine(path)
        self._on_game_selected(path, detection)

    def _on_game_selected(self, path: Path, detection):
        logger.clear()

        if detection.engine != EngineType.RENPY or detection.confidence < 0.3:
            self._project_path = None
            self._path_var.set(t("label.no_game"))
            self._info_label.configure(
                text=f"Motor no compatible ({detection.engine.value if detection.engine else '?'},"
                     f" confianza {detection.confidence:.0%}) — selecciona un juego Ren'Py.",
                text_color=ACCENT_ERROR,
            )
            logger.error(
                f"'{path.name}' no es un juego Ren'Py "
                f"(detectado: {detection.engine.value if detection.engine else 'desconocido'}, "
                f"confianza: {detection.confidence:.0%})"
            )
            return

        self._project_path = path
        self._path_var.set(str(path))
        ver = detection.version or ""
        self._info_label.configure(
            text=f"  {path.name}  ·  Ren'Py {ver}" if ver else f"  {path.name}  ·  Ren'Py",
            text_color=ACCENT_SUCCESS,
        )
        self._propagate_project(path, detection)

    def _propagate_project(self, path: Path, detection):
        self._translation_tab.set_project(path, detection)
        self._tools_tab.set_project(path)
        self._saves_tab.set_project(path)
