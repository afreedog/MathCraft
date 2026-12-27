"""Exercise the actual Windows exporter and its published reports in a test tree."""
import json
import re
import runpy
import shutil
import subprocess
import sys

# Keep the filename non-ASCII and include a space in both process launch paths.
MASTER = "联测 讲义"
DOCUMENT = r"""\documentclass[practice,font=auto]{mathcraft}
\title{双版导出联测}
\MathCraftSetup{paging=flow,question-label=boxed,answer-style=lines,
  answer-mode=fixed,solutions=end,answer-key=true}
\begin{document}
\maketitle
\begin{question}[space=2cm,label=first]
  计算 $1+1$，答案是否唯一？
  \begin{solution}相加得二。\FinalAnswer{$2$}\end{solution}
\end{question}
\begin{question}[space=none]
  对照第 \ref{first} 题，计算 $2+2$。
  \begin{solution}相加得四。\FinalAnswer{$4$}\end{solution}
\end{question}
\end{document}
"""


def run_integration(work, shell, require, verify_pdf):
    scan = runpy.run_path(str(work / "template/MathCraft-check.py"))["check_student_text"]
    for prefix in ("", "1. ", "【例 1】", "第 1 题", "（1）", "例题 1.1 ", "练习 1 ", "问题 1 "):
        for text, expected in (("答案为 2。", (1, 0)), ("【答案】B", (1, 0)),
                               ("解析：先移项。", (0, 1)), ("答案是否唯一？", (0, 0)),
                               ("答案为 ______。", (0, 0)), ("解方程。", (0, 0))):
            errors, warnings = [], []
            scan(prefix + text, "", errors, warnings)
            require((len(errors), len(warnings)) == expected, f"Student text check: {prefix}{text}")

    source = work / (MASTER + ".tex")
    build = work / "output/build" / MASTER
    pair = build.with_name(MASTER + "-check.txt")
    editions = ("blank", "full")
    files = {ed: work / "output" / ed / (MASTER + ".pdf") for ed in editions}
    baseline = work / "parallel"

    def invoke(args, success=True):
        result = subprocess.run(args, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                encoding="utf-8", errors="replace", timeout=180)
        require((result.returncode == 0) == success, f"{args} exit {result.returncode}\n{result.stdout[-1200:]}")
        return result.stdout

    def export(mode, *options, success=True):
        return invoke([shell, "-NoProfile", "-NonInteractive", "-File", "template/MathCraft-export.ps1",
                       mode, source.name, *options], success)

    def check(ed, success=True):
        invoke([sys.executable, "-B", "-X", "utf8", "template/MathCraft-check.py",
                source.name, ed], success)
        text = (build / ed / "check.txt").read_text(encoding="utf-8-sig")
        if success:
            require("检查通过" in text and "警告 0 项" in text, text)
        return text

    def report(path):
        return path.read_text(encoding="utf-8-sig")

    def record(ed):
        return json.loads(report(build / ed / "document.json"))

    def snapshots():
        return {ed: path.read_bytes() for ed, path in files.items()}

    source.write_text(DOCUMENT, encoding="utf-8")
    for serial in (False, True):
        log = export("both", *(["-Serial"] if serial else []))
        order = re.findall(r"\| (blank|full) \| XeLaTeX ([12])/2", log)
        expected = [(ed, turn) for ed in editions for turn in ("1", "2")]
        if not serial:
            expected.sort(key=lambda item: item[1])
        require(order == expected, f"Wrong build order: {order}")
        export("check")
        require("检查通过" in report(pair) and "警告 0 项" in report(pair), report(pair))
        require(record("full")["run"] == record("blank")["run"], "Mixed export runs")
        for ed, path in files.items():
            entry = record(ed)
            require(entry["fields"]["solutions"] == "end" and entry["fields"]["answerKey"] == "yes",
                    "Missing teaching metadata")
            if ed == "blank":
                a, b = entry["questions"]
                require(a["spaceMin"] > 0 and b["spaceMin"] == 0, "Wrong recorded writing space")
            target = baseline / path.relative_to(work)
            if serial:
                verify_pdf(work, path.relative_to(work), baseline)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)

    # Single checks must never overwrite the paired result or the other edition.
    saved = pair.read_bytes()
    for ed in editions:
        check(ed)
        require(pair.read_bytes() == saved, "Single check replaced the paired report")
    for ed, other in (("blank", "full"), ("full", "blank")):
        protected = [files[other], build / other / "check.txt", build / other / "document.json"]
        before = [path.read_bytes() for path in protected]
        export(ed)
        require("基础检查通过" in report(build / ed / "basic-check.txt"), "Missing single report")
        require("未完成" in report(pair) and "未完成" in report(build / ed / "check.txt"),
                "Stale check after single export")
        require(before == [path.read_bytes() for path in protected], "Unrelated files changed")
        check(ed)
    export("check")
    require("两版分次导出" in report(pair) and "检查通过" in report(pair), report(pair))

    # A bad second edition, missing space or unresolved reference must leave both PDFs intact.
    published = snapshots()
    failures = [
        (DOCUMENT.replace(r"\end{document}", r"\ifHandoutBlank\else\undefinedcommand\fi\end{document}"),
         "full XeLaTeX"),
        (DOCUMENT.replace(r"\ref{first}", r"\ref{unknown}"), "未定义的交叉引用"),
        (DOCUMENT.replace(r"\end{document}", r"\clearpage\typeout{MATHCRAFT-STEM: start 1 0}\end{document}"),
         "题干或作答区位置数量与题目数量不符"),
        (DOCUMENT.replace(r"\end{document}",
                          r"\ifHandoutBlank\else\typeout{MATHCRAFT-SOLUTION: 9 1}\fi\end{document}"),
         "集中解析记录与原题不匹配"),
        (r"""\documentclass[practice,font=auto]{mathcraft}
\begin{document}\begin{answerblock}\begin{example}测试\end{example}\end{answerblock}\end{document}
""", "缺少作答区"),
    ]
    for bad, reason in failures:
        source.write_text(bad, encoding="utf-8")
        export("both", success=False)
        message = report(build / "basic-check.txt")
        require(reason in message, message)
        require(snapshots() == published, "Failed export changed a published PDF")
        require(not list(build.parent.glob(".mc-*")) and not (build / "export.lock").exists(),
                "A failed process left temporary files or a lock")
        require("未完成" in report(pair), "Outdated successful report after failure")

    # A viewer can lock the second file on Windows. Roll back the first replacement, too.
    if sys.platform == "win32":
        source.write_text(DOCUMENT.replace("双版导出联测", "发布回滚测试"), encoding="utf-8")
        with files["full"].open("rb"):
            export("both", success=False)
        require("发布失败" in report(build / "basic-check.txt"), "Did not reach publication")
        require(snapshots() == published, "A locked second target left a mixed edition pair")

    # The PDF checker must still scan answers when custom question labels are active.
    leak = DOCUMENT.replace(r"计算 $1+1$，答案是否唯一？", r"答案为 $2$。")
    source.write_text(leak, encoding="utf-8")
    export("blank")
    result = check("blank", success=False)
    require("检测到已填写的答案" in result, result)
    source.write_text(DOCUMENT, encoding="utf-8")
    export("both")
    export("check")
    require("检查通过" in report(pair), "A clean export failed to recover")
    print("Integration passed: build modes, reports, publication guards and student answer checks.")
