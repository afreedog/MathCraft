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
\forcsvlist{\MC@module}{config,cover,fonts,layout,methodsummary,mindmap,modes,pages,space,topic,editions}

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
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{elegantbook}}
\ProcessOptions\relax
\providecommand{\MathCraftMode}{book}
\typeout{MATHCRAFT-MODE: \MathCraftMode}
\LoadClass[lang=cn,10pt,scheme=chinese]{elegantbook}
\newif\ifMathCraftBook
\newif\ifMathCraftHandout
\newif\ifMathCraftPractice
\ifdefstring{\MathCraftMode}{book}{\MathCraftBooktrue}{}
\ifdefstring{\MathCraftMode}{handout}{\MathCraftHandouttrue}{}
\ifdefstring{\MathCraftMode}{practice}{\MathCraftPracticetrue}{}
\RequirePackage{MathCraft-layout}
\graphicspath{{./template/figure/}{./content/}{./content/figure/}}

% 只有书籍模式显示英文题名。切换模式时可保留这项设置。
\newcommand{\MathCraftCoverEnglish}[1]{\def\MC@english{#1}}

% 普通入口在导言区选择版本。独立发放两版时，两个入口各自指定版本。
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
\else
  \RequirePackage{MathCraft-modes}
\fi
\endinput
