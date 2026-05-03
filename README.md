# fixbox

*[中文](#中文)*

Fix malformed ASCII and Unicode box-drawing diagrams produced by AI assistants.

AI often generates box diagrams using `+-|` or `┌┐└┘├┤┬┴┼│─` that are unclosed, misaligned, or missing corners. fixbox repairs them automatically.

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

Two steps (no pip, no terminal, no git clone):

```
/plugin marketplace add https://github.com/Study-ym/fixbox.git
/plugin install fixbox@fixbox
```

> **Note:** If you encounter SSH authentication errors with the `owner/repo` format, use the full HTTPS URL instead.

After installation, type `/fixbox` to repair box diagrams anytime.

## Usage

Type `/fixbox` in Claude Code to repair box diagrams in the current conversation.

You can also run it standalone (requires Python 3.9+):

```bash
# Pipe text through fixbox
echo "+----+\n|    |\n+----" | python3 fixbox.py

# Fix a file in place
python3 fixbox.py diagram.md

# Run directly from GitHub
curl -sSL https://raw.githubusercontent.com/Study-ym/fixbox/main/fixbox.py | python3 - << 'EOF'
+----+
|    |
+----
EOF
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

---

## 中文

fixbox 修复 AI 生成的不规整 ASCII / Unicode 框图。

AI 助手经常用 `+-|` 或 `┌┐└┘├┤┬┴┼│─` 画框图，但常常不闭合、竖线对不齐、缺角。fixbox 自动检测并修复这些问题。

## 效果

```
修复前:                          修复后:
+----+                           +----+
|    |                           |    |
+----                            +----+
```

```
修复前:                          修复后:
┌────┐                           ┌────┐
│ hi │                           │ hi │
└────                            └────┘
```

## 在 Claude Code 中安装

两步完成（不需要 pip、终端、git clone）：

```
/plugin marketplace add https://github.com/Study-ym/fixbox.git
/plugin install fixbox@fixbox
```

> **注意：** 如果使用 `owner/repo` 格式遇到 SSH 认证错误，请使用完整 HTTPS URL。

安装完成后，输入 `/fixbox` 即可使用。

## 使用方式

在 Claude Code 中输入 `/fixbox`，即可修复当前对话中的框图。

也可以独立运行（需要 Python 3.9+）：

```bash
# 管道输入
echo "+----+\n|    |\n+----" | python3 fixbox.py

# 修复文件
python3 fixbox.py diagram.md

# 从 GitHub 直接运行
curl -sSL https://raw.githubusercontent.com/Study-ym/fixbox/main/fixbox.py | python3 - << 'EOF'
+----+
|    |
+----
EOF
```

Markdown 表格自动识别，不会被误改。

## 算法

fixbox 使用**网格重建法**：

1. **区域检测** — 找到连续的框图字符块，排除 Markdown 表格
2. **网格解析** — 将文本映射到 2D 显示网格（正确处理中文宽度）
3. **列聚类** — 将相近的竖线位置归并，修复不对齐
4. **水平修复** — 确保横线两端有 `+`，中间用 `-` 连接
5. **垂直修复** — 在同一列簇的角之间用 `|` 连接
6. **转角选择** — 根据四方向连通性选择正确的 Unicode 制表符

支持 ASCII（`+-|`）和 Unicode（`┌┐└┘├┤┬┴┼│─` 及粗线/双线变体）。

## 开源协议

MIT
