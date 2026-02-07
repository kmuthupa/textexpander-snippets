#!/usr/bin/env python3
"""Convert TextExpander snippets to a single Alfred .alfredsnippets bundle.

Skips snippets that rely heavily on unsupported TextExpander features:
- %fill:...%, %filltext:...%, %fillpart:...%, %fillarea:...%, %fillpopup:...%
- %snippet:...% (cross-references)
- snippetType=3 (shell script execution)
- Snippets with no abbreviation

Converts supported placeholders:
- %|  -> {cursor}
- %clipboard -> {clipboard}
- Date/time macros -> Alfred {date:format} / {time:format}
"""

import json
import os
import plistlib
import re
import zipfile
from pathlib import Path

REPO_DIR = Path("/home/user/textexpander-snippets")

TE_FILES = [
    "Git.textexpander",
    "JavaScript.textexpander",
    "Markdown.textexpander",
    "Ruby.textexpander",
    "Shell Commands.textexpander",
    "Utilities.textexpander",
]

UNSUPPORTED_PATTERNS = [
    r"%fill:",
    r"%filltext:",
    r"%fillpart:",
    r"%fillpartend%",
    r"%fillarea:",
    r"%fillpopup:",
    r"%snippet:",
]

# Date/time snippet UUIDs need special conversion
DATE_SNIPPET_MAP = {
    "CD4C01B0-B0D2-11E6-8375-5F38640B11C1": "{date:yyyy-MM-dd}",
    "CD5C2E50-B0D2-11E6-8375-5F38640B11C1": "{date:MMMM d, yyyy}",
    "CD8931C0-B0D2-11E6-8375-5F38640B11C1": "{time:h:mm a}",
    "CDA8C7B0-B0D2-11E6-8375-5F38640B11C1": "{date:yyyy-MM-dd HH:mm:ss}",
}


def should_skip(snippet):
    abbreviation = snippet.get("abbreviation", "")
    plain_text = snippet.get("plainText", "")
    snippet_type = snippet.get("snippetType", 0)

    if not abbreviation.strip():
        return True
    if snippet_type == 3:
        return True
    for pattern in UNSUPPORTED_PATTERNS:
        if re.search(re.escape(pattern), plain_text):
            return True
    return False


def convert_text(snippet):
    uid = snippet.get("uuidString", "")
    if uid in DATE_SNIPPET_MAP:
        return DATE_SNIPPET_MAP[uid]

    text = snippet.get("plainText", "")
    text = text.replace("%|", "{cursor}")
    text = text.replace("%clipboard", "{clipboard}")
    return text


def snippet_name(snippet, group_name):
    label = snippet.get("label", "").strip()
    abbr = snippet.get("abbreviation", "").strip()
    if label:
        return f"[{group_name}] {label}"
    return f"[{group_name}] {abbr}"


def sanitize_filename(name):
    return re.sub(r'[/\\:*?"<>|]', "-", name)


def clean_xml_bytes(raw):
    """Remove characters invalid in XML 1.0 (control chars except tab/newline/cr)."""
    return bytes(b for b in raw if b in (0x09, 0x0A, 0x0D) or b >= 0x20)


def main():
    all_snippets = []
    total_included = 0
    total_skipped = 0

    for te_file in TE_FILES:
        filepath = REPO_DIR / te_file
        raw = filepath.read_bytes()
        data = plistlib.loads(clean_xml_bytes(raw))

        group_name = data.get("groupInfo", {}).get("groupName", "Unknown")
        te_snippets = data.get("snippetsTE2", [])
        included = 0
        skipped = 0

        for s in te_snippets:
            if should_skip(s):
                skipped += 1
                continue
            included += 1
            all_snippets.append(
                {
                    "alfredsnippet": {
                        "snippet": convert_text(s),
                        "uid": s.get("uuidString", ""),
                        "name": snippet_name(s, group_name),
                        "keyword": s.get("abbreviation", ""),
                    }
                }
            )

        total_included += included
        total_skipped += skipped
        print(f"  {te_file}: {included} included, {skipped} skipped")

    print(f"\nTotal: {total_included} included, {total_skipped} skipped")

    bundle_path = REPO_DIR / "TextExpander Snippets.alfredsnippets"
    with zipfile.ZipFile(bundle_path, "w", zipfile.ZIP_DEFLATED) as zf:
        info = {"snippetkeywordprefix": "", "snippetkeywordsuffix": ""}
        zf.writestr("info.plist", json.dumps(info, indent=2))

        for entry in all_snippets:
            uid = entry["alfredsnippet"]["uid"]
            name = entry["alfredsnippet"]["name"]
            filename = sanitize_filename(f"{name} [{uid}].json")
            zf.writestr(filename, json.dumps(entry, indent=2, ensure_ascii=False))

    print(f"\nBundle created: {bundle_path}")
    print(f"Contains {len(all_snippets)} snippets")


if __name__ == "__main__":
    main()
