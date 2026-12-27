# 知序 · MathCraft 更新记录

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

升级方法、适用范围和历史组件说明见 [README](README.md#升级到-20)。
