"""
Subtab 'Traducción' dentro de la pestaña Ren'Py.
Orquesta: detección → extracción → traducción → escritura en un solo flujo.
"""
import threading
import tkinter as tk
from pathlib import Path
import customtkinter as ctk

from gui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_TERTIARY, ACCENT, ACCENT_WARNING, ACCENT_SUCCESS,
    TEXT_PRIMARY, TEXT_SECONDARY,
    BORDER, FONT_UI_SMALL, FONT_UI_BOLD, FONT_UI_LARGE,
    PAD_M, PAD_S, PAD_L,
)
from core.models import LANGUAGES, EngineType, TranslationJob
from core.config import config
from core.logger import logger
from core.i18n import t
from core.text_processor import prepare_renpy, restore_renpy, should_skip
from core.translation_store import TranslationStore
from utils.glossary import GlossaryManager


def _write_language_definer(project_path: Path, lang: str) -> None:
    game_dir = project_path / "game"
    if not game_dir.exists():
        logger.warning("No se encontró carpeta game/ — no se generó set_language.rpy")
        return
    out = game_dir / "set_language.rpy"
    out.write_text(
        f"## Generado por Game Translator\n"
        f"## Activa el idioma '{lang}' si no hay uno seleccionado al inicio\n\n"
        f"init -1 python:\n"
        f"    if config.language is None:\n"
        f'        config.language = "{lang}"\n',
        encoding="utf-8",
    )
    logger.success(f"Definidor de idioma: game/set_language.rpy → '{lang}'")


# (chars/day limit, chars/request limit, note)
_TRANSLATOR_LIMITS: dict[str, tuple[int | None, int | None, str]] = {
    "google":         (None,      None, "Sin límite estricto (uso razonable)"),
    "mymemory":       (50_000,    500,  "~1000 palabras/día sin key · 500 chars/req"),
    "libretranslate": (None,      None, "Depende de la instancia pública"),
    "deepl_free":     (500_000,   None, "500,000 chars/mes (Free API)"),
    "deepl":          (None,      None, "Según plan Pro"),
    "openai":         (None,      None, "Según tokens disponibles"),
}


def _is_rate_limit(e: Exception) -> bool:
    msg = str(e).lower()
    return any(k in msg for k in ("429", "rate limit", "quota", "too many", "exceeded", "throttl"))


def _get_translator(name: str, src: str, dst: str):
    if name == "google":
        from translators.google_translator import GoogleTranslator
        return GoogleTranslator(src=src, dst=dst)
    elif name == "deepl":
        from translators.deepl_translator import DeepLTranslator
        return DeepLTranslator(api_key=config.get("api_keys.deepl", ""), src=src, dst=dst)
    elif name == "deepl_free":
        from translators.deepl_translator import DeepLTranslator
        key = config.get("api_keys.deepl_free", "")
        if key and not key.endswith(":fx"):
            key = key + ":fx"
        return DeepLTranslator(api_key=key, src=src, dst=dst)
    elif name == "openai":
        from translators.openai_translator import OpenAITranslator
        return OpenAITranslator(api_key=config.get("api_keys.openai", ""), src=src, dst=dst)
    elif name == "mymemory":
        from translators.mymemory_translator import MyMemoryTranslator
        return MyMemoryTranslator(api_key=config.get("api_keys.mymemory", ""), src=src, dst=dst)
    elif name == "libretranslate":
        from translators.libretranslate_translator import LibreTranslateTranslator
        return LibreTranslateTranslator(
            api_key=config.get("api_keys.libretranslate", ""), src=src, dst=dst
        )
    raise ValueError(f"Traductor desconocido: {name}")


class RenpyTranslationTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", BG_PRIMARY)
        super().__init__(master, **kwargs)
        self._strings: list = []
        self._project_path: Path | None = None
        self._busy = False
        self._cancel_event = threading.Event()
        self._build_ui()

    # ------------------------------------------------------------------ UI --

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self._build_info_card()
        self._build_settings_card()
        self._build_action_buttons()
        self._build_progress()


    def _build_info_card(self):
        self._info_card = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=8)
        self._info_card.pack(fill="x", padx=PAD_L, pady=PAD_S)

        name_row = ctk.CTkFrame(self._info_card, fg_color="transparent")
        name_row.pack(fill="x", padx=PAD_L, pady=(PAD_M, 0))

        self._info_name = ctk.CTkLabel(
            name_row, text="", font=FONT_UI_BOLD, text_color=TEXT_PRIMARY, anchor="w")
        self._info_name.pack(side="left")

        self._info_ver = ctk.CTkLabel(
            name_row, text="", font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w")
        self._info_ver.pack(side="left", padx=(PAD_S, 0))

        files_row = ctk.CTkFrame(self._info_card, fg_color="transparent")
        files_row.pack(fill="x", padx=PAD_L, pady=(PAD_S, 0))

        self._info_files = ctk.CTkLabel(
            files_row, text="", font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w")
        self._info_files.pack(side="left")

        langs_row = ctk.CTkFrame(self._info_card, fg_color="transparent")
        langs_row.pack(fill="x", padx=PAD_L, pady=(PAD_S, PAD_M))

        self._info_langs = ctk.CTkLabel(
            langs_row, text="", font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w")
        self._info_langs.pack(side="left")

    def _update_info_card(self, name: str, ver: str, n_rpy: int, n_rpyc: int,
                          n_rpa: int, langs: list[str]):
        self._info_name.configure(text=name)
        self._info_ver.configure(text=f"Ren'Py {ver}" if ver else "")
        self._info_files.configure(
            text=f"{n_rpy} .rpy  ·  {n_rpyc} .rpyc  ·  {n_rpa} .rpa")
        if langs:
            self._info_langs.configure(text="Traducciones existentes:  " + "  ".join(f"[{l}]" for l in langs))
        else:
            self._info_langs.configure(text="Sin traducciones previas en game/tl/")

    def _clear_info_card(self):
        for lbl in (self._info_name, self._info_ver, self._info_files, self._info_langs):
            lbl.configure(text="")

    def _build_settings_card(self):
        card = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=8)
        card.pack(fill="x", padx=PAD_L, pady=PAD_S)

        ctk.CTkLabel(
            card, text="Traducción:",
            font=FONT_UI_BOLD, text_color=ACCENT,
        ).pack(anchor="w", padx=PAD_L, pady=(PAD_M, PAD_S))

        # Language row
        lang_row = ctk.CTkFrame(card, fg_color="transparent")
        lang_row.pack(fill="x", padx=PAD_L, pady=(0, PAD_S))

        lang_options = list(LANGUAGES.values())

        ctk.CTkLabel(lang_row, text=t("label.source_lang"), font=FONT_UI_SMALL,
                    text_color=TEXT_SECONDARY, width=40, anchor="w").pack(side="left")
        self._src_lang_var = tk.StringVar(
            value=LANGUAGES.get(config.get("source_language", "auto"), "Auto-detectar"))
        ctk.CTkComboBox(
            lang_row, variable=self._src_lang_var, values=lang_options,
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            button_color=BG_TERTIARY, dropdown_fg_color=BG_TERTIARY,
            width=180, height=32,
        ).pack(side="left", padx=(0, PAD_L))

        ctk.CTkLabel(lang_row, text=t("label.target_lang"), font=FONT_UI_SMALL,
                    text_color=TEXT_SECONDARY, width=20, anchor="w").pack(side="left")
        self._dst_lang_var = tk.StringVar(
            value=LANGUAGES.get(config.get("target_language", "es"), "Español"))
        ctk.CTkComboBox(
            lang_row, variable=self._dst_lang_var, values=lang_options,
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            button_color=BG_TERTIARY, dropdown_fg_color=BG_TERTIARY,
            width=180, height=32,
        ).pack(side="left")

        # Engine row
        engine_row = ctk.CTkFrame(card, fg_color="transparent")
        engine_row.pack(fill="x", padx=PAD_L, pady=(0, PAD_S))

        ctk.CTkLabel(engine_row, text=t("label.translator"), font=FONT_UI_SMALL,
                    text_color=TEXT_SECONDARY, width=60, anchor="w").pack(side="left")

        self._translator_var = tk.StringVar(value=config.get("translator", "google"))
        _engine_options = {
            "google":         "Google Translate (Gratis)",
            "mymemory":       "MyMemory (Gratis)",
            "libretranslate": "LibreTranslate (Gratis)",
            "deepl_free":     "DeepL Free (500K/mes)",
            "deepl":          "DeepL Pro",
            "openai":         "OpenAI GPT-4o",
        }
        _engine_display = tk.StringVar(
            value=_engine_options.get(self._translator_var.get(), "Google Translate (Gratis)"))

        def _on_engine(val):
            code = {v: k for k, v in _engine_options.items()}.get(val, "google")
            self._translator_var.set(code)
            config.set("translator", code)

        ctk.CTkComboBox(
            engine_row, variable=_engine_display,
            values=list(_engine_options.values()),
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            button_color=BG_TERTIARY, dropdown_fg_color=BG_TERTIARY,
            width=280, height=32, command=_on_engine,
        ).pack(side="left")

        # Output options row
        opts_row = ctk.CTkFrame(card, fg_color="transparent")
        opts_row.pack(fill="x", padx=PAD_L, pady=(0, PAD_M))

        self._single_file_var = tk.BooleanVar(
            value=config.get("single_dialogue_file", False))

        def _on_single_file():
            config.set("single_dialogue_file", self._single_file_var.get())

        ctk.CTkCheckBox(
            opts_row,
            text=t("label.single_file"),
            variable=self._single_file_var,
            command=_on_single_file,
            font=FONT_UI_SMALL,
            text_color=TEXT_SECONDARY,
            fg_color=ACCENT,
            hover_color=ACCENT_WARNING,
            checkmark_color=TEXT_PRIMARY,
            height=28,
        ).pack(side="left", padx=(0, PAD_L))

        self._extract_rpa_var = tk.BooleanVar(
            value=config.get("extract_rpa_full", False))

        def _on_extract_rpa():
            config.set("extract_rpa_full", self._extract_rpa_var.get())

        ctk.CTkCheckBox(
            opts_row,
            text=t("label.extract_rpa"),
            variable=self._extract_rpa_var,
            command=_on_extract_rpa,
            font=FONT_UI_SMALL,
            text_color=TEXT_SECONDARY,
            fg_color=ACCENT,
            hover_color=ACCENT_WARNING,
            checkmark_color=TEXT_PRIMARY,
            height=28,
        ).pack(side="left")

    def _build_action_buttons(self):
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=PAD_L, pady=PAD_S)
        btn_frame.columnconfigure(0, weight=1)

        self._btn_start = ctk.CTkButton(
            btn_frame, text=t("btn.translate"), height=44,
            font=FONT_UI_LARGE,
            fg_color=ACCENT, hover_color=ACCENT_WARNING,
            text_color=TEXT_PRIMARY, command=self._run_start,
        )
        self._btn_start.grid(row=0, column=0, sticky="ew", pady=(0, PAD_S))

        self._btn_cancel = ctk.CTkButton(
            btn_frame, text=t("btn.cancel"), height=44,
            font=FONT_UI_LARGE,
            fg_color="#45475A", hover_color="#585B70",
            text_color=TEXT_PRIMARY, command=self._run_cancel,
            state="disabled",
        )
        self._btn_cancel.grid(row=0, column=1, sticky="ew", padx=(PAD_S, 0), pady=(0, PAD_S))

    def _build_progress(self):
        frame = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=8)
        frame.pack(fill="x", padx=PAD_L, pady=PAD_S)

        top_row = ctk.CTkFrame(frame, fg_color="transparent")
        top_row.pack(fill="x", padx=PAD_L, pady=(PAD_M, PAD_S))
        top_row.columnconfigure(0, weight=1)

        self._stage_var = tk.StringVar(value="Sin actividad")
        ctk.CTkLabel(
            top_row, textvariable=self._stage_var,
            font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self._pct_var = tk.StringVar(value="")
        ctk.CTkLabel(
            top_row, textvariable=self._pct_var,
            font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="e",
        ).grid(row=0, column=1, sticky="e")

        self._progress_bar = ctk.CTkProgressBar(
            frame, height=8,
            fg_color=BG_TERTIARY,
            progress_color=ACCENT,
        )
        self._progress_bar.pack(fill="x", padx=PAD_L, pady=(0, PAD_M))
        self._progress_bar.set(0)

    # -------------------------------------------------------- Game select ----

    def set_project(self, path: Path, detection):
        """Called by RenpyTab when a valid Ren'Py game is selected."""
        self._project_path = path
        self._strings = []

        game_dir = path / "game" if (path / "game").is_dir() else path
        _SKIP = {"__TranslatorTemp__", "tl", "renpy", "lib"}

        def _count(ext):
            return sum(
                1 for p in game_dir.rglob(f"*{ext}")
                if not any(part in _SKIP for part in p.parts)
            )

        n_rpy  = _count(".rpy")
        n_rpyc = _count(".rpyc")
        n_rpa  = len(list(game_dir.rglob("*.rpa")))

        tl_dir = game_dir / "tl"
        existing_langs = sorted(
            d.name for d in tl_dir.iterdir() if d.is_dir()
        ) if tl_dir.exists() else []

        ver = detection.version or ""
        self._update_info_card(path.name, ver, n_rpy, n_rpyc, n_rpa, existing_langs)

        logger.success(f"Ren'Py {ver}  —  {path.name}" if ver else f"Ren'Py  —  {path.name}")
        logger.info(
            f"{n_rpy} .rpy  ·  {n_rpyc} .rpyc  ·  {n_rpa} .rpa"
            + ("  (scripts en RPA)" if n_rpa else "")
        )

    # --------------------------------------------------------- Lang helpers --

    def _get_lang_code(self, display: str) -> str:
        for code, name in LANGUAGES.items():
            if name == display:
                return code
        return display

    def _get_src_code(self) -> str:
        return self._get_lang_code(self._src_lang_var.get())

    def _get_dst_code(self) -> str:
        return self._get_lang_code(self._dst_lang_var.get())

    # --------------------------------------------------------- Actions ------

    def _run_start(self):
        if self._busy:
            return
        if not self._project_path:
            logger.error("Selecciona un juego primero.")
            return
        self._cancel_event.clear()
        self._set_busy(True)
        threading.Thread(target=self._do_start, daemon=True).start()

    def _run_cancel(self):
        self._cancel_event.set()
        self._stage_var.set(t("status.cancelling"))
        self._btn_cancel.configure(state="disabled")

    def _do_start(self):
        try:
            from engines.renpy.engine import RenpyEngine
            engine = RenpyEngine()

            src        = self._get_src_code()
            dst        = self._get_dst_code()
            trans_name = self._translator_var.get()
            excluded   = config.get("excluded_names", [])
            full_rpa   = self._extract_rpa_var.get()

            # ── Etapa 1: Lectura de archivos ──────────────────────────────
            self._update_progress(t("stage.reading"), 0.02)
            logger.info("─── Etapa 1/4: Lectura de archivos")

            result = engine.extract(
                self._project_path,
                progress_callback=lambda f, n: self._update_progress(
                    f"{t('stage.reading')} {n}", 0.02 + f * 0.20,
                ),
                full_rpa=full_rpa,
            )
            self._strings = result.strings
            for w in result.warnings:
                logger.warning(w)
            for e in result.errors:
                logger.error(e)

            if not self._strings:
                logger.error("No se encontraron strings para traducir.")
                return

            logger.success(
                f"Lectura completa: {result.total} strings · {result.files_scanned} archivos"
            )
            self._update_progress(t("stage.reading_done"), 0.22)

            # ── Etapa 2: Generación de Textos ─────────────────────────────
            self._update_progress(t("stage.generating"), 0.24)
            logger.info("─── Etapa 2/4: Generación de textos")

            job = TranslationJob(
                project_path=self._project_path,
                engine=EngineType.RENPY,
                source_lang=src,
                target_lang=dst,
                translator_name=trans_name,
                strings=self._strings,
                single_dialogue_file=self._single_file_var.get(),
            )

            # .rpy con originales como preview
            engine.generate_texts(job)

            # JSON por tipo (no sobreescribe entradas ya traducidas)
            store = TranslationStore(self._project_path, dst)
            store.populate([s for s in self._strings if not should_skip(s.original, excluded)])
            store.save()

            self._update_progress(t("stage.generating_done"), 0.35)

            # ── Etapa 3: Traducción ───────────────────────────────────────
            pending_dlg  = store.pending_dialogos()
            pending_txt  = store.pending_textos()
            # nombres.json NO se traduce automáticamente
            all_pending  = pending_dlg + pending_txt
            all_pending.sort(key=len, reverse=True)
            total = len(all_pending)

            if total == 0:
                logger.info("─── Etapa 3/4: Sin strings nuevos que traducir.")
                self._update_progress(t("stage.translating_done"), 0.85)
            else:
                import time as _time
                translator  = _get_translator(trans_name, src, dst)
                glossary    = GlossaryManager()

                day_limit, req_limit, limit_note = _TRANSLATOR_LIMITS.get(
                    trans_name, (None, None, "")
                )
                total_chars = sum(len(o) for o in all_pending)
                logger.info(
                    f"─── Etapa 3/4: {total} strings · {total_chars:,} chars "
                    f"({len(pending_dlg)} diálogos · {len(pending_txt)} textos)"
                )
                logger.info(f"  Traductor: {limit_note}")
                if day_limit and total_chars > day_limit:
                    logger.warning(
                        f"  ⚠ {total_chars:,} chars supera el límite diario "
                        f"({day_limit:,}). Considera varios días o cambiar de traductor."
                    )

                # Determinar tipo de cada pendiente para enrutar al store correcto
                dlg_set = set(pending_dlg)

                clean_texts: list[str] = []
                token_maps: list[tuple[str, str]] = []  # (original, type_key)
                for orig in all_pending:
                    clean, tokens = prepare_renpy(orig)
                    clean_texts.append(clean)
                    type_key = "dialogue" if orig in dlg_set else "screen"
                    token_maps.append((orig, tokens, type_key))

                chunk_size = config.get("translation.batch_size", 30)
                req_delay  = config.get("translation.delay_between_requests", 0.0)
                done = 0
                cancelled = False
                t0 = _time.time()

                for chunk_start in range(0, total, chunk_size):
                    if self._cancel_event.is_set():
                        logger.warning(f"Cancelado. {done}/{total} strings guardados.")
                        cancelled = True
                        break

                    chunk_end   = min(chunk_start + chunk_size, total)
                    chunk_clean = clean_texts[chunk_start:chunk_end]
                    chunk_meta  = token_maps[chunk_start:chunk_end]

                    chunk_translated = None
                    for attempt in range(4):
                        try:
                            chunk_translated = translator.translate_batch(chunk_clean)
                            break
                        except Exception as e:
                            if _is_rate_limit(e) and attempt < 3:
                                wait = 10 * (2 ** attempt)
                                logger.warning(
                                    f"  Rate limit — esperando {wait}s "
                                    f"(intento {attempt + 1}/3)..."
                                )
                                _time.sleep(wait)
                            else:
                                logger.error(f"  Error en lote: {e}")
                                chunk_translated = chunk_clean
                                break

                    if chunk_translated is None:
                        chunk_translated = chunk_clean

                    for (orig, tokens, type_key), translated in zip(chunk_meta, chunk_translated):
                        restored = restore_renpy(translated, tokens)
                        restored = glossary.apply(restored)
                        store.set(orig, restored, type_key)

                    done = chunk_end
                    store.save()

                    if req_delay > 0:
                        _time.sleep(req_delay)

                    elapsed = _time.time() - t0
                    rate    = done / elapsed if elapsed > 0 else 1
                    eta_s   = (total - done) / rate
                    eta_str = (
                        f"{int(eta_s // 60)}m {int(eta_s % 60)}s"
                        if eta_s >= 60 else f"{int(eta_s)}s"
                    )
                    self._update_progress(
                        t("stage.translating", done=done, total=total) + f" ETA {eta_str}",
                        0.35 + (done / total) * 0.50,
                    )

                if cancelled:
                    self._update_progress(
                        t("stage.cancelled", done=done, total=total),
                        0.35 + (done / max(total, 1)) * 0.50,
                    )
                    return

                logger.success(f"Traducidos: {done} strings")
                self._update_progress(t("stage.translating_done"), 0.85)

            # ── Etapa 4: Aplicando Traducción ─────────────────────────────
            self._update_progress(t("stage.applying"), 0.87)
            logger.info("─── Etapa 4/4: Aplicando traducción")

            store.apply_to_strings(self._strings)
            job.strings = self._strings

            if engine.apply_translations(job):
                logger.success("Archivos .rpy generados con traducciones")
            else:
                logger.error("Falló la escritura de los archivos de traducción.")

            _write_language_definer(self._project_path, dst)
            self._update_progress(t("stage.done"), 1.0, done=True)

        except Exception as e:
            import traceback
            logger.error(f"Error inesperado: {e}")
            logger.error(traceback.format_exc())
        finally:
            from core.temp_manager import temp_manager
            temp_manager.cleanup()
            self.after(0, lambda: self._set_busy(False))

    def _delete_translation(self):
        if not self._project_path:
            logger.error("Selecciona un juego primero.")
            return
        import shutil
        dst = self._get_dst_code()
        tl_path = self._project_path / "game" / "tl" / dst
        if tl_path.exists():
            shutil.rmtree(tl_path)
            logger.success(f"Traducción eliminada: {tl_path}")
        else:
            logger.warning(f"No se encontró traducción en: {tl_path}")

    def _update_progress(self, label: str, value: float, done: bool = False):
        def _do():
            self._stage_var.set(label)
            self._pct_var.set(f"{int(value * 100)}%")
            self._progress_bar.set(value)
            self._progress_bar.configure(
                progress_color=ACCENT_SUCCESS if done else ACCENT
            )
        self.after(0, _do)

    def _set_busy(self, busy: bool):
        self._busy = busy
        self._btn_start.configure(state="disabled" if busy else "normal")
        self._btn_cancel.configure(state="normal" if busy else "disabled")
        if busy:
            self._stage_var.set("Iniciando...")
            self._pct_var.set("0%")
            self._progress_bar.set(0)
            self._progress_bar.configure(progress_color=ACCENT)
