"""Build public fixtures in a clean directory, without touching teaching PDFs."""
import argparse
from itertools import product
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if os.getenv("LOCALAPPDATA"):
    sys.path.append(str(Path(os.environ["LOCALAPPDATA"]) / "MathHandout" /
                        ("py%d%d" % sys.version_info[:2])))
import pymupdf as pdf

EDITIONS = ("blank", "full")
BANNED = re.compile(r"^(?:elegantbook|exam-zh(?:-.*)?)\.(?:sty|cls)$", re.I)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def prepare(work):
    # Copy an explicit list. Never copy output/, content/local/ or a personal master.
    files = ["mathcraft.cls", "MathCraft.tex", "sample-mistakes.tex", "MathCraft-manual.tex",
             "content/zero-product.tex", "content/zero-product-questions.tex",
             "content/mistake-questions.tex", "template/MathCraft-export.ps1",
             "template/MathCraft-check.py"]
    if (ROOT / "local/logo.pdf").is_file():
        files.append("local/logo.pdf")
    files.extend(p.relative_to(ROOT) for p in (ROOT / "template").glob("MathCraft-*.sty"))
    for name in files:
        target = work / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    for name in ("choices.tex", "structure.tex", "compatibility.tex"):
        shutil.copyfile(ROOT / "tests" / name, work / name)
    source = (work / "MathCraft.tex").read_text(encoding="utf-8-sig")
    for mode in ("handout", "practice"):
        (work / (mode + ".tex")).write_text(
            source.replace("[book,font=auto]", f"[{mode},font=auto]"), encoding="utf-8")
    (work / "portable.tex").write_text(source.replace("font=auto", "font=portable"), encoding="utf-8")


def dependencies(recorder, *, export=False):
    names = {Path(line[6:].replace("\\", "/")).name for line in
             recorder.read_text(encoding="utf-8", errors="replace").splitlines()
             if line.startswith("INPUT ")}
    old = [n for n in names if BANNED.fullmatch(n)]
    require(not old, f"{recorder}: loaded {old}")
    modules = ("base", "theme", "fonts", "structure", "theorem", "choices", "editions")
    required = {"book.cls", "mathcraft.cls"} | {f"MathCraft-{key}.sty" for key in modules}
    require(required <= names, f"{recorder}: missing {required - names}")
    require(("MathCraft-audit.sty" in names) == export, f"{recorder}: wrong audit mode")


def verify_pdf(work, rel, baseline):
    with pdf.open(work / rel) as doc:
        require(len(doc) > 0, f"{rel}: empty PDF")
        if baseline:
            with pdf.open(baseline / rel) as ref:
                require(len(doc) == len(ref), f"{rel}: page count changed")
                require(doc.get_toc() == ref.get_toc(), f"{rel}: bookmarks changed")
                for i, page in enumerate(doc):
                    image = page.get_pixmap(dpi=144)
                    other = ref[i].get_pixmap(dpi=144)
                    require(image.irect == other.irect and image.samples == other.samples,
                            f"{rel}: changed rendering at page {i + 1}")
        if rel.name in ("choices.pdf", "compatibility.pdf"):
            red = [s["text"].strip() for page in doc for block in page.get_text("dict")["blocks"]
                   for line in block.get("lines", []) for s in line["spans"]
                   if s["color"] == 0xff0000]
            answers = "".join("".join(red).split())
            expected = "A,CCACABA" if rel.parent.name == "full" else ""
            if rel.name == "compatibility.pdf":
                expected = "5b,d"
                require(len(doc) == 4 and not doc[1].get_text().strip() and not doc[1].get_drawings(),
                        "Double-sided blank page should have no header or page number")
                require("解析版" not in doc[-1].get_text() and
                        not any(d["rect"].y0 < 72 for d in doc[-1].get_drawings()),
                        "Header rule or edition still present")
            require(answers == expected, f"{rel}: unexpected choice answers {answers!r}")
        print(f"  {rel} ({len(doc)} pages)")


FIELDS = {"source": "随堂练习", "knowledge": "等价无穷小", "error": "漏掉根式展开的系数"}


def field_cases(work):
    source = (work / "sample-mistakes.tex").read_text(encoding="utf-8-sig")
    cases = {}
    for states in product(("true", "false", "full"), repeat=len(FIELDS)):
        name = "fields-" + "-".join(states)
        text = source
        cases[name] = dict(zip(FIELDS, states))
        for key, state in cases[name].items():
            old = f"mistake-{key}=true"
            require(old in text, f"Missing setting in sample: {old}")
            text = text.replace(old, f"mistake-{key}={state}")
        (work / (name + ".tex")).write_text(text, encoding="utf-8")
    return cases


def check_fields(path, fields, policies, edition):
    # Inspect only the first heading. A solution may repeat words from the heading.
    with pdf.open(path) as doc:
        heading, stem, _ = "".join(doc[0].get_text().split()).partition("当")
    require(stem, f"{path}: first question not found")
    for key, state in policies.items():
        require(fields[key + "Policy"] == state, f"{path}: wrong {key} record")
        visible = state == "true" or (state == "full" and edition == "full")
        require((FIELDS[key] in heading) == visible, f"{path}: wrong {key} visibility")


def run(work, baseline, extended, fields):
    shell = shutil.which("pwsh") or shutil.which("powershell")
    require(shell, "PowerShell is required for the MathCraft export commands.")
    prepare(work)
    names = ["MathCraft", "handout", "practice", "sample-mistakes", "choices"]
    if extended:
        names.append("portable")
    cases = field_cases(work) if fields else {}
    names.extend(cases)
    for name in names:
        subprocess.run([shell, "-NoProfile", "-File", "template/MathCraft-export.ps1",
                        "both", name + ".tex"], cwd=work, check=True)
        subprocess.run([sys.executable, "-B", "-X", "utf8", "template/MathCraft-check.py",
                        name + ".tex"], cwd=work, check=True)
        report = work / "output/build" / (name + "-check.txt")
        require("检查通过" in report.read_text(encoding="utf-8-sig").splitlines()[0], str(report))
        for ed in EDITIONS:
            base = work / "output/build" / name / ed
            dependencies(base / "document.fls", export=True)
            record = json.loads((base / "document.json").read_text(encoding="utf-8-sig"))
            mode = {"MathCraft": "book", "portable": "book", "handout": "handout"}.get(name, "practice")
            require(record["fields"]["mode"] == mode, f"{name}: wrong mode")
            count = 8 if name in cases or name == "sample-mistakes" else 6 if name == "choices" else 2
            require(record["count"] == count, f"{name}: wrong question count")
            rel = Path("output", ed, name + ".pdf")
            verify_pdf(work, rel, baseline)
            if name in cases:
                check_fields(work / rel, record["fields"], cases[name], ed)
    previews = ["structure", "compatibility"]
    if extended:
        previews.append("MathCraft-manual")
    for master in previews:
        for _ in range(2):
            subprocess.run(["xelatex", "-halt-on-error", "-no-shell-escape", "-recorder",
                            "-interaction=batchmode", master + ".tex"], cwd=work, check=True)
        dependencies(work / (master + ".fls"))
        log = (work / (master + ".log")).read_text(encoding="utf-8", errors="replace")
        require(not re.search(r"Missing character:|Overfull \\[hv]box|undefined references|"
                              r"multiply defined|^!", log, re.M), f"Check {master}.log")
        verify_pdf(work, Path(master + ".pdf"), baseline)
    counters = (work / "compatibility.aux").read_text(encoding="utf-8")
    require(r"\newlabel{d:first}{{1.1}" in counters and r"\newlabel{t:next}{{1.2}" in counters,
            "Shared statement numbering changed")
    aux = (work / "structure.aux").read_text(encoding="utf-8")
    dest = re.findall(r"\\newlabel\{th:[qr]\}\{\{1\.1\}\{\d+\}\{[^}]*\}\{([^}]+)\}", aux)
    require(len(set(dest)) == 2, f"Theorems in different parts must have distinct targets: {dest}")
    with pdf.open(work / "structure.pdf") as doc:
        toc = doc.get_toc()
        require(sum("第一章" in row[1] for row in toc) == 2, "Chapter numbering changed")
        require("结论索引" in toc[-1][1], "Appendix missing")
        require(len({link.get("page") for link in doc[-1].get_links()
                     if link.get("nameddest") in dest}) == 2, "Incorrect theorem links")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Include portable fonts and the manual")
    parser.add_argument("--fields", action="store_true", help="Test all 27 mistake field policies")
    parser.add_argument("--compare", type=Path, help="Compare with a previous test directory")
    args = parser.parse_args()
    directory = ROOT / "output" / "build"
    directory.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="regression-", dir=directory))
    print(f"Test files: {work}", flush=True)
    run(work, args.compare, args.full, args.fields)
    print(f"Passed. Test files: {work}")
