import csv
import json
import re
from pathlib import Path
from core.logger import logger

GLOSSARY_DIR = Path.home() / ".game_translator" / "glossaries"


class GlossaryManager:
    def __init__(self, project_name: str = "global"):
        self.project_name = project_name
        self._terms: dict[str, str] = {}
        self._excluded: set[str] = set()
        GLOSSARY_DIR.mkdir(parents=True, exist_ok=True)
        self._load()

    @property
    def glossary_file(self) -> Path:
        return GLOSSARY_DIR / f"{self.project_name}.json"

    def _load(self):
        if self.glossary_file.exists():
            try:
                data = json.loads(self.glossary_file.read_text(encoding="utf-8"))
                self._terms = data.get("terms", {})
                self._excluded = set(data.get("excluded", []))
            except (json.JSONDecodeError, IOError):
                pass

    def save(self):
        data = {"terms": self._terms, "excluded": sorted(self._excluded)}
        self.glossary_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def add_term(self, original: str, translation: str):
        self._terms[original] = translation
        self.save()

    def remove_term(self, original: str):
        self._terms.pop(original, None)
        self.save()

    def add_excluded(self, name: str):
        self._excluded.add(name)
        self.save()

    def remove_excluded(self, name: str):
        self._excluded.discard(name)
        self.save()

    def apply(self, text: str) -> str:
        for term, replacement in self._terms.items():
            text = re.sub(re.escape(term), replacement, text, flags=re.IGNORECASE)
        return text

    def is_excluded(self, text: str) -> bool:
        return text.strip() in self._excluded

    def export_csv(self, path: Path):
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Original", "Translation"])
            for k, v in self._terms.items():
                writer.writerow([k, v])
        logger.success(f"Glosario exportado: {path}")

    def import_csv(self, path: Path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    orig = row.get("Original", "").strip()
                    trans = row.get("Translation", "").strip()
                    if orig and trans:
                        self._terms[orig] = trans
                        count += 1
            self.save()
            logger.success(f"Glosario importado: {count} términos")
        except (IOError, csv.Error) as e:
            logger.error(f"Error importando glosario: {e}")

    def all_terms(self) -> dict[str, str]:
        return dict(self._terms)

    def all_excluded(self) -> list[str]:
        return sorted(self._excluded)

    def __len__(self):
        return len(self._terms)
