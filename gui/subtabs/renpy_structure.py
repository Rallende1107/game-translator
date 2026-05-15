import tkinter.ttk as ttk
from pathlib import Path
import customtkinter as ctk

from gui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_TERTIARY, ACCENT, ACCENT_SUCCESS,
    TEXT_PRIMARY, TEXT_SECONDARY, BORDER, FONT_UI_SMALL, PAD_M, PAD_S, PAD_L,
)
from core.logger import logger
from utils.file_utils import format_size, get_folder_size


class RenpyStructureTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", BG_PRIMARY)
        super().__init__(master, **kwargs)
        self._project_path: Path | None = None
        self._build_ui()

    def set_project(self, path: Path):
        self._project_path = path
        self._load_structure(path)

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text="ESTRUCTURA DEL JUEGO", font=("Segoe UI", 12, "bold"),
                     text_color=ACCENT).pack(anchor="w", padx=PAD_L, pady=PAD_M)

        # Stats bar
        self._stats_bar = ctk.CTkFrame(header, fg_color="transparent")
        self._stats_bar.pack(fill="x", padx=PAD_L, pady=(0, PAD_M))
        self._stat_widgets = {}
        for key in ["rpy", "rpyc", "rpa", "images", "audio", "size"]:
            frame = ctk.CTkFrame(self._stats_bar, fg_color=BG_TERTIARY, corner_radius=4)
            frame.pack(side="left", padx=(0, PAD_S))
            lbl = ctk.CTkLabel(frame, text="—", font=("Segoe UI", 11, "bold"),
                               text_color=ACCENT, padx=8, pady=2)
            lbl.pack()
            desc = ctk.CTkLabel(frame, text=key, font=("Segoe UI", 8),
                                text_color=TEXT_SECONDARY, padx=8)
            desc.pack()
            self._stat_widgets[key] = lbl

        # Tree
        tree_frame = ctk.CTkFrame(self, fg_color=BG_TERTIARY, corner_radius=6)
        tree_frame.pack(fill="both", expand=True, padx=PAD_L, pady=PAD_L)

        style = ttk.Style()
        style.configure("Struct.Treeview",
            background=BG_TERTIARY, foreground=TEXT_PRIMARY,
            fieldbackground=BG_TERTIARY, borderwidth=0,
            font=("Consolas", 10), rowheight=22,
        )
        style.map("Struct.Treeview", background=[("selected", "#45475A")])

        cols = ("size", "type")
        self._tree = ttk.Treeview(tree_frame, columns=cols, show="tree headings", style="Struct.Treeview")
        self._tree.heading("#0", text="Nombre")
        self._tree.heading("size", text="Tamaño")
        self._tree.heading("type", text="Tipo")
        self._tree.column("#0", width=350)
        self._tree.column("size", width=80)
        self._tree.column("type", width=100)
        self._tree.pack(fill="both", expand=True, padx=PAD_M, pady=PAD_M)

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._tree.yview)
        vsb.place(relx=1, rely=0, relheight=1, anchor="ne")
        self._tree.configure(yscrollcommand=vsb.set)

        # Tag colors
        self._tree.tag_configure("rpy", foreground=ACCENT_SUCCESS)
        self._tree.tag_configure("rpa", foreground="#CBA6F7")
        self._tree.tag_configure("media", foreground="#89DCEB")
        self._tree.tag_configure("tl", foreground=ACCENT)

    def _load_structure(self, path: Path):
        self._tree.delete(*self._tree.get_children())
        root = self._tree.insert("", "end", text=f"📁 {path.name}", open=True,
                                 values=(format_size(get_folder_size(path)), "carpeta"))
        self._populate(path, root, 0)
        self._update_stats(path)

    def _populate(self, folder: Path, parent: str, depth: int):
        if depth > 5:
            return
        try:
            entries = sorted(folder.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        except PermissionError:
            return

        for entry in entries:
            if entry.name.startswith(".") or entry.name == "__TranslatorTemp__":
                continue

            if entry.is_dir():
                icon = "📁"
                size = ""
                ftype = "carpeta"
                tag = "tl" if entry.name == "tl" else ""
            else:
                ext = entry.suffix.lower()
                icon = {"rpy": "📄", ".rpyc": "🔒", ".rpa": "📦",
                        ".png": "🖼", ".jpg": "🖼", ".ogg": "🎵", ".mp4": "🎬"}.get(ext, "📄")
                try:
                    size = format_size(entry.stat().st_size)
                except Exception:
                    size = ""
                ftype = ext.lstrip(".")
                tag = {".rpy": "rpy", ".rpyc": "rpy", ".rpa": "rpa"}.get(ext, "")
                if ext in {".png", ".jpg", ".ogg", ".mp4", ".webm"}:
                    tag = "media"

            node = self._tree.insert(
                parent, "end",
                text=f"{icon} {entry.name}",
                values=(size, ftype),
                open=depth < 1,
                tags=(tag,) if tag else (),
            )
            if entry.is_dir():
                self._populate(entry, node, depth + 1)

    def _update_stats(self, path: Path):
        counts = {
            "rpy":    len(list(path.rglob("*.rpy"))),
            "rpyc":   len(list(path.rglob("*.rpyc"))),
            "rpa":    len(list(path.rglob("*.rpa"))),
            "images": len(list(path.rglob("*.png"))) + len(list(path.rglob("*.jpg"))),
            "audio":  len(list(path.rglob("*.ogg"))) + len(list(path.rglob("*.mp3"))),
            "size":   format_size(get_folder_size(path)),
        }
        for key, val in counts.items():
            self._stat_widgets[key].configure(text=str(val))
