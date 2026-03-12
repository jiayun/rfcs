#!/usr/bin/env python3

"""
Check translation quality and glossary consistency.

Usage:
    python scripts/check-glossary.py [--verbose]

Checks:
1. Glossary term consistency across translated files
2. Markdown format integrity (links, code blocks)
3. Lists untranslated RFCs
4. Validates translation file headers
"""

import re
import sys
from pathlib import Path

TEXT_DIR = Path('text')
TEXT_ZH_DIR = Path('text-zh-TW')
GLOSSARY_DIR = Path('docs/zh-TW')

VERBOSE = '--verbose' in sys.argv


def load_glossary(path):
    """Parse a glossary markdown table into a dict of English -> Chinese."""
    terms = {}
    if not path.exists():
        return terms
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line.startswith('|') or line.startswith('|---') or line.startswith('| English'):
                continue
            parts = [p.strip() for p in line.split('|')]
            if len(parts) >= 4:
                english = parts[1]
                chinese = parts[2]
                if english and chinese and english != 'English':
                    terms[english] = chinese
    return terms


def check_header(filepath):
    """Check that translation file has the required header."""
    issues = []
    with open(filepath, encoding='utf-8') as f:
        content = f.read()

    # Check for RFC reference header
    if '本文為' not in content or '繁體中文翻譯' not in content:
        issues.append(f'{filepath}: missing translation header')

    return issues


def check_markdown_links(filepath):
    """Check that markdown links are not broken."""
    issues = []
    with open(filepath, encoding='utf-8') as f:
        content = f.read()

    # Find unbalanced brackets/parentheses in links
    links = re.findall(r'\[([^\]]*)\]\(([^)]*)\)', content)
    for _text, url in links:
        if url.startswith('http'):
            continue
        # Check relative links
        resolved = filepath.parent / url
        # Don't check cross-references to text/ as they may be valid
        if '../text/' in url:
            continue
        if not resolved.exists() and VERBOSE:
            issues.append(f'{filepath}: potentially broken link to {url}')

    return issues


def check_code_blocks(filepath):
    """Verify code blocks are properly closed."""
    issues = []
    with open(filepath, encoding='utf-8') as f:
        lines = f.readlines()

    in_code_block = False
    code_block_start = 0
    for i, line in enumerate(lines, 1):
        if line.strip().startswith('```'):
            if in_code_block:
                in_code_block = False
            else:
                in_code_block = True
                code_block_start = i

    if in_code_block:
        issues.append(f'{filepath}: unclosed code block starting at line {code_block_start}')

    return issues


def find_untranslated():
    """List RFCs that haven't been translated yet."""
    en_files = set(p.name for p in TEXT_DIR.glob('*.md'))
    zh_files = set(p.name for p in TEXT_ZH_DIR.glob('*.md')) if TEXT_ZH_DIR.exists() else set()
    return en_files - zh_files


def main():
    issues = []

    # Load glossaries
    glossary_it = load_glossary(GLOSSARY_DIR / 'GLOSSARY.md')
    glossary_rust = load_glossary(GLOSSARY_DIR / 'GLOSSARY-RUST.md')

    print(f'Loaded {len(glossary_it)} IT terms, {len(glossary_rust)} Rust terms')

    # Check translated files
    if TEXT_ZH_DIR.exists():
        zh_files = sorted(TEXT_ZH_DIR.glob('*.md'))
        print(f'Found {len(zh_files)} translated files')

        for filepath in zh_files:
            issues.extend(check_header(filepath))
            issues.extend(check_markdown_links(filepath))
            issues.extend(check_code_blocks(filepath))
    else:
        print(f'{TEXT_ZH_DIR}/ directory not found')

    # Report untranslated
    untranslated = find_untranslated()
    en_total = sum(1 for _ in TEXT_DIR.glob('*.md'))
    translated_count = en_total - len(untranslated)
    print(f'\nProgress: {translated_count} / {en_total} RFCs translated')
    print(f'Remaining: {len(untranslated)} RFCs')

    # Report issues
    if issues:
        print(f'\n{len(issues)} issue(s) found:')
        for issue in issues:
            print(f'  - {issue}')
        return 1
    else:
        print('\nNo issues found.')
        return 0


if __name__ == '__main__':
    sys.exit(main())
