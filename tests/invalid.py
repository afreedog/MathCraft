"""Optional negative tests for use with tests/regression.py --invalid."""
import re
import subprocess

CASES = [
    ("step", r"\MathCraftSetup{answer-step=0mm}", "x", "answer-step"),
    ("work", r"\MathCraftOutput{blank}", r"\MathCraftWorkArea{35cm}", "taller than one page"),
    ("style", r"\MathCraftSetup{answer-style=invalid}", "x", "answer-style"),
    ("duplicate", r"\MathCraftSetup{solutions=end}",
     r"\begin{example}题干\end{example}\begin{solution}甲\end{solution}\begin{solution}乙\end{solution}",
     "duplicate solution"),
    ("orphan", r"\MathCraftSetup{solutions=section}", r"\begin{solution}孤立解答\end{solution}",
     "missing question"),
    ("empty-answer", r"\MathCraftSetup{answer-key=true}",
     r"\begin{example}题干\end{example}\begin{solution}\FinalAnswer{}\end{solution}", "empty answer"),
    ("missing", "", r"\begin{question}题干\end{question}", "missing a solution"),
    ("second", "", r"\begin{question}题干\begin{solution}答\end{solution}"
     r"\begin{solution}重复\end{solution}\end{question}", "second"),
    ("empty-stem", "", r"\begin{question}\begin{solution}答\end{solution}\end{question}", "empty stem"),
    ("empty", "", r"\begin{question}题干\begin{solution}\end{solution}\end{question}", "empty solution"),
    ("paragraph-stem", "", r"\begin{question}\par\begin{solution}答\end{solution}\end{question}", "empty stem"),
    ("paragraph-answer", "", r"\begin{question}题干\begin{solution}\par\end{solution}\end{question}", "empty solution"),
    ("paper", r"\MathCraftSetup{paper=b3}", "x", "paper"),
    ("binding", r"\MathCraftSetup{binding=-1cm}", "x", "binding"),
    ("indexes", r"\MathCraftSetup{indexes={examples,typo}}", "x", "indexes"),
    ("sigma", r"\MathCraftSetup{plots=true}",
     r"\begin{MathCraftPlot}\MCNormalDensity{0}{0}\end{MathCraftPlot}", "sigma"),
    ("rate", r"\MathCraftSetup{plots=true}",
     r"\begin{MathCraftPlot}\MCExpCDF{-1}{3}\end{MathCraftPlot}", "rate"),
]


def run_invalid(work, jobs=1):
    """Require a specific diagnostic, not just a nonzero compiler exit status."""
    from concurrent.futures import ThreadPoolExecutor

    def check(case):
        name, options, body, diagnostic = case
        test = work / f"invalid-{name}.tex"
        test.write_text(r"\documentclass[practice,font=auto]{mathcraft}" + "\n" + options +
                        "\n" + r"\begin{document}" + body + r"\end{document}", encoding="utf-8")
        result = subprocess.run(["xelatex", "-interaction=batchmode", "-halt-on-error",
                                 "-no-pdf", "-no-shell-escape", test.name], cwd=work,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        log = test.with_suffix(".log").read_text(encoding="utf-8", errors="replace")
        message = log.partition("\n! ")[2].split("\nl.", 1)[0]
        message = " ".join(re.sub(r"\(mathcraft\)", " ", message, flags=re.I).split())
        if result.returncode == 0 or diagnostic not in message:
            raise RuntimeError(f"{test}: expected {diagnostic!r}, got {message[:240]!r}")
        return name

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for name in pool.map(check, CASES):
            print(f"  Correctly rejected {name}", flush=True)
