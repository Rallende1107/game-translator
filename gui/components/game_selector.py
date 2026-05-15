import tkinter as tk
import tkinter.filedialog as fd
from pathlib import Path
from typing import Callable
import customtkinter as ctk
from gui.theme import (
    BG_SECONDARY, BG_TERTIARY, ACCENT, ACCENT_SUCCESS, ACCENT_ERROR, ACCENT_WARNING,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_DISABLED, BORDER,
    FONT_UI, FONT_UI_SMALL, FONT_UI_BOLD, PAD_M, PAD_S, PAD_L,
)
from core.models import EngineType, DetectionResult


_ENGINE_COLORS = {
    EngineType.RENPY:    ACCENT_SUCCESS,
    EngineType.RPGMAKER: "#F9E2AF",
    EngineType.UNITY:    "#CBA6F7",
    EngineType.WEB:      ACCENT,
    EngineType.UNKNOWN:  ACCENT_ERROR,
}

_ENGINE_LABELS = {
    EngineType.RENPY:    "Ren'Py",
    EngineType.RPGMAKER: "RPG Maker",
    EngineType.UNITY:    "Unity",
    EngineType.WEB:      "HTML/Web",
    EngineType.UNKNOWN:  "Desconocido",
}


class GameSelectorPanel(ctk.CTkFrame):
    """
    Panel de selección de juego.
    Emite on_game_selected(path, detection_result) cuando cambia el juego.
    """

    def __init__(self, master, on_game_selected: Callable | None = None,
                 allowed_engine: EngineType | None = None, **kwargs):
        kwargs.setdefault("fg_color", BG_SECONDARY)
        kwargs.setdefault("corner_radius", 6)
        super().__init__(master, **kwargs)
        self._callback = on_game_selected
        self._allowed_engine = allowed_engine
        self._path: Path | None = None
        self._detection: DetectionResult | None = None
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self, text="JUEGO", font=("Segoe UI", 9, "bold"),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=PAD_M, pady=(PAD_M, PAD_S))

        # Path row
        path_row = ctk.CTkFrame(self, fg_color="transparent")
        path_row.pack(fill="x", padx=PAD_M, pady=2)
        path_row.columnconfigure(0, weight=1)

        self._path_var = tk.StringVar(value="Ningún juego seleccionado...")
        self._path_entry = ctk.CTkEntry(
            path_row, textvariable=self._path_var,
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY,
            border_color=BORDER, text_color=TEXT_SECONDARY,
            state="readonly", height=32,
        )
        self._path_entry.grid(row=0, column=0, sticky="ew", padx=(0, PAD_S))

        ctk.CTkButton(
            path_row, text="Examinar", width=90, height=32,
            font=FONT_UI_SMALL, fg_color=ACCENT, hover_color=ACCENT_SUCCESS,
            text_color="#1E1E2E", command=self._browse,
        ).grid(row=0, column=1)

        # Detection result
        info_row = ctk.CTkFrame(self, fg_color="transparent")
        info_row.pack(fill="x", padx=PAD_M, pady=(PAD_S, PAD_M))

        self._engine_badge = ctk.CTkLabel(
            info_row, text="Motor: —", font=FONT_UI_SMALL,
            text_color=TEXT_DISABLED, fg_color=BG_TERTIARY,
            corner_radius=4, padx=8, pady=2,
        )
        self._engine_badge.pack(side="left", padx=(0, PAD_S))

        self._confidence_label = ctk.CTkLabel(
            info_row, text="", font=FONT_UI_SMALL, text_color=TEXT_DISABLED,
        )
        self._confidence_label.pack(side="left")

        self._validation_label = ctk.CTkLabel(
            info_row, text="", font=FONT_UI_SMALL, text_color=TEXT_DISABLED, wraplength=400,
        )
        self._validation_label.pack(side="left", padx=PAD_M)

    def _browse(self):
        folder = fd.askdirectory(title="Selecciona la carpeta del juego")
        if not folder:
            return
        self._load_path(Path(folder))

    def _load_path(self, path: Path):
        self._path = path
        self._path_var.set(str(path))

        from engines.detector import detect_engine
        detection = detect_engine(path)
        self._detection = detection

        engine_label = _ENGINE_LABELS.get(detection.engine, "Desconocido")
        engine_color = _ENGINE_COLORS.get(detection.engine, TEXT_DISABLED)

        self._engine_badge.configure(
            text=f"Motor: {engine_label}",
            text_color=engine_color,
        )
        self._confidence_label.configure(
            text=f"{detection.confidence:.0%}",
            text_color=engine_color,
        )

        # Validate against allowed engine
        if self._allowed_engine and detection.engine != self._allowed_engine and detection.engine != EngineType.UNKNOWN:
            msg = f"Juego detectado: {engine_label} — no compatible con esta pestaña"
            self._validation_label.configure(text=msg, text_color=ACCENT_ERROR)
            from core.logger import logger
            logger.error(f"Juego detectado: {engine_label}")
            logger.error(f"El juego seleccionado no pertenece al motor {_ENGINE_LABELS[self._allowed_engine]}")
            return
        else:
            self._validation_label.configure(text="", text_color=TEXT_DISABLED)

        if self._callback:
            self._callback(path, detection)

    def get_path(self) -> Path | None:
        return self._path

    def get_detection(self) -> DetectionResult | None:
        return self._detection

    def set_path(self, path: Path):
        self._load_path(path)
