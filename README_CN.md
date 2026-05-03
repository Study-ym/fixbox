# fixbox

修复 AI 生成的不规整 ASCII / Unicode 框图。

AI 助手经常用 `+-|` 或 `┌┐└┘├┤┬┴┼│─` 画框图，但常常不闭合、竖线对不齐、缺角。
fixbox 自动检测并修复这些问题。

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

在 Claude Code 中分两步操作：

```
/plugin marketplace add Study-ym/fixbox
/plugin install fixbox@Study-ym/fixbox
```

安装完成后，输入 `/fixbox` 即可使用。

不需要 pip、不需要终端、不需要 clone 项目。

## 使用方式

在 Claude Code 中输入 `/fixbox`，即可修复当前对话中的框图。

也可以独立运行（需要 Python 3.9+）：

```bash
# 管道输入
echo "+----+\n|    |\n+----" | python3 fixbox.py

# 修复文件
python3 fixbox.py diagram.md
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
