# fixbox

Fix malformed ASCII and Unicode box-drawing diagrams produced by AI assistants.

AI often generates box diagrams using `+-|` or `┌┐└┘├┤┬┴┼│─` that are
unclosed, misaligned, or missing corners. fixbox repairs them automatically.

## Before → After

```
Before:                          After:
+----+                           +----+
|    |                           |    |
+----                            +----+
```

```
Before:                          After:
┌────┐                           ┌────┐
│ hi │                           │ hi │
└────                            └────┘
```

## Install in Claude Code

Two steps in Claude Code:

```
/plugin marketplace add Study-ym/fixbox
/plugin install fixbox@Study-ym/fixbox
```

After installation, type `/fixbox` to repair box diagrams anytime.

That's it. No pip, no terminal, no clone.

## Usage

Type `/fixbox` in Claude Code to repair box diagrams in the current conversation.

You can also run it standalone (requires Python 3.9+):

```bash
# Pipe text through fixbox
echo "+----+\n|    |\n+----" | python3 fixbox.py

# Fix a file
python3 fixbox.py diagram.md
```

Markdown tables are automatically detected and left untouched.

## How it works

fixbox uses a **grid reconstruction** algorithm:

1. **Region detection** — finds blocks of box-drawing characters, excludes Markdown tables
2. **Grid parsing** — maps text to a 2D display grid (handles CJK character widths)
3. **Column clustering** — groups nearby vertical lines to fix misalignment
4. **Horizontal fixing** — ensures `-` runs are capped with `+` at both ends
5. **Vertical fixing** — connects paired corners in the same column with `|`
6. **Corner selection** — picks the correct Unicode box character from 4-direction connectivity

Supports ASCII (`+-|`) and Unicode (`┌┐└┘├┤┬┴┼│─`, heavy, double variants).

## License

MIT
