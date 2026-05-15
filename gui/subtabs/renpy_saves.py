"""
Ren'Py save file browser and viewer.

Auto-discovery order:
  1. <game>/game/saves/          — portable install
  2. options.rpy  config.save_directory  →  %APPDATA%/RenPy/<dir>/
  3. %APPDATA%/RenPy/<game_name>*/       — fuzzy match fallback

Excludes: persistent, *.bak
"""
import json
import pickle
import re
import threading
import zlib
from datetime import datetime
from pathlib import Path
import tkinter as tk
import tkinter.ttk as ttk
import customtkinter as ctk

from gui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_TERTIARY, ACCENT, ACCENT_SUCCESS,
    ACCENT_WARNING, ACCENT_ERROR, TEXT_PRIMARY, TEXT_SECONDARY, BORDER,
    FONT_UI_SMALL, FONT_UI_BOLD, PAD_M, PAD_S, PAD_L,
)
from core.logger import logger


# ─────────────────────────────────────────────────────────────────────────────
# Save discovery
# ─────────────────────────────────────────────────────────────────────────────

def _read_save_dir_from_options(game_path: Path) -> str | None:
    for name in ("options.rpy", "options.rpyc"):
        f = game_path / "game" / name
        if f.exists():
            try:
                text = f.read_text(encoding="utf-8", errors="ignore")
                m = re.search(r'config\.save_directory\s*=\s*["\']([^"\']+)["\']', text)
                if m:
                    return m.group(1)
            except Exception:
                pass
    return None


def find_save_dir(game_path: Path) -> Path | None:
    # 1. Portable: game/saves/
    portable = game_path / "game" / "saves"
    if portable.is_dir() and _has_saves(portable):
        return portable

    # 2. options.rpy → AppData
    renpy_appdata = Path.home() / "AppData" / "Roaming" / "RenPy"
    save_dir_name = _read_save_dir_from_options(game_path)
    if save_dir_name:
        candidate = renpy_appdata / save_dir_name
        if candidate.is_dir():
            return candidate

    # 3. Fuzzy match in AppData: folder starts with game name
    if renpy_appdata.is_dir():
        name_lower = game_path.name.lower().replace(" ", "").replace("-", "")
        for d in renpy_appdata.iterdir():
            if d.is_dir():
                d_lower = d.name.lower().replace(" ", "").replace("-", "")
                if d_lower.startswith(name_lower[:6]) and _has_saves(d):
                    return d

    return None


def _has_saves(d: Path) -> bool:
    return any(f.suffix == ".save" for f in d.iterdir() if f.is_file())


def list_saves(save_dir: Path) -> list[Path]:
    files = [
        f for f in save_dir.iterdir()
        if f.is_file() and f.suffix == ".save" and f.stem != "persistent"
    ]
    return sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)


# ─────────────────────────────────────────────────────────────────────────────
# Save reader
# ─────────────────────────────────────────────────────────────────────────────

def _read_save(path: Path) -> tuple[dict, dict]:
    """
    Returns (metadata, variables).
    Handles both modern (JSON header) and old (raw pickle) formats.
    Variables dict may be partial — we read what we can without Ren'Py runtime.
    """
    with open(path, "rb") as f:
        raw = f.read()

    metadata: dict = {}
    variables: dict = {}

    # Modern format: first line is JSON metadata
    binary = raw
    try:
        nl = raw.index(b"\n")
        first_line = raw[:nl].decode("utf-8", errors="replace").strip()
        if first_line.startswith("{"):
            metadata = json.loads(first_line)
            binary = raw[nl + 1:]
    except (ValueError, json.JSONDecodeError):
        pass

    # Binary section: zlib-compressed pickle
    for attempt in (binary, raw):
        try:
            decompressed = zlib.decompress(attempt)
            obj = _safe_unpickle(decompressed)
            if obj is not None:
                variables = _extract_vars(obj)
                break
        except Exception:
            pass
        try:
            obj = _safe_unpickle(attempt)
            if obj is not None:
                variables = _extract_vars(obj)
                break
        except Exception:
            pass

    return metadata, variables


def _safe_unpickle(data: bytes):
    """Unpickle with a permissive loader that skips unknown classes."""
    class _Loader(pickle.Unpickler):
        def find_class(self, module, name):
            try:
                return super().find_class(module, name)
            except (AttributeError, ModuleNotFoundError):
                # Return a dummy placeholder for Ren'Py-specific types
                return type(name, (), {"__reduce__": lambda s: (type(s), ())})

    import io
    try:
        return _Loader(io.BytesIO(data)).load()
    except Exception:
        return None


def _extract_vars(obj) -> dict:
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "__dict__"):
        return obj.__dict__
    if isinstance(obj, (list, tuple)) and obj:
        # Some formats wrap state as (extra_info, log, vars_dict)
        for item in obj:
            if isinstance(item, dict):
                return item
    return {}


def _fmt_mtime(path: Path) -> str:
    try:
        ts = path.stat().st_mtime
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d  %H:%M")
    except Exception:
        return ""


# ─────────────────────────────────────────────────────────────────────────────
# Tab
# ─────────────────────────────────────────────────────────────────────────────

class RenpySavesTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", BG_PRIMARY)
        super().__init__(master, **kwargs)
        self._project_path: Path | None = None
        self._save_dir: Path | None = None
        self._build_ui()

    def set_project(self, path: Path):
        self._project_path = path
        threading.Thread(target=self._do_find_saves, daemon=True).start()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Header with save dir info
        header = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=0)
        header.pack(fill="x")

        hrow = ctk.CTkFrame(header, fg_color="transparent")
        hrow.pack(fill="x", padx=PAD_L, pady=PAD_M)
        ctk.CTkLabel(hrow, text="EDITOR DE SAVES", font=FONT_UI_BOLD,
                     text_color=ACCENT).pack(side="left")
        ctk.CTkButton(hrow, text="↻ Refrescar", width=100, height=26, font=FONT_UI_SMALL,
                      fg_color=BG_TERTIARY, command=self._refresh).pack(side="right")

        self._dir_label = ctk.CTkLabel(
            header, text="Selecciona un juego para buscar saves.",
            font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w",
        )
        self._dir_label.pack(anchor="w", padx=PAD_L, pady=(0, PAD_M))

        # Body: left list + right detail
        body = ctk.CTkFrame(self, fg_color=BG_PRIMARY)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=0, minsize=220)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # ── Left: save list ────────────────────────────────────────────────
        left = ctk.CTkFrame(body, fg_color=BG_SECONDARY, corner_radius=0)
        left.grid(row=0, column=0, sticky="nsew")

        ctk.CTkLabel(left, text="SAVES", font=("Segoe UI", 9, "bold"),
                     text_color=TEXT_SECONDARY).pack(anchor="w", padx=PAD_M, pady=(PAD_M, PAD_S))

        style = ttk.Style()
        style.configure("Saves.Treeview",
            background=BG_SECONDARY, foreground=TEXT_PRIMARY,
            fieldbackground=BG_SECONDARY, borderwidth=0,
            font=("Consolas", 10), rowheight=24,
        )
        style.map("Saves.Treeview", background=[("selected", "#45475A")])

        self._save_list = ttk.Treeview(
            left, columns=("name", "date"), show="headings",
            style="Saves.Treeview", selectmode="browse",
        )
        self._save_list.heading("name", text="Archivo")
        self._save_list.heading("date", text="Fecha")
        self._save_list.column("name", width=110)
        self._save_list.column("date", width=110)
        self._save_list.pack(fill="both", expand=True, padx=PAD_S, pady=(0, PAD_M))
        self._save_list.bind("<<TreeviewSelect>>", self._on_select)

        # ── Right: detail ──────────────────────────────────────────────────
        right = ctk.CTkFrame(body, fg_color=BG_PRIMARY)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)

        # Metadata card
        self._meta_card = ctk.CTkFrame(right, fg_color=BG_SECONDARY, corner_radius=8)
        self._meta_card.grid(row=0, column=0, sticky="ew", padx=PAD_M, pady=(PAD_M, PAD_S))

        self._meta_slot  = ctk.CTkLabel(self._meta_card, text="", font=FONT_UI_BOLD,
                                         text_color=TEXT_PRIMARY, anchor="w")
        self._meta_slot.pack(anchor="w", padx=PAD_L, pady=(PAD_M, 0))
        self._meta_info  = ctk.CTkLabel(self._meta_card, text="", font=FONT_UI_SMALL,
                                         text_color=TEXT_SECONDARY, anchor="w")
        self._meta_info.pack(anchor="w", padx=PAD_L, pady=(PAD_S, PAD_M))

        # Variables table
        var_frame = ctk.CTkFrame(right, fg_color=BG_TERTIARY, corner_radius=6)
        var_frame.grid(row=1, column=0, sticky="nsew", padx=PAD_M, pady=(0, PAD_M))

        ctk.CTkLabel(var_frame, text="VARIABLES", font=("Segoe UI", 9, "bold"),
                     text_color=TEXT_SECONDARY).pack(anchor="w", padx=PAD_M, pady=(PAD_M, PAD_S))

        style2 = ttk.Style()
        style2.configure("Vars.Treeview",
            background=BG_TERTIARY, foreground=TEXT_PRIMARY,
            fieldbackground=BG_TERTIARY, borderwidth=0,
            font=("Consolas", 10), rowheight=22,
        )
        style2.map("Vars.Treeview", background=[("selected", "#45475A")])

        cols = ("key", "value", "type")
        self._vars_table = ttk.Treeview(
            var_frame, columns=cols, show="headings",
            style="Vars.Treeview", selectmode="browse",
        )
        self._vars_table.heading("key",   text="Variable")
        self._vars_table.heading("value", text="Valor")
        self._vars_table.heading("type",  text="Tipo")
        self._vars_table.column("key",   width=180)
        self._vars_table.column("value", width=240)
        self._vars_table.column("type",  width=80, anchor="center")

        vsb = ttk.Scrollbar(var_frame, orient="vertical", command=self._vars_table.yview)
        self._vars_table.configure(yscrollcommand=vsb.set)
        self._vars_table.pack(side="left", fill="both", expand=True,
                              padx=(PAD_M, 0), pady=(0, PAD_M))
        vsb.pack(side="right", fill="y", pady=(0, PAD_M), padx=(0, PAD_S))

        ctk.CTkLabel(
            right,
            text="Los saves de Ren'Py pueden contener tipos internos no completamente legibles.",
            font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w",
        ).grid(row=2, column=0, sticky="w", padx=PAD_M, pady=(0, PAD_M))

    # ── Discovery ─────────────────────────────────────────────────────────────

    def _do_find_saves(self):
        save_dir = find_save_dir(self._project_path)
        self._save_dir = save_dir
        self.after(0, self._populate_list)

    def _refresh(self):
        if self._project_path:
            self._dir_label.configure(text="Buscando…")
            threading.Thread(target=self._do_find_saves, daemon=True).start()

    def _populate_list(self):
        self._save_list.delete(*self._save_list.get_children())
        self._clear_detail()

        if not self._save_dir:
            self._dir_label.configure(
                text="No se encontró carpeta de saves para este juego.",
                text_color=ACCENT_WARNING,
            )
            return

        saves = list_saves(self._save_dir)
        self._dir_label.configure(
            text=f"  {self._save_dir}  ({len(saves)} save(s))",
            text_color=ACCENT_SUCCESS,
        )

        if not saves:
            self._dir_label.configure(
                text=f"  {self._save_dir}  — sin archivos .save",
                text_color=TEXT_SECONDARY,
            )
            return

        for f in saves:
            self._save_list.insert("", "end",
                                   values=(f.stem, _fmt_mtime(f)),
                                   iid=str(f))

    # ── Save loading ──────────────────────────────────────────────────────────

    def _on_select(self, _event=None):
        sel = self._save_list.selection()
        if not sel:
            return
        path = Path(sel[0])
        threading.Thread(target=self._do_load, args=(path,), daemon=True).start()

    def _do_load(self, path: Path):
        try:
            metadata, variables = _read_save(path)
            self.after(0, self._show_detail, path, metadata, variables)
        except Exception as e:
            logger.error(f"Error al leer save: {e}")

    def _show_detail(self, path: Path, metadata: dict, variables: dict):
        # Metadata card
        extra_info = metadata.get("extra_info", "") or ""
        slot_text = f"  {path.stem}"
        info_parts = []
        if extra_info:
            info_parts.append(extra_info)
        info_parts.append(_fmt_mtime(path))
        self._meta_slot.configure(text=slot_text)
        self._meta_info.configure(text="  |  ".join(info_parts))

        # Variables table
        self._vars_table.delete(*self._vars_table.get_children())
        if not variables:
            self._vars_table.insert("", "end",
                                    values=("—", "No se pudieron leer variables", ""))
            return

        # Filter to readable/interesting entries — skip private/internal keys
        skip_prefixes = ("_", "__", "renpy", "config", "persistent")
        shown = 0
        for key, val in sorted(variables.items(), key=lambda x: str(x[0])):
            key_str = str(key)
            if any(key_str.startswith(p) for p in skip_prefixes):
                continue
            val_str = str(val)
            if len(val_str) > 120:
                val_str = val_str[:117] + "…"
            type_name = type(val).__name__
            self._vars_table.insert("", "end",
                                    values=(key_str, val_str, type_name))
            shown += 1

        if shown == 0:
            # Show everything if filtering removed all entries
            for key, val in sorted(variables.items(), key=lambda x: str(x[0])):
                val_str = str(val)[:120]
                self._vars_table.insert("", "end",
                                        values=(str(key), val_str, type(val).__name__))

    def _clear_detail(self):
        self._meta_slot.configure(text="")
        self._meta_info.configure(text="")
        self._vars_table.delete(*self._vars_table.get_children())
