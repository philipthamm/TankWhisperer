"""Check repository documentation links, examples and required artwork."""

import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

import yaml
from openapi_spec_validator import validate_spec

from tankwhisperer.config import validate

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = (
    "dashboard-desktop dashboard-mobile settings-desktop settings-mobile calibration-mobile "
    "history-desktop diagnostics-desktop first-run sensor-error"
).split()


def main():
    docs = [*ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md"), *ROOT.glob(".github/*.md")]
    for doc in docs:
        text = re.sub(r"```.*?```", "", doc.read_text(), flags=re.S)
        targets = re.findall(r'\]\(([^)]+)\)|\bsrc="([^"]+)"', text)
        for link, source in targets:
            link = link or source
            if re.fullmatch(r"https?://[^\s]+", link):
                continue
            url = urlsplit(link)
            if url.path and not (doc.parent / unquote(url.path)).exists():
                raise SystemExit(f"{doc.relative_to(ROOT)}: missing {link}")
    for picture in SCREENSHOTS:
        path = ROOT / "docs/screenshots" / f"{picture}.png"
        assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), path
    for directory in ("branding", "docs/hardware", "tankwhisperer/static"):
        for drawing in (ROOT / directory).glob("*.svg"):
            assert (
                ElementTree.parse(drawing).getroot().tag
                == "{http://www.w3.org/2000/svg}svg"
            )
    for config in (ROOT / "config").glob("*.json"):
        validate(json.loads(config.read_text()))
    validate_spec(yaml.safe_load((ROOT / "docs/api/openapi.yaml").read_text()))
    assert "MIT License" in (ROOT / "LICENSE").read_text()
    assert "Waitress" in (ROOT / "NOTICE.md").read_text()


if __name__ == "__main__":
    main()
