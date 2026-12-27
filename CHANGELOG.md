# 知序 · MathCraft 更新记录

## 2.5　数学绘图

- `plots=tikz` 提供坐标平面、向量和线性变换。选择 `plots=true` 后再加载 PGFPlots，使用函数曲线、切线、两曲线间阴影和旋转曲面组件。
- 提供正态密度、指数密度与分布函数，支持黑白打印时的线型区分。见[三科绘图示例](examples/plots.tex)。
- 测试核对宏包的加载条件、矢量图的阴影面积和曲面尺寸、黑白样张及解析图的学生版可见性。默认逐项测试，`--jobs` 可调整同时编译的样张数。

## 2.4　出版与打印

- 新增彩色、黑白和省纸设置，支持 A4、ISO B5、单面、双面与装订边距。双面时页眉、版本标记和目录链接随奇偶页换侧。
- 书籍支持极简封面、无封面、单栏或双栏目录、分隔扉页和返回目录链接。原有四款封面继续使用。
- 可自动收录例题、带编号的定理类环境和自动编号的公式。导出检查使用实际版心、纸张及索引跳转信息。见[打印示例](examples/printing.tex)。
- 简写题目允许在解答结束和整题结束之间留空行。只有空行的题干或解答会提示补写内容。

## 2.3　整题简写与数学命令

- 用 `question` 包含题干和一个 `solution`，支持题型、标题、交叉引用、留白档位及自动选择题留白。传统环境继续使用同一套排版和双版检查逻辑。
- `math-shortcuts=true` 按需注册微分、秩、转置、期望、方差、协方差、绝对值和范数命令。导言区已有定义优先，保留带前缀的完整命令。
- `preset=worksheet|lecture|review` 提供三组简洁设置，后写的单项参数优先。见[三科示例](examples/questions.tex)。

## 2.2　分层讲解与集中解析

- `solutions=inline|section|chapter|end` 控制解析位置，默认仍逐题讲解。集中的解答可跳回原题，在 `answerblock` 中也可点击题号查看解析。
- 多解法自动编号，提供分析、提示、注意、易错提醒、评注、小结和推广等教师专用环境。
- `answer-key=true` 在解析版末尾增加答案速查。标准字母选择题可读取星号标记，其他题使用 `\FinalAnswer{...}`。详见[分层解析示例](examples/teaching.tex)。
- 导出时核对解析与速查表的题目顺序，检查时继续核对实际 PDF 链接、书签和学生版可见性。

## 2.1　作答区与公式排版

- `answer-mode=fixed` 固定作答高度，默认 `adaptive` 继续分配页内余量。`answer-style` 可选 `blank`、`lines`、`grid`，每问可用 `\MathCraftSubquestion[高度][样式]{题干}` 单独指定。
- `paging=flow` 允许长题分页。`question-align=hanging`、`number-width` 和 `question-label` 调整题号与续行，检查器同时核对实际印刷题号。
- 使用 `MathCraftAlign` 或无编号的 `MathCraftAlign*` 明确指定断行位置。`\MathCraftFitMath` 按需缩小宽矩阵。
- [演示入口](MathCraft-examples.tex)与[进阶手册](MathCraft-advanced.tex)独立于旧主文件。

## 2.0　独立排版模块

- 使用标准 `book` 文档类。MathCraft 自己处理中文篇章、目录、教学环境、选择题、圈号和计数器，保留原有的三种模式、字体方案和双版导出方式。
- 选择题先保存排版结果再测量宽度，选项里的计数器只会递增一次。较高的插图按首行对齐，避免自动排版遗漏图片。
- 保留旧版辅助文件的读取能力。可选的汉仪大宋缺失时，错题标题仍使用 Fandol 宋体粗体。
- 增加 [独立回归检查](tests/regression.py)，可以用 `--full` 检查手册和便携字体，用 `--fields` 核验错题题头的 27 种显示组合。

升级方法、适用范围和历史组件说明见 [README](README.md#从旧版升级到-2x)。
