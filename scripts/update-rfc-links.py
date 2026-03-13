#!/usr/bin/env python3
"""Update RFC translation header links from relative paths to official URLs."""

import re
from pathlib import Path

TEXT_ZH_TW_DIR = Path('text-zh-TW')

# Pattern: [RFC 0002](../text/0002-rfc-process.md)
# Matches lowercase, uppercase, digits, hyphens, underscores, and dots
PATTERN = re.compile(r'\[RFC (\d+)\]\(\.\./text/([0-9a-zA-Z_.-]+)\.md\)')

def main():
    updated = 0
    for md_file in sorted(TEXT_ZH_TW_DIR.glob('*.md')):
        content = md_file.read_text(encoding='utf-8')
        new_content = PATTERN.sub(
            r'[RFC \1](https://rust-lang.github.io/rfcs/\2.html)',
            content
        )
        if content != new_content:
            md_file.write_text(new_content, encoding='utf-8')
            print(f'Updated: {md_file.name}')
            updated += 1
    print(f'\nTotal: {updated} files updated')

if __name__ == '__main__':
    main()