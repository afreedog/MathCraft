# 知序 · MathCraft

**知识有脉络，学习各有序。**

MathCraft is a LaTeX template for one-on-one mathematics tutoring. A single source produces a student worksheet and a matching edition with worked solutions.

> 这套模板，是我和 ChatGPT 一起完成的。

2026 年 12 月 15 日，我们给这套讲义模板取名「知序 · MathCraft」。随附的线性代数小专题从矩阵零乘积出发，串起分块、齐次方程组和矩阵的秩。

## 可选的进阶功能

原有主文件可以直接使用。想试新功能时，打开 [演示入口](MathCraft-examples.tex)，每次只启用一个示例。按 F6 两次预览，导出与检查继续使用原有命令。排版参数和可复制的示例见[进阶手册](MathCraft-advanced.tex)和[更新记录](CHANGELOG.md)。

| 示例 | 功能 |
| --- | --- |
| [作答区和公式](examples/layout.tex) | 分问编号、固定或弹性留白、横线和方格、题号对齐、多行公式 |
| [分层解析](examples/teaching.tex) | 解法自动编号、教师提示、四种解析位置、速查表与原题跳转 |
| [简写与数学命令](examples/questions.tex) | 用一个 `question` 组织整题，按需启用八个数学命令及三组预设 |
| [出版打印](examples/printing.tex) | 纸张、彩色或黑白、省纸模式、单双面装订、封面、目录和三类索引 |
| [三科绘图](examples/plots.tex) | 函数、切线、面积、旋转体、向量变换、密度和分布函数 |

`plots=tikz` 开启平面向量与变换组件。`plots=true` 同时启用 PGFPlots 曲线、阴影和曲面组件，需要安装 PGFPlots 1.18 或更高版本。模板原有的封面、导图和教学框继续使用 TikZ。没有开启绘图扩展的原稿无需安装 PGFPlots。

## 工程目录

| 目录 | 用途 |
| --- | --- |
| [content/](content/) | 保存各章正文和题目。在 [MathCraft.tex](MathCraft.tex) 中按授课顺序写入 `\MathCraftChapter{content/章名}` |
| [template/](template/) | 调整版式、字号、题记和封面，维护数学环境、选项布局及检查脚本 |
| [output/](output/) | 学生版放在 `blank/`，解析版放在 `full/`，辅助文件和检查报告放在 `build/` |
| [examples/](examples/) | 五份完整示例，按需从 [演示入口](MathCraft-examples.tex) 选择一份 |
| [tests/](tests/) | 版式、双版导出和错误输入的回归测试，日常编写无需执行 |
| [local/](local/) | 项目标志和个人素材。更新模板时保留自己的文件 |

## 用 XeLaTeX 直接编译

1. 保持 [mathcraft.cls](mathcraft.cls)、[MathCraft.tex](MathCraft.tex) 和各子目录的相对位置不变。安装带有 XeLaTeX 和中文支持的 TeX Live。从 MathCraft 2.0 起，模板直接加载 LaTeX 标准 `book` 类，章节、定理和选项由 `template/` 下的排版模块实现。
2. 示例入口使用 `\documentclass[book,font=auto]{mathcraft}`。安装完整的 TeX Live 后即可试排。需要完全复现方正版式时，请看[字体和检查](#字体和检查)。
3. 在 TeXstudio 打开 [MathCraft.tex](MathCraft.tex)。仓库默认编译 `book` 模式的[《矩阵的零乘积》](content/zero-product.tex)，包括封面、章节导图、定理、两道例题和方法总结。
4. 保存后按 **F6**，查看根目录下的 `MathCraft.pdf`。若编译器提示重跑，或目录、书签与交叉引用尚未更新，再按一次 **F6**。等效命令为 `xelatex MathCraft.tex`。

### 在一个主文件里编排讲义

以 [MathCraft.tex](MathCraft.tex) 为例，按文件中的四个分区编辑。为不同学生备课时，可在同一目录另存多份主文件，共用文档类、章节和题目。

| 分区 | 常用操作 |
| --- | --- |
| 01 文档模式与输出版本 | 选择书籍、讲义或习题模式，设置日常预览的版本 |
| 02 文档基本信息 | 填写标题和可选的副标题 |
| 03 排版参数 | 使用默认版式时保留注释。需要调整时，取消整段注释并保留要修改的参数 |
| 04 正文编排 | 每章写一行 `\MathCraftChapter`。切换到 `practice` 时自动按相同顺序读取各章题目 |

**正文由第 04 区的引用决定。** 把样章放进 `content/` 不会自动切换到合订本。需要编排三科时，参照[多篇合订本](#多篇合订本)设置标题和正文。

### 按章自动引用题目

在第 04 区写 `\MathCraftChapter{content/zero-product}`，路径省略 `.tex` 和 `-questions`。只需在第 01 区切换模式。

| 模式 | 直接读取的文件 |
| --- | --- |
| `book`、`handout` | [zero-product.tex](content/zero-product.tex)，完整专题在例题处用 `\input{content/zero-product-questions}` 引入题目 |
| `practice` | [zero-product-questions.tex](content/zero-product-questions.tex)，只排题目及对应版本的作答区或解析 |

例如，准备好两章正文和配套题目后，按下面的顺序编排。习题模式依次读取 `calculus-chapter01-questions.tex` 和 `calculus-chapter02-questions.tex`，题号跨章连续。

~~~latex
\MathCraftChapter{content/calculus-chapter01}
\MathCraftChapter{content/calculus-chapter02}
~~~

若缺少配套题目文件，习题模式会报出缺失的文件名，不会改读整章。独立题单仍可用 `\input{content/local/review}` 直接引用，文件名不随模式变化。

### 调整字号、行距和留白

在 `\documentclass` 和 `\begin{document}` 之间调用 `\MathCraftSetup`。下面列出书籍和讲义模式的默认值。普通习题的主标题默认为 `16pt`，错题本为 `20pt`，两者的副标题均为 `10.5pt`。实际只写需要调整的项即可。多次调用时，后写的同名设置生效。

~~~latex
\MathCraftSetup{
  body-size=10.5pt, chapter-size=18pt, topic-size=15pt,
  example-size=11pt, note-size=10pt, line-spread=1.28,
  answer-space=4cm, choice-columns=0,
  mindmap=true, method-summary=true,
  header=true, edition-mark=true,
  student-info=false, student-name={}, collection-period={},
  mistake-book=false,
  logo={}, logo-width=30mm,
  mistake-source=true, mistake-knowledge=true, mistake-error=true
}
~~~

- 字号依次控制正文、章标题（讲义和习题的首页主标题）、题型标题、例题编号和注释。字号写成带单位的长度，行距倍数只写数字。
- `question-size` 单独控制题干、题内公式和选项。省略时，书籍、讲义和普通习题跟随正文字号，错题本默认使用 `11.5pt`。题号和解析保持各自的字号。
- `answer-space` 是未指定档位时的作答高度。题目自带的 `[medium]`、`[proof]` 和 `[7cm]` 等设置优先。`choice-columns=0` 表示自动分栏。
- `mindmap`、`method-summary`、`header` 和 `edition-mark` 分别控制章节导图、方法总结、页眉和页脚版本标记。可取 `true` 或 `false`。习题模式始终省略导图和方法总结。
- 例如只想去掉导图并增加普通题的留白，写 `\MathCraftSetup{mindmap=false,answer-space=5cm}`。原有 `\Handout...` 命令仍可使用。

### 选择日常预览的版本

在 `\documentclass` 后、`\begin{document}` 前设置 `\MathCraftOutput`。书籍、讲义和习题模式都使用这个开关。

| 全局命令 | 同名预览 PDF 中的内容 |
| --- | --- |
| `\MathCraftOutput{blank}` | 学生空白版，隐藏解答、分析和选择题答案，保留作答区 |
| `\MathCraftOutput{full}` | 解析版，标红选择题答案，保留解答、分析和评注。省略命令时使用此版本 |

切换版本会覆盖同一个预览文件。**F6 不更新 `output/` 中的两份发放文件。** 旧入口中的 `both` 请改成 `blank` 或 `full`。

### 在 TeXstudio 导出当前讲义

在 Windows 上，打开与 `mathcraft.cls` 同目录的讲义主文件并保存全部文件。选择 **工具 → 用户** 下的 **MathCraft · 导出学生版**、**MathCraft · 导出解析版** 或 **MathCraft · 导出双版本**。书籍、讲义、习题都用这三条命令，包括 [sample-mistakes.tex](sample-mistakes.tex)。手册单独按 F6 编译。

以 `张三-复习.tex` 为例，主文件名可以含中文、空格和英文句点。建议只用汉字、字母、数字、空格、短横线及下划线，避免 TeX 特殊字符。

| 操作 | 文件 |
| --- | --- |
| F6 预览 | `张三-复习.pdf`，由 `\MathCraftOutput` 选择版本 |
| 导出学生版 | `output/blank/张三-复习.pdf` |
| 导出解析版 | `output/full/张三-复习.pdf` |
| 导出双版本 | 同时更新上述两份发放文件 |
| 查看编译记录 | `output/build/张三-复习/blank/document.log` 或同级 `full/document.log` |

每版自动运行两遍 XeLaTeX。双版导出默认同时编译学生版和解析版。机器负载较高时，可在双版命令末尾加上空格和 `-Serial`，例如 `powershell.exe -NoProfile -NonInteractive -File template/MathCraft-export.ps1 both "张三-复习.tex" -Serial`。两版全部编译并通过基础检查后才替换发放文件。单版不会更新另一版，正式导出也不会覆盖 F6 预览。若目标 PDF 被占用，请关闭阅读器后重新导出。**发放前请核对导出成功提示、版本目录、姓名和时间**。旧的 `output/MathCraft-blank.pdf` 和 `output/MathCraft-full.pdf` 不再更新。

**从章节导出**　[TeXstudio 的主文件](https://texstudio-org.github.io/background.html#root-document)决定整份讲义的内容。若 `content/本周复习.tex` 只属于这一份讲义，可在它的首行写入以下指令。

~~~latex
% !TeX root = ../张三-复习.tex
~~~

多份讲义共用的章节不要绑定某个学生。在 TeXstudio 中把本次讲义明确设为主文件，或直接切换到讲义入口再导出。换学生时先取消或更改原来的显式主文件设置。新建的个人主文件位于根目录，Git 不会自动忽略它，请勿提交学生资料。

#### 发放前检查

1. 保存所有源文件，选择 **MathCraft · 导出双版本**。基础检查会在发布前核对标题、副标题、已启用的学生信息、实际题数、题号、题序、题干和选项的源码记录、错题属性和篇章目录。每个 `answerblock` 或 `mistake` 应含一题及非空的 `solution`。第二遍编译后仍有未定义的交叉引用，或学生版题组缺少作答区、作答区跨页或超出版心时，停止发布并保留原 PDF。启用 `paging=flow` 后，超长题干可以跨页，末尾作答区仍需与题干末行同页并达到设定的最小高度。主动不留白可写 `\begin{solution}[none]` 或 `\begin{solution}[0cm]`。此步骤无需 Python，F6 预览不加载导出检查模块。
2. 只导出一版时，另一版不会被改写。另一版缺失、过期或记录无法核实时会给出提示。两版可以分次导出，判断依据包括引用文件的内容和两版记录，导出时间可以不同。
3. 发放前选择 **工具 → 用户 → MathCraft · 检查双版本**。需要 Python 3 和 PyMuPDF，命令只读已导出的 PDF 和编译记录。检查首页信息、学生版疑似答案、解析版解答标签、选择题括号、题目内容、书签、导图和分页。两版允许分页、答案和作答区不同。
4. 出现“错误”时暂停发放，按报告定位后重新导出。学生版正文中的“答案为 2”“【答案】B”等明显答案会报错，疑似解答或分析会提示人工复核。此项依赖 PDF 文本提取，仍需抽查公式和图片。“未完成”表示缺少记录、依赖或提取失败，不能当作通过。旧版工程先重新导出双版本。重新导出后，请重新检查涉及该版本的 PDF。

以 `张三-复习.tex` 为例，双版基础报告在 `output/build/张三-复习/basic-check.txt`，双版完整报告在 `output/build/张三-复习-check.txt`。单版导出和检查分别在 `output/build/张三-复习/blank/` 或 `full/` 下保存 `basic-check.txt` 和 `check.txt`。只运行单版检查不会覆盖双版结果。两版子目录各自的 `document.json` 保存导出编号、时间、版别、题目记录及项目内引用文件、PDF 和辅助文件的 SHA-256 指纹。记录可能含学生信息，请仅发放 `output/blank/` 下的对应 PDF。

检查范围限于模板支持的环境和项目内由 XeLaTeX 记录的输入。复杂宏、公式、插图和解答的数学正确性仍需人工复核。两版都写错同一个名字时，程序也无法判断实际收件人。

#### 在另一台 Windows 电脑配置一次

使用 Windows PowerShell 5.1 和能从 PATH 调用的 XeLaTeX。打开 **选项 → 设置 TeXstudio → 构建 → 用户命令**，添加以下四行。已有 `mathcraftboth` 时替换原命令。每个命令栏只粘贴右列的一整行。

| 标识与显示名称 | 命令 |
| --- | --- |
| `mathcraftblank:MathCraft · 导出学生版` | `powershell.exe -NoProfile -NonInteractive -File template/MathCraft-export.ps1 blank "?ame)"` |
| `mathcraftfull:MathCraft · 导出解析版` | `powershell.exe -NoProfile -NonInteractive -File template/MathCraft-export.ps1 full "?ame)"` |
| `mathcraftboth:MathCraft · 导出双版本` | `powershell.exe -NoProfile -NonInteractive -File template/MathCraft-export.ps1 both "?ame)"` |
| `mathcraftcheck:MathCraft · 检查双版本` | `powershell.exe -NoProfile -NonInteractive -File template/MathCraft-export.ps1 check "?ame)"` |

保留 `"?ame)"` 的双引号与右括号。这个 [TeXstudio 占位符](https://texstudio-org.github.io/configuration.html#command-syntax-in-detail)传入主文件绝对路径。导出仅在可信的 MathCraft 工程中使用。如果本机禁止执行脚本，请先确认本机策略和脚本来源，F6 预览仍可独立使用。

## 用一个文档类切换三种模式

在 [MathCraft.tex](MathCraft.tex) 的 `\documentclass` 中选择一种模式，省略时按 `book` 排版。`\MathCraftOutput` 决定预览版本。若同一份主文件要切换模式，把书籍专用的命令放在 `\ifMathCraftBook` 与 `\fi` 之间，并检查第 04 区引用的正文是否适合当前模式。

| 选项 | 适用场景 | 首页和编号 |
| --- | --- | --- |
| `book` | 全书、单章 | 简约封面，按章编排例题 1.1、定理 1.1 等。可启用双栏目录 |
| `handout` | 课堂讲义、专题讲解 | 标题下直接进入正文。用 `\section`、`\subsection` 分层，例题、定理和公式各自从 1 连续编号 |
| `practice` | 章节习题册、错题复练、专项练习 | 专项训练连续编号。章节习题册自动生成独立目录，按节编号（如 2.1-1），可选横排封面。解析紧跟每道题 |

### 简洁版的定理标题

在 `simple` 模式下，可以让定义、定理、引理、推论、命题、公理和公设的标题独占一行。正文从下一行左端开始，独立公式仍居中，列表沿用原来的缩进。

~~~latex
\documentclass[handout,font=auto,simple]{mathcraft}
\MathCraftSetup{theorem-heading=separate}
~~~

题名写法保持不变。例如 `\begin{theorem}[极限的不等式性质]` 会排成“定理 1（极限的不等式性质）”。省略题名时不显示括号，带星号的环境不显示编号。省略该设置或使用 `theorem-heading=inline` 可恢复原来的行内标题。例题、证明和解答不受影响。

### 框式定理的右下角花饰

在默认框式版（`fancy`）的导言区加一行即可切换花饰。

~~~latex
\MathCraftSetup{theorem-mark=ornament}
~~~

定义用四瓣花，定理、引理、推论、公理和公设用空心四角星，命题用菱花。花饰与边框同色，带星号的环境也适用。省略该设置或用 `theorem-mark=classic` 保留原花色，`theorem-mark=none` 隐藏角标。`simple` 和隐藏角标的知序专用主题保持原样。

### 书籍与默认封面

~~~latex
% !TeX program = xelatex
\documentclass[book,font=auto]{mathcraft}
\MathCraftOutput{full}
\title{线性代数}
\subtitle{矩阵的零乘积\quad 专题讲义}
\begin{document}
\maketitle
\ifMathCraftBook
  \mainmatter % 需要双栏目录时，将这一行换成 \MathCraftContents
\fi
\MathCraftChapter{content/zero-product}
\end{document}
~~~

书籍模式按 `\title` 中的完整书名自动选择主图和英文题名。四款主图均由 TikZ 绘制，无需额外图片。学生版和解析版共用封面。讲义和普通习题从标题及正文开始，习题可单独启用[横排封面](#章节习题本与专项训练)。

| 书名设置 | 封面主图 | 英文题名 |
| --- | --- | --- |
| `\title{考研数学}` | 综合封面，融合星形线、线性变换网格和圆弦 | MATHEMATICS |
| `\title{高等数学}` | 星形线、切线与内滚圆 | CALCULUS |
| `\title{线性代数}` | 单位正方形与线性变换后的网格 | LINEAR ALGEBRA |
| `\title{概率论}` | 随机弦与同心圆 | PROBABILITY THEORY |

### 多篇合订本

下面是完整的书籍模式示例。沿用现有主文件时，在第 02 区修改标题和副标题，再将第 04 区 `\maketitle` 与 `\end{document}` 之间的内容替换为下面对应的目录、分篇和正文命令。

仓库不含三科教材节选。迁移本机样章时，请一并复制 `content/` 下三份第一章正文及 `content/mindmaps/` 下的三份同名导图。

~~~latex
\documentclass[book,font=auto]{mathcraft}
\MathCraftOutput{full}
\title{考研数学}
\subtitle{高等数学\quad 线性代数\quad 概率论}

\begin{document}
\maketitle
\ifMathCraftBook
  \MathCraftContents
  \MathCraftPart{高等数学}
\fi
\MathCraftChapter{content/calculus-chapter01}

\ifMathCraftBook\MathCraftPart{线性代数}\fi
\MathCraftChapter{content/linear-algebra-chapter01}

\ifMathCraftBook\MathCraftPart{概率论}\fi
\MathCraftChapter{content/probability-chapter01}
\end{document}
~~~

`\MathCraftContents` 包含前置页、目录和正文切换。`\MathCraftPart{篇名}` 让下一章从第一章开始，默认的例题、定理和公式随章编号。PDF 链接会区分各篇的同号章节，手写的 `\label` 名称仍需全书唯一。若要跨篇连续编号，继续使用普通的 `\part`。

### 切换书籍目录

原稿不用改。默认使用经典双栏目录。需要知序单栏目录时，在导言区加入

~~~latex
\MathCraftSetup{toc-style=zhixu}
~~~

知序目录将篇名、章名和节名左端对齐，章号与节号在左侧单独对齐，标题与页码之间用浅色点线引导。无编号的导图保留空白编号位。将 `zhixu` 改为 `classic` 即可切回经典样式。

如果原稿已经指定 `toc-columns=1` 或 `toc-columns=2`，该设置优先。删除这一项即可让栏数随样式切换。两种目录都能配合 `toc-return=true`，并且可以独立搭配 `fancy` 或 `simple` 正文。切换后用 XeLaTeX 连续编译两遍，或运行原来的导出命令。

### 晨读封面

在书籍主文件的导言区加入下面两行，即可使用[晨读透明主图](template/figure/cover.png)和[手写 M 标志](template/figure/logo-blue.png)。标志放在右下角，与左侧版本信息对齐。

~~~latex
\cover{cover.png}
\logo{logo-blue.png}
~~~

两行可以单独使用。省略 `\cover` 时按书名选用几何主图，省略 `\logo` 时不显示标志。旧稿中的 `\cover{cover.jpg}` 仍可使用，模板会优先读取已有的同名 JPG，找不到时加载透明 PNG。

### 封面细节

- 书名过长时自动缩小。其他书名沿用网格主图，默认省略英文行。可用 `\MathCraftCoverEnglish{CALCULUS}` 自定英文题名，或用 `\MathCraftCoverEnglish{}` 隐藏。
- `\subtitle` 可省略。副标题中用 `\quad` 分隔的文字之间会显示一条金色竖线。
- 自备图片可放在 `template/figure/`，用 `\cover{my-cover.jpg}` 指定主图，或用 `\logo{my-logo.png}` 在右上角显示自备标志。
- 封面默认不印标语和共同创作题记。需要题记时，可在扉页或封底的独立段落中写 `\MathCraftImprint`。

### 讲义与专题

~~~latex
% !TeX program = xelatex
\documentclass[handout,font=auto]{mathcraft}
\MathCraftOutput{full}
\title{矩阵的秩与线性方程组}
\begin{document}
\maketitle
\MathCraftChapter{content/zero-product}
\end{document}
~~~

增加专题时，按授课顺序添加 `\MathCraftChapter`。

### 导入错题或专项题目

将导出的题目文件放在 `content/local/` 下，在主文件中设置标题和 `\input`。下面是用习题模式生成学生空白版的完整入口示例。

~~~latex
% !TeX program = xelatex
\documentclass[practice,font=auto]{mathcraft}
\MathCraftOutput{blank}
\title{矩阵错题复练}
\begin{document}
\maketitle
\input{content/zero-product-questions} % 换成自己的导出文件，例如 content/local/review
\end{document}
~~~

- 导出格式见 [共用题目示例](content/zero-product-questions.tex)。每道题用 `answerblock` 包住题干和 `solution`，题干写在 `example` 中。习题模式也接受 `exercise`、`problem`，三者共用题号。题目按文件顺序直接排版，无需数据库或选题脚本。
- 只导出正文片段，省去文档类、封面和手写题号。可用 `\section{选择题}` 等标题分组。每题写全条件，便于单独抽取。
- 学生版留出作答区，解析版在题后显示解答。习题模式两版都跳过 `ChapterMap` 和 `methodsummary`，学生版另隐藏 `\sourceguide` 和 `\sourceremark`。普通正文会照常排出，请将答案和提示放进 `solution`。

### 章节习题本与专项训练

[章节习题本样例](sample-practice.tex) 使用同一份题目生成两版。学生版在每道题下方留出作答空间，解析版在同一位置排出对应解答。选择题的解答紧跟选项。正文用标准的章、节和小节命令编排。

~~~latex
\documentclass[practice,font=auto]{mathcraft}
\MathCraftSetup{
  practice-type=chapter,practice-numbering=section,practice-toc=true,
  cover=workbook,exam-year=2028,solutions=inline
}
\title{线性代数}
\subtitle{基础习题册}
\begin{document}
\maketitle
\chapter{矩阵}
\section{矩阵乘法}
\subsection{零乘积问题}
\input{content/zero-product-questions}
\end{document}
~~~

**独立目录**在 `practice-type=chapter` 下默认开启。沿用 `\maketitle` 即可，无需另写 `\tableofcontents` 或 `\MathCraftContents`。有封面时目录从下一页开始，没有封面时首页为目录。正文另起一页，从第 1 页编号。

- 目录列出章和节，长目录自动续页。点击标题或页码可跳转到正文。小节仍可通过 PDF 书签访问。加上 `toc-return=true` 可在正文页脚显示“返回目录”。
- 学生版和解析版分别生成目录。F6 预览时，首次生成或改变章、节和分页后请连续编译两遍。正式导出自动完成两遍编译。
- 短册可用 `practice-toc=false` 取消目录，保留章标题与编号。专项训练和普通错题本默认不显示目录。

**横排封面**由 `cover=workbook` 开启，仅用于 `practice`。`\title` 填学科名，按上方书籍封面表自动选图。`\subtitle` 填“基础习题册”或“强化习题册”。`exam-year` 填考试年份，省略时隐藏右上角年份及“考研数学”。去掉 `cover=workbook` 即恢复原来的首页标题。

- 学科名和册名横向并排，A4 标准字号分别为 57 pt 和 33 pt。长标题会自动缩小。学科名优先使用思源宋体粗体，未安装时使用 Fandol 粗宋体。
- 两版共用封面，左下角保留姓名、班级手写栏，右下角默认使用手写 M 标志。用 `\logo{文件名}` 替换，`\logo{}` 隐藏。另开 `student-info=true` 时，带题数和收录时间的信息栏排在正文第一页。
- 第一章从正文首页开始，后续各章另起一页。节编号为 1.1、1.2，小节用一、二、三分组。没有分组时可直接写题。
- 每道题和对应的 `solution` 写在同一个 `answerblock` 中。`solutions=inline` 让解析版逐题显示解答。
- 学生版每道题下方保留演算空间。每章最后一页的剩余空间会按各题可增高的幅度分配，达到上限后多余空间留在页底。选择题 `choice` 最多 5 cm，短题 `small` 最多 6.5 cm，中题 `medium` 最多 9 cm，大题和证明题最多 12 cm，综合题最多 14 cm。`answer-mode=fixed` 保留指定高度，`none` 和 `0cm` 不分配空间。
- 章节习题册默认使用 `practice-numbering=section`。第 2 章第 1 节依次编为 **2.1-1、2.1-2**，第 2 节从 **2.2-1** 开始。节内的“一、二、三”不重置题号。章下直接出题时用 **2-1、2-2**。
- `practice-numbering=chapter` 保留每章从 1 开始的纯数字题号，`practice-numbering=continuous` 按全册连续编号。学生信息栏始终统计全册题数。
- 按文件编排时，可用 `\MathCraftChapter[矩阵]{content/zero-product}` 一次生成章标题并读入配套题目，不要再重复写章标题。省略方括号只读取题目。
- 专项训练默认使用 `practice-type=special`，忽略文件入口的可选章名，按全文连续编号。直接编写专项训练时省略 `\chapter`，可用 `\section` 分组。错题本仍由 `mistake-book=true` 独立控制。

### 使用错题本版式

[错题本样例](sample-mistakes.tex) 已启用 `\MathCraftSetup{mistake-book=true}`。该设置仅在 `practice` 模式生效。主标题使用 20 pt 汉仪大宋简，汉字间距增加 1 pt，章名保持 10.5 pt。未安装汉仪大宋简时，主标题使用 Fandol 粗宋体。

错题本的题干、题内公式和选项默认使用 11.5 pt，解答和分析沿用正文字号（默认 10.5 pt）。学生版和解析版的文字均为黑色，标志、分隔线和解析框保留原色。普通习题默认关闭此设置。

下面的设置将错题本主标题缩到 18 pt，题目放大到 12 pt，解析字号保持不变。

~~~latex
\MathCraftSetup{mistake-book=true, chapter-size=18pt, question-size=12pt}
~~~

### 在错题题号后显示出处、知识点和原错因

在题库导出的题单中，每道错题用 `mistake` 替换最外层的 `answerblock`，内部保留题干和 `solution`。下面是一道示例题，出处和原题号为演示数据。

~~~latex
\begin{mistake}[
  source={高数基础讲义}, source-number={例 1.12},
  knowledge={泰勒公式}, error={等价替换不当}
]
  \begin{exercise}
    求极限 $\displaystyle\lim_{x\to0}\frac{x-\sin x}{x^3}$。
  \end{exercise}
  \begin{solution}[medium]
    由泰勒公式，$x-\sin x=x^3/6+o(x^3)$，故所求极限为 $1/6$。
  \end{solution}
\end{mistake}
~~~

`practice` 模式默认在两版的题号后显示题头，题干另起一行。字段由题库提供或手工填写，均可省略。出处按资料名 `source`、原章节 `source-chapter`、原题号 `source-number`、页码 `source-page` 的顺序拼接。页码只填数字。多项知识点可写为 `knowledge={等价无穷小、泰勒公式}`。

三个参数都接受 `true`（默认，两版显示）、`full`（仅解析版显示）和 `false`（两版隐藏）。在主文件的 `\MathCraftSetup` 中按需设置即可，无需改动每道题。下表中的场景仅为配置示例。

| 用途 | 出处 `mistake-source` | 知识点 `mistake-knowledge` | 原错因 `mistake-error` |
|---|---|---|---|
| 错题订正 | `true` | `true` | `true` |
| 专项巩固 | `true` | `true` | `full` |
| 独立复测 | `true` | `full` | `full` |
| 综合检测 | `full` | `full` | `full` |

例如，复测时学生只看到出处，解析版保留全部信息。

~~~latex
\MathCraftSetup{mistake-source=true, mistake-knowledge=full, mistake-error=full}
~~~

空项和多余分隔线自动省略，长题头可以换行。没有可见字段时按普通习题排版。错题与普通题共用编号和作答区规则，在书籍和讲义中只排普通题。上述开关仅控制题头，章节标题和手写在题干中的提示仍会显示。

导出时会核对两版的原始字段及显示规则，完整检查再按版本核对实际题头和题干。`output/build` 的本地检查记录包含隐藏字段，发给学生时只需提供 `output/blank` 中的 PDF。

### 在习题首页显示学生信息栏

信息栏默认关闭。使用 `practice` 模式时，在 `MathCraft.tex` 第 03 区取消学生信息栏那一行的注释，按需填写姓名和收录时间。

~~~latex
\MathCraftSetup{
  student-info=true,
  student-name={张三},
  collection-period={2026.11.01\,--\,11.30}
}
~~~

学生版和解析版都只在首页标题下显示一行。姓名和收录时间留空时会显示手写横线，题数自动统计，复练日期留空手写。首次开启或增删题目后，预览需运行两遍 XeLaTeX 才能显示最新题数。双版导出已包含这两遍编译。

### 在错题本首页和内页放置机构标志

项目已附带[华研考研横版标志](local/logo.pdf)。[错题本样例](sample-mistakes.tex) 已配置好标志，换机后拉取项目即可使用。其他题单可在 `practice` 模式的导言区加入以下设置。

~~~latex
\MathCraftSetup{logo={local/logo.pdf}, logo-width=30mm}
~~~

学生版和解析版都会用标志替换首页左上角的模板名，右侧细线与标志垂直居中。`logo-width` 只设置首页宽度，默认为 `30mm`。内页页眉左侧显示同一标志，宽度固定为 `21mm`，关闭页眉时一同隐藏。省略 `logo` 时保留原版式。书籍和讲义不受影响。

样例会先检查标志文件是否存在，缺少文件时仍可编译。`local/` 目录中只有 `logo.pdf` 随项目同步，其他文件仍由 Git 忽略。

### 给讲义添加专题

`handout` 模式下，一个 `topic` 表示一个教学专题。把下面的代码放在 `\maketitle` 之后。可以直接写正文，也可以用 `\input` 引用已经整理好的专题内容。

~~~latex
\begin{topic}[question={已知 $AB=O$，如何由 $A$ 的秩限制 $B$ 的秩？}]{矩阵的零乘积 $AB=O$}
  \input{content/zero-product}
\end{topic}

\begin{topic}{伴随矩阵的秩}
  \section{核心知识}
  设 $A$ 是 $n$ 阶方阵，则 $AA^*=A^*A=|A|E$。
  \section{典型例题}
  % 在这里插入已有的 answerblock
\end{topic}
~~~

- 编号自动显示为“专题 01”“专题 02”。省略 `question` 时，核心问题一行自动收起。标题含复杂公式时，可用 `\texorpdfstring{公式}{书签文字}`。
- 专题内用 `\section`、`\subsection` 分层。进入新专题时节号从“一、”重新开始，例题、定理和公式各自连续编号。专题之间不强制换页，正文可以自然分页。
- 只整理一个短专题时，也可以省略 `topic`，直接在讲义标题下写正文。一个文件若已带 `topic`，只需引用一次，不要嵌套。

## 从示例开始

打开 [矩阵的零乘积](content/zero-product.tex) 查看章标题、导图和定理的写法。三个模式共用 [同一份题目](content/zero-product-questions.tex)。第一题展示选择题和分析框，第二题展示反例和评注。

- `\item*` 标记正确选项。模板自动生成题干右侧的括号，选项按可用宽度分栏。
- `\begin{solution}[medium]` 选择作答区档位。可选 `choice`、`small`、`medium`、`large`、`proof`、`composite`、`none`，也可直接填写 `4cm`。
- `\sourceanalysis` 只在解析版显示。书籍和讲义模式的 `methodsummary` 在两版中都显示。
- `ChapterMap` 根据节点文字测量布局。用 `\MapMain`、`\MapBranch`、`\MapItem`、`\MapDetail` 表示层级。
- 单章示例使用 PDF 书签导航。需要纸面目录时，在 `\maketitle` 后用 `\MathCraftContents` 替换 `\mainmatter`。

把自己的课堂资料存放到单独的工程，或放在 Git 忽略的 `content/local/` 下。发布前检查 `git status` 和暂存内容，避免包含学生信息、私人笔记和教材原文。

## 修改模板

| 文件 | 作用 |
| --- | --- |
| [MathCraft.tex](MathCraft.tex) | 主入口。选择文档模式、输出版本，修改标题、封面和正文顺序 |
| [mathcraft.cls](mathcraft.cls) | 文档类、模式和版本选择、模板名、标语与共同创作题记 |
| [template/MathCraft-base.sty](template/MathCraft-base.sty) | 版心、文档信息与基础宏包 |
| [template/MathCraft-theme.sty](template/MathCraft-theme.sty) | 正文配色、列表和链接样式 |
| [template/MathCraft-structure.sty](template/MathCraft-structure.sty) | 篇章标题、附录、经典与知序目录、书签 |
| [template/MathCraft-theorem.sty](template/MathCraft-theorem.sty) | 定义、定理、证明、编号和引用 |
| [template/MathCraft-choices.sty](template/MathCraft-choices.sty) | 选项解析、标签、测宽与分栏 |
| [template/MathCraft-layout.sty](template/MathCraft-layout.sty) | 例题与习题、正文、公式和题组排版 |
| [template/MathCraft-editions.sty](template/MathCraft-editions.sty) | 学生版与解析版的答案、解析及选择题显示规则 |
| [template/MathCraft-writing.sty](template/MathCraft-writing.sty) | 作答区、题号样式、分问与公式排版 |
| [template/MathCraft-teaching.sty](template/MathCraft-teaching.sty) | 多解法、逐题与集中解析、答案速查和跳转 |
| [template/MathCraft-authoring.sty](template/MathCraft-authoring.sty) | 简洁题目环境、数学命令和预设 |
| [template/MathCraft-print.sty](template/MathCraft-print.sty) | 纸张、双面装订、灰度输出、极简封面与返回目录 |
| [template/MathCraft-index.sty](template/MathCraft-index.sty) | 例题、定理和公式索引及对应页码 |
| [template/MathCraft-plots.sty](template/MathCraft-plots.sty) | 按需启用的坐标轴、曲线、阴影、向量和分布图 |
| [template/MathCraft-space.sty](template/MathCraft-space.sty) | 题目分页与作答区高度 |
| [template/MathCraft-fonts.sty](template/MathCraft-fonts.sty) | 字体设置 |
| [template/MathCraft-pages.sty](template/MathCraft-pages.sty) | 页眉、页码及版本标记 |
| [template/MathCraft-mindmap.sty](template/MathCraft-mindmap.sty) | 章节思维导图 |
| [template/MathCraft-methodsummary.sty](template/MathCraft-methodsummary.sty) | 方法总结框 |
| [template/MathCraft-practice-toc.sty](template/MathCraft-practice-toc.sty) | 章节习题册的独立目录、跳转和正文起始页码 |
| [template/MathCraft-workbook.sty](template/MathCraft-workbook.sty) | 习题册横排封面、年份、手写栏及标志 |
| [template/MathCraft-cover.sty](template/MathCraft-cover.sty) | 书籍封面的标题、配色、综合与分科 TikZ 主图及自选图片 |
| [template/MathCraft-modes.sty](template/MathCraft-modes.sty) | 讲义和习题的首页、层级与连续编号 |
| [template/MathCraft-mistake.sty](template/MathCraft-mistake.sty) | 错题环境、出处、知识点和原错因 |
| [template/MathCraft-topic.sty](template/MathCraft-topic.sty) | 讲义专题标题、核心问题、专题内编号与书签 |
| [template/MathCraft-config.sty](template/MathCraft-config.sty) | 字号、行距、选择题、作答高度、导图和页眉开关 |
| [template/figure/](template/figure/) | 晨读透明主图、手写 M 标志及[标志矢量源文件](template/figure/mathcraft-logo.tex)。正文插图可放在 `content/` 中 |
| [template/MathCraft-export.ps1](template/MathCraft-export.ps1) | 按主文件名和版别调用 XeLaTeX，发布单版或双版 PDF |
| [template/MathCraft-audit.sty](template/MathCraft-audit.sty) | 仅在正式导出时记录讲义信息、题干、选项和解答状态 |
| [template/MathCraft-check.py](template/MathCraft-check.py) | 按需核对已发布的 PDF、编译记录和引用文件 |

Git 保留 `output/.gitignore`，生成的 PDF、SyncTeX 同步文件和编译缓存仅保存在本地。

## 字体和检查

字体方案写在文档类选项中，例如 `\documentclass[handout,font=auto]{mathcraft}`。三种文档模式均可使用下列方案。

| 选项 | 中文 | 数学 |
| --- | --- | --- |
| `font=auto` | 优先方正三款，缺少时改用 Fandol | 优先 MathTime Pro 2 Lite，检测不到时改用 NewTX |
| `font=classic` | 要求方正三款 | 要求 MathTime Pro 2 Lite，缺少时提示错误 |
| `font=portable` | 封面和正文均使用 Fandol | 使用 NewTX |

- 方正三款指方正书宋 GBK、方正黑体 GBK、方正楷体 GBK。自动方案分别选择中文和数学字体。缺少 NewTX 时，备用数学字体为 Computer Modern。字体变化可能影响折行及分页。
- 可在编译日志中搜索 `MATHCRAFT-FONT:` 查看实际选择。自动检测会试读 MTPro2 的宏包、核心字形及度量，字体映射仍须在本机正确安装。若出现映射错误，可先改用 `font=portable`。
- 旧稿如 `\documentclass[book,mtpro2]{mathcraft}` 仍按原设置加载。不要把 `font=...` 和旧的 `mtpro2`、`cm`、`newtx` 或 `math=...` 选项混用。仓库不含字体文件。

预览用 XeLaTeX，Windows 导出命令由 PowerShell 调用 XeLaTeX。可选的排版检查需要 Python 3 和 PyMuPDF。以下两条命令分别检查 `MathCraft.pdf` 预览和该主文件的两份正式版。

~~~sh
python -B -X utf8 template/MathCraft-check.py
python -B -X utf8 template/MathCraft-check.py MathCraft
~~~

两条命令的报告分别保存为 `output/build/MathCraft-preview-check.txt` 和 `output/build/MathCraft-check.txt`。检查其他讲义时，将第二行最后的 `MathCraft` 换成主文件名，例如 `sample-mistakes` 或 `"张三 复习.tex"`，可再加 `preview`、`blank` 或 `full` 只检查一个版本。检查前请保留预览旁的日志和 `output/build/` 中相应的辅助文件。检查项目包括字体与溢出警告、书签、纸面目录（如启用）、例题编号、答题括号、学生版疑似答案和导图节点。脚本只能提示排版异常，题目和解答的数学正确性需要另行核对。

## 从旧版升级到 2.x

1. 同步更新根目录下的 `mathcraft.cls` 和整个 `template/`。保留自己的主文件、`content/`、`local/` 和 `output/`。若曾直接改过模板，先备份并核对这些改动。
2. 原有的 `\documentclass`、`\MathCraftSetup`、题目写法、F6 预览和 TeXstudio 四条用户命令继续使用。旧版的两个组件目录可移出工程。自定义内容若直接调用其他模板的内部命令，需要单独核对。
3. 想试用进阶功能时，一并复制 `MathCraft-examples.tex`、`examples/` 和 `MathCraft-advanced.tex`。两册手册分别编译，原有的主文件无需引入手册或示例。
4. 先用 XeLaTeX 预览两遍，再按需导出双版本。正式检查会校验源文件指纹，升级前的 PDF 依然可以阅读，重新导出后才能用当前源码核对。

### 模板回归检查

维护模板时，在项目根目录运行 [回归脚本](tests/regression.py)。脚本需要 PowerShell、XeLaTeX、Python 3 和 PyMuPDF。它把公开样例和模板复制到独立的 `output/build/regression-…/` 目录，不读取个人章节，不覆盖日常导出的 PDF。

~~~sh
python -B -X utf8 tests/regression.py
python -B -X utf8 tests/regression.py --full
~~~

常规检查覆盖三种文档模式、错题本、长短选项、多选题、跨篇编号与引用，并读取 XeLaTeX 的文件清单来确认实际加载的文档类和模块。`--full` 还会检查便携字体、两册手册、各版新示例、简写和原写法的逐页对照、打印版心、链接及数学绘图。完整测试和编译进阶手册需要 PGFPlots。要逐一验证错题题头的 27 种显示组合，可加 `--fields`，这会额外导出 54 份 PDF。

加上 `--invalid` 会额外验证 17 组无效参数或错误写法，要求编译器给出与错误对应的诊断。错误样本只在隔离目录生成。常规回归默认逐项测试，每组串行导出两版。加上 `--jobs 4` 可同时测试四份独立样张。该参数只影响测试脚本。

加上 `--integration` 会在常规回归后单独测试双版并行与串行导出、中文带空格文件名、单版报告隔离、学生版答案外露和导出失败后的恢复。并行用例会同时启动两个 XeLaTeX 进程。

保留一次成功运行所打印的测试目录，下次使用相同参数并加上 `--compare "上次的测试目录"`，即可逐页对比图像和书签。比较时应保持字体、TeX Live 和 PyMuPDF 版本相同。

## 组件沿革

早期版本使用了 ElegantLaTeX 的 [ElegantBook 4.7](https://github.com/ElegantLaTeX/ElegantBook) 和 Zeping Lee、Kangwei Xia 的 [exam-zh 0.3.8](https://github.com/xkwxdyy/exam-zh)。感谢两项工作的作者。历史版本 `462b877` 保留原始文件和版权声明。两份相同的许可文本合并保存在 [LPPL 1.3c](template/LPPL-1.3c.txt)。

2.0 直接使用标准 `book` 和通用 LaTeX 宏包。MathCraft 自己实现中文篇章、目录、教学环境、计数和选择题排版，编译时不加载上述两个模板。可选的封面图片与标志已换为晨读主图和 MathCraft 手写 M。共同创作题记指本项目对一对一讲义模板的设计与实现。
