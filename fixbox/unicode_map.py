"""
Unicode box-drawing character support for fixbox.

Detects Unicode box-drawing characters, normalizes them to ASCII for
internal processing, and renders back to appropriate Unicode characters
based on 4-direction connectivity.
"""

import unicodedata

# --- Character classification ---

ASCII_H = frozenset({'-'})      # horizontal
ASCII_V = frozenset({'|'})      # vertical
ASCII_C = frozenset({'+'})      # corner / intersection
ASCII_BOX = ASCII_H | ASCII_V | ASCII_C

# Light set (most common from AI output)
UNI_H_LIGHT = frozenset({'─'})
UNI_V_LIGHT = frozenset({'│'})
UNI_C_LIGHT = frozenset({
    '┌', '┐', '└', '┘',   # corners: TL, TR, BL, BR
    '├', '┤', '┬', '┴', '┼',  # T-junctions & cross
})

# Heavy set
UNI_H_HEAVY = frozenset({'━'})
UNI_V_HEAVY = frozenset({'┃'})
UNI_C_HEAVY = frozenset({
    '┏', '┓', '┗', '┛',
    '┣', '┫', '┳', '┻', '╋',
})

# Double set
UNI_H_DOUBLE = frozenset({'═'})
UNI_V_DOUBLE = frozenset({'║'})
UNI_C_DOUBLE = frozenset({
    '╔', '╗', '╚', '╝',
    '╠', '╣', '╦', '╩', '╬',
})

UNI_H = UNI_H_LIGHT | UNI_H_HEAVY | UNI_H_DOUBLE
UNI_V = UNI_V_LIGHT | UNI_V_HEAVY | UNI_V_DOUBLE
UNI_C = UNI_C_LIGHT | UNI_C_HEAVY | UNI_C_DOUBLE
UNI_BOX = UNI_H | UNI_V | UNI_C

# Unified sets
HORIZONTAL = ASCII_H | UNI_H
VERTICAL = ASCII_V | UNI_V
CORNER = ASCII_C | UNI_C
ALL_BOX = HORIZONTAL | VERTICAL | CORNER


def is_box_char(ch: str) -> bool:
    """Check if a character is any box-drawing character."""
    return ch in ALL_BOX


def is_horizontal(ch: str) -> bool:
    return ch in HORIZONTAL


def is_vertical(ch: str) -> bool:
    return ch in VERTICAL


def is_corner(ch: str) -> bool:
    return ch in CORNER


# Sentinel placed at the second display column of CJK characters
# to prevent the fixer from overwriting "shadow" positions.
_CJK_SHADOW = '\x00'


def display_width(ch: str) -> int:
    """Return the display width of a character (1 or 2 for CJK)."""
    ea = unicodedata.east_asian_width(ch)
    return 2 if ea in ('W', 'F') else 1


def is_cjk_shadow(ch: str) -> bool:
    """Check if a grid cell is a CJK shadow guard position."""
    return ch == _CJK_SHADOW


def detect_style(region: list[list[str]]) -> str:
    """
    Detect the predominant box-drawing style in a region.
    Returns 'ascii', 'light', 'heavy', or 'double'.
    """
    counts = {'ascii': 0, 'light': 0, 'heavy': 0, 'double': 0}
    for row in region:
        for ch in row:
            if ch in ASCII_BOX:
                counts['ascii'] += 1
            elif ch in UNI_C_LIGHT | UNI_H_LIGHT | UNI_V_LIGHT:
                counts['light'] += 1
            elif ch in UNI_C_HEAVY | UNI_H_HEAVY | UNI_V_HEAVY:
                counts['heavy'] += 1
            elif ch in UNI_C_DOUBLE | UNI_H_DOUBLE | UNI_V_DOUBLE:
                counts['double'] += 1
    # If any unicode box chars present, return the most common non-ascii style
    total_uni = counts['light'] + counts['heavy'] + counts['double']
    if total_uni == 0:
        return 'ascii'
    best = max(['light', 'heavy', 'double'], key=lambda k: counts[k])
    return best if counts[best] > 0 else 'light'


# Mapping from 4-direction connectivity bits (top, bottom, left, right)
# to Unicode box-drawing characters.
# 1 = connected in that direction, 0 = not connected.
_UNICODE_LIGHT = {
    # Corners: top,bottom,left,right → char
    (0, 1, 0, 1): '┌',   # down + right → ┌
    (0, 1, 1, 0): '┐',   # down + left  → ┐
    (1, 0, 0, 1): '└',   # up + right   → └
    (1, 0, 1, 0): '┘',   # up + left    → ┘
    # T-junctions
    (1, 1, 0, 1): '├',   # up, down, right → ├
    (1, 1, 1, 0): '┤',   # up, down, left  → ┤
    (1, 0, 1, 1): '┴',   # up, left, right → ┴
    (0, 1, 1, 1): '┬',   # down, left, right → ┬
    # Cross
    (1, 1, 1, 1): '┼',
    # Straights
    (1, 1, 0, 0): '│',
    (0, 0, 1, 1): '─',
    # Dead ends
    (1, 0, 0, 0): '╵',
    (0, 1, 0, 0): '╷',
    (0, 0, 1, 0): '╴',
    (0, 0, 0, 1): '╶',
}

_UNICODE_HEAVY = {
    (0, 1, 0, 1): '┏', (0, 1, 1, 0): '┓', (1, 0, 0, 1): '┗',
    (1, 0, 1, 0): '┛', (1, 1, 0, 1): '┣', (1, 1, 1, 0): '┫',
    (1, 0, 1, 1): '┻', (0, 1, 1, 1): '┳', (1, 1, 1, 1): '╋',
    (1, 1, 0, 0): '┃', (0, 0, 1, 1): '━',
    (1, 0, 0, 0): '╹', (0, 1, 0, 0): '╻', (0, 0, 1, 0): '╸',
    (0, 0, 0, 1): '╺',
}

_UNICODE_DOUBLE = {
    (0, 1, 0, 1): '╔', (0, 1, 1, 0): '╗', (1, 0, 0, 1): '╚',
    (1, 0, 1, 0): '╝', (1, 1, 0, 1): '╠', (1, 1, 1, 0): '╣',
    (1, 0, 1, 1): '╩', (0, 1, 1, 1): '╦', (1, 1, 1, 1): '╬',
    (1, 1, 0, 0): '║', (0, 0, 1, 1): '═',
    (1, 0, 0, 0): '╨', (0, 1, 0, 0): '╥', (0, 0, 1, 0): '╞',
    (0, 0, 0, 1): '╡',
}

_STYLE_MAPS = {
    'light': _UNICODE_LIGHT,
    'heavy': _UNICODE_HEAVY,
    'double': _UNICODE_DOUBLE,
}


def select_corner(top: bool, bottom: bool, left: bool, right: bool,
                  style: str = 'light') -> str:
    """
    Select the correct Unicode box-drawing character for a junction
    with given connectivity in four directions.

    Args:
        top: Connected upward.
        bottom: Connected downward.
        left: Connected leftward.
        right: Connected rightward.
        style: 'light', 'heavy', or 'double'.

    Returns:
        The appropriate Unicode character.
    """
    bits = (
        1 if top else 0,
        1 if bottom else 0,
        1 if left else 0,
        1 if right else 0,
    )
    char_map = _STYLE_MAPS.get(style, _UNICODE_LIGHT)
    ch = char_map.get(bits)
    if ch is not None:
        return ch
    # Fallback: try to infer from partial connectivity
    if not any(bits):
        return '┼'
    return '+'
