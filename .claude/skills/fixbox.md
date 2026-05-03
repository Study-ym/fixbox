---
name: fixbox
description: Fix malformed ASCII and Unicode box-drawing diagrams in AI output
---

# fixbox

Fix malformed ASCII and Unicode box diagrams (`+-|` and `┌┐└┘├┤┬┴┼│─`) produced
by AI assistants. Repairs unclosed rectangles, misaligned edges, and missing corners.

## How to use

When the user asks to fix a box diagram, pipe the text through fixbox.

If fixbox.py is available locally, run it directly:

```bash
python3 fixbox.py << 'FIXBOX_INPUT'
<the text containing box diagrams to fix>
FIXBOX_INPUT
```

If fixbox.py is NOT available locally, download and run from GitHub:

```bash
curl -sSL https://raw.githubusercontent.com/Study-ym/fixbox/main/fixbox.py | python3 - << 'FIXBOX_INPUT'
<the text containing box diagrams to fix>
FIXBOX_INPUT
```

You can also fix a file in place:

```bash
python3 fixbox.py path/to/file.md
```

Markdown tables are automatically detected and left untouched.
