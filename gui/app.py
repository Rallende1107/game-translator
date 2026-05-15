"""
Main application window.
"""
import sys
import tkinter as tk
import customtkinter as ctk

from gui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_TERTIARY, ACCENT, ACCENT_SUCCESS, ACCENT_HOVER,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_DISABLED,
    FONT_UI, FONT_UI_SMALL, FONT_UI_BOLD, FONT_TITLE,
    PAD_M, PAD_S, STATUS_BAR_HEIGHT,
)
from gui.tabs.renpy_tab import RenpyTab
from gui.tabs.rpgmaker_tab import RPGMakerTab
from gui.tabs.unity_tab import UnityTab
from gui.tabs.web_tab import WebTab
from gui.tabs.tools_tab import ToolsTab
from gui.components.log_panel import LogPanel
from core.config import config
from core.logger import logger
from core.temp_manager import temp_manager
from core.i18n import t

APP_TITLE = "Game Translator"
APP_VERSION = "1.0.0"
MIN_WIDTH = 1200
MIN_HEIGHT = 740


class GameTranslatorApp:
    def __init__(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self._root = ctk.CTk()
        self._root.title(f"{APP_TITLE}  v{APP_VERSION}")
        self._root.geometry("1400x820")
        self._root.minsize(MIN_WIDTH, MIN_HEIGHT)
        self._root.configure(fg_color=BG_PRIMARY)

        self._set_icon()
        self._build_ui()
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)

        logger.info(f"{APP_TITLE} v{APP_VERSION} iniciado.")
        logger.info("Motor Ren'Py listo. Fases 2+ (RPG Maker, Unity, HTML) en desarrollo.")

    def _set_icon(self):
        try:
            self._root.iconbitmap("assets/icon.ico")
        except Exception:
            pass

    def _build_ui(self):
        # Title bar
        self._build_titlebar()

        # Main tabs
        self._build_tabs()

        # Status bar
        self._build_statusbar()

    def _build_titlebar(self):
        bar = ctk.CTkFrame(self._root, fg_color=BG_SECONDARY, corner_radius=0, height=48)
        bar.pack(fill="x", side="top")
        bar.pack_propagate(False)

        ctk.CTkLabel(
            bar, text=f"  {APP_TITLE}",
            font=FONT_TITLE, text_color=ACCENT,
        ).pack(side="left", padx=PAD_M)

        ctk.CTkLabel(
            bar, text=f"v{APP_VERSION}",
            font=FONT_UI_SMALL, text_color=TEXT_DISABLED,
        ).pack(side="left")

        # Right side: quick links
        right = ctk.CTkFrame(bar, fg_color="transparent")
        right.pack(side="right", padx=PAD_M)

        ctk.CTkLabel(right, text="●  Ren'Py", font=FONT_UI_SMALL,
                     text_color=ACCENT_SUCCESS).pack(side="left", padx=PAD_S)
        ctk.CTkLabel(right, text="○  RPG Maker", font=FONT_UI_SMALL,
                     text_color=TEXT_DISABLED).pack(side="left", padx=PAD_S)
        ctk.CTkLabel(right, text="○  Unity", font=FONT_UI_SMALL,
                     text_color=TEXT_DISABLED).pack(side="left", padx=PAD_S)
        ctk.CTkLabel(right, text="○  HTML", font=FONT_UI_SMALL,
                     text_color=TEXT_DISABLED).pack(side="left", padx=PAD_S)

    def _build_tabs(self):
        self._tabs = ctk.CTkTabview(
            self._root,
            fg_color=BG_PRIMARY,
            segmented_button_fg_color=BG_SECONDARY,
            segmented_button_selected_color=ACCENT,
            segmented_button_selected_hover_color=ACCENT_HOVER,
            segmented_button_unselected_color=BG_SECONDARY,
            segmented_button_unselected_hover_color=BG_TERTIARY,
            text_color=TEXT_PRIMARY,
            anchor="nw",
        )
        self._tabs.pack(fill="both", expand=True, padx=0, pady=0)

        _T = [t("tab.renpy"), t("tab.rpgm"), t("tab.unity"), t("tab.html"),
              t("tab.config"), t("tab.log")]
        for name in _T:
            self._tabs.add(name)

        RenpyTab(self._tabs.tab(t("tab.renpy"))).pack(fill="both", expand=True)
        RPGMakerTab(self._tabs.tab(t("tab.rpgm"))).pack(fill="both", expand=True)
        UnityTab(self._tabs.tab(t("tab.unity"))).pack(fill="both", expand=True)
        WebTab(self._tabs.tab(t("tab.html"))).pack(fill="both", expand=True)
        ToolsTab(self._tabs.tab(t("tab.config"))).pack(fill="both", expand=True)

        log_tab = self._tabs.tab(t("tab.log"))
        LogPanel(log_tab, max_lines=2000).pack(fill="both", expand=True, padx=8, pady=8)

    def _build_statusbar(self):
        self._statusbar = ctk.CTkFrame(
            self._root, fg_color=BG_SECONDARY, corner_radius=0, height=STATUS_BAR_HEIGHT,
        )
        self._statusbar.pack(fill="x", side="bottom")
        self._statusbar.pack_propagate(False)

        self._status_text = ctk.CTkLabel(
            self._statusbar, text=f"  {t('status.ready')}",
            font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w",
        )
        self._status_text.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            self._statusbar,
            text=f"Python {sys.version_info.major}.{sys.version_info.minor}  |  {APP_TITLE} {APP_VERSION}  ",
            font=FONT_UI_SMALL, text_color=TEXT_DISABLED,
        ).pack(side="right")

        logger.subscribe(self._on_log_status)

    def _on_log_status(self, entry):
        def update():
            self._status_text.configure(text=f"  {entry.message[:80]}")
        self._root.after(0, update)

    def _on_close(self):
        keep = config.get("temp.keep_decompiled", False)
        auto_clean = config.get("temp.auto_clean", True)
        if auto_clean:
            try:
                temp_manager.cleanup(keep_decompiled=keep)
            except Exception:
                pass
        config.save()
        self._root.destroy()

    def run(self):
        self._root.mainloop()
