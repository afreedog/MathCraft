# 知序讲义 · 彩色试排

这份草稿保留了两套配色，尚未选定正式方案。两份讲义共用《矩阵的零乘积》，学生版与解析版均可导出。原项目的主文件和默认样式保持不变。

## 换电脑后继续

切换到 `wip/zhixu-handout` 分支。用 TeXstudio 打开仓库根目录下的一个入口，以 XeLaTeX 编译两次。

| 入口 | 预览内容 |
| --- | --- |
| [MathCraft-zhixu-palette.tex](../../MathCraft-zhixu-palette.tex) | 两套配色与色值表 |
| [MathCraft-zhixu-A.tex](../../MathCraft-zhixu-A.tex) | 青绿定义、琥珀色定理、灰蓝色推论 |
| [MathCraft-zhixu-B.tex](../../MathCraft-zhixu-B.tex) | 青绿定义、深蓝色定理、灰蓝色推论 |

A、B 两份讲义默认预览解析版。将入口中的 `\MathCraftOutput{full}` 换成 `\MathCraftOutput{blank}` 即可预览学生版。各入口默认使用 `font=auto`，换电脑后字形与换行可能略有差异。安装完整 TeX Live 后，可选用 `font=portable`。

![定义、定理和推论的彩色对照](palette.png)

## 继续调整

- 在 [mathcraft-zhixu.sty](../../mathcraft-zhixu.sty) 中搜索 `ZXAmber` 或 `ZXBlue` 调整颜色。修改色值时同步更新对照页内印出的色号。
- 两套样张沿用[原有专题](../../content/zero-product.tex)，[第二页](equality.tex)补充了定义、定理、证明和例题。
- 试排仅适用于 MathCraft 2.5 的 `handout` 模式。本次核对范围为这份两页的彩色样张，长篇讲义与其他模式尚未验证。
