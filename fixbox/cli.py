"""
CLI for fixbox — fix malformed ASCII / Unicode box-drawing diagrams.

Usage:
    fixbox <file>              Fix file(s) in place
    fixbox -                   Read stdin, write stdout
    fixbox -i <file>           Fix file in place (explicit)
    fixbox -o OUT <file>       Write output to OUT
    fixbox --check <file>      Exit non-zero if fixes were needed
    fixbox --ascii <file>      Force ASCII output style
    fixbox --install-skill     Install Claude Code skill and exit
"""

import argparse
import sys
from pathlib import Path

from .fixer import fix_text
from . import __version__

# Claude Code skill file content, embedded so it works from PyPI installs too.
_SKILL_CONTENT = """\
---
name: fixbox
description: Fix malformed ASCII and Unicode box-drawing diagrams in AI output
---

# fixbox

Fix malformed ASCII and Unicode box diagrams (`+-|` and `┌┐└┘├┤┬┴┼│─`) produced
by AI assistants. Repairs unclosed rectangles, misaligned edges, and missing
corners.

## When to use

- The user's previous AI response contains a broken box diagram (misaligned edges,
  missing `+` corners, unclosed sides)
- The user asks to "fix the diagram", "align the box", "repair the ASCII art"
- The user mentions fixbox by name

## How to use

Invoke via the fixbox CLI:

```bash
# Fix text from stdin, write to stdout
echo "the text with broken box" | fixbox

# Fix a file in place
fixbox path/to/file.md
```

When the user asks to fix a diagram, read the relevant text/file, pipe it through
`fixbox`, and present the result. If the user is working in the current Claude
Code session, use the `Bash` tool to run fixbox directly.
"""


def main():
    parser = argparse.ArgumentParser(
        prog='fixbox',
        description='Fix malformed ASCII and Unicode box-drawing diagrams.',
    )
    parser.add_argument(
        'files', nargs='*', default=None,
        help='Files to fix (use - for stdin)',
    )
    parser.add_argument(
        '-i', '--in-place', action='store_true', default=None,
        help='Edit files in place (default when files are given)',
    )
    parser.add_argument(
        '-o', '--output', metavar='FILE',
        help='Write output to FILE (single file only)',
    )
    parser.add_argument(
        '--check', action='store_true',
        help='Exit with code 1 if any fixes were made (dry-run)',
    )
    parser.add_argument(
        '--ascii', action='store_true', dest='force_ascii',
        help='Force ASCII output (+, -, |)',
    )
    parser.add_argument(
        '--install-skill', action='store_true',
        help='Install the Claude Code skill and exit',
    )
    parser.add_argument(
        '--skill-dir', metavar='DIR', default='.',
        help='Target directory for --install-skill (default: current)',
    )
    parser.add_argument(
        '--version', action='version', version=f'fixbox {__version__}',
    )

    args = parser.parse_args()

    # --install-skill is a standalone operation
    if args.install_skill:
        _install_skill(args.skill_dir)
        return

    # Default: if files given, operate in-place (unless -o)
    if args.in_place is None and args.output is None:
        args.in_place = bool(args.files and args.files != ['-'])

    if not args.files:
        _process_stdin(args)
    elif args.files == ['-']:
        _process_stdin(args)
    elif args.output:
        if len(args.files) != 1:
            print('error: --output requires exactly one input file', file=sys.stderr)
            sys.exit(2)
        _process_file_to_output(args.files[0], args.output, args)
    elif args.check:
        _process_check(args.files, args)
    else:
        _process_in_place(args.files, args)


def _install_skill(target_dir_str):
    """Write the fixbox skill file into .claude/skills/ under target_dir."""
    target = Path(target_dir_str).resolve()
    skills_dir = target / '.claude' / 'skills'
    skills_dir.mkdir(parents=True, exist_ok=True)
    skill_path = skills_dir / 'fixbox.md'
    if skill_path.exists():
        print(f'fixbox: updating existing skill at {skill_path}', file=sys.stderr)
    skill_path.write_text(_SKILL_CONTENT)
    print(f'fixbox: skill installed to {skill_path}', file=sys.stderr)
    print('You can now use /fixbox in Claude Code.', file=sys.stderr)


# ---------------------------------------------------------------------------
# Processing helpers
# ---------------------------------------------------------------------------

def _process_stdin(args):
    text = sys.stdin.read()
    fixed = fix_text(text)
    if args.check:
        sys.exit(0 if text == fixed else 1)
    sys.stdout.write(fixed)


def _process_in_place(files, args):
    exit_code = 0
    for path_str in files:
        p = Path(path_str)
        if not p.is_file():
            print(f'fixbox: {path_str}: no such file', file=sys.stderr)
            exit_code = 1
            continue
        original = p.read_text()
        fixed = fix_text(original)
        if args.check:
            if original != fixed:
                exit_code = 1
        else:
            if original != fixed:
                p.write_text(fixed)
                print(f'fixbox: fixed {path_str}', file=sys.stderr)
    sys.exit(exit_code)


def _process_file_to_output(in_path, out_path, args):
    original = Path(in_path).read_text()
    fixed = fix_text(original)
    if args.check:
        sys.exit(0 if original == fixed else 1)
    Path(out_path).write_text(fixed)


def _process_check(files, args):
    exit_code = 0
    for path_str in files:
        p = Path(path_str)
        text = p.read_text() if p.is_file() else path_str
        if fix_text(text) != text:
            print(path_str)
            exit_code = 1
    sys.exit(exit_code)


if __name__ == '__main__':
    main()
