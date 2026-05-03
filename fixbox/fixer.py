"""
Core box-fixing algorithm: grid reconstruction.

1. Detect box regions in text (excluding Markdown tables)
2. Parse each region into a display-aware 2D grid
3. Find anchor nodes (+, unicode corners)
4. Cluster nearby column positions for alignment
5. Fill horizontal edges (-) between paired anchors on each row
6. Fill vertical edges (|) between paired anchors in each column cluster
7. Select correct corner characters based on 4-direction connectivity
"""

from collections import defaultdict
from statistics import median

from .unicode_map import (
    HORIZONTAL, VERTICAL, CORNER,
    is_horizontal, is_vertical, is_corner, is_box_char,
    display_width, detect_style, select_corner,
    _CJK_SHADOW, is_cjk_shadow,
)
from .tables import find_table_lines

# Characters that are "transparent" — box lines can overwrite them
_TRANSPARENT = {' ', '\t'}


def fix_text(text: str) -> str:
    """Fix all box-drawing diagrams in *text*. Main entry point."""
    lines = text.split('\n')
    regions = _find_regions(lines)
    result = list(lines)
    for start, end in reversed(regions):
        fixed = _fix_region(result[start:end])
        result[start:end] = fixed
    return '\n'.join(result)


# ---------------------------------------------------------------------------
# Region detection
# ---------------------------------------------------------------------------

def _find_regions(lines):
    """Return (start, end) pairs for contiguous box-drawing regions."""
    n = len(lines)
    table_lines = find_table_lines(lines)
    is_box_line = [False] * n
    for i, line in enumerate(lines):
        if i in table_lines:
            continue
        if any(is_box_char(ch) for ch in line):
            is_box_line[i] = True

    regions = []
    i = 0
    while i < n:
        if is_box_line[i]:
            start = i
            while i < n and is_box_line[i]:
                i += 1
            # Include 1 context line above and below (for edge detection)
            ctx_start = max(0, start - 1)
            ctx_end = min(n, i + 1)
            regions.append((ctx_start, ctx_end))
        else:
            i += 1
    return regions


# ---------------------------------------------------------------------------
# Grid parsing
# ---------------------------------------------------------------------------

def _parse_to_grid(region_lines):
    """
    Parse region lines into a uniform 2D grid indexed by (row, display_col).

    Returns (grid, style) where grid[row][col] is a character and style
    is one of 'ascii', 'light', 'heavy', 'double'.
    """
    # First pass: collect all display positions
    parsed_rows = []          # [(display_x, char), ...] per row
    all_chars = []            # flat list for style detection
    max_width = 0

    for line in region_lines:
        cells = []
        x = 0
        for ch in line:
            cells.append((x, ch))
            x += display_width(ch)
        parsed_rows.append(cells)
        all_chars.extend(ch for _, ch in cells)
        if x > max_width:
            max_width = x

    style = detect_style([all_chars])

    # Build uniform grid: every row has exactly max_width columns
    # CJK characters occupy 2 display columns; fill the second column
    # with a sentinel so the fixer won't overwrite it.
    grid = []
    for cells in parsed_rows:
        row = [' '] * max_width
        for x, ch in cells:
            if x < max_width:
                row[x] = ch
                dw = display_width(ch)
                if dw == 2 and x + 1 < max_width:
                    row[x + 1] = _CJK_SHADOW
        grid.append(row)

    return grid, style, parsed_rows


# ---------------------------------------------------------------------------
# Column clustering
# ---------------------------------------------------------------------------

def _cluster_columns(grid, threshold=2):
    """
    Find all display columns that contain vertical box chars,
    cluster nearby columns, return dict mapping col → canonical_col.
    """
    n_rows = len(grid)
    if n_rows == 0:
        return {}
    n_cols = max(len(r) for r in grid)

    all_cols = set()
    for r in range(n_rows):
        row = grid[r]
        for c in range(min(n_cols, len(row))):
            ch = row[c]
            if is_corner(ch) or is_vertical(ch):
                all_cols.add(c)

    if not all_cols:
        return {}

    clusters = _cluster_values(sorted(all_cols), threshold)
    col_map = {}
    for group in clusters:
        canonical = int(median(group))
        for c in group:
            col_map[c] = canonical
    return col_map


def _cluster_values(values, threshold):
    """Group nearby integers into clusters."""
    if not values:
        return []
    values = sorted(set(values))
    groups = [[values[0]]]
    for v in values[1:]:
        if v - groups[-1][-1] <= threshold:
            groups[-1].append(v)
        else:
            groups.append([v])
    return groups


# ---------------------------------------------------------------------------
# Horizontal fixing
# ---------------------------------------------------------------------------

def _fix_horizontal(grid, style):
    """
    For every row: locate horizontal segments (runs of -) and ensure
    they are terminated by + at both ends.  Then fill - between every
    consecutive pair of + on the same row that was originally connected.
    """
    n_rows = len(grid)
    if n_rows == 0:
        return
    n_cols = max(len(r) for r in grid)

    # Pad right side for + insertion room
    n_cols += 1
    for row in grid:
        if len(row) < n_cols:
            row.extend([' '] * (n_cols - len(row)))

    for r in range(n_rows):
        row = grid[r]

        # --- Left-side cap: if row starts with - instead of +, convert it ---
        for c in range(n_cols):
            ch = row[c]
            if is_corner(ch):
                break
            if is_horizontal(ch):
                # First horizontal char without preceding corner — make it a +
                row[c] = '+'
                break

        # --- Scan for horizontal runs and cap them with + on the right ---
        in_run = False
        run_start = None
        for c in range(n_cols):
            ch = row[c]
            if is_horizontal(ch) or is_corner(ch):
                if not in_run:
                    run_start = c
                    in_run = True
            else:
                if in_run:
                    # Put + at current position c if run doesn't already end with +
                    if run_start is not None \
                            and not is_corner(row[c - 1]) \
                            and row[c] in _TRANSPARENT:
                        row[c] = '+'
                    in_run = False
                    run_start = None

        # Safety net for run extending to line end
        if in_run and run_start is not None:
            last = n_cols - 1
            if not is_corner(row[last]) and row[last] in _TRANSPARENT:
                row[last] = '+'

        # --- Connect paired + with - fill ---
        plus_cols = [c for c in range(n_cols) if is_corner(row[c])]
        plus_cols.sort()

        for i in range(len(plus_cols) - 1):
            left, right = plus_cols[i], plus_cols[i + 1]
            has_h = any(is_horizontal(row[c]) for c in range(left + 1, right))
            if not has_h:
                continue
            for c in range(left + 1, right):
                if row[c] in _TRANSPARENT:
                    row[c] = _h_char(style)


# ---------------------------------------------------------------------------
# Vertical fixing
# ---------------------------------------------------------------------------

def _fix_vertical(grid, col_map, style):
    """
    For every column cluster: connect consecutive + with | fill,
    provided there is evidence of a vertical connection.
    """
    n_rows = len(grid)
    if n_rows == 0:
        return
    n_cols = max(len(r) for r in grid)

    # Group + positions by canonical column
    canon_to_rows = defaultdict(list)
    for r in range(n_rows):
        row = grid[r]
        for c in range(min(n_cols, len(row))):
            if is_corner(row[c]):
                canonical = col_map.get(c, c)
                canon_to_rows[canonical].append(r)

    for canonical_col, rows in canon_to_rows.items():
        rows = sorted(set(rows))
        for i in range(len(rows) - 1):
            top, bottom = rows[i], rows[i + 1]
            gap = bottom - top - 1
            if gap <= 0:
                continue

            # Evidence of vertical connection
            has_v = any(
                is_vertical(grid[r][canonical_col])
                or is_corner(grid[r][canonical_col])
                for r in range(top + 1, bottom)
                if canonical_col < len(grid[r])
            )

            if not has_v and gap <= 15:
                # No existing | — check if top and bottom rows share another
                # + column, implying they belong to the same box structure.
                top_cols = {c for c in range(len(grid[top]))
                            if is_corner(grid[top][c])}
                bottom_cols = {c for c in range(len(grid[bottom]))
                               if is_corner(grid[bottom][c])}
                # Require same corner count to avoid phantom connections
                # when CJK characters shift the right edge of a content row.
                if len(top_cols) == len(bottom_cols) \
                        and len(top_cols & bottom_cols) >= 2:
                    has_v = True

            if not has_v:
                continue

            # Fill |
            for r in range(top + 1, bottom):
                row = grid[r]
                if canonical_col < len(row) and row[canonical_col] in _TRANSPARENT:
                    # Don't fill if the row already has a vertical edge
                    # at an adjacent column (within clustering threshold).
                    nearby = range(max(0, canonical_col - 1),
                                   min(len(row), canonical_col + 2))
                    has_nearby_v = any(
                        c != canonical_col and (is_vertical(row[c]) or is_corner(row[c]))
                        for c in nearby
                    )
                    if not has_nearby_v:
                        row[canonical_col] = _v_char(style)


# ---------------------------------------------------------------------------
# Corner character selection
# ---------------------------------------------------------------------------

def _fix_corners(grid, style):
    """Replace '+' with appropriate Unicode corner character per connectivity."""
    if style == 'ascii':
        return  # ASCII uses '+' everywhere

    n_rows = len(grid)
    n_cols = max(len(r) for r in grid)

    for r in range(n_rows):
        row = grid[r]
        for c in range(min(n_cols, len(row))):
            if row[c] not in CORNER:
                continue
            top = r > 0 and c < len(grid[r - 1]) and grid[r - 1][c] in VERTICAL | CORNER
            bottom = r + 1 < n_rows and c < len(grid[r + 1]) and grid[r + 1][c] in VERTICAL | CORNER
            left = c > 0 and row[c - 1] in HORIZONTAL | CORNER
            right = c + 1 < len(row) and row[c + 1] in HORIZONTAL | CORNER
            row[c] = select_corner(top, bottom, left, right, style)


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def _render(grid, style, parsed_rows, region_lines):
    """
    Reconstruct text lines from the fixed grid, preserving original
    non-box content and CJK character widths.
    """
    n_rows = len(grid)
    n_cols = max(len(r) for r in grid) if grid else 0

    result = []
    for r in range(n_rows):
        row = grid[r]
        orig_cells = parsed_rows[r]  # [(display_x, char), ...]

        # Map: display_x -> original char
        orig_map = {x: ch for x, ch in orig_cells}

        # Build output by walking display positions
        out_chars = []
        x = 0
        orig_positions = sorted(orig_map.keys())
        orig_idx = 0

        while x < n_cols:
            if orig_idx < len(orig_positions) and orig_positions[orig_idx] == x:
                # At an original character position
                orig_ch = orig_map[x]
                grid_ch = row[x] if x < len(row) else ' '
                if is_box_char(orig_ch) or orig_ch in _TRANSPARENT:
                    # Box char or whitespace: use fixed version if available
                    if grid_ch != ' ' and grid_ch != orig_ch:
                        out_chars.append(grid_ch)
                    elif grid_ch != ' ':
                        out_chars.append(grid_ch)
                    else:
                        out_chars.append(orig_ch)
                else:
                    # Non-box content: preserve original
                    out_chars.append(orig_ch)
                x += display_width(orig_ch)
                orig_idx += 1
            else:
                # Gap between original positions: check for inserted box char
                if x < len(row) and row[x] != ' ' and not is_cjk_shadow(row[x]):
                    out_chars.append(row[x])
                else:
                    out_chars.append(' ')
                x += 1

        line = ''.join(out_chars).rstrip()
        result.append(line)

    return result


# ---------------------------------------------------------------------------
# Main fix for a single region
# ---------------------------------------------------------------------------

def _fix_region(region_lines):
    """Fix box diagrams in one region, return fixed lines."""
    grid, style, parsed_rows = _parse_to_grid(region_lines)

    # No box characters found — return unchanged
    if style is None:
        return list(region_lines)

    col_map = _cluster_columns(grid, threshold=1)
    _fix_horizontal(grid, style)
    _fix_vertical(grid, col_map, style)
    _fix_corners(grid, style)

    result = _render(grid, style, parsed_rows, region_lines)

    # Safety net: if the fix introduced dead-end corners (half-lines)
    # that weren't in the input, the fix likely made things worse.
    # Revert to original in that case.
    if _introduced_dead_ends(region_lines, result):
        return list(region_lines)

    return result


def _introduced_dead_ends(original, fixed):
    """
    Return True if the fix introduced dead-end corner characters
    (╴ ╶ ╵ ╷ ╸ ╺ ╹ ╻ ╞ ╡ ╥ ╨) that weren't in the original.
    These indicate orphaned connections and a failed fix.
    """
    DEAD_ENDS = frozenset('╴╶╵╷╸╺╹╻╞╡╥╨')
    orig_text = '\n'.join(original)
    fixed_text = '\n'.join(fixed)
    for ch in DEAD_ENDS:
        if ch in fixed_text and ch not in orig_text:
            return True
    return False


# ---------------------------------------------------------------------------
# Character helpers
# ---------------------------------------------------------------------------

def _h_char(style):
    """Return the horizontal line character for a given style."""
    return {'ascii': '-', 'light': '─', 'heavy': '━', 'double': '═'}.get(style, '-')


def _v_char(style):
    """Return the vertical line character for a given style."""
    return {'ascii': '|', 'light': '│', 'heavy': '┃', 'double': '║'}.get(style, '|')
