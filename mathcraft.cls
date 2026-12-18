% !TeX encoding = UTF-8
% 知序 · MathCraft  |  2026 年 12 月 15 日命名
% 基于 ElegantBook 定制。第三方源码和许可随附在 template/elegantbook 和 template/exam-zh 中。
\NeedsTeXFormat{LaTeX2e}[2022-11-01]
\ProvidesClass{mathcraft}[2026/12/16 MathCraft mathematics handouts]
\RequirePackage{iftex}
\RequireXeTeX
\RequirePackage{etoolbox}

% 仅映射本项目的文件。即使系统装了其他版本，也使用随附的第三方组件。
\declare@file@substitution{elegantbook.cls}{template/elegantbook/elegantbook.cls}
\newcommand*\MC@examfile[1]{%
  \declare@file@substitution{exam-zh-#1.sty}{template/exam-zh/exam-zh-#1.sty}}
\forcsvlist{\MC@examfile}{choices,circlednumber,counter}
\newcommand*\MC@module[1]{%
  \declare@file@substitution{MathCraft-#1.sty}{template/MathCraft-#1.sty}}
\forcsvlist{\MC@module}{config,cover,fonts,layout,methodsummary,mindmap,mistake,modes,pages,space,topic,editions}

% 只截取 MathCraft 自己的模式选项。旧文档省略模式时仍使用原书籍版式。
\newcommand*\MC@selectmode[1]{%
  \ifdefined\MathCraftMode
    \ClassError{mathcraft}{Conflicting document modes: \MathCraftMode\space and #1}%
      {Choose exactly one of book, handout or practice.}%
  \else
    \def\MathCraftMode{#1}%
  \fi}
\DeclareOption{book}{\MC@selectmode{book}}
\DeclareOption{handout}{\MC@selectmode{handout}}
\DeclareOption{practice}{\MC@selectmode{practice}}
% 字体必须在 ElegantBook 载入数学宏包前选定。旧稿仍可直接使用 mtpro2、cm、newtx。
\newcommand*\MC@profile[1]{%
  \ifdefined\MathCraftFontProfile
    \ClassError{mathcraft}{Choose a single font profile}{Use font=auto, font=classic or font=portable.}%
  \else
    \def\MathCraftFontProfile{#1}%
  \fi}
\DeclareOption{font=auto}{\MC@profile{auto}}
\DeclareOption{font=classic}{\MC@profile{classic}}
\DeclareOption{font=portable}{\MC@profile{portable}}
\DeclareOption*{%
  \expandafter\MC@forward\CurrentOption=\@nil}
\def\MC@forward#1=#2\@nil{%
  \ifstrequal{#1}{font}{%
    \ClassError{mathcraft}{Unknown option \CurrentOption}{Use font=auto, font=classic or font=portable.}%
  }{%
    \ifinlist{#1}{\MC@mathkeys}{\def\MC@explicitmath{1}}{}%
    \PassOptionsToClass{\CurrentOption}{elegantbook}}}
\def\MC@mathkeys{}
\forcsvlist{\listadd\MC@mathkeys}{math,mtpro2,cm,newtx}
\ProcessOptions\relax
\providecommand{\MathCraftMode}{book}
\providecommand{\MathCraftFontProfile}{legacy}
\ifdefstring{\MathCraftFontProfile}{legacy}{}{%
  \ifdefined\MC@explicitmath
    \ClassError{mathcraft}{Do not mix font profiles with math options}%
      {Keep either font=... or the original math option.}%
  \fi}

% XeTeX 的字体查找路径与普通 TeX 文件不同，不能只检测 mtpro2.sty。
% 分别试读 Lite 核心字体的 Type 1 字形和 TFM 度量，不调用外部命令。
\newif\ifMC@mtready
\newcommand*\MC@probeMT[1]{%
  \ifMC@mtready
    \font\MC@probe="[#1.pfb]" at 10pt\relax
    \ifx\MC@probe\nullfont \MC@mtreadyfalse
    \else
      \font\MC@probe=#1 at 10pt\relax
      \ifx\MC@probe\nullfont \MC@mtreadyfalse\fi
    \fi
  \fi}
\newcommand*\MC@mathfallback{%
  \IfFileExists{newtxmath.sty}{\PassOptionsToClass{newtx}{elegantbook}}{%
    \PassOptionsToClass{cm}{elegantbook}%
    \ClassInfo{mathcraft}{newtxmath unavailable. Using Computer Modern}}}
\ifdefstring{\MathCraftFontProfile}{legacy}{}{%
  \ifdefstring{\MathCraftFontProfile}{portable}{%
    \PassOptionsToPackage{fontset=fandol}{ctex}%
    \MC@mathfallback
  }{%
    \IfFileExists{mtpro2.sty}{%
      \MC@mtreadytrue
      \edef\MC@restorefontflag{\suppressfontnotfounderror=\the\suppressfontnotfounderror\relax}%
      \suppressfontnotfounderror=1\relax
      \forcsvlist{\MC@probeMT}{mt2mit,mt2mis,mt2mif,mt2syt,mt2sys,mt2syf,mt2exa,mt2exe,mt2exf,mt2exg,mt2xl,mt2xxxl}%
      \MC@restorefontflag
    }{}%
    \ifMC@mtready
      \PassOptionsToClass{mtpro2}{elegantbook}%
    \else
      \ifdefstring{\MathCraftFontProfile}{classic}{%
        \ClassError{mathcraft}{MathTime Pro 2 Lite is unavailable}%
          {Install MTPro2 Lite or use font=auto.}%
      }{\ClassInfo{mathcraft}{MTPro2 Lite unavailable. Using portable math}}%
      \MC@mathfallback
    \fi
  }}
\typeout{MATHCRAFT-MODE: \MathCraftMode}
\LoadClass[lang=cn,10pt,scheme=chinese]{elegantbook}
\newif\ifMathCraftBook
\newif\ifMathCraftHandout
\newif\ifMathCraftPractice
\ifdefstring{\MathCraftMode}{book}{\MathCraftBooktrue}{}
\ifdefstring{\MathCraftMode}{handout}{\MathCraftHandouttrue}{}
\ifdefstring{\MathCraftMode}{practice}{\MathCraftPracticetrue}{}
\RequirePackage{MathCraft-layout}
\RequirePackage{MathCraft-mistake}
\graphicspath{{./template/figure/}{./content/}{./content/figure/}}

% 每章只列一次路径（省略 .tex）。缺少题目文件时由 \input 报出路径，不回退到整章。
\NewDocumentCommand{\MathCraftChapter}{m}{%
  \ifMathCraftPractice
    \input{#1-questions.tex}%
  \else
    \input{#1.tex}%
  \fi}

% 只有书籍模式显示英文题名。切换模式时可保留这项设置。
\newcommand{\MathCraftCoverEnglish}[1]{\def\MC@english{#1}}

% F6 预览采用导言区选择的版本。导出时由公共脚本指定版本。
\NewDocumentCommand{\MathCraftOutput}{m}{%
  \ifdefined\HandoutEdition
    \edef\MC@output{\HandoutEdition}%
  \else
    \edef\MC@output{\zap@space#1 \@empty}%
  \fi
  \ifdefstring{\MC@output}{blank}{\HandoutBlanktrue}{%
    \ifdefstring{\MC@output}{full}{\HandoutBlankfalse}{%
      \ClassError{mathcraft}{Invalid output setting '\MC@output'}%
        {Use blank or full. Use the separate TeXstudio command for both editions.}%
      \@@end}}}
\@onlypreamble\MathCraftOutput
\MathCraftOutput{full}
\AtBeginDocument{\typeout{MATHCRAFT-OUTPUT: \MC@output}}

% 保留共同创作题记。需要时可在扉页或封底单独调用 \MathCraftImprint。
\newcommand{\MathCraftName}{知序 · MathCraft}
\newcommand{\MathCraftMotto}{知识有脉络，学习各有序。}
\newcommand{\MathCraftCredit}{这套模板，是我和 ChatGPT 一起完成的。}
\newcommand{\MathCraftImprint}{%
  \begingroup
  \normalfont\centering\setstretch{1.0}%
  {\color{structurecolor!78!black}\bfseries\fontsize{14pt}{19pt}\selectfont
    \textcolor{coverlinecolor}{\rule[.34em]{1.8em}{.55pt}}\enspace
    \MathCraftName\enspace
    \textcolor{coverlinecolor}{\rule[.34em]{1.8em}{.55pt}}\par}%
  \vspace{4pt}%
  {\kaishu\color{black!85}\fontsize{12pt}{16pt}\selectfont\MathCraftMotto\par}%
  \vspace{3pt}%
  {\color{black!68}\fontsize{10.5pt}{15pt}\selectfont\MathCraftCredit\par}%
  \endgroup}
\ifMathCraftBook
  \RequirePackage{MathCraft-cover}
  \NewDocumentCommand{\MathCraftContents}{}{\frontmatter\tableofcontents\mainmatter}
  % 每篇从第一章开始，例题、定理与公式仍跟随章计数器。超链接另含篇号。
  \NewDocumentCommand{\MathCraftPart}{m}{%
    \part{#1}%
    \setcounter{chapter}{0}%
    \renewcommand{\theHchapter}{\arabic{part}.\arabic{chapter}}}
\else
  \RequirePackage{MathCraft-modes}
\fi
\ifdefined\MathCraftAudit
  \MC@module{audit}\RequirePackage{MathCraft-audit}
\fi
\endinput
