import customtkinter as ctk
from gui.theme import (
    BG_TERTIARY, BG_SECONDARY, ACCENT, ACCENT_SUCCESS,
    TEXT_PRIMARY, TEXT_SECONDARY, FONT_UI, FONT_UI_SMALL, PAD_M, PAD_S,
)


class ProgressPanel(ctk.CTkFrame):
    """Shows extraction + translation progress bars with labels."""

    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", BG_SECONDARY)
        kwargs.setdefault("corner_radius", 6)
        super().__init__(master, **kwargs)
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self, text="PROGRESO", font=("Segoe UI", 9, "bold"),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=PAD_M, pady=(PAD_M, PAD_S))

        # Extraction
        row1 = ctk.CTkFrame(self, fg_color="transparent")
        row1.pack(fill="x", padx=PAD_M, pady=2)
        ctk.CTkLabel(row1, text="Extracción:", font=FONT_UI_SMALL,
                     text_color=TEXT_SECONDARY, width=90, anchor="w").pack(side="left")
        self._extract_bar = ctk.CTkProgressBar(row1, height=10, progress_color=ACCENT)
        self._extract_bar.pack(side="left", fill="x", expand=True, padx=(PAD_S, PAD_S))
        self._extract_label = ctk.CTkLabel(row1, text="0%", font=FONT_UI_SMALL,
                                           text_color=TEXT_SECONDARY, width=40)
        self._extract_label.pack(side="left")
        self._extract_bar.set(0)

        # Translation
        row2 = ctk.CTkFrame(self, fg_color="transparent")
        row2.pack(fill="x", padx=PAD_M, pady=(2, PAD_M))
        ctk.CTkLabel(row2, text="Traducción:", font=FONT_UI_SMALL,
                     text_color=TEXT_SECONDARY, width=90, anchor="w").pack(side="left")
        self._trans_bar = ctk.CTkProgressBar(row2, height=10, progress_color=ACCENT_SUCCESS)
        self._trans_bar.pack(side="left", fill="x", expand=True, padx=(PAD_S, PAD_S))
        self._trans_label = ctk.CTkLabel(row2, text="0%", font=FONT_UI_SMALL,
                                         text_color=TEXT_SECONDARY, width=40)
        self._trans_label.pack(side="left")
        self._trans_bar.set(0)

        # Status text
        self._status_label = ctk.CTkLabel(
            self, text="Listo.", font=FONT_UI_SMALL,
            text_color=TEXT_SECONDARY, anchor="w",
        )
        self._status_label.pack(fill="x", padx=PAD_M, pady=(0, PAD_M))

    def set_extraction(self, value: float, label: str = ""):
        self.after(0, self._set_extraction_safe, value, label)

    def _set_extraction_safe(self, value: float, label: str):
        self._extract_bar.set(min(max(value, 0), 1))
        self._extract_label.configure(text=f"{int(value * 100)}%")
        if label:
            self._status_label.configure(text=label)

    def set_translation(self, value: float, label: str = ""):
        self.after(0, self._set_translation_safe, value, label)

    def _set_translation_safe(self, value: float, label: str):
        self._trans_bar.set(min(max(value, 0), 1))
        self._trans_label.configure(text=f"{int(value * 100)}%")
        if label:
            self._status_label.configure(text=label)

    def set_status(self, text: str):
        self.after(0, self._status_label.configure, {"text": text})

    def reset(self):
        self.after(0, self._reset_safe)

    def _reset_safe(self):
        self._extract_bar.set(0)
        self._trans_bar.set(0)
        self._extract_label.configure(text="0%")
        self._trans_label.configure(text="0%")
        self._status_label.configure(text="Listo.")
