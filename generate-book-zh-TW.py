#!/usr/bin/env python3

"""
Generate the zh-TW mdBook based on translated RFCs in text-zh-TW/.

Only includes RFCs that have been translated (i.e. exist in text-zh-TW/).
Uses book-zh-TW.toml for configuration.

Usage:
    python generate-book-zh-TW.py
"""

import shutil
import subprocess
import sys
from pathlib import Path

SRC_DIR = Path('src-zh-TW')
TEXT_DIR = Path('text-zh-TW')
TEXT_EN_DIR = Path('text')
TOML = Path('book-zh-TW.toml')


def main():
    if not TEXT_DIR.is_dir():
        print(f'Error: {TEXT_DIR}/ directory not found.')
        sys.exit(1)

    # Count progress
    translated = sorted(TEXT_DIR.glob('*.md'))
    total = len(list(TEXT_EN_DIR.glob('*.md')))
    print(f'Translation progress: {len(translated)} / {total} RFCs')

    if not translated:
        print('No translated RFCs found. Building empty book.')

    # Prepare src directory
    if SRC_DIR.exists():
        shutil.rmtree(SRC_DIR)
    SRC_DIR.mkdir()

    # Symlink translated files and subdirectories
    for path in TEXT_DIR.iterdir():
        symlink(Path('..') / TEXT_DIR / path.name, SRC_DIR / path.name)

    # Create introduction page
    with open(SRC_DIR / 'introduction.md', 'w', encoding='utf-8') as f:
        f.write('# Rust RFC 手冊（繁體中文）\n\n')
        f.write('本書為 [Rust RFC Book](https://rust-lang.github.io/rfcs/) 的繁體中文翻譯。\n\n')
        f.write(f'翻譯進度：{len(translated)} / {total} 篇\n\n')
        f.write('> 如有疑義，以[英文原文](https://rust-lang.github.io/rfcs/)為準。\n')

    # Generate SUMMARY.md
    with open(SRC_DIR / 'SUMMARY.md', 'w', encoding='utf-8') as summary:
        summary.write('[簡介](introduction.md)\n\n')
        collect(summary, TEXT_DIR, 0)

    # Build with mdbook using the zh-TW config
    # mdbook 0.5+ removed --config flag, so temporarily swap book.toml
    original_toml = Path('book.toml')
    backup_toml = Path('book.toml.bak')
    try:
        if original_toml.exists():
            original_toml.rename(backup_toml)
        shutil.copy2(TOML, original_toml)
        subprocess.call(['mdbook', 'build'])
    except FileNotFoundError:
        print('Error: mdbook not found. Install it with: cargo install mdbook')
        sys.exit(1)
    finally:
        original_toml.unlink(missing_ok=True)
        if backup_toml.exists():
            backup_toml.rename(original_toml)


def collect(summary, path, depth):
    entries = sorted(
        (e for e in path.iterdir() if e.name.endswith('.md')),
        key=lambda e: e.name
    )
    for entry in entries:
        indent = '    ' * depth
        name = entry.stem
        link_path = entry.name
        summary.write(f'{indent}- [{name}]({link_path})\n')
        maybe_subdir = path / name
        if maybe_subdir.is_dir():
            collect(summary, maybe_subdir, depth + 1)


def symlink(src, dst):
    if not dst.exists():
        dst.symlink_to(src)


if __name__ == '__main__':
    main()
