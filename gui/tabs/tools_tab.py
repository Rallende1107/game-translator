import tkinter as tk
import tkinter.ttk as ttk
from pathlib import Path
import customtkinter as ctk

from gui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_TERTIARY, ACCENT, ACCENT_SUCCESS, ACCENT_WARNING,
    TEXT_PRIMARY, TEXT_SECONDARY, BORDER, FONT_UI, FONT_UI_SMALL, FONT_UI_BOLD, PAD_M, PAD_S, PAD_L,
)
from core.config import config
from core.logger import logger
from core.i18n import t


class ToolsTab(ctk.CTkFrame):
    """Configuración global: API keys, glosario, caché, backups."""

    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", BG_PRIMARY)
        super().__init__(master, **kwargs)
        self._build_ui()

    def _build_ui(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color=BG_PRIMARY)
        scroll.pack(fill="both", expand=True)

        # Idioma de la interfaz
        self._add_language_section(scroll)

        # API Keys
        self._add_api_section(scroll)

        # Glosario
        self._add_glossary_section(scroll)

        # Translation settings
        self._add_settings_section(scroll)

        # Cache
        self._add_cache_section(scroll)

    def _section(self, parent, title: str) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color=BG_SECONDARY, corner_radius=6)
        frame.pack(fill="x", padx=PAD_L, pady=(0, PAD_M))
        ctk.CTkLabel(frame, text=title, font=("Segoe UI", 11, "bold"),
                     text_color=ACCENT).pack(anchor="w", padx=PAD_M, pady=(PAD_M, PAD_S))
        return frame

    def _add_language_section(self, parent):
        from core.i18n import available_locales, current_lang
        frame = self._section(parent, t("label.ui_language").upper())

        row = ctk.CTkFrame(frame, fg_color="transparent")
        row.pack(fill="x", padx=PAD_M, pady=(0, PAD_M))

        ctk.CTkLabel(row, text=t("label.ui_language"), font=FONT_UI_SMALL,
                     text_color=TEXT_SECONDARY, width=180, anchor="w").pack(side="left")

        _locale_names = {"es": "Español", "en": "English"}
        locales = available_locales()
        options = [_locale_names.get(lc, lc) for lc in locales]
        cur = _locale_names.get(current_lang(), current_lang())

        self._lang_var = tk.StringVar(value=cur)
        ctk.CTkComboBox(
            row, variable=self._lang_var, values=options,
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            button_color=BG_TERTIARY, dropdown_fg_color=BG_TERTIARY,
            width=160, height=28,
        ).pack(side="left", padx=PAD_S)

        def _apply_lang():
            display = self._lang_var.get()
            code = {v: k for k, v in _locale_names.items()}.get(display, display)
            config.set("ui_language", code)
            logger.success(f"Idioma de UI guardado: '{code}' — reinicia la app para aplicar.")

        ctk.CTkButton(row, text=t("btn.save"), width=80, height=28, font=FONT_UI_SMALL,
                      fg_color=ACCENT, text_color="#1E1E2E",
                      command=_apply_lang).pack(side="left")

        ctk.CTkLabel(frame, text="El cambio de idioma se aplica al reiniciar la aplicación.",
                     font=FONT_UI_SMALL, text_color=TEXT_SECONDARY).pack(anchor="w", padx=PAD_M, pady=(0, PAD_M))

    def _add_api_section(self, parent):
        frame = self._section(parent, t("section.api_keys"))
        ctk.CTkLabel(frame, text="Las claves se guardan localmente en ~/.game_translator/config.json",
                     font=FONT_UI_SMALL, text_color=TEXT_SECONDARY).pack(anchor="w", padx=PAD_M)

        fields = [
            ("deepl", "DeepL API Key", "api_keys.deepl"),
            ("openai", "OpenAI API Key", "api_keys.openai"),
        ]
        self._api_vars = {}
        for key, label, cfg_path in fields:
            row = ctk.CTkFrame(frame, fg_color="transparent")
            row.pack(fill="x", padx=PAD_M, pady=3)
            ctk.CTkLabel(row, text=f"{label}:", font=FONT_UI_SMALL,
                         text_color=TEXT_SECONDARY, width=140, anchor="w").pack(side="left")
            var = tk.StringVar(value=config.get(cfg_path, ""))
            entry = ctk.CTkEntry(row, textvariable=var, show="*", font=FONT_UI_SMALL,
                                 fg_color=BG_TERTIARY, border_color=BORDER, height=28)
            entry.pack(side="left", fill="x", expand=True, padx=(PAD_S, PAD_S))
            ctk.CTkButton(row, text=t("btn.save"), width=70, height=28, font=FONT_UI_SMALL,
                          fg_color=ACCENT, text_color="#1E1E2E",
                          command=lambda p=cfg_path, v=var: self._save_key(p, v)).pack(side="left")
            ctk.CTkButton(row, text="👁", width=32, height=28, font=FONT_UI_SMALL,
                          fg_color=BG_TERTIARY,
                          command=lambda e=entry: self._toggle_show(e)).pack(side="left", padx=(PAD_S, 0))
            self._api_vars[key] = var

        ctk.CTkLabel(frame, text="", height=4).pack()

    def _save_key(self, cfg_path: str, var: tk.StringVar):
        config.set(cfg_path, var.get().strip())
        logger.success(f"API key guardada: {cfg_path}")

    def _toggle_show(self, entry: ctk.CTkEntry):
        current = entry.cget("show")
        entry.configure(show="" if current == "*" else "*")

    def _add_glossary_section(self, parent):
        frame = self._section(parent, t("section.glossary"))
        ctk.CTkLabel(frame,
                     text="Términos en el glosario nunca serán modificados por el traductor.",
                     font=FONT_UI_SMALL, text_color=TEXT_SECONDARY).pack(anchor="w", padx=PAD_M)

        # Add term row
        add_row = ctk.CTkFrame(frame, fg_color="transparent")
        add_row.pack(fill="x", padx=PAD_M, pady=PAD_S)

        self._glos_orig = ctk.CTkEntry(add_row, placeholder_text="Original",
                                        font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
                                        height=28, width=180)
        self._glos_orig.pack(side="left", padx=(0, PAD_S))
        self._glos_trans = ctk.CTkEntry(add_row, placeholder_text="Traducción",
                                         font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
                                         height=28, width=180)
        self._glos_trans.pack(side="left", padx=(0, PAD_S))
        ctk.CTkButton(add_row, text=t("btn.add"), height=28, font=FONT_UI_SMALL,
                      fg_color=ACCENT_SUCCESS, text_color="#1E1E2E",
                      command=self._add_glossary_term).pack(side="left")

        # Excluded names
        ctk.CTkLabel(frame, text="Nombres excluidos (no se traducen):",
                     font=FONT_UI_SMALL, text_color=TEXT_SECONDARY).pack(anchor="w", padx=PAD_M, pady=(PAD_S, 2))

        excl_row = ctk.CTkFrame(frame, fg_color="transparent")
        excl_row.pack(fill="x", padx=PAD_M, pady=(2, PAD_M))
        self._excl_entry = ctk.CTkEntry(excl_row, placeholder_text="Nombre propio...",
                                         font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
                                         height=28, width=200)
        self._excl_entry.pack(side="left", padx=(0, PAD_S))
        ctk.CTkButton(excl_row, text="Agregar exclusión", height=28, font=FONT_UI_SMALL,
                      fg_color=BG_TERTIARY, command=self._add_excluded).pack(side="left")

    def _add_glossary_term(self):
        from utils.glossary import GlossaryManager
        orig = self._glos_orig.get().strip()
        trans = self._glos_trans.get().strip()
        if orig and trans:
            GlossaryManager().add_term(orig, trans)
            logger.success(f"Glosario: '{orig}' → '{trans}'")
            self._glos_orig.delete(0, "end")
            self._glos_trans.delete(0, "end")

    def _add_excluded(self):
        name = self._excl_entry.get().strip()
        if name:
            excluded = config.get("excluded_names", [])
            if name not in excluded:
                excluded.append(name)
                config.set("excluded_names", excluded)
                logger.success(f"Nombre excluido: '{name}'")
            self._excl_entry.delete(0, "end")

    def _add_settings_section(self, parent):
        frame = self._section(parent, t("section.translation_settings"))

        fields = [
            ("Tamaño de batch:", "translation.batch_size", 30),
            ("Delay entre peticiones (seg):", "translation.delay_between_requests", 0.3),
            ("Máximo reintentos:", "translation.max_retries", 3),
        ]
        for label, cfg_path, default in fields:
            row = ctk.CTkFrame(frame, fg_color="transparent")
            row.pack(fill="x", padx=PAD_M, pady=2)
            ctk.CTkLabel(row, text=label, font=FONT_UI_SMALL,
                         text_color=TEXT_SECONDARY, width=220, anchor="w").pack(side="left")
            var = tk.StringVar(value=str(config.get(cfg_path, default)))
            entry = ctk.CTkEntry(row, textvariable=var, font=FONT_UI_SMALL,
                                  fg_color=BG_TERTIARY, border_color=BORDER, height=28, width=80)
            entry.pack(side="left", padx=PAD_S)
            ctk.CTkButton(row, text="✓", width=32, height=28, font=FONT_UI_SMALL,
                          fg_color=ACCENT, text_color="#1E1E2E",
                          command=lambda p=cfg_path, v=var: self._save_setting(p, v)).pack(side="left")

        ctk.CTkLabel(frame, text="", height=4).pack()

    def _save_setting(self, cfg_path: str, var: tk.StringVar):
        try:
            val = var.get().strip()
            if "." in val:
                config.set(cfg_path, float(val))
            else:
                config.set(cfg_path, int(val))
            logger.success(f"Configuración guardada: {cfg_path} = {val}")
        except ValueError:
            logger.error(f"Valor inválido: {var.get()}")

    def _add_cache_section(self, parent):
        frame = self._section(parent, t("section.cache"))
        ctk.CTkLabel(frame,
                     text="El caché evita re-traducir strings ya procesados. Se guarda en ~/.game_translator/cache/",
                     font=FONT_UI_SMALL, text_color=TEXT_SECONDARY).pack(anchor="w", padx=PAD_M)

        btn_row = ctk.CTkFrame(frame, fg_color="transparent")
        btn_row.pack(padx=PAD_M, pady=PAD_M, anchor="w")

        ctk.CTkButton(btn_row, text=t("btn.clear_cache"), height=28, font=FONT_UI_SMALL,
                      fg_color=ACCENT_WARNING, text_color="#1E1E2E",
                      command=self._clear_cache).pack(side="left", padx=(0, PAD_S))

        ctk.CTkButton(btn_row, text=t("btn.cache_stats"), height=28, font=FONT_UI_SMALL,
                      fg_color=BG_TERTIARY, command=self._cache_stats).pack(side="left")

    def _clear_cache(self):
        from pathlib import Path
        cache_dir = Path.home() / ".game_translator" / "cache"
        if cache_dir.exists():
            import shutil
            shutil.rmtree(cache_dir)
            logger.success("Caché eliminado.")
        else:
            logger.info("No hay caché activo.")

    def _cache_stats(self):
        from pathlib import Path
        cache_dir = Path.home() / ".game_translator" / "cache"
        if not cache_dir.exists():
            logger.info("No hay caché activo.")
            return
        total = 0
        for f in cache_dir.glob("*.json"):
            import json
            try:
                data = json.loads(f.read_text())
                count = len(data)
                total += count
                logger.info(f"  {f.stem}: {count} entradas")
            except Exception:
                pass
        logger.info(f"Total en caché: {total} traducciones")
