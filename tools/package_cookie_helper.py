#!/usr/bin/env python3
"""Build the public extension from an explicit allowlist, with no credentials."""
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "tools" / "cookie-helper"
FILES = ("manifest.json", "cookies.mjs", "popup.html", "popup.css", "popup.mjs", "README.md")
OUTPUT = ROOT / "docs" / "downloads" / "coolapk-cookie-helper.zip"


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as archive:
        entries = [(name, EXTENSION / name) for name in FILES] + [("LICENSE", ROOT / "LICENSE")]
        for name, path in entries:
            info = ZipInfo("coolapk-cookie-helper/" + name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())
    digest = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    OUTPUT.with_suffix(".zip.sha256").write_text(digest + "  " + OUTPUT.name + "\n", encoding="ascii")
    print("Packaged %d public files; SHA256 %s" % (len(entries), digest))


if __name__ == "__main__":
    main()
