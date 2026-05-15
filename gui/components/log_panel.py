import tkinter as tk
import customtkinter as ctk
from gui.theme import (
    BG_SECONDARY, BG_TERTIARY, BORDER, TEXT_SECONDARY,
    LOG_INFO, LOG_SUCCESS, LOG_WARNING, LOG_ERROR, LOG_DEBUG,
    FONT_MONO_SMALL, FONT_UI_SMALL, PAD_S, PAD_M,
)
from core.logger import AppLogger, LogEntry, LogLevel, logger


class LogPanel(ctk.CTkFrame):
    """Real-time scrollable log panel with color-coded entries."""

    def __init__(self, master, max_lines: int = 1000, **kwargs):
        kwargs.setdefault("fg_color", BG_SECONDARY)
        kwargs.setdefault("corner_radius", 6)
        super().__init__(master, **kwargs)
        self._max_lines = max_lines
        self._line_count = 0
        self._build_ui()
        logger.subscribe(self._on_log_entry)
        logger.subscribe_clear(self._on_clear)

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=PAD_M, pady=(PAD_M, 0))

        ctk.CTkLabel(
            header, text="CONSOLA", font=("Segoe UI", 9, "bold"),
            text_color=TEXT_SECONDARY,
        ).pack(side="left")

        ctk.CTkButton(
            header, text="Limpiar", width=60, height=20,
            font=("Segoe UI", 9), fg_color=BG_TERTIARY,
            hover_color=BORDER, text_color=TEXT_SECONDARY,
            command=self.clear,
        ).pack(side="right")

        self._text = tk.Text(
            self,
            bg=BG_SECONDARY,
            fg=LOG_INFO,
            font=FONT_MONO_SMALL,
            wrap="word",
            state="disabled",
            relief="flat",
            bd=0,
            selectbackground="#45475A",
            insertbackground=LOG_INFO,
            padx=PAD_M,
            pady=PAD_S,
        )
        self._text.pack(fill="both", expand=True, padx=PAD_M, pady=(PAD_S, PAD_M))

        scrollbar = ctk.CTkScrollbar(self, command=self._text.yview)
        scrollbar.place(relx=1, rely=0, relheight=1, anchor="ne")
        self._text.configure(yscrollcommand=scrollbar.set)

        # Configure color tags
        self._text.tag_configure("INFO", foreground=LOG_INFO)
        self._text.tag_configure("SUCCESS", foreground=LOG_SUCCESS)
        self._text.tag_configure("WARNING", foreground=LOG_WARNING)
        self._text.tag_configure("ERROR", foreground=LOG_ERROR)
        self._text.tag_configure("DEBUG", foreground=LOG_DEBUG)
        self._text.tag_configure("timestamp", foreground="#585B70")

    def _on_log_entry(self, entry: LogEntry):
        self.after(0, self._append_entry, entry)

    def _append_entry(self, entry: LogEntry):
        self._text.configure(state="normal")

        if self._line_count >= self._max_lines:
            self._text.delete("1.0", "50.0")
            self._line_count -= 50

        self._text.insert("end", f"[{entry.timestamp}] ", "timestamp")
        self._text.insert("end", f"{entry.message}\n", entry.level.value)
        self._line_count += 1

        self._text.configure(state="disabled")
        self._text.see("end")

    def clear(self):
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")
        self._line_count = 0

    def replay_history(self):
        for entry in logger.get_history():
            self._append_entry(entry)

    def destroy(self):
        logger.unsubscribe(self._on_log_entry)
        logger.unsubscribe_clear(self._on_clear)
        super().destroy()

    def _on_clear(self):
        self.after(0, self.clear)
