#!/usr/bin/env python3
"""
fixbox — Fix malformed ASCII / Unicode box-drawing diagrams.
Single-file, zero-dependency.  Works with Python 3.9+.

Usage:
    python3 fixbox.py                  read stdin, write stdout
    python3 fixbox.py file.md          fix file in place
    python3 fixbox.py --install-skill  install Claude Code skill
    curl -sSL <url>/fixbox.py | python3 -   run directly from GitHub

GitHub: https://github.com/Study-ym/fixbox
"""

import argparse
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from statistics import median

__version__ = "0.1.0"

# ============================================================================
# Character classification (unicode_map)
# ============================================================================

ASCII_H = frozenset({'-'})
ASCII_V = frozenset({'|'})
ASCII_C = frozenset({'+'})
ASCII_BOX = ASCII_H | ASCII_V | ASCII_C

UNI_H_LIGHT = frozenset({'─'})
UNI_V_LIGHT = frozenset({'│'})
UNI_C_LIGHT = frozenset({'┌', '┐', '└', '┘', '├', '┤', '┬', '┴', '┼'})
UNI_H_HEAVY = frozenset({'━'})
UNI_V_HEAVY = frozenset({'┃'})
UNI_C_HEAVY = frozenset({'┏', '┓', '┗', '┛', '┣', '┫', '┳', '┻', '╋'})
UNI_H_DOUBLE = frozenset({'═'})
UNI_V_DOUBLE = frozenset({'║'})
UNI_C_DOUBLE = frozenset({'╔', '╗', '╚', '╝', '╠', '╣', '╦', '╩', '╬'})

UNI_H = UNI_H_LIGHT | UNI_H_HEAVY | UNI_H_DOUBLE
UNI_V = UNI_V_LIGHT | UNI_V_HEAVY | UNI_V_DOUBLE
UNI_C = UNI_C_LIGHT | UNI_C_HEAVY | UNI_C_DOUBLE

HORIZONTAL = ASCII_H | UNI_H
VERTICAL = ASCII_V | UNI_V
CORNER = ASCII_C | UNI_C
ALL_BOX = HORIZONTAL | VERTICAL | CORNER
_TRANSPARENT = {' ', '\t'}

_UNICODE_CHAR_MAP = {
    'light': {
        (0, 1, 0, 1): '┌', (0, 1, 1, 0): '┐', (1, 0, 0, 1): '└', (1, 0, 1, 0): '┘',
        (1, 1, 0, 1): '├', (1, 1, 1, 0): '┤', (1, 0, 1, 1): '┴', (0, 1, 1, 1): '┬',
        (1, 1, 1, 1): '┼', (1, 1, 0, 0): '│', (0, 0, 1, 1): '─',
        (1, 0, 0, 0): '╵', (0, 1, 0, 0): '╷', (0, 0, 1, 0): '╴', (0, 0, 0, 1): '╶',
    },
    'heavy': {
        (0, 1, 0, 1): '┏', (0, 1, 1, 0): '┓', (1, 0, 0, 1): '┗', (1, 0, 1, 0): '┛',
        (1, 1, 0, 1): '┣', (1, 1, 1, 0): '┫', (1, 0, 1, 1): '┻', (0, 1, 1, 1): '┳',
        (1, 1, 1, 1): '╋', (1, 1, 0, 0): '┃', (0, 0, 1, 1): '━',
        (1, 0, 0, 0): '╹', (0, 1, 0, 0): '╻', (0, 0, 1, 0): '╸', (0, 0, 0, 1): '╺',
    },
    'double': {
        (0, 1, 0, 1): '╔', (0, 1, 1, 0): '╗', (1, 0, 0, 1): '╚', (1, 0, 1, 0): '╝',
        (1, 1, 0, 1): '╠', (1, 1, 1, 0): '╣', (1, 0, 1, 1): '╩', (0, 1, 1, 1): '╦',
        (1, 1, 1, 1): '╬', (1, 1, 0, 0): '║', (0, 0, 1, 1): '═',
        (1, 0, 0, 0): '╨', (0, 1, 0, 0): '╥', (0, 0, 1, 0): '╞', (0, 0, 0, 1): '╡',
    },
}

_HCHAR = {'ascii': '-', 'light': '─', 'heavy': '━', 'double': '═'}
_VCHAR = {'ascii': '|', 'light': '│', 'heavy': '┃', 'double': '║'}
_CJK_SHADOW = '\x00'  # sentinel for CJK second display column


def _dw(ch):
    """Display width: 2 for CJK wide chars, 1 otherwise."""
    return 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1


def _is_cjk_shadow(ch):
    return ch == _CJK_SHADOW


def _is_h(ch):   return ch in HORIZONTAL
def _is_v(ch):   return ch in VERTICAL
def _is_c(ch):   return ch in CORNER
def _is_box(ch): return ch in ALL_BOX


def _detect_style(region_chars):
    counts = {'ascii': 0, 'light': 0, 'heavy': 0, 'double': 0}
    for ch in region_chars:
        if ch in ASCII_BOX:
            counts['ascii'] += 1
        elif ch in UNI_C_LIGHT | UNI_H_LIGHT | UNI_V_LIGHT:
            counts['light'] += 1
        elif ch in UNI_C_HEAVY | UNI_H_HEAVY | UNI_V_HEAVY:
            counts['heavy'] += 1
        elif ch in UNI_C_DOUBLE | UNI_H_DOUBLE | UNI_V_DOUBLE:
            counts['double'] += 1
    total_uni = counts['light'] + counts['heavy'] + counts['double']
    if total_uni == 0:
        return 'ascii'
    best = max(['light', 'heavy', 'double'], key=lambda k: counts[k])
    return best if counts[best] > 0 else 'light'


def _select_corner(top, bottom, left, right, style):
    if style == 'ascii':
        return '+'
    bits = (1 if top else 0, 1 if bottom else 0, 1 if left else 0, 1 if right else 0)
    ch = _UNICODE_CHAR_MAP.get(style, {}).get(bits)
    return ch if ch else '+'


# ============================================================================
# Markdown table detection (tables)
# ============================================================================

_TABLE_SEP_RE = re.compile(r'^\s*\|(\s*:?[-]{3,}:?\s*\|)+\s*$')
_INLINE_CODE_RE = re.compile(r'`[^`]*`')


def _visible_pipes(line):
    return _INLINE_CODE_RE.sub(' ', line).count('|')


def _find_table_lines(lines):
    n = len(lines)
    table_lines = set()
    for i, line in enumerate(lines):
        if not _TABLE_SEP_RE.match(line):
            continue
        table_lines.add(i)
        pipe_count = _visible_pipes(line)
        j = i - 1
        while j >= 0 and _is_table_candidate(lines[j], pipe_count):
            table_lines.add(j)
            j -= 1
        j = i + 1
        while j < n and _is_table_candidate(lines[j], pipe_count):
            table_lines.add(j)
            j += 1
    return table_lines


def _is_table_candidate(line, expected_pipes):
    s = line.strip()
    return s.startswith('|') and s.endswith('|') and _visible_pipes(s) == expected_pipes


# ============================================================================
# Core fixer (fixer.py)
# ============================================================================

def fix_text(text):
    """Fix all box-drawing diagrams in *text*."""
    lines = text.split('\n')
    regions = _find_regions(lines)
    result = list(lines)
    for start, end in reversed(regions):
        fixed = _fix_region(result[start:end])
        result[start:end] = fixed
    return '\n'.join(result)


def _find_regions(lines):
    n = len(lines)
    table_lines = _find_table_lines(lines)
    is_box_line = [False] * n
    for i, line in enumerate(lines):
        if i in table_lines:
            continue
        if any(_is_box(ch) for ch in line):
            is_box_line[i] = True

    regions = []
    i = 0
    while i < n:
        if is_box_line[i]:
            start = i
            while i < n and is_box_line[i]:
                i += 1
            ctx_start = max(0, start - 1)
            ctx_end = min(n, i + 1)
            regions.append((ctx_start, ctx_end))
        else:
            i += 1
    return regions


def _parse_to_grid(region_lines):
    parsed_rows = []
    all_chars = []
    max_width = 0
    for line in region_lines:
        cells = []
        x = 0
        for ch in line:
            cells.append((x, ch))
            x += _dw(ch)
        parsed_rows.append(cells)
        all_chars.extend(ch for _, ch in cells)
        if x > max_width:
            max_width = x
    style = _detect_style(all_chars)
    grid = []
    for cells in parsed_rows:
        row = [' '] * max_width
        for x, ch in cells:
            if x < max_width:
                row[x] = ch
                dw = _dw(ch)
                if dw == 2 and x + 1 < max_width:
                    row[x + 1] = _CJK_SHADOW
        grid.append(row)
    return grid, style, parsed_rows


def _cluster_columns(grid, threshold=2):
    n_rows, n_cols = len(grid), max((len(r) for r in grid), default=0)
    all_cols = set()
    for r in range(n_rows):
        row = grid[r]
        for c in range(min(n_cols, len(row))):
            if _is_c(row[c]) or _is_v(row[c]):
                all_cols.add(c)
    if not all_cols:
        return {}
    vals = sorted(set(all_cols))
    groups = [[vals[0]]]
    for v in vals[1:]:
        if v - groups[-1][-1] <= threshold:
            groups[-1].append(v)
        else:
            groups.append([v])
    col_map = {}
    for group in groups:
        canonical = int(median(group))
        for c in group:
            col_map[c] = canonical
    return col_map


def _fix_horizontal(grid, style):
    n_rows = len(grid)
    if n_rows == 0:
        return
    n_cols = max(len(r) for r in grid)
    n_cols += 1
    for row in grid:
        if len(row) < n_cols:
            row.extend([' '] * (n_cols - len(row)))

    for r in range(n_rows):
        row = grid[r]
        for c in range(n_cols):
            ch = row[c]
            if _is_c(ch):
                break
            if _is_h(ch):
                row[c] = '+'
                break

        in_run = False
        run_start = None
        for c in range(n_cols):
            ch = row[c]
            if _is_h(ch) or _is_c(ch):
                if not in_run:
                    run_start = c
                    in_run = True
            else:
                if in_run:
                    if run_start is not None and not _is_c(row[c - 1]) and row[c] in _TRANSPARENT:
                        row[c] = '+'
                    in_run = False
                    run_start = None

        if in_run and run_start is not None:
            last = n_cols - 1
            if not _is_c(row[last]) and row[last] in _TRANSPARENT:
                row[last] = '+'

        plus_cols = sorted(c for c in range(n_cols) if _is_c(row[c]))
        for i in range(len(plus_cols) - 1):
            left, right = plus_cols[i], plus_cols[i + 1]
            has_h = any(_is_h(row[c]) for c in range(left + 1, right))
            if not has_h:
                continue
            for c in range(left + 1, right):
                if row[c] in _TRANSPARENT:
                    row[c] = _HCHAR.get(style, '-')


def _fix_vertical(grid, col_map, style):
    n_rows, n_cols = len(grid), max((len(r) for r in grid), default=0)
    canon_to_rows = defaultdict(list)
    for r in range(n_rows):
        row = grid[r]
        for c in range(min(n_cols, len(row))):
            if _is_c(row[c]):
                canon_to_rows[col_map.get(c, c)].append(r)

    for canonical_col, rows in canon_to_rows.items():
        rows = sorted(set(rows))
        for i in range(len(rows) - 1):
            top, bottom = rows[i], rows[i + 1]
            gap = bottom - top - 1
            if gap <= 0:
                continue
            has_v = any(
                _is_v(grid[r][canonical_col]) or _is_c(grid[r][canonical_col])
                for r in range(top + 1, bottom)
                if canonical_col < len(grid[r])
            )
            if not has_v and gap <= 15:
                top_cols = {c for c in range(len(grid[top])) if _is_c(grid[top][c])}
                bottom_cols = {c for c in range(len(grid[bottom])) if _is_c(grid[bottom][c])}
                if len(top_cols) == len(bottom_cols) \
                        and len(top_cols & bottom_cols) >= 2:
                    has_v = True
            if not has_v:
                continue
            for r in range(top + 1, bottom):
                row = grid[r]
                if canonical_col < len(row) and row[canonical_col] in _TRANSPARENT:
                    nearby = range(max(0, canonical_col - 1),
                                   min(len(row), canonical_col + 2))
                    has_nearby_v = any(
                        c != canonical_col and (_is_v(row[c]) or _is_c(row[c]))
                        for c in nearby
                    )
                    if not has_nearby_v:
                        row[canonical_col] = _VCHAR.get(style, '|')


def _fix_corners(grid, style):
    if style == 'ascii':
        return
    n_rows, n_cols = len(grid), max((len(r) for r in grid), default=0)
    for r in range(n_rows):
        row = grid[r]
        for c in range(min(n_cols, len(row))):
            if row[c] not in CORNER:
                continue
            top = r > 0 and c < len(grid[r - 1]) and grid[r - 1][c] in VERTICAL | CORNER
            bottom = r + 1 < n_rows and c < len(grid[r + 1]) and grid[r + 1][c] in VERTICAL | CORNER
            left = c > 0 and row[c - 1] in HORIZONTAL | CORNER
            right = c + 1 < len(row) and row[c + 1] in HORIZONTAL | CORNER
            row[c] = _select_corner(top, bottom, left, right, style)


def _render(grid, style, parsed_rows):
    n_rows, n_cols = len(grid), max((len(r) for r in grid), default=0)
    result = []
    for r in range(n_rows):
        row = grid[r]
        orig_map = {x: ch for x, ch in parsed_rows[r]}
        out_chars = []
        x = 0
        orig_positions = sorted(orig_map.keys())
        orig_idx = 0
        while x < n_cols:
            if orig_idx < len(orig_positions) and orig_positions[orig_idx] == x:
                orig_ch = orig_map[x]
                grid_ch = row[x] if x < len(row) else ' '
                if _is_box(orig_ch) or orig_ch in _TRANSPARENT:
                    out_chars.append(grid_ch if grid_ch != ' ' else orig_ch)
                else:
                    out_chars.append(orig_ch)
                x += _dw(orig_ch)
                orig_idx += 1
            else:
                if x < len(row) and row[x] != ' ' and not _is_cjk_shadow(row[x]):
                    out_chars.append(row[x])
                else:
                    out_chars.append(' ')
                x += 1
        result.append(''.join(out_chars).rstrip())
    return result


def _fix_region(region_lines):
    grid, style, parsed_rows = _parse_to_grid(region_lines)
    if style is None:
        return list(region_lines)
    col_map = _cluster_columns(grid, threshold=1)
    _fix_horizontal(grid, style)
    _fix_vertical(grid, col_map, style)
    _fix_corners(grid, style)
    result = _render(grid, style, parsed_rows)
    # Safety net: if fix introduced dead-end corners, revert to original
    if _introduced_dead_ends(region_lines, result):
        return list(region_lines)
    return result


def _introduced_dead_ends(original, fixed):
    DEAD_ENDS = frozenset('╴╶╵╷╸╺╹╻╞╡╥╨')
    orig_text = '\n'.join(original)
    fixed_text = '\n'.join(fixed)
    for ch in DEAD_ENDS:
        if ch in fixed_text and ch not in orig_text:
            return True
    return False


# ============================================================================
# Claude Code skill (embedded)
# ============================================================================

_SKILL_CONTENT = r"""---
name: fixbox
description: Fix malformed ASCII and Unicode box-drawing diagrams in AI output
---

# fixbox

Fix malformed ASCII and Unicode box diagrams (`+-|` and `┌┐└┘├┤┬┴┼│─`) produced
by AI assistants. Repairs unclosed rectangles, misaligned edges, and missing
corners.

## How to use

When the user asks to fix a box diagram, pipe the text through fixbox:

```bash
python3 <(curl -sSL https://raw.githubusercontent.com/Study-ym/fixbox/main/fixbox.py) << 'FIXBOX_INPUT'
<the text containing box diagrams to fix>
FIXBOX_INPUT
```

Or if fixbox.py is available locally:

```bash
python3 fixbox.py << 'FIXBOX_INPUT'
<text>
FIXBOX_INPUT
```

You can also fix a file in place:

```bash
python3 fixbox.py path/to/file.md
```
"""


def _install_skill(target_dir_str):
    target = Path(target_dir_str).resolve()
    skills_dir = target / '.claude' / 'skills'
    skills_dir.mkdir(parents=True, exist_ok=True)
    skill_path = skills_dir / 'fixbox.md'
    if skill_path.exists():
        print(f'fixbox: updating existing skill at {skill_path}', file=sys.stderr)
    skill_path.write_text(_SKILL_CONTENT)
    print(f'fixbox: skill installed to {skill_path}', file=sys.stderr)
    print('You can now use /fixbox in Claude Code.', file=sys.stderr)


# ============================================================================
# CLI
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        prog='fixbox',
        description='Fix malformed ASCII and Unicode box-drawing diagrams.',
    )
    parser.add_argument(
        'files', nargs='*', default=None,
        help='Files to fix (use - for stdin)',
    )
    parser.add_argument('-i', '--in-place', action='store_true', default=None)
    parser.add_argument('-o', '--output', metavar='FILE')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--ascii', action='store_true', dest='force_ascii')
    parser.add_argument('--install-skill', action='store_true')
    parser.add_argument('--skill-dir', metavar='DIR', default='.')
    parser.add_argument('--version', action='version', version=f'fixbox {__version__}')

    args = parser.parse_args()

    if args.install_skill:
        _install_skill(args.skill_dir)
        return

    if args.in_place is None and args.output is None:
        args.in_place = bool(args.files and args.files != ['-'])

    if not args.files:
        text = sys.stdin.read()
        fixed = fix_text(text)
        if args.check:
            sys.exit(0 if text == fixed else 1)
        sys.stdout.write(fixed)
    elif args.files == ['-']:
        text = sys.stdin.read()
        fixed = fix_text(text)
        if args.check:
            sys.exit(0 if text == fixed else 1)
        sys.stdout.write(fixed)
    elif args.output:
        if len(args.files) != 1:
            print('error: --output requires exactly one input file', file=sys.stderr)
            sys.exit(2)
        original = Path(args.files[0]).read_text()
        fixed = fix_text(original)
        if args.check:
            sys.exit(0 if original == fixed else 1)
        Path(args.output).write_text(fixed)
    elif args.check:
        exit_code = 0
        for path_str in args.files:
            p = Path(path_str)
            text = p.read_text() if p.is_file() else path_str
            if fix_text(text) != text:
                print(path_str)
                exit_code = 1
        sys.exit(exit_code)
    else:
        exit_code = 0
        for path_str in args.files:
            p = Path(path_str)
            if not p.is_file():
                print(f'fixbox: {path_str}: no such file', file=sys.stderr)
                exit_code = 1
                continue
            original = p.read_text()
            fixed = fix_text(original)
            if original != fixed:
                p.write_text(fixed)
                print(f'fixbox: fixed {path_str}', file=sys.stderr)
        sys.exit(exit_code)


if __name__ == '__main__':
    main()
