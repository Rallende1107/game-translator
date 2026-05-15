"""
Translation store — tres JSON por proyecto/idioma.

  dialogos.json  → dialogue / narrator
  nombres.json   → character_name   (el usuario edita manualmente; no se auto-traduce)
  textos.json    → screen / menu_option / input

Cada archivo: {"original": "traducción"}  (traducción vacía = pendiente)
Ubicación: game/tl/<lang>/
"""
import json
from pathlib import Path
from core.logger import logger

_TYPE_TO_FILE = {
    "dialogue":      "dialogos",
    "narrator":      "dialogos",
    "character_name": "nombres",
    "screen":        "textos",
    "menu_option":   "textos",
    "input":         "textos",
}


class _SingleStore:
    def __init__(self, path: Path):
        self._path = path
        self._data: dict[str, str] = {}
        self._load()

    def _load(self):
        if self._path.exists():
            try:
                self._data = json.loads(self._path.read_text(encoding="utf-8"))
            except Exception as e:
                logger.warning(f"No se pudo leer {self._path.name}: {e}")

    def get(self, original: str) -> str | None:
        return self._data.get(original)

    def set(self, original: str, translation: str):
        self._data[original] = translation

    def save(self):
        try:
            sorted_data = dict(sorted(
                self._data.items(),
                key=lambda x: (-len(x[0]), x[0].casefold()),
            ))
            self._path.write_text(
                json.dumps(sorted_data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as e:
            logger.error(f"No se pudo guardar {self._path.name}: {e}")

    def pending(self) -> list[str]:
        """Originals with empty translation (pendientes de traducir)."""
        return [orig for orig, trans in self._data.items() if not trans.strip()]

    def __len__(self) -> int:
        return len(self._data)


class TranslationStore:
    """
    Fachada sobre los tres stores.
    Todas las operaciones reciben el type_ del TranslatableString
    para enrutar al JSON correcto.
    """

    def __init__(self, project_path: Path, lang: str):
        tl_dir = project_path / "game" / "tl" / lang
        tl_dir.mkdir(parents=True, exist_ok=True)
        self._stores = {
            "dialogos": _SingleStore(tl_dir / "dialogos.json"),
            "nombres":  _SingleStore(tl_dir / "nombres.json"),
            "textos":   _SingleStore(tl_dir / "textos.json"),
        }
        logger.info(
            f"Store cargado: "
            f"{len(self._stores['dialogos'])} diálogos · "
            f"{len(self._stores['nombres'])} nombres · "
            f"{len(self._stores['textos'])} textos"
        )

    # ── Routing ──────────────────────────────────────────────────────────

    def _store(self, type_: str) -> _SingleStore:
        key = _TYPE_TO_FILE.get(type_, "textos")
        return self._stores[key]

    # ── Public API ────────────────────────────────────────────────────────

    def get(self, original: str, type_: str) -> str | None:
        return self._store(type_).get(original)

    def set(self, original: str, translation: str, type_: str):
        self._store(type_).set(original, translation)

    def populate(self, strings: list):
        """
        Agrega entradas nuevas (vacías) al store sin sobreescribir
        traducciones existentes. Llama a esto en Etapa 2.
        """
        added = {"dialogos": 0, "nombres": 0, "textos": 0}
        for s in strings:
            key  = _TYPE_TO_FILE.get(s.metadata.get("type", ""), "textos")
            store = self._stores[key]
            if store.get(s.original) is None:
                store.set(s.original, "")
                added[key] += 1
        logger.info(
            f"Store actualizado: +{added['dialogos']} diálogos · "
            f"+{added['nombres']} nombres · +{added['textos']} textos"
        )

    def save(self):
        for store in self._stores.values():
            store.save()

    def pending_dialogos(self) -> list[str]:
        return self._stores["dialogos"].pending()

    def pending_textos(self) -> list[str]:
        return self._stores["textos"].pending()

    def pending_nombres(self) -> list[str]:
        return self._stores["nombres"].pending()

    def apply_to_strings(self, strings: list):
        """
        Etapa 4: copia las traducciones del store a cada TranslatableString.
        Los nombres sin traducción en el store conservan el original.
        """
        for s in strings:
            type_ = s.metadata.get("type", "")
            trans = self._store(type_).get(s.original)
            if trans and trans.strip():
                s.translation = trans
            elif type_ == "character_name":
                s.translation = s.original  # nombre sin traducción → usar original
