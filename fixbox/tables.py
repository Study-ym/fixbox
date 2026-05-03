"""
Markdown table detection for fixbox.

Prevents false positives on Markdown tables. Uses region-level detection:
if a line is a table separator (|---|...), the surrounding lines that
share the same | count are treated as table rows.
"""

import re

# Pattern: a line that looks like a markdown table separator
# e.g. | --- | --- | or |:---:| ---:|
_TABLE_SEP = re.compile(
    r'^\s*\|'
    r'(\s*:?[-]{3,}:?\s*\|)+'
    r'\s*$'
)


# Inline code: `...`
_INLINE_CODE = re.compile(r'`[^`]*`')


def _visible_pipes(line: str) -> int:
    """Count | characters, ignoring those inside inline code spans."""
    return _INLINE_CODE.sub(' ', line).count('|')


def is_table_separator(line: str) -> bool:
    """Check if a line is a Markdown table separator like |---|----|."""
    return bool(_TABLE_SEP.match(line))


def find_table_lines(lines: list[str]) -> set:
    """
    Find indices of all lines that belong to Markdown tables.

    A table is a contiguous block of lines where:
    - At least one line is a separator (|---|...)
    - Surrounding lines have the same number of visible | and start/end with |
    """
    n = len(lines)
    table_lines = set()

    for i, line in enumerate(lines):
        if not is_table_separator(line):
            continue
        table_lines.add(i)
        pipe_count = _visible_pipes(line)

        # Mark lines above the separator (header)
        j = i - 1
        while j >= 0 and _is_table_row_candidate(lines[j], pipe_count):
            table_lines.add(j)
            j -= 1

        # Mark lines below the separator (data rows)
        j = i + 1
        while j < n and _is_table_row_candidate(lines[j], pipe_count):
            table_lines.add(j)
            j += 1

    return table_lines


def _is_table_row_candidate(line: str, expected_pipes: int) -> bool:
    """Check if a line looks like it belongs to a table with the given pipe count."""
    stripped = line.strip()
    if not stripped.startswith('|') or not stripped.endswith('|'):
        return False
    return _visible_pipes(stripped) == expected_pipes
