# 知序 · MathCraft

**知识有脉络，学习各有序。**

MathCraft is a LaTeX template for one-on-one mathematics tutoring. A single source produces a student worksheet and a matching edition with worked solutions.

> 这套模板，是我和 ChatGPT 一起完成的。

2026 年 12 月 15 日，我们给这套讲义模板取名「知序 · MathCraft」。随附的线性代数小专题从矩阵零乘积出发，串起分块、齐次方程组和矩阵的秩。

## 三个目录

| 目录 | 用途 |
| --- | --- |
| [content/](content/) | 编辑讲义正文。新增专题时，在 [handout.tex](handout.tex) 中按授课顺序写入 `\input{content/文件名}` |
| [template/](template/) | 调整版式、字号、题记和封面，维护第三方组件及检查脚本 |
| [output/](output/) | 编译后在此查看两版 PDF。日志、中间文件和检查报告在 `output/build/` |

## 第一次编译

1. 保留完整目录和根目录的 `.latexmkrc`。安装包含 XeLaTeX、latexmk 和中文支持的 TeX Live。当前已在 Windows 和 TeX Live 2025 环境测试。
2. 默认使用 MathTime Pro 2 Lite。若未安装，请将 [handout.tex](handout.tex) 的首个文档类命令改为 `\documentclass{mathcraft}`。如果使用 `[mtpro2]`，请确保宏包、字形、度量和字体映射均已安装。
3. 用 TeXstudio 打开 [handout.tex](handout.tex)，按 **F6**。首次运行可能提示确认项目编译指令。项目调用 latexmk，在当前编译进程中优先加载随附模块，随后用 XeLaTeX 排出两版。

| 文件 | 用途 |
| --- | --- |
| `output/handout-blank.pdf` | 学生版。选择题括号留空，解答区保留书写空间 |
| `output/handout-full.pdf` | 解析版。选择题标红答案，保留分析、推导与评注 |
| `output/build/handout-check.txt` | 安装检查依赖后生成的两版核对结果 |

在命令行使用时，从工程根目录运行 `latexmk handout.tex`。直接运行 `xelatex handout.tex` 会绕过模板配置与双版编译。

## 从示例开始

打开 [矩阵的零乘积](content/zero-product.tex)。第一道题展示选择题和分析框，第二道题展示证明思路和评注。每道题在 `answerblock` 内只写一次，题干放在 `example`，解析放在 `solution`。

- `\item*` 标记正确选项。模板自动生成题干右侧的括号，选项按可用宽度分栏。
- `\begin{solution}[medium]` 选择作答区档位。可选 `choice`、`small`、`medium`、`large`、`proof`、`composite`、`none`，也可直接填写 `4cm`。
- `\sourceanalysis` 只在解析版显示。只想让教师或解题者看到的文字要放在 `solution` 内。`methodsummary` 在两版中都显示。
- `ChapterMap` 根据节点文字测量布局。用 `\MapMain`、`\MapBranch`、`\MapItem`、`\MapDetail` 表示层级。
- 默认示例以 PDF 书签导航。长讲义可取消入口文件中 `\frontmatter\tableofcontents` 的注释，显示双栏目录。

把自己的课堂资料存放到单独的工程，或放在 Git 忽略的 `content/local/` 下。提交前检查 `git status`，避免包含学生信息、私人笔记和教材原文。新克隆的默认示例无需这些资料即可编译。

## 修改模板

| 文件 | 作用 |
| --- | --- |
| [handout.tex](handout.tex) | 主入口。修改课程名称、封面和正文顺序 |
| [template/mathcraft.cls](template/mathcraft.cls) | 文档类、模板名、标语与共同创作题记 |
| [template/handout-config.sty](template/handout-config.sty) | 字号、行距、选择题、作答高度、导图和页眉开关 |
| [template/figure/](template/figure/) | 封面照片与 ElegantLaTeX 标志。正文插图可放在 `content/` 中 |
| [template/handout-blank.tex](template/handout-blank.tex) 和 [template/handout-full.tex](template/handout-full.tex) | 分别设置学生版和解析版，共用根目录的 `handout.tex` |
| [.latexmkrc](.latexmkrc) | 模块路径、双版编译和检查入口 |
| [template/handout-check.py](template/handout-check.py) | 自动检查脚本 |

从项目根目录运行 `latexmk template/handout-blank.tex` 或 `latexmk template/handout-full.tex` 可单独编译某一版。需要同时生成两版时，在 TeXstudio 打开根目录的 `handout.tex` 按 F6。

Git 保留 `output/.gitignore`，生成的 PDF、SyncTeX 同步文件和编译缓存仅保存在本地。

## 字体和检查

本机采用方正书宋 GBK（FZShuSong-Z01）、方正黑体 GBK（FZHei-B01）和方正楷体 GBK（FZKai-Z03）。缺少其中任一款时，模板会发出警告并使用 ctex 默认中文字体。系统需有可用的中文字体，替换后请核对换行、导图及页码。仓库不含字体安装文件。

可选安装 Python 3 和 PyMuPDF，供编译后检查使用。本机测试版本为 Python 3.13 和 PyMuPDF 1.26.5。

~~~sh
python -m pip install pymupdf
latexmk handout.tex
python -B -X utf8 template/handout-check.py handout
~~~

最后一条命令可单独重新检查已编译的两版。检查项目包括字体与溢出警告、书签、纸面目录（如启用）、例题编号、答题括号、学生版疑似答案和导图节点。脚本只能提示排版异常，题目和解答的数学正确性需要另行核对。

## 组件来源

- [ElegantBook 4.7](https://github.com/ElegantLaTeX/ElegantBook) 提供基础文档类。见 [ElegantBook 许可](template/elegantbook/LICENSE.txt)。
- [exam-zh 0.3.8](https://github.com/xkwxdyy/exam-zh) 提供选择题、圈号和计数器模块。见 [exam-zh 许可](template/exam-zh/LICENSE.txt)。

两组第三方源码按原样保留。共同创作题记指本项目对一对一讲义模板的设计与实现。
