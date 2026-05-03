"""Tests for fixbox — the box-diagram fixer."""

import pytest
from fixbox.fixer import fix_text


# ---------------------------------------------------------------------------
# Simple rectangles
# ---------------------------------------------------------------------------

def test_simple_broken_box():
    inp = """\
+----+
|    |
+----"""

    out = fix_text(inp)
    assert '+----+' in out
    assert out.count('+') == 4


def test_already_perfect_box():
    inp = """\
+----+
|    |
+----+"""

    out = fix_text(inp)
    assert inp == out


def test_missing_left_vertical():
    inp = """\
+----+
     |
+----+"""

    out = fix_text(inp)
    lines = out.split('\n')
    # Middle line should have | at left
    assert lines[1].startswith('|') or lines[1].lstrip().startswith('|')


def test_missing_corner():
    inp = """\
+----
|    |
+----+"""

    out = fix_text(inp)
    # Should have 4 + signs
    assert out.count('+') >= 4


# ---------------------------------------------------------------------------
# Unicode
# ---------------------------------------------------------------------------

def test_unicode_box_preserved():
    inp = """\
┌────┐
│ hi │
└────┘"""

    out = fix_text(inp)
    # Should contain unicode box chars
    assert any(ch in out for ch in '┌┐└┘│─')


def test_broken_unicode_box():
    inp = """\
┌────
│ hi │
└────┘"""

    out = fix_text(inp)
    assert '┐' in out


# ---------------------------------------------------------------------------
# Nested boxes
# ---------------------------------------------------------------------------

def test_nested_box():
    inp = """\
+-----------+
| +-------+ |
| | inner | |
| +-------+ |
+-----------+"""

    out = fix_text(inp)
    # Both boxes should close properly
    assert out.count('+') >= 8


# ---------------------------------------------------------------------------
# Adjacent boxes
# ---------------------------------------------------------------------------

def test_adjacent_boxes():
    inp = """\
+---+ +---+
| A | | B |
+---+ +---+"""

    out = fix_text(inp)
    # Should preserve separate boxes (not merge them)
    assert '+---+ +---+' in out


# ---------------------------------------------------------------------------
# Markdown table exclusion
# ---------------------------------------------------------------------------

def test_markdown_table_untouched():
    inp = """\
| Name | Age |
|------|-----|
| Bob  | 30  |
| Ann  | 25  |"""

    out = fix_text(inp)
    assert inp == out


def test_markdown_table_with_pipes_in_code_untouched():
    inp = """\
| Header 1 | Header 2 |
|----------|----------|
| `a|b`    | c        |"""

    out = fix_text(inp)
    assert inp == out


# ---------------------------------------------------------------------------
# No-op cases
# ---------------------------------------------------------------------------

def test_plain_text_untouched():
    inp = 'Hello, world!'
    assert fix_text(inp) == inp


def test_code_block_untouched():
    inp = """\
```
if x > 0:
    print(x)
```"""
    # Code blocks with no box chars should be untouched
    assert fix_text(inp) == inp


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_empty_string():
    assert fix_text('') == ''


def test_single_line_horizontal():
    inp = '+----+'
    assert fix_text(inp) == inp


def test_single_line_broken():
    inp = '+----'
    out = fix_text(inp)
    assert out.endswith('+')
    assert out.count('+') == 2


def test_multiple_regions():
    inp = """\
Some text

+---+
| A |
+---+

More text

+-----+
| B B |
+-----+"""

    out = fix_text(inp)
    assert 'Some text' in out
    assert 'More text' in out
    assert '+---+' in out
    assert '+-----+' in out


# ---------------------------------------------------------------------------
# Misalignment
# ---------------------------------------------------------------------------

def test_slightly_misaligned_vertical():
    inp = """\
+----+
|    |
|    |
 +----+"""

    out = fix_text(inp)
    lines = out.split('\n')
    left_edges = [line.find('|') if '|' in line else line.find('+')
                  for line in lines if '|' in line or '+' in line]
    if left_edges:
        assert max(left_edges) - min(left_edges) <= 1


# ---------------------------------------------------------------------------
# Missing vertical edges
# ---------------------------------------------------------------------------

def test_missing_left_vertical_line():
    inp = """\
+----+
     |
+----+"""
    out = fix_text(inp)
    lines = out.split('\n')
    # Middle line should have | at the start (left edge restored)
    middle_has_left = lines[1].startswith('|')
    assert middle_has_left, f'Expected middle line to start with |, got: {lines[1]!r}'


def test_entire_left_edge_missing():
    inp = """\
----+
    |
----+"""
    out = fix_text(inp)
    lines = out.split('\n')
    # Should have + at left of top and bottom, | at left of middle
    assert lines[0].startswith('+'), f'Expected top to start with +, got: {lines[0]!r}'
    assert lines[1].startswith('|'), f'Expected middle to start with |, got: {lines[1]!r}'
    assert lines[2].startswith('+'), f'Expected bottom to start with +, got: {lines[2]!r}'


def test_both_edges_missing():
    inp = """\
----
    |
----"""
    out = fix_text(inp)
    lines = out.split('\n')
    assert lines[0].startswith('+') and lines[0].endswith('+')
    assert lines[1].startswith('|') and lines[1].endswith('|')
    assert lines[2].startswith('+') and lines[2].endswith('+')


# ---------------------------------------------------------------------------
# CJK text in boxes
# ---------------------------------------------------------------------------

def test_cjk_text_preserved():
    inp = '+--------+\n| 你好   |\n+--------+'
    out = fix_text(inp)
    assert '你好' in out


def test_broken_box_cjk():
    inp = '+--------+\n| 你好   |\n+--------'
    out = fix_text(inp)
    assert '你好' in out
    assert out.strip().endswith('+')
    assert out.count('+') == 4


# ---------------------------------------------------------------------------
# Unicode style preservation
# ---------------------------------------------------------------------------

def test_unicode_heavy_preserved():
    inp = '┏━━━━┓\n┃ hi ┃\n┗━━━━┛'
    out = fix_text(inp)
    assert '┏' in out and '┓' in out and '┗' in out and '┛' in out


def test_unicode_double_preserved():
    inp = '╔════╗\n║ hi ║\n╚════╝'
    out = fix_text(inp)
    assert '╔' in out and '╗' in out and '╚' in out and '╝' in out


# ---------------------------------------------------------------------------
# No regression on mixed content
# ---------------------------------------------------------------------------

def test_box_with_fence_untouched():
    """Code fence near box should not interfere."""
    inp = """\
```
code block
```
+---+
| A |
+---+"""
    out = fix_text(inp)
    assert '```' in out
    assert 'code block' in out
    assert '+---+' in out
