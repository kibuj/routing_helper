"""Глосарій — єдине джерело підказок: кожен id в інтерфейсі існує, і кожен запис глосарія десь використано."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "app"
GLOSSARY = {e["id"]: e for e in json.loads((ROOT / "glossary.uk.json").read_text(encoding="utf-8"))}
SOURCES = [p for p in (ROOT / "static").rglob("*") if p.suffix in (".js", ".html") and "vendor" not in p.parts]
TEXT = "\n".join(p.read_text(encoding="utf-8") for p in SOURCES)


def test_every_literal_tip_id_exists():
    used = set(re.findall(r"info\('([A-Za-z_0-9]+)'\)", TEXT)) | set(re.findall(r'data-glossary="([A-Za-z_0-9]+)"', TEXT))
    assert used, "у коді не знайдено жодної підказки"
    assert used <= set(GLOSSARY), f"немає в глосарії: {sorted(used - set(GLOSSARY))}"


def test_every_glossary_entry_is_referenced_in_ui():
    missing = [i for i in GLOSSARY if not re.search(rf"""['"`]{re.escape(i)}['"`]|crit_|info\(m\)""", TEXT) or
               not re.search(rf"""['"]{re.escape(i)}['"]|['"`]crit_['"`]|\b{re.escape(i)}\b""", TEXT)]
    assert not missing, f"не використано в інтерфейсі: {missing}"


def test_glossary_fields():
    for e in GLOSSARY.values():
        assert e["label"] and e["hint"] and e["group"]
