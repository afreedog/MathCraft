% !TeX encoding = UTF-8
% 知序 · MathCraft  |  2026 年 12 月 15 日命名
% 基于 ElegantBook 定制。第三方源码和许可随附在 template/elegantbook 和 template/exam-zh 中。
\NeedsTeXFormat{LaTeX2e}[2022-11-01]
\ProvidesClass{mathcraft}[2026/12/15 MathCraft mathematics handouts]
\RequirePackage{iftex}
\RequireXeTeX

% .latexmkrc sets project-local TEXINPUTS before XeLaTeX starts.
\IfFileExists{handout-layout.sty}{}{%
  \ClassError{mathcraft}{MathCraft modules not found}{Run latexmk handout.tex in the MathCraft folder.}}
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{elegantbook}}
\ProcessOptions\relax
\LoadClass[lang=cn,10pt,scheme=chinese]{elegantbook}
\RequirePackage{handout-layout}
\graphicspath{{./template/figure/}{./content/}{./content/figure/}}

% 封面默认保留共同创作题记。可在入口文件中用 \extrainfo{} 隐藏。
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
\extrainfo{\MathCraftImprint}
\endinput
