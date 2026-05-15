import threading
import tkinter as tk
from pathlib import Path
import customtkinter as ctk

from gui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_TERTIARY, ACCENT, ACCENT_WARNING, ACCENT_SUCCESS,
    TEXT_PRIMARY, TEXT_SECONDARY, BORDER,
    FONT_UI_SMALL, FONT_UI_BOLD, FONT_UI_LARGE,
    PAD_M, PAD_S, PAD_L,
)
from core.models import LANGUAGES, EngineType, TranslationJob
from core.config import config
from core.logger import logger
from core.i18n import t
from core.text_processor import prepare_rpgmaker, restore_rpgmaker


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
    raise ValueError(f"Traductor desconocido: {name}")


class RPGMakerTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", BG_PRIMARY)
        super().__init__(master, **kwargs)
        self._project_path: Path | None = None
        self._strings: list = []
        self._busy = False
        self._cancel_event = threading.Event()
        self._build_ui()

    # ─────────────────────────────────────────────────────── UI construction ──

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self._build_game_card()
        self._build_info_card()
        self._build_settings_card()
        self._build_action_buttons()
        self._build_progress()

    def _build_game_card(self):
        card = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=8)
        card.pack(fill="x", padx=PAD_L, pady=(PAD_L, PAD_S))

        ctk.CTkLabel(
            card, text="🟠  RPG Maker MV / MZ",
            font=FONT_UI_BOLD, text_color=ACCENT,
        ).pack(anchor="w", padx=PAD_L, pady=(PAD_M, PAD_S))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=PAD_L, pady=(0, PAD_M))
        row.columnconfigure(0, weight=1)

        self._path_var = tk.StringVar(value=t("label.no_game"))
        ctk.CTkEntry(
            row, textvariable=self._path_var,
            font=FONT_UI_SMALL, fg_color=BG_TERTIARY, border_color=BORDER,
            text_color=TEXT_SECONDARY, state="readonly", height=36,
        ).grid(row=0, column=0, sticky="ew", padx=(0, PAD_S))

        ctk.CTkButton(
            row, text=t("btn.select_game"), width=120, height=36,
            font=FONT_UI_SMALL, fg_color="#6C63FF", hover_color="#574FCC",
            text_color="#FFFFFF", command=self._browse_game,
        ).grid(row=0, column=1)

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
        files_row.pack(fill="x", padx=PAD_L, pady=(PAD_S, PAD_M))
        self._info_files = ctk.CTkLabel(
            files_row, text="", font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w")
        self._info_files.pack(side="left")

    def _update_info_card(self, name: str, n_json: int, has_www: bool):
        self._info_name.configure(text=name)
        self._info_ver.configure(text="RPG Maker MV/MZ" if has_www else "RPG Maker (data/)")
        self._info_files.configure(text=f"{n_json} archivos JSON en data/")

    def _clear_info_card(self):
        for lbl in (self._info_name, self._info_ver, self._info_files):
            lbl.configure(text="")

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

        engine_row = ctk.CTkFrame(card, fg_color="transparent")
        engine_row.pack(fill="x", padx=PAD_L, pady=(0, PAD_M))

        ctk.CTkLabel(engine_row, text=t("label.translator"), font=FONT_UI_SMALL,
                     text_color=TEXT_SECONDARY, width=60, anchor="w").pack(side="left")
        self._translator_var = tk.StringVar(value=config.get("translator", "google"))
        _engine_options = {
            "google":     "Google Translate (Gratis)",
            "mymemory":   "MyMemory (Gratis)",
            "deepl_free": "DeepL Free (500K/mes)",
            "deepl":      "DeepL Pro",
            "openai":     "OpenAI GPT-4o",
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

    def _build_action_buttons(self):
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=PAD_L, pady=PAD_S)
        btn_frame.columnconfigure(0, weight=1)

        self._btn_start = ctk.CTkButton(
            btn_frame, text=t("btn.translate"), height=44,
            font=FONT_UI_LARGE, fg_color=ACCENT, hover_color=ACCENT_WARNING,
            text_color=TEXT_PRIMARY, command=self._run_start,
        )
        self._btn_start.grid(row=0, column=0, sticky="ew", pady=(0, PAD_S))

        self._btn_cancel = ctk.CTkButton(
            btn_frame, text=t("btn.cancel"), height=44,
            font=FONT_UI_LARGE, fg_color="#45475A", hover_color="#585B70",
            text_color=TEXT_PRIMARY, command=self._run_cancel, state="disabled",
        )
        self._btn_cancel.grid(row=0, column=1, sticky="ew", padx=(PAD_S, 0), pady=(0, PAD_S))

    def _build_progress(self):
        frame = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=8)
        frame.pack(fill="x", padx=PAD_L, pady=PAD_S)

        top_row = ctk.CTkFrame(frame, fg_color="transparent")
        top_row.pack(fill="x", padx=PAD_L, pady=(PAD_M, PAD_S))
        top_row.columnconfigure(0, weight=1)

        self._stage_var = tk.StringVar(value="")
        ctk.CTkLabel(top_row, textvariable=self._stage_var,
                     font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="w").grid(row=0, column=0, sticky="w")

        self._pct_var = tk.StringVar(value="")
        ctk.CTkLabel(top_row, textvariable=self._pct_var,
                     font=FONT_UI_SMALL, text_color=TEXT_SECONDARY, anchor="e").grid(row=0, column=1, sticky="e")

        self._progress_bar = ctk.CTkProgressBar(
            frame, height=8, fg_color=BG_TERTIARY, progress_color=ACCENT)
        self._progress_bar.pack(fill="x", padx=PAD_L, pady=(0, PAD_M))
        self._progress_bar.set(0)

    # ──────────────────────────────────────────────────────── Game selection ──

    def _browse_game(self):
        import tkinter.filedialog as fd
        folder = fd.askdirectory(title="Selecciona la carpeta del juego RPG Maker")
        if not folder:
            return
        path = Path(folder)
        from engines.detector import detect_engine
        detection = detect_engine(path)

        logger.clear()

        if detection.engine != EngineType.RPGMAKER or detection.confidence < 0.3:
            self._project_path = None
            self._strings = []
            self._path_var.set(t("label.no_game"))
            self._clear_info_card()
            detected = detection.engine.value if detection.engine else "desconocido"
            logger.error(
                f"'{path.name}' no parece un juego RPG Maker "
                f"(detectado: {detected}, confianza: {detection.confidence:.0%})"
            )
            return

        from engines.rpgmaker.extractor import find_data_dir, list_json_files
        data_dir = find_data_dir(path)
        n_json   = len(list_json_files(data_dir)) if data_dir else 0
        has_www  = (path / "www").is_dir()

        self._project_path = path
        self._strings = []
        self._path_var.set(str(path))
        self._update_info_card(path.name, n_json, has_www)

        logger.success(f"RPG Maker MV/MZ  —  {path.name}")
        logger.info(f"{n_json} archivos JSON en {'www/' if has_www else ''}data/")

    # ──────────────────────────────────────────────────────── Lang helpers ────

    def _get_lang_code(self, display: str) -> str:
        for code, name in LANGUAGES.items():
            if name == display:
                return code
        return display

    def _get_src_code(self) -> str:
        return self._get_lang_code(self._src_lang_var.get())

    def _get_dst_code(self) -> str:
        return self._get_lang_code(self._dst_lang_var.get())

    # ──────────────────────────────────────────────────────── Actions ─────────

    def _run_start(self):
        if self._busy:
            return
        if not self._project_path:
            logger.error("Selecciona un juego primero.")
            return
        self._cancel_event.clear()
        self._set_busy(True)
        threading.Thread(target=self._do_translate, daemon=True).start()

    def _run_cancel(self):
        self._cancel_event.set()
        self._stage_var.set(t("status.cancelling"))
        self._btn_cancel.configure(state="disabled")

    def _do_translate(self):
        try:
            from engines.rpgmaker.engine import RPGMakerEngine
            from engines.rpgmaker.store import RPGMakerStore

            engine    = RPGMakerEngine()
            src       = self._get_src_code()
            dst       = self._get_dst_code()
            trans_name = self._translator_var.get()

            # ── Etapa 1: Lectura de JSONs ────────────────────────────────────
            self._update_progress(t("stage.reading"), 0.02)
            logger.info("─── Etapa 1/4: Lectura de archivos JSON")

            result = engine.extract(
                self._project_path,
                progress_callback=lambda f, n: self._update_progress(
                    f"{t('stage.reading')} {n}", 0.02 + f * 0.23,
                ),
            )
            self._strings = result.strings
            for w in result.warnings:
                logger.warning(w)
            for e in result.errors:
                logger.error(e)

            if not self._strings:
                logger.error("No se encontraron strings para traducir.")
                return

            self._update_progress(t("stage.reading_done"), 0.25)

            # ── Etapa 2: Store de traducciones ───────────────────────────────
            self._update_progress(t("stage.generating"), 0.27)
            logger.info("─── Etapa 2/4: Generando store de traducciones")

            store = RPGMakerStore(self._project_path, dst)
            added = store.populate(self._strings)
            store.save()

            pending = store.pending()
            total   = len(pending)
            logger.info(
                f"Store guardado: {store.path.name}  "
                f"({len(store)} únicos · {added} nuevos · {total} pendientes)"
            )
            self._update_progress(t("stage.generating_done"), 0.35)

            # ── Etapa 3: Traducción ──────────────────────────────────────────
            if total == 0:
                logger.info("─── Etapa 3/4: Sin strings nuevos que traducir.")
                self._update_progress(t("stage.translating_done"), 0.85)
            else:
                import time as _time
                translator = _get_translator(trans_name, src, dst)

                chunk_size = config.get("translation.batch_size", 30)
                req_delay  = config.get("translation.delay_between_requests", 0.0)
                done = 0
                cancelled = False
                t0 = _time.time()

                logger.info(f"─── Etapa 3/4: Traduciendo {total} strings únicos...")

                for chunk_start in range(0, total, chunk_size):
                    if self._cancel_event.is_set():
                        logger.warning(f"Cancelado. {done}/{total} strings guardados.")
                        cancelled = True
                        break

                    chunk_end  = min(chunk_start + chunk_size, total)
                    chunk_orig = pending[chunk_start:chunk_end]

                    # Protect RPG Maker escape sequences before sending to translator
                    chunk_clean  = []
                    chunk_tokens = []
                    for orig in chunk_orig:
                        clean, tokens = prepare_rpgmaker(orig)
                        chunk_clean.append(clean)
                        chunk_tokens.append(tokens)

                    chunk_translated = None
                    for attempt in range(4):
                        try:
                            chunk_translated = translator.translate_batch(chunk_clean)
                            break
                        except Exception as e:
                            msg = str(e).lower()
                            if any(k in msg for k in ("429", "rate limit", "quota")) and attempt < 3:
                                wait = 10 * (2 ** attempt)
                                logger.warning(f"  Rate limit — esperando {wait}s...")
                                _time.sleep(wait)
                            else:
                                logger.error(f"  Error en lote: {e}")
                                chunk_translated = chunk_clean
                                break

                    if chunk_translated is None:
                        chunk_translated = chunk_clean

                    for orig, translated, tokens in zip(chunk_orig, chunk_translated, chunk_tokens):
                        store.set(orig, restore_rpgmaker(translated, tokens))

                    done = chunk_end
                    store.save()  # persist after every batch — safe to cancel

                    if req_delay > 0:
                        _time.sleep(req_delay)

                    elapsed = _time.time() - t0
                    rate    = done / elapsed if elapsed > 0 else 1
                    eta_s   = (total - done) / rate
                    eta_str = (f"{int(eta_s // 60)}m {int(eta_s % 60)}s"
                               if eta_s >= 60 else f"{int(eta_s)}s")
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

                logger.success(f"Traducidos: {done} strings únicos")
                self._update_progress(t("stage.translating_done"), 0.85)

            # ── Etapa 4: Aplicando traducción ────────────────────────────────
            self._update_progress(t("stage.applying"), 0.87)
            logger.info("─── Etapa 4/4: Aplicando traducciones a los JSON")

            store.apply_to_strings(self._strings)

            job = TranslationJob(
                project_path=self._project_path,
                engine=EngineType.RPGMAKER,
                source_lang=src,
                target_lang=dst,
                translator_name=trans_name,
                strings=self._strings,
            )
            engine.apply_translations(
                job,
                progress_callback=lambda f, n: self._update_progress(
                    f"{t('stage.applying')} {n}", 0.87 + f * 0.12,
                ),
            )

            self._update_progress(t("stage.done"), 1.0, done=True)

        except Exception as e:
            import traceback
            logger.error(f"Error inesperado: {e}")
            logger.error(traceback.format_exc())
        finally:
            self.after(0, lambda: self._set_busy(False))

    def _update_progress(self, label: str, value: float, done: bool = False):
        def _do():
            self._stage_var.set(label)
            self._pct_var.set(f"{int(value * 100)}%")
            self._progress_bar.set(value)
            self._progress_bar.configure(
                progress_color=ACCENT_SUCCESS if done else ACCENT)
        self.after(0, _do)

    def _set_busy(self, busy: bool):
        self._busy = busy
        self._btn_start.configure(state="disabled" if busy else "normal")
        self._btn_cancel.configure(state="normal" if busy else "disabled")
